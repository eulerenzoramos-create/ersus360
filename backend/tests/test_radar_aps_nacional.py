"""Radar APS: regiões de saúde, comparação entre estados e ranking de todos os estados coletados."""
from __future__ import annotations

import httpx
import pytest
from sqlalchemy import func, select

from models.radar_aps import RadarApsMunicipio, RadarApsRegiaoSaude, RadarApsResultado
from routers import radar_aps_publico as publico
from services import radar_aps as radar
from services import radar_aps_coleta as coleta
from services import radar_aps_nacional as nacional
from tests.test_isolamento_tenant import _h, _token, ambiente  # noqa: F401 (fixture)
from tests.test_radar_aps import _fontes

GESTOR = "gestor.apui@teste.gov.br"
# trecho real do Portal de Dados Abertos do SUS, lido em 20/12/2026
APUI = {"codigo_uf": "13", "codigo_macrorregiao_saude": "1303", "macrorregiao_saude": "LESTE", "codigo_regiao_saude": "13003",
        "regiao_saude": "RIO MADEIRA", "codigo_municipio": "130014"}


@pytest.fixture(autouse=True)
def _limpa():
    nacional._memoria.clear(); publico._guardado.clear()
    yield
    nacional._memoria.clear(); publico._guardado.clear()


def _com_regioes(monkeypatch, resposta):
    """Acrescenta a fonte de regiões às fontes simuladas do teste original."""
    _fontes(monkeypatch)
    antes = coleta.httpx.AsyncClient

    def cliente(*a, **k):
        c = antes(*a, **k)
        original = c.get

        async def get(url, **kw):
            if url == coleta.REGIOES:
                assert kw["params"]["sigla_uf"] == "AM"
                return httpx.Response(resposta[0], json=resposta[1], request=httpx.Request("GET", url))
            return await original(url, **kw)
        c.get = get
        return c
    monkeypatch.setattr(coleta.httpx, "AsyncClient", cliente)


async def _roraima(S, otimo=2, regular=0):
    """Estado FICTÍCIO mínimo para a comparação."""
    async with S() as db:
        db.add(RadarApsMunicipio(ibge6="140010", ibge7="1400100", nome="Boa Vista", uf="RR", regiao="Norte", populacao=400000))
        db.add(RadarApsResultado(ibge6="140010", uf="RR", quadrimestre="2026Q2", indicadores=[], dimensoes=[], hash="x", componentes=[
            {"origem": "CVAT", "equipe": "eSF", "otimo": otimo, "bom": 0, "suficiente": 0, "regular": regular}]))
        await db.commit()


async def test_regiao_de_saude_na_coleta_e_no_filtro(ambiente, monkeypatch):
    c, S = ambiente["client"], ambiente["Session"]
    _com_regioes(monkeypatch, (200, {"macrorregiao_regiao_saude_municipios": [APUI, {**APUI, "codigo_uf": "11", "codigo_municipio": "110001"}]}))
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM", forcar=True)
        assert (await db.execute(select(func.count()).select_from(RadarApsRegiaoSaude))).scalar() == 1     # linha de outra UF é descartada
    h = _h(await _token(c, GESTOR))
    d = (await c.get("/api/radar-aps/ranking?regiao_saude=13003", headers=h)).json()
    assert [m["nome"] for m in d["municipios"]] == ["Apuí"] and d["municipios"][0]["regiao_saude"] == "RIO MADEIRA"
    assert d["macros"] == [{"id": "1303", "nome": "LESTE"}] and d["regioes_saude"][0]["macro"] == "1303"
    assert len((await c.get("/api/radar-aps/ranking?macro=9999", headers=h)).json()["municipios"]) == 0
    m = (await c.get("/api/radar-aps/municipio/1300144", headers=h)).json()
    assert (m["regiao_saude"], m["macrorregiao"]) == ("RIO MADEIRA", "LESTE") and m["indicadores"]


@pytest.mark.parametrize("resposta", [(503, {}), (200, {"outra": 1}), (200, {"macrorregiao_regiao_saude_municipios": [{"codigo_uf": "13"}]})])
async def test_falha_nas_regioes_nao_derruba_a_coleta(ambiente, monkeypatch, resposta):
    S = ambiente["Session"]
    async with S() as db:
        db.add(RadarApsRegiaoSaude(ibge6="130014", uf="AM", regiao_co="13003", regiao_nome="RIO MADEIRA", macro_co="1303", macro_nome="LESTE"))
        await db.commit()
    _com_regioes(monkeypatch, resposta)
    async with S() as db:
        assert (await coleta.sincronizar_uf(db, "AM", forcar=True))["novos"] > 0
        assert (await db.get(RadarApsRegiaoSaude, "130014")).regiao_nome == "RIO MADEIRA"                  # o que já havia fica


