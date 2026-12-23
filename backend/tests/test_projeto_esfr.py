"""Projeto da equipe ribeirinha (eSFR): somas, conferência, mapa, documento e isolamento entre municípios. Tudo FICTÍCIO."""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime

import pytest
from PIL import Image

from models.cnes_xml import CnesXmlImportacao
from models.projeto_esfr import ProjetoEsfr
from services import projeto_esfr as E
from services import projeto_esfr_documento as doc
from services import projeto_esfr_geo as geo
from services import projeto_esfr_normas as N
from services import radar_aps_saida as saida
from tests.test_isolamento_tenant import _auditoria, _h, _token, ambiente  # noqa: F401 (fixture)

GESTOR, CONSULTA, OUTRO = "gestor.apui@teste.gov.br", "ana.consulta@apui.gov.br", "gestor.b@teste.gov.br"
URL = "/api/projeto-esfr"


def _dados(**k) -> dict:
    com = lambda i, nome, p, f, lat, lon: {"id": i, "nome": nome, "rio": "Rio Teste", "localizacao": "Margem direita, subindo o rio",   # noqa: E731
                                           "pessoas": p, "familias": f, "ponto": {"lat": lat, "lon": lon, "origem": "GPS", "conferido": True}}
    return {"equipe": {"solicitacao": "mudanca", "nome": "EQUIPE TESTE", "unidade": "UBS Teste", "cnes": "1234567", "ine_esf": "0000000001",
                       "ine_esb": "0000000002", "saude_bucal": "I", "ponto": {"lat": -7.5, "lon": -60.6}},
            "comunidades": [com("a", "Água Boa", 100, 20, -7.4, -60.6), com("b", "São João", 50, 10, -7.6, -60.7), com("c", "Três Barras", 30, 6, -7.6, -60.5)],
            "apoios": [{"id": "ap1", "nome": "Escola Teste", "codigo_tipo": "INEP", "codigo": "13000001", "sede": "a", "localizacao": "Centro", "comunidades": ["a", "b"]}],
            "transportes": [{"id": "t1", "nome": "Barco 1", "localizacao": "Porto", "comunidades": ["b", "c"]}],
            "profissionais": [{"grupo": "minima", "categoria": c} for c in ("medico", "enfermeiro", "aux_tec_enfermagem", "dentista", "aux_tec_saude_bucal")]
            + [{"grupo": "ampliada", "categoria": "aux_tec_enfermagem", "quantidade": 10}, {"grupo": "ampliada", "categoria": "nivel_superior", "quantidade": 2},
               {"grupo": "ampliada", "categoria": "microscopista", "quantidade": 3}],
            "viagens": [{"dias": "1 a 3", "percurso": "Sede", "comunidades": ["a", "b"]}, {"dias": "18", "atividade": "Educação permanente"}],
            "percursos": [[[-7.5, -60.6], [-7.6, -60.7]]], **k}


async def _params(Session):
    async with Session() as db:
        return await E.parametros(db, 1)


async def _sem_fundo(*_):
    return None


def _textos(achados, nivel=None):
    return " | ".join(x["texto"] for x in achados if nivel in (None, x["nivel"]))


def test_soma_vem_so_das_comunidades():
    d = E.Dados.model_validate(_dados())
    assert E.soma(d) == {"comunidades": 3, "pessoas": 180, "familias": 36, "incompleta": False}
    assert E.soma(d, ["a", "a", "b", "zz"])["pessoas"] == 150


async def test_estimativa_segue_a_norma_e_o_limite(ambiente):
    p = await _params(ambiente["Session"])
    e = E.estimativa(E.Dados.model_validate(_dados()), p)
    assert e["total_mensal"] == 24000 + 10 * 2375 + 2 * 5000 + 4000 + 6000 and e["implantacao"] is None
    assert any("microscopistas" in x for x in e["nao_somado"])
    muitos = E.Dados.model_validate(_dados(apoios=[{"id": f"p{i}"} for i in range(6)], equipe={"solicitacao": "nova"}))
    e = E.estimativa(muitos, p)
    assert next(x for x in e["linhas"] if x["item"] == "Unidade de apoio")["total"] == 16000 and e["implantacao"]["valor"] == 50000


