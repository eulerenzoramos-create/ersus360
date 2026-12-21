"""Radar APS (entrega 1): coleta pública em lote, índice próprio, ranking e histórico.
Amostra real do SIAPS de cinco municípios do Amazonas, lida em 19/12/2026 (tests/dados/radar_aps_am_20261219.json)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from models.radar_aps import RadarApsColeta, RadarApsResultado
from services import radar_aps as radar
from services import radar_aps_coleta as coleta
from tests.test_isolamento_tenant import _auditoria, _h, _token, ambiente  # noqa: F401 (fixture)

_CLIENTE_REAL = httpx.AsyncClient
REAL = json.loads((Path(__file__).parent / "dados" / "radar_aps_am_20261219.json").read_text(encoding="utf-8"))
MUN = {"1300144": ("Apuí", 21971), "1300029": ("Alvarães", 16938), "1303502": ("Pauini", 19000),
       "1302603": ("Manaus", 2300000), "1300201": ("Atalaia do Norte", 15000)}


def _fontes(monkeypatch, dados=None, falhar_em=None):
    dados = dados or REAL

    def handler(req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        if falhar_em and falhar_em in url:
            return httpx.Response(502, text="Bad Gateway")
        if "/localidades/" in url:
            return httpx.Response(200, json=[{"id": int(k), "nome": v[0], "regiao-imediata": {
                "nome": "Manaus" if k == "1302603" else "Interior",
                "regiao-intermediaria": {"nome": "X", "UF": {"regiao": {"nome": "Norte"}}}}} for k, v in MUN.items()])
        if "/agregados/6579/" in url:
            return httpx.Response(200, json=[{"resultados": [{"series": [
                {"localidade": {"id": k}, "serie": {"2026": str(v[1])}} for k, v in MUN.items()]}]}])
        if "/malhas/" in url:
            return httpx.Response(200, json={"type": "FeatureCollection", "features": [{"properties": {"codarea": "1300144"}}]})
        if url.endswith("/filtros/competencias"):
            return httpx.Response(200, json=[{"nuCompetencia": q, "quadrimestre": True} for q in dados])
        corpo = json.loads(req.content)
        assert set(corpo["coMunicipioIbge"]) == {k[:6] for k in MUN}
        return httpx.Response(200, json=dados[corpo["nuQuadrimestre"][0]])
    monkeypatch.setattr(coleta.httpx, "AsyncClient",
                        lambda *a, **k: _CLIENTE_REAL(transport=httpx.MockTransport(handler), timeout=5))


def _apui(r):
    return next(m for m in r["municipios"] if m["ibge"] == "1300144")


# ── Índice ───────────────────────────────────────────────────────────────────

def test_indice_de_apui_com_o_resultado_oficial():
    comp = coleta.separar_por_municipio(REAL["2026Q2"])["130014"]["componentes"]
    v = radar.calcular(comp, "vinculo")
    assert [v[c] for c in radar.CLASSES] == [1, 5, 1, 2] and v["indice"] == 63.9   # 46.000 / 72.000
    assert radar.calcular(comp, "bucal")["indice"] == 84.0                        # 2 Ótimo + 8 Bom (80%)
    assert radar.calcular(comp, "emulti")["indice"] == 100.0
    g = radar.calcular(comp, "geral")
    assert g["avaliacoes"] == 30 and g["indice"] == 83.0


def test_escala_vem_das_tabelas_das_portarias():
    assert radar.ESCALA[("CVAT", "eSF")] == {"otimo": 1, "bom": .75, "suficiente": .5, "regular": .25}
    assert radar.ESCALA[("QUALIDADE", "eSB")] == {"otimo": 1, "bom": .8, "suficiente": .6, "regular": .4}


def test_sem_equipe_avaliada_nao_vira_zero_e_eapp_fica_fora():
    assert radar.calcular([], "geral")["indice"] is None
    assert radar.calcular([{"origem": "QUALIDADE", "equipe": "eAPP", "otimo": 1, "bom": 0, "suficiente": 0,
                            "regular": 0}])["avaliacoes"] == 0


def test_empate_ocupa_a_mesma_posicao():
    assert radar.posicoes({"a": 90, "b": 80, "c": 80, "d": 70, "e": None}) == {"a": 1, "b": 2, "c": 2, "d": 4}


@pytest.mark.parametrize("pop,esperado", [(20000, "ate20"), (20001, "ate50"), (50000, "ate50"), (100001, "acima100"),
                                          (None, None)])
def test_porte(pop, esperado):
    assert radar.porte(pop) == esperado


def test_ufs_habilitadas(monkeypatch):
    monkeypatch.delenv("RADAR_APS_UFS", raising=False)
    assert coleta.ufs_habilitadas() == ["AM"]
    monkeypatch.setenv("RADAR_APS_UFS", "am, RO,XX")
    assert coleta.ufs_habilitadas() == ["AM", "RO"]


# ── Coleta e API ─────────────────────────────────────────────────────────────

async def test_coleta_ranking_filtros_e_historico(ambiente, monkeypatch):
    c, S = ambiente["client"], ambiente["Session"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    vazio = (await c.get("/api/radar-aps/ranking", headers=h)).json()
    assert vazio["situacao_dado"] == "nao_disponivel" and vazio["municipios"] == []
    assert (await c.get("/api/radar-aps/malha", headers=h)).status_code == 404

    _fontes(monkeypatch)
    r = await c.post("/api/radar-aps/sincronizar", headers=h)
    assert r.status_code == 200 and r.json()["novos"] == 10, r.text
    assert await _auditoria(S, "RADAR_APS_SINCRONIZADO")
    assert (await c.post("/api/radar-aps/sincronizar", headers=h)).status_code == 429

    g = (await c.get("/api/radar-aps/ranking", headers=h)).json()
    assert not any(m["do_usuario"] for m in g["municipios"])      # nenhum município vem destacado por padrão
    g = (await c.get("/api/radar-aps/ranking?municipio=1300144", headers=h)).json()
    assert g["quadrimestre"] == "2026Q2" and g["quadrimestre_anterior"] == "2026Q1" and g["total_uf"] == 5
    assert _apui(g)["do_usuario"] and _apui(g)["indice"] == 83.0 and _apui(g)["porte"] == "ate50"
    pos = [m["posicao"] for m in g["municipios"]]
    assert pos == sorted(pos) and g["ultima_atualizacao"].endswith("Z")

    f = (await c.get("/api/radar-aps/ranking?porte=ate50&recorte=vinculo", headers=h)).json()
    assert [m["nome"] for m in f["municipios"]] == ["Apuí"] and _apui(f)["posicao"] == 1
    assert _apui(f)["posicao_uf"] >= 1 and _apui(f)["indice"] == 63.9

    m = (await c.get("/api/radar-aps/municipio/1300144", headers=h)).json()
    assert [x["quadrimestre"] for x in m["historico"]] == ["2026Q1", "2026Q2"]
    assert m["historico"][1]["recortes"]["geral"]["indice"] == 83.0 and m["indicadores"] and m["dimensoes"]
    # município de fora da sessão: permitido porque só há dado público agregado
    outro = await c.get("/api/radar-aps/municipio/1302603", headers=h)
    assert outro.status_code == 200 and outro.json()["nome"] == "Manaus"
    assert (await c.get("/api/radar-aps/municipio/9999999", headers=h)).status_code == 404
    assert (await c.get("/api/radar-aps/malha", headers=h)).json()["features"]


async def test_revisao_do_ms_preserva_versao_e_falha_nao_apaga(ambiente, monkeypatch):
    S = ambiente["Session"]
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM")
    async with S() as db:
        r = await coleta.sincronizar_uf(db, "AM", forcar=True)
        assert (r["novos"], r["revisados"], r["sem_mudanca"]) == (0, 0, 10)

    # o MS revisa Apuí; Manaus some da resposta (não pode ser apagado)
    rev = copy.deepcopy(REAL)
    for k, lista in rev["2026Q2"].items():
        rev["2026Q2"][k] = [i for i in lista if i["coMunicipioIbge"] != "130260"]
    for i in rev["2026Q2"]["classificacaoFinalComponente"]:
        if i["coMunicipioIbge"] == "130014" and i["tipoOrigem"] == "CVAT":
            i["qtdClassificacaoOtimo"], i["qtdClassificacaoBom"] = 2, 4
    _fontes(monkeypatch, rev)
    async with S() as db:
        assert (await coleta.sincronizar_uf(db, "AM", forcar=True))["revisados"] == 1
        vs = (await db.execute(select(RadarApsResultado).where(
            RadarApsResultado.ibge6 == "130014", RadarApsResultado.quadrimestre == "2026Q2")
            .order_by(RadarApsResultado.versao))).scalars().all()
        assert [(v.versao, v.ativa) for v in vs] == [(1, False), (2, True)]
        g = await radar.ranking(db, "AM", "1300144")
        assert next(m for m in g["municipios"] if m["nome"] == "Manaus")["indice"] is not None

    _fontes(monkeypatch, falhar_em="indicador-quadrimestre")
    async with S() as db:
        with pytest.raises(coleta.ColetaIndisponivel):
            await coleta.sincronizar_uf(db, "AM", forcar=True)
    async with S() as db:
        assert (await db.execute(select(func.count()).select_from(RadarApsResultado))).scalar() == 11
        ult = await coleta.ultima_coleta(db, "AM")
        assert isinstance(ult, RadarApsColeta) and not ult.sucesso and "502" in ult.erro
        g = await radar.ranking(db, "AM", "1300144")
        assert g["municipios"] and g["ultima_tentativa_falhou"]


async def test_sem_malha_a_coleta_continua(ambiente, monkeypatch):
    _fontes(monkeypatch, falhar_em="/malhas/")
    async with ambiente["Session"]() as db:
        assert (await coleta.sincronizar_uf(db, "AM"))["novos"] == 10
        assert await radar.malha(db, "AM") is None


async def test_exige_login_e_uf_habilitada(ambiente):
    c = ambiente["client"]
    for rota in ("ranking", "malha", "metodologia", "municipio/1300144"):
        assert (await c.get(f"/api/radar-aps/{rota}")).status_code == 401
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    assert (await c.post("/api/radar-aps/sincronizar?uf=SP", headers=h)).status_code == 422
    assert (await c.get("/api/radar-aps/ranking?uf=AMM", headers=h)).status_code == 422


async def test_metodologia_avisa_que_nao_e_nota_do_ms(ambiente):
    c = ambiente["client"]
    m = (await c.get("/api/radar-aps/metodologia", headers=_h(await _token(c, "gestor.apui@teste.gov.br")))).json()
    assert "Não é nota" in m["aviso"] and len(m["escalas"]) == 9
    assert all(e["norma"].startswith("PRT GM/MS") for e in m["escalas"])


def test_radar_so_le_tabelas_publicas():
    """Trava: o Radar mostra outros municípios, então não pode importar modelo com dado interno."""
    import re
    raiz = Path(__file__).resolve().parent.parent
    for arq in ("services/radar_aps.py", "services/radar_aps_coleta.py", "services/radar_aps_nacional.py", "routers/radar_aps_publico.py", "routers/radar_aps.py", "services/radar_aps_raiox.py"):
        modelos = set(re.findall(r"from models\.(\w+)", (raiz / arq).read_text(encoding="utf-8")))
        assert modelos <= {"radar_aps"}, (arq, modelos)
    from models import radar_aps as m
    for t in (m.RadarApsMunicipio, m.RadarApsResultado, m.RadarApsMalha, m.RadarApsColeta):
        assert "municipio_id" not in t.__table__.columns


async def test_analise_de_todos_os_municipios_do_estado(ambiente, monkeypatch):
    c = ambiente["client"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    assert (await c.get("/api/radar-aps/analise")).status_code == 401
    vazio = (await c.get("/api/radar-aps/analise", headers=h)).json()
    assert vazio["situacao_dado"] == "nao_disponivel" and vazio["municipios"] == []

    _fontes(monkeypatch)
    assert (await c.post("/api/radar-aps/sincronizar", headers=h)).status_code == 200
    assert not any(m["do_usuario"] for m in (await c.get("/api/radar-aps/analise", headers=h)).json()["municipios"])
    a = (await c.get("/api/radar-aps/analise?municipio=1300144", headers=h)).json()
    rk = (await c.get("/api/radar-aps/ranking", headers=h)).json()
    assert a["quadrimestre"] == "2026Q2" and a["quadrimestre_anterior"] == "2026Q1"
    assert len(a["municipios"]) == 5 and a["resumo"]["total"] == 5
    ap = _apui(a)
    assert ap["do_usuario"] and ap["recortes"]["geral"]["indice"] == 83.0 == _apui(rk)["indice"]
    assert ap["recortes"]["geral"]["posicao_uf"] == _apui(rk)["posicao_uf"]
    assert ap["recortes"]["vinculo"]["indice"] == 63.9
    assert a["medianas"]["geral"] == rk["mediana"]
    # cada recorte abaixo da mediana é mesmo menor que ela
    for m in a["municipios"]:
        for r in m["abaixo_da_mediana"]:
            assert m["recortes"][r]["indice"] < a["medianas"][r]
    # indicadores do estado: soma das contagens públicas de cada município, sem nome de equipe
    assert a["indicadores"] and all(set(i) >= {"nome", "equipe", "regular", "pct_abaixo_de_bom", "municipios"} for i in a["indicadores"])
    pct = [i["pct_abaixo_de_bom"] for i in a["indicadores"]]
    assert pct == sorted(pct, reverse=True)
    assert all("ine" not in i for i in a["indicadores"]) and all("ine" not in m for m in a["municipios"])
    antes = (await c.get("/api/radar-aps/analise?quadrimestre=2026Q1", headers=h)).json()
    assert antes["quadrimestre"] == "2026Q1" and antes["quadrimestre_anterior"] is None
    assert antes["resumo"]["melhoraram"] == antes["resumo"]["pioraram"] == 0


async def test_raiox_de_qualquer_municipio_e_simulacao(ambiente, monkeypatch):
    c = ambiente["client"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    assert (await c.get("/api/radar-aps/raiox/1300144")).status_code == 401
    _fontes(monkeypatch)
    assert (await c.post("/api/radar-aps/sincronizar", headers=h)).status_code == 200

    e = (await c.get("/api/radar-aps/analise", headers=h)).json()
    assert e["estado"]["geral"]["indice"] is not None and e["brasil"]["municipios"] == 5
    assert e["estado"]["geral"]["brasil"] == e["brasil"]["indice"]   # só AM no Radar: Brasil = AM
    ap = _apui(e)
    assert ap["posicao_brasil"] == ap["recortes"]["geral"]["posicao_uf"]
    for g in (e["regioes_saude"], e["macrorregioes"]):
        pos = [x["posicao"] for x in g if x["posicao"]]
        assert pos == sorted(pos)

    # outro município, de fora da sessão
    r = (await c.get("/api/radar-aps/raiox/1302603", headers=h)).json()
    assert r["nome"] == "Manaus" and r["situacao_dado"] == "oficial_publicado"
    a = (await c.get("/api/radar-aps/raiox/1300144", headers=h)).json()
    assert a["geral"]["indice"] == 83.0 and a["posicoes"]["estado"][0] == ap["recortes"]["geral"]["posicao_uf"]
    assert [x["id"] for x in a["componentes"]] == ["geral", "vinculo", "qualidade", "bucal", "emulti"]
    assert a["indicadores"] and all(i["total_uf"] >= 1 for i in a["indicadores"] if i["posicao_uf"])
    assert a["texto"] and "Apuí" in a["texto"][0] and a["vizinhos"]
    assert any(v["do_municipio"] for v in a["vizinhos"])
    assert all(i["abaixo_de_bom"] > 0 for i in a["pontos_que_faltam"])
    cen = {x["id"]: x for x in a["cenarios"]}
    # subir de faixa nunca piora o índice nem a posição; duas faixas ≥ uma faixa
    assert cen["uma"]["indice"] >= 83.0 and cen["duas"]["indice"] >= cen["uma"]["indice"]
    assert cen["duas"]["posicao_uf"] <= cen["uma"]["posicao_uf"] <= a["posicoes"]["estado"][0]
    assert cen["ate_bom"]["indice"] >= 83.0 and all(x["ganho"] >= 0 for x in a["cenarios"])
    assert (await c.get("/api/radar-aps/raiox/9999999", headers=h)).status_code == 404
    assert "ine" not in r and all("ine" not in i for i in r["indicadores"])