def test_brasil_liga_as_27(monkeypatch):
    monkeypatch.setenv("RADAR_APS_UFS", " br ")
    assert len(coleta.ufs_habilitadas()) == 27
    monkeypatch.delenv("RADAR_APS_UFS")
    assert coleta.ufs_habilitadas() == ["AM"]


def test_posicoes_com_empate():
    assert radar.posicoes({"a": 90.0, "b": 80.0, "c": 80.0, "d": 70.0, "e": None}) == {"a": 1, "b": 2, "c": 2, "d": 4}


async def test_entre_estados_e_todos_os_municipios(ambiente, monkeypatch):
    c, S = ambiente["client"], ambiente["Session"]
    monkeypatch.setenv("RADAR_APS_UFS", "AM,RR,AC")
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM", forcar=True)
    await _roraima(S)
    h = _h(await _token(c, GESTOR))
    e = (await c.get("/api/radar-aps/estados?recorte=vinculo&uf_destaque=AM", headers=h)).json()
    assert [x["uf"] for x in e["estados"]] == ["RR", "AM"] and e["estados"][0]["indice"] == 100.0
    assert e["completo"] is False and e["sem_dado"] == ["Acre"] and e["estados"][1]["do_usuario"]
    # o índice do estado é a média de todas as avaliações, não a média dos municípios
    async with S() as db:
        comp = [x for r in (await db.execute(select(RadarApsResultado.componentes).where(
            RadarApsResultado.uf == "AM", RadarApsResultado.quadrimestre == "2026Q2"))).scalars() for x in r]
    assert e["estados"][1]["indice"] == radar.calcular(comp, "vinculo")["indice"]
    assert (await c.get("/api/radar-aps/nacional", headers=h)).json()["meu_municipio"] is None      # sem escolha, sem destaque
    n = (await c.get("/api/radar-aps/nacional?municipio=1300144", headers=h)).json()
    uf = (await c.get("/api/radar-aps/ranking?municipio=1300144", headers=h)).json()
    no_uf = next(m for m in uf["municipios"] if m["do_usuario"])
    assert n["avaliados"] == 6 and n["meu_municipio"]["indice"] == no_uf["indice"]
    assert n["meu_municipio"]["posicao"] == no_uf["posicao_uf"] + 1                                       # Boa Vista entra na frente
    b = (await c.get("/api/radar-aps/nacional?busca=APUI", headers=h)).json()
    assert [(m["nome"], m["posicao"]) for m in b["municipios"]] == [("Apuí", n["meu_municipio"]["posicao"])]   # busca não muda a posição
    assert (await c.get("/api/radar-aps/nacional?porte=acima100&municipio=1300144", headers=h)).json()["meu_municipio"] is None
    assert (await c.get("/api/radar-aps/nacional?pagina=9", headers=h)).json()["municipios"] == []
    monkeypatch.setenv("RADAR_APS_UFS", "AM")                                                             # estado desligado sai da conta
    assert (await c.get("/api/radar-aps/nacional", headers=h)).json()["avaliados"] == 5


async def test_calculo_guardado_muda_com_nova_coleta(ambiente, monkeypatch):
    S = ambiente["Session"]
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM", forcar=True)
        await nacional.estados(db)
        antes = set(nacional._memoria)
        await nacional.estados(db)
        assert set(nacional._memoria) == antes
        await coleta.sincronizar_uf(db, "AM", forcar=True)
        await nacional.estados(db)
        assert nacional._memoria and not antes & set(nacional._memoria)                  # só fica o cálculo da coleta nova


async def test_publico_sem_marca_de_sessao(ambiente, monkeypatch):
    c, S = ambiente["client"], ambiente["Session"]
    for rota in ("estados", "nacional"):
        assert (await c.get(f"/api/radar-aps/{rota}")).status_code == 401
        assert (await c.get(f"/api/publico/radar-aps/{rota}")).status_code == 404                          # fechada por padrão
    monkeypatch.setenv("RADAR_APS_PUBLICO", "1")
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM", forcar=True)
    for rota in ("estados", "nacional"):
        r = await c.get(f"/api/publico/radar-aps/{rota}")
        assert r.status_code == 200 and "do_usuario" not in r.text and "meu_municipio" not in r.text
    for ruim in ("ranking?macro=9999", "ranking?regiao_saude=9999", "estados?quadrimestre=1999Q1", "nacional?quadrimestre=1999Q1"):
        assert (await c.get(f"/api/publico/radar-aps/{ruim}")).status_code == 404
    ids = [x["id"] for x in (await c.get("/api/publico/radar-aps/nacional")).json()["quadrimestres"]]
    assert (await c.get(f"/api/publico/radar-aps/nacional?quadrimestre={ids[-1]}")).json()["quadrimestre"] == ids[-1]
    guardadas = len(publico._guardado)
    assert (await c.get("/api/publico/radar-aps/nacional?busca=apui")).json()["encontrados"] == 1
    assert len(publico._guardado) == guardadas                                                            # busca não ocupa a memória