async def test_conferencia_aponta_os_erros(ambiente):
    p = await _params(ambiente["Session"])
    d = _dados()
    d["profissionais"][5]["quantidade"] = 12
    d["comunidades"][2]["ponto"] = {}
    d["transportes"].append({"id": "t2", "nome": "Barco 2", "comunidades": ["b"]})
    d["equipe"]["ine_esf"] = "0000000002"
    cnes = {"data": "2026-09-28", "equipes": {"0000000002": {"ine": "0000000002", "nome": "X", "tp_equipe": "71"}}}
    quadrado = [[(-7.45, -61), (-7.45, -60), (-7, -60), (-7, -61)]]
    r = E.conferir(E.Dados.model_validate(d), p, cnes, quadrado, ["ap1"])
    erros, atencao = _textos(r, "erro"), _textos(r, "atencao")
    for x in ("12 pedidos; a norma permite até 11", "1 sem coordenada: Três Barras", "Fora do cronograma de viagens: Três Barras", "mas no CNES é uma equipe de Saúde Bucal",
              "estão iguais"):
        assert x in erros, x
    assert "Em mais de uma das embarcações: São João" in atencao and "mapa simplificado do IBGE" in atencao and "São João" in atencao
    assert "(embarcações): Barco 1, Barco 2" in atencao and "(unidades de apoio): Escola" not in atencao and "foto" not in erros
    assert "Com INEP no lugar do CNES: Escola Teste" in atencao and "sem os dias do mês" in atencao


async def test_dias_do_mes_60_dias_e_rio_obrigatorio(ambiente):
    p = await _params(ambiente["Session"])
    d = _dados(viagens=[{"permanencia": "01º ao 06º dia", "comunidades": ["a", "b", "c"]}, {"permanencia": "7 a 13", "comunidades": ["a"]},
                        {"permanencia": "18º dia", "atividade": "Educação permanente"}])
    d["comunidades"][1]["rio"] = ""
    erros = _textos(E.conferir(E.Dados.model_validate(d), p, uf="AM"), "erro")
    assert "13 dia(s) de atendimento" in erros and "1 dia(s) de educação permanente" in erros and "1 sem rio de acesso, que o Gerência APS exige: São João" in erros
    d["viagens"][1]["permanencia"], d["viagens"][2]["permanencia"] = "7 a 14", "18 e 19"
    r = E.conferir(E.Dados.model_validate(d), p, uf="AM")
    assert "atendimento;" not in _textos(r, "erro") and "1 viagem(ns) sem os dias" in _textos(r, "atencao")


@pytest.mark.parametrize("texto,dias", [("03º ao 06º dia", {3, 4, 5, 6}), ("dia 5", {5}), ("18º dia", {18}), ("1-3", {1, 2, 3}), ("3 dias", None), ("", None), ("6 a 3", None), ("1 a 40", None),
                                        ("2h", None), ("1 a 3 horas", None)])
def test_le_os_dias_da_permanencia(texto, dias):
    assert N.dias_de(texto) == dias


