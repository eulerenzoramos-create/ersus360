"""Radar APS (entrega 6): área pública sem login e conferência dos dados. SIAPS público = amostra real agregada; equipes FICTÍCIAS."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from models.radar_aps import RadarApsMunicipio
from models.siaps_publico import SiapsQuadrimestreEquipe
from routers import radar_aps_publico as publico
from services import radar_aps_coleta as coleta
from services import radar_aps_conferencia as conferencia
from tests.test_aps_simulador import _semear
from tests.test_isolamento_tenant import _h, _token, ambiente  # noqa: F401 (fixture)
from tests.test_radar_aps import _fontes
from tests.test_radar_aps_bucal_auditoria import _popular

BASE = "/api/publico/radar-aps"
GESTOR = "gestor.apui@teste.gov.br"


@pytest.fixture(autouse=True)
def _memoria_limpa():
    publico._guardado.clear()
    yield
    publico._guardado.clear()


async def test_nasce_fechada(ambiente, monkeypatch):
    monkeypatch.delenv("RADAR_APS_PUBLICO", raising=False)
    for rota in ("ranking", "malha", "metodologia", "municipio/1300144"):
        assert (await ambiente["client"].get(f"{BASE}/{rota}")).status_code == 404


async def test_aberta_so_com_dado_agregado(ambiente, monkeypatch):
    c, S, mid = ambiente["client"], ambiente["Session"], ambiente["ids"]["apui"]
    monkeypatch.setenv("RADAR_APS_PUBLICO", "1")
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM")
    await _popular(S, mid)                                              # dado interno fictício que não pode aparecer
    r = await c.get(f"{BASE}/ranking")
    d = r.json()
    assert r.status_code == 200 and "max-age" in r.headers["cache-control"] and d["uf_nome"] == "Amazonas"
    apui = next(m for m in d["municipios"] if m["ibge"] == "1300144")
    assert apui["indice"] == 83.0 and "do_usuario" not in apui and "ultima_tentativa_falhou" not in d
    m = await c.get(f"{BASE}/municipio/1300144")
    assert m.json()["nome"] == "Apuí" and (await c.get(f"{BASE}/malha")).json()["features"]
    tudo = r.text + m.text + (await c.get(f"{BASE}/metodologia")).text
    for proibido in ("EQUIPE A", "BUCAL", "FULANO", "0000000101", "CHAVE-SECRETA", '"ine"', '"cnes"', "municipio_id"):
        assert proibido not in tudo
    for ruim, cod in (("ranking?uf=SP", 404), ("ranking?uf=xx", 422), ("ranking?regiao=Inventada", 404), ("ranking?quadrimestre=2019Q1", 404),
                      ("malha?uf=SP", 404), ("municipio/9999999", 404), ("municipio/abc", 401)):
        assert (await c.get(f"{BASE}/{ruim}")).status_code == cod, ruim


async def test_nao_abre_o_resto_do_sistema(ambiente, monkeypatch):
    c = ambiente["client"]
    monkeypatch.setenv("RADAR_APS_PUBLICO", "1")
    for metodo in ("post", "put", "delete"):
        assert (await getattr(c, metodo)(f"{BASE}/ranking")).status_code in (401, 405)
    for rota in ("ranking", "painel", "conferencia", "financeiro", "plano", "documentos"):
        assert (await c.get(f"/api/radar-aps/{rota}")).status_code == 401
    for rota in ("/api/publico/outra", "/api/publico/radar-aps", "/api/publico/radar-aps/nada", "/api/publico/radar-aps/ranking/x", "/api/publico/radar-aps/../../radar-aps/painel", "/api/publico/radar-aps/%2e%2e/%2e%2e/radar-aps/painel"):
        assert (await c.get(rota)).status_code == 401, rota


async def test_memoria_evita_nova_consulta(ambiente, monkeypatch):
    c, S = ambiente["client"], ambiente["Session"]
    monkeypatch.setenv("RADAR_APS_PUBLICO", "1")
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM")
    vezes, original = [], publico.radar.ranking

    async def contar(*a, **k):
        vezes.append(1)
        return await original(*a, **k)
    monkeypatch.setattr(publico.radar, "ranking", contar)
    for _ in range(3):
        assert (await c.get(f"{BASE}/ranking?recorte=vinculo")).status_code == 200
    assert len(vezes) == 1
    monkeypatch.setattr(publico, "MAXIMO", 1)
    await c.get(f"{BASE}/ranking?recorte=bucal")
    assert len(publico._guardado) == 1


def test_router_publico_nao_importa_dado_interno():
    raiz = Path(__file__).resolve().parent.parent
    txt = (raiz / "routers/radar_aps_publico.py").read_text(encoding="utf-8")
    assert not re.findall(r"from models", txt)
    assert set(re.findall(r"from services import (\w+)", txt)) == {"radar_aps", "radar_aps_coleta", "radar_aps_nacional"}
    assert re.findall(r"@router\.(\w+)", txt) == ["get"] * 6


async def test_estado_padrao_e_o_da_sessao(ambiente, monkeypatch):
    c = ambiente["client"]
    h = _h(await _token(c, GESTOR))
    monkeypatch.setenv("RADAR_APS_UFS", "RO,AM")
    d = (await c.get("/api/radar-aps/ranking", headers=h)).json()
    assert d["uf"] == "AM" and [u["nome"] for u in d["ufs"]] == ["Rondônia", "Amazonas"]
    assert (await c.get("/api/radar-aps/ranking?uf=RO", headers=h)).json()["uf_nome"] == "Rondônia"
    monkeypatch.setenv("RADAR_APS_UFS", "RO")
    assert (await c.get("/api/radar-aps/ranking", headers=h)).json()["uf"] == "RO"
    assert set(coleta.NOME_UF) == set(coleta.COD_UF) and len(coleta.COD_UF) == 27


# ── Conferência dos dados ────────────────────────────────────────────────────

def _e(comp="CVAT", sg="eSF", cls="bom", inds=None, quad="2026Q2", ine="1"):
    return SiapsQuadrimestreEquipe(componente=comp, sg_equipe=sg, classificacao=cls, indicadores=inds, quadrimestre=quad, ine=ine, equipe=f"EQUIPE {ine}", equipe_valida=True)


def test_publico_x_restrito():
    pub = [{"origem": "CVAT", "equipe": "eSF", "otimo": 0, "bom": 2, "suficiente": 0, "regular": 0}]
    assert conferencia.publico_x_restrito(pub, [_e(), _e(), _e(sg="eSFR")]) == (1, [])     # vínculo da eSFR não é publicado: não é divergência
    total, dif = conferencia.publico_x_restrito(pub, [_e(), _e(cls="regular")])
    assert total == 1 and dif == ["Vínculo eSF: Bom 2 na pública e 1 na restrita; Regular 0 na pública e 1 na restrita"]


def test_indicadores_x_ficha():
    i = lambda s, c: [{"codigo": "B3", "score": s, "classificacao": c}]  # noqa: E731
    assert conferencia.indicadores_x_ficha([_e(inds=i(5, "otimo")), _e(inds=i(None, "regular"))]) == (1, [])
    assert conferencia.indicadores_x_ficha([_e(inds=i(5, "bom"))])[1] == ["EQUIPE 1, B3: SIAPS Bom, ficha técnica Ótimo"]
    assert conferencia.indicadores_x_ficha([_e(inds=i(5, "bom"), quad="2026Q1")]) == (0, [])   # faixa da época não cadastrada


async def test_conferencia_do_municipio(ambiente, monkeypatch):
    c, S, mid = ambiente["client"], ambiente["Session"], ambiente["ids"]["apui"]
    h = _h(await _token(c, GESTOR))
    vazio = (await c.get("/api/radar-aps/conferencia", headers=h)).json()
    assert vazio["sem_dado"] == 4 and all(i["resultado"].startswith("Falta") for i in vazio["itens"])      # sem dado nunca é "confere"
    _fontes(monkeypatch)
    async with S() as db:
        await coleta.sincronizar_uf(db, "AM")
        assert await db.get(RadarApsMunicipio, "130014")
    await _popular(S, mid)
    from sqlalchemy import delete
    from models.egestor_pagamento import EgestorPagamentoComponente, EgestorValidacaoEquipe
    async with S() as db:
        for m in (EgestorPagamentoComponente, EgestorValidacaoEquipe):
            await db.execute(delete(m))
        await db.commit()
    await _semear(S, mid, monkeypatch)
    d = {i["id"]: i for i in (await c.get("/api/radar-aps/conferencia", headers=h)).json()["itens"]}
    assert d["vinculo"]["situacao"] == "confere" and d["vinculo"]["resultado"] == "1 de 1 notas iguais"
    assert d["pagamento"]["situacao"] == "confere" and "10ª parcela/2026" in d["pagamento"]["nome"]
    assert d["publico_restrito"]["situacao"] == "diverge" and d["publico_restrito"]["divergencias"]         # equipes fictícias × dado real
    hb = _h(await _token(c, "gestor.b@teste.gov.br"))
    assert (await c.get("/api/radar-aps/conferencia", headers=hb)).json()["sem_dado"] == 4