async def test_duas_coletas_ao_mesmo_tempo(ambiente, monkeypatch):
    """Botão e rotina diária juntos: a segunda desiste sem erro e sem desfazer a primeira."""
    S = ambiente["Session"]
    _fontes(monkeypatch)
    original = coleta._guardar

    async def com_concorrente(db, uf, quad, por_mun, resumo):
        await original(db, uf, quad, por_mun, resumo)
        ibge6 = next(iter(por_mun))
        db.add(RadarApsResultado(ibge6=ibge6, uf=uf, quadrimestre=quad, componentes=[], indicadores=[], dimensoes=[], hash="y", versao=1))
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM", forcar=True)
        n = (await db.execute(select(func.count()).select_from(RadarApsResultado))).scalar()
        monkeypatch.setattr(coleta, "_guardar", com_concorrente)
        with pytest.raises(coleta.ColetaRecente):
            await coleta.sincronizar_uf(db, "AM", forcar=True)
        assert (await db.execute(select(func.count()).select_from(RadarApsResultado))).scalar() == n


def test_pagina_publica_abre_no_estado_piloto(monkeypatch):
    monkeypatch.setenv("RADAR_APS_UFS", "BR")
    assert publico._uf(None) == "AM" and publico._uf("RR") == "RR"
    monkeypatch.setenv("RADAR_APS_UFS", "RR,RO")
    assert publico._uf(None) == "RR"


async def test_analise_do_estado_com_regioes_e_brasil(ambiente, monkeypatch):
    """Regiões e Roraima FICTÍCIOS (só estrutura): ranking por região, posição no Brasil e simulação."""
    c, S = ambiente["client"], ambiente["Session"]
    monkeypatch.setenv("RADAR_APS_UFS", "AM,RR")
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    outro = {**APUI, "codigo_municipio": "130260", "codigo_regiao_saude": "13001", "regiao_saude": "REGIAO TESTE",
             "codigo_macrorregiao_saude": "1301", "macrorregiao_saude": "MACRO TESTE"}
    _com_regioes(monkeypatch, (200, {"macrorregiao_regiao_saude_municipios": [
        APUI, {**APUI, "codigo_municipio": "130002"}, outro]}))
    assert (await c.post("/api/radar-aps/sincronizar", headers=h)).status_code == 200
    await _roraima(S)

    e = (await c.get("/api/radar-aps/analise", headers=h)).json()
    rm = next(r for r in e["regioes_saude"] if r["nome"] == "RIO MADEIRA")
    assert rm["municipios"] == 2 and rm["lider"] and rm["posicao"] in (1, 2)
    assert {m["nome"] for m in e["macrorregioes"]} == {"LESTE", "MACRO TESTE"}
    ap = next(m for m in e["municipios"] if m["ibge"] == "1300144")
    assert ap["total_regiao"] == 2 and ap["posicao_regiao"] in (1, 2) and ap["macrorregiao"] == "LESTE"
    assert e["brasil"]["municipios"] == 6 and e["brasil"]["estados_com_dado"] == 2
    assert ap["posicao_brasil"] >= ap["recortes"]["geral"]["posicao_uf"] and ap["total_brasil"] == 6
    assert e["estado"]["geral"]["estados"] == 2 and e["estado"]["geral"]["posicao_entre_estados"] in (1, 2)

    # raio-x de um município de outro estado
    rr = (await c.get("/api/radar-aps/raiox/1400100", headers=h)).json()
    assert rr["uf"] == "RR" and rr["geral"]["indice"] == 100.0 and rr["posicoes"]["brasil"][0] == 1
    a = (await c.get("/api/radar-aps/raiox/1300144", headers=h)).json()
    assert a["regiao_saude"] == "RIO MADEIRA" and a["posicoes"]["regiao_saude"][1] == 2
    assert all(x["posicao_brasil"] <= a["posicoes"]["brasil"][0] for x in a["cenarios"])