async def test_limites_por_territorio(ambiente):
    p = await _params(ambiente["Session"])
    assert [N.territorio("", u) for u in ("AM", "MA", "MS", "SP", None)] == ["rio_al", None, None, "rio_fora", None]
    cheio, log = E.limites(p, "rio_al")
    assert cheio["aux_tec_enfermagem"] == 11 and log == {"embarcacao": 4, "pickup": 2, "apoio": 4}
    assert E.limites(p, "costa_al") == ({k: v // 2 for k, v in cheio.items()}, log)                        # só os profissionais caem pela metade
    prof, log = E.limites(p, "rio_fora")
    assert prof["aux_tec_enfermagem"] == 5 and prof["nivel_superior"] == 1 and log == {"embarcacao": 2, "pickup": 1, "apoio": 2}
    d = E.Dados.model_validate(_dados())
    assert "10 pedidos; a norma permite até 5" in _textos(E.conferir(d, p, uf="SP"), "erro")
    assert "Informe o tipo de território" in _textos(E.conferir(d, p, uf="MA"), "erro")
    assert "território" not in _textos(E.conferir(d, p, uf="AM"))
    assert E.estimativa(d, p, "SP")["total_mensal"] == 24000 + 5 * 2375 + 5000 + 4000 + 6000


def test_matriz_e_folha_do_gerencia_aps():
    assert all(m["url"].startswith("https://") and ".gov.br/" in m["url"] and m["documento"] and m["redacao_em"] <= m["conferido_em"] for m in N.MATRIZ)
    assert set(N._PASSOS) == set(E.SOLICITACOES) and not any("282" in str(x) for x in (N.MATRIZ, N.BASE_NORMATIVA, N._PASSOS))
    assert "Confirme" in str(N.passos("mudanca")) and "Confirme" not in str(N.passos("mudanca", documento=True))
    f = N.folha(E.Dados.model_validate(_dados()), "AM")
    assert f["territorio"].startswith("Rios (Amazônia Legal") and f["ine"] == "0000000001"
    assert f["comunidades"][0] == {"nome": "Água Boa", "pessoas": 100, "hidrografia": "Rio Teste"}
    assert {c["nome"]: c["quantidade"] for c in f["componentes"]}["Auxiliar ou técnico de enfermagem"] == 10


def test_dados_recusam_coordenada_trocada_e_campo_estranho():
    for ruim in ({"lat": -60.6, "lon": -7.5}, {"lat": 1, "cpf": "x"}):
        with pytest.raises(ValueError):
            E.Ponto.model_validate(ruim)


KML = """<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>
<Placemark><name>Água  Boa</name><Point><coordinates>-60.6,-7.4,0</coordinates></Point></Placemark>
<Placemark><name>Fora</name><Point><coordinates>10,50</coordinates></Point></Placemark>
<Placemark><name>Rota</name><LineString><coordinates>-60.6,-7.4 -60.7,-7.6</coordinates></LineString></Placemark>
<Placemark><name>Área</name><Polygon><outerBoundaryIs><LinearRing><coordinates>-60,-7 -61,-7 -61,-8 -60,-7</coordinates></LinearRing></outerBoundaryIs>
<innerBoundaryIs><LinearRing><coordinates>-60.5,-7.1 -60.6,-7.1 -60.6,-7.2 -60.5,-7.1</coordinates></LinearRing></innerBoundaryIs></Polygon></Placemark></Document></kml>""".encode()


def test_le_kml_kmz_e_gpx():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("doc.kml", KML)
    for arq in (KML, b.getvalue()):
        r = geo.ler_arquivo(arq)
        assert r["pontos"] == [{"nome": "Água Boa", "lat": -7.4, "lon": -60.6}] and len(r["linhas"][0]["pontos"]) == 2
        assert len(r["areas"]) == 1 and r["areas"][0]["pontos"][0] == (-7.0, -60.0)
    g = geo.ler_arquivo(b'<gpx><wpt lat="-7.4" lon="-60.6"><name>P</name></wpt><trk><trkseg><trkpt lat="-7.4" lon="-60.6"/><trkpt lat="-7.5" lon="-60.6"/></trkseg></trk></gpx>')
    assert g["pontos"][0]["nome"] == "P" and len(g["linhas"]) == 1


@pytest.mark.parametrize("ruim", [b"", b"nada", b"PK\x03\x04quebrado", b"<kml/>", b'<!DOCTYPE k [<!ENTITY a "b">]><kml>&a;</kml>',
                                  '<!DOCTYPE k [<!ENTITY a "b">]><kml>&a;</kml>'.encode("utf-16")])
def test_arquivo_ruim_e_recusado(ruim):
    with pytest.raises(geo.ArquivoInvalido):
        geo.ler_arquivo(ruim)


def test_area_e_distancia():
    d = E.Dados.model_validate(_dados())
    c = geo.cobertura(d)
    assert not c["informada"] and len(c["contorno"]) == 3 and 240 < c["km2"] < 250      # triângulo de 0,2° x 0,2°
    assert 11 < c["distancias"]["a"] < 11.3
    assert geo.envoltoria([(-7, -60), (-7.1, -60), (-7.2, -60)]) == []                   # em linha reta não há área


async def test_mapa_sem_ponto_e_sem_fundo():
    assert await geo.mapa_png(E.Dados(), None, "Apuí/AM", _sem_fundo) is None
    png = await geo.mapa_png(E.Dados.model_validate(_dados()), None, "Apuí/AM", _sem_fundo)
    assert Image.open(io.BytesIO(png)).size == (2500, 1376)


async def test_documento_com_mapa_foto_e_somas_iguais(ambiente):
    from docx import Document
    d = E.Dados.model_validate(_dados())
    b = io.BytesIO()
    Image.new("RGB", (3000, 1000), "green").save(b, "PNG")
    foto = geo.foto_jpeg(b.getvalue())
    assert Image.open(io.BytesIO(foto)).size == (1400, 467)
    png = await geo.mapa_png(d, None, "Apuí/AM", _sem_fundo)
    m = doc.montar(d, "Apuí", "AM", await _params(ambiente["Session"]), png, [("ap1", foto, "Fachada"), ("excluido", foto, "Sobra")])
    assert m.titulo == ("Projeto de mudança da modalidade Estratégia Saúde da Família para Estratégia Saúde da Família Ribeirinha Ampliada "
                        "com Saúde Bucal Modalidade I – UBS Teste")
    w = Document(io.BytesIO(saida.gerar(m, "docx")))
    texto = "\n".join([p.text for p in w.paragraphs] + ["|".join(c.text for c in r.cells) for t in w.tables for r in t.rows])
    assert len(w.inline_shapes) == 2 and "Fachada" in texto and "Sobra" not in texto
    for x in ("Total|—|—|—|180|36", "Nota Técnica nº 53/2026", "Escola Teste|INEP 13000001|Água Boa, São João|Água Boa: Centro|—|150", "Barco 1|São João, Três Barras|Porto|—|80", "[INFORMAR: CNPJ do FMS]"):
        assert x in texto, x
    assert "282/2023" not in texto and "282/2023" not in m.rodape and "Fotos das embarcações" not in texto
    assert saida.gerar(m, "pdf")[:4] == b"%PDF"
    vazio = doc.montar(E.Dados(), "Apuí", "AM", await _params(ambiente["Session"]), None, [])
    assert all(saida.gerar(vazio, f) for f in ("docx", "pdf"))


async def test_rotas_ciclo_completo_e_isolamento(ambiente, monkeypatch):
    monkeypatch.setattr(geo.mapa_png, "__defaults__", (_sem_fundo,))
    c, S = ambiente["client"], ambiente["Session"]
    g, leitor, outro = [_h(await _token(c, u)) for u in (GESTOR, CONSULTA, OUTRO)]
    assert (await c.get(URL)).status_code == 401
    async with S() as db:
        db.add(CnesXmlImportacao(municipio_id=ambiente["ids"]["apui"], municipio_ibge="1300144", data_arquivo="2026-09-28", totais="{}", importado_em=datetime.utcnow(),
                                 dados=json.dumps({"equipes": [{"ine": "0000000001", "nome": "Y", "tp_equipe": "71", "cnes": "1"}]})))
        await db.commit()
    assert (await c.post(URL, json={"titulo": "Teste"}, headers=leitor)).status_code == 403
    pid = (await c.post(URL, json={"titulo": "Teste", "dados": _dados()}, headers=g)).json()["id"]
    p = (await c.get(f"{URL}/{pid}", headers=leitor)).json()
    assert p["soma"]["pessoas"] == 180 and p["pode_editar"] is False and "equipe de Saúde Bucal" in _textos(p["conferencia"])
    assert p["normas"]["matriz"] and p["normas"]["folha"]["ine"] == "0000000001" and p["dados"]["equipe"]["territorio"] == ""
    corpo = {"titulo": "Teste 2", "dados": p["dados"], "versao": 1}
    assert (await c.put(f"{URL}/{pid}", json=corpo, headers=g)).json()["versao"] == 2
    assert (await c.put(f"{URL}/{pid}", json=corpo, headers=g)).status_code == 409
    assert (await c.post(f"{URL}/importar-mapa", files={"arquivo": ("a.kml", KML)}, headers=g)).json()["pontos"][0]["nome"] == "Água Boa"
    assert (await c.post(f"{URL}/importar-mapa", files={"arquivo": ("a.kml", b"x")}, headers=g)).status_code == 422
    b = io.BytesIO()
    Image.new("RGB", (40, 30)).save(b, "PNG")
    envio = {"data": {"alvo": "ap1", "legenda": "Fachada"}, "files": {"arquivo": ("f.png", b.getvalue())}}
    fid = (await c.post(f"{URL}/{pid}/fotos", headers=g, **envio)).json()["id"]
    assert (await c.post(f"{URL}/{pid}/fotos", headers=g, data=envio["data"], files={"arquivo": ("f.png", b"<svg/>")})).status_code == 422
    assert (await c.get(f"{URL}/{pid}/fotos/{fid}", headers=g)).content[:2] == b"\xff\xd8"
    for f, ini in (("docx", b"PK"), ("pdf", b"%PDF"), ("png", b"\x89PNG")):
        r = await c.post(f"{URL}/{pid}/documento", json={"formato": f}, headers=leitor)
        assert r.status_code == 200 and r.content.startswith(ini)
    # outro município não vê, não altera e não baixa
    assert (await c.get(URL, headers=outro)).json()["projetos"] == []
    for r in (await c.get(f"{URL}/{pid}", headers=outro), await c.put(f"{URL}/{pid}", json={**corpo, "versao": 2}, headers=outro), await c.delete(f"{URL}/{pid}", headers=outro),
              await c.get(f"{URL}/{pid}/fotos/{fid}", headers=outro), await c.post(f"{URL}/{pid}/documento", json={"formato": "pdf"}, headers=outro)):
        assert r.status_code in (403, 404)
    assert (await c.delete(f"{URL}/{pid}/fotos/{fid}", headers=g)).status_code == 200
    assert (await c.delete(f"{URL}/{pid}", headers=g)).status_code == 200
    assert (await c.get(f"{URL}/{pid}", headers=g)).status_code == 404
    async with S() as db:
        assert (await db.get(ProjetoEsfr, pid)).excluido_em                            # some da tela, mas o registro fica
    assert len(await _auditoria(S, "PROJETO_ESFR_DOCUMENTO")) == 3


async def test_link_curto_do_google_maps_so_consulta_o_google():
    import httpx

    vistos = []

    def cliente(destino):
        def responde(req):
            vistos.append(str(req.url))
            return httpx.Response(302, headers={"location": destino})
        return httpx.AsyncClient(transport=httpx.MockTransport(responde), follow_redirects=False)

    bom = "https://www.google.com/maps?q=-7.5,-60.6"
    assert await geo.abrir_link_curto("https://maps.app.goo.gl/AbC123?g_st=aw", cliente(bom)) == bom
    assert vistos == ["https://maps.app.goo.gl/AbC123"]
    for destino in ("http://169.254.169.254/", "https://google.com.exemplo.net/maps", "https://www.google.com@exemplo.net/", ""):
        with pytest.raises(geo.ArquivoInvalido):
            await geo.abrir_link_curto("https://goo.gl/maps/AbC123", cliente(destino))
    vistos.clear()
    for link in ("http://localhost/AbC123", "https://maps.app.goo.gl.exemplo.net/AbC123", "https://exemplo.net/?u=https://maps.app.goo.gl/AbC123"):
        with pytest.raises(geo.ArquivoInvalido):
            await geo.abrir_link_curto(link, cliente(bom))
    assert vistos == []


def test_kml_so_com_link_de_rede_explica_como_exportar():
    with pytest.raises(geo.ArquivoInvalido, match="Exporte de novo"):
        geo.ler_arquivo(b"<kml><Document><NetworkLink><Link><href>https://x</href></Link></NetworkLink></Document></kml>")


async def test_abrir_link_exige_perfil_de_edicao(ambiente):
    c = ambiente["client"]
    corpo = {"link": "https://exemplo.net/AbC123"}
    assert (await c.post(f"{URL}/abrir-link", json=corpo)).status_code == 401
    assert (await c.post(f"{URL}/abrir-link", json=corpo, headers=_h(await _token(c, CONSULTA)))).status_code == 403
    assert (await c.post(f"{URL}/abrir-link", json=corpo, headers=_h(await _token(c, GESTOR)))).status_code == 422
