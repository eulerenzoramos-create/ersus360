"""Radar APS (entrega 3): cálculo do vínculo pela NT 30/2025, causas e simulação. Equipes FICTÍCIAS na parte de rotas.
OFICIAIS são totais por equipe do relatório CVAT do SIAPS (out/2026), sem nenhum dado de pessoa."""
from __future__ import annotations

import json

import pytest

from models.egestor_ausencia import EgestorAusencia, EgestorAusenciaColeta
from models.equipe_siaps import EquipeSiaps
from models.radar_aps import RadarApsMunicipio
from models.siaps_relatorio import SiapsRelatorio
from services import radar_aps_vinculo as v
from tests.test_isolamento_tenant import _h, _token, ambiente  # noqa: F401 (fixture)

# A, B, D, E, F, G, nota publicada pelo SIAPS (parâmetro 2.500)
OFICIAIS = [(6, 1652, 704, 286, 578, 69, 8.25), (6, 1686, 744, 321, 496, 56, 8.25), (9, 1640, 746, 276, 541, 49, 8.25),
            (8, 1070, 345, 160, 500, 52, 5.0), (14, 1744, 733, 344, 579, 57, 8.25), (2, 1770, 588, 278, 814, 70, 10.0),
            (6, 774, 234, 144, 352, 29, 3.25), (11, 1557, 608, 265, 595, 61, 8.25), (1, 746, 252, 133, 327, 25, 2.5)]


def _l(a, b, d, e, f, g, nota=None, i=None, j=None, ine="0000000101", nome="EQUIPE A", sigla="eSF", par=2500):
    return {"ine": ine, "equipe": nome, "sigla": sigla, "ubs": "UBS FICTICIA", "cnes": "0000001", "parametro": par, "A": a,
            "B": b, "C": a + b, "D": d, "E": e, "F": f, "G": g, "H": d + e + f + g, "I": i, "J": j, "K": d + e + f + g,
            "pontuacao": nota}


@pytest.mark.parametrize("caso", OFICIAIS)
def test_reproduz_as_notas_publicadas(caso):
    assert v.calcular(_l(*caso[:6]), 2500)["nota"] == caso[6]


@pytest.mark.parametrize("pontos,classe", [(449.9, "regular"), (450, "suficiente"), (649.9, "suficiente"), (650, "bom"),
                                           (850, "bom"), (850.1, "otimo")])
def test_limites_das_faixas(pontos, classe):
    assert v.calcular(_l(0, 0, pontos, 0, 0, 0), 1000)["acompanhamento"]["classificacao"] == classe


def test_satisfacao_soma_bonus_e_respeita_o_teto():
    base = _l(6, 1652, 704, 286, 578, 69, i=2000, j=100)
    m = v.calcular(base, 2500)
    assert (m["satisfacao"], m["nota"], m["classificacao"]) == ("acima5", 8.55, "otimo")
    assert v.calcular({**base, "J": 99}, 2500)["nota"] == 8.4
    assert v.calcular({**base, "J": None}, 2500)["bonus"] == 0
    assert v.calcular({**_l(2, 1770, 588, 278, 814, 70), "I": 10, "J": 10}, 2500)["nota"] == 10   # Y não passa de 7


def test_acima_do_limite_maximo_paga_no_maximo_bom():
    m = v.calcular(_l(0, 3751, 3000, 0, 0, 0), 2500)
    assert m["classificacao"] == "otimo" and m["acima_do_limite"] and m["classificacao_para_pagamento"] == "bom"
    assert not v.calcular(_l(0, 3750, 3000, 0, 0, 0), 2500)["acima_do_limite"]


@pytest.mark.parametrize("caso", [c for c in OFICIAIS if c[6] < 8.5])
def test_proxima_classificacao_chega_la_e_com_menos_gente_nao(caso):
    l = _l(*caso[:6])
    p = v.proxima_classificacao(l, 2500)
    h = l["H"]

    def com(cad, aco):
        return v.calcular({**l, "B": l["B"] + cad, **{k: l[k] * (h + aco) / h for k in "DEFG"}}, 2500)
    alvo = com(p["cadastrar"], p["acompanhar"])
    assert alvo["classificacao"] == p["alvo"] or v.ORDEM.index(alvo["classificacao"]) > v.ORDEM.index(p["alvo"])
    assert alvo["acompanhadas"] <= alvo["cadastradas"]
    assert v.ORDEM.index(com(p["cadastrar"], p["acompanhar"] - 1)["classificacao"]) < v.ORDEM.index(p["alvo"])


def test_causas_testam_cada_hipotese():
    linhas = [_l(*c[:6]) for c in OFICIAIS]
    menor = linhas[6]                                                       # 780 cadastradas, 759 acompanhadas
    c = {x["id"]: x for x in v.causas(menor, v.calcular(menor, 2500), {"eSF": 2500}, linhas, {"coletas": 12, "meses": []})}
    assert len(c) == 8
    assert c["acompanhamento"]["situacao"] == "nao_explica" and c["populacao"]["situacao"] == "contribui"
    assert c["territorio"]["situacao"] == "contribui" and c["parametro"]["situacao"] == "nao_explica"
    assert c["vinculacao"]["situacao"] == "sem_dado"
    # falta de acompanhamento de verdade: muita gente cadastrada, pouca acompanhada
    l = _l(0, 2400, 500, 0, 0, 0)
    c = {x["id"]: x for x in v.causas(l, v.calcular(l, 2500), {"eSF": 2000}, [l], {"coletas": 3, "meses": ["09/2026"]})}
    assert c["acompanhamento"]["situacao"] == "contribui" and c["populacao"]["situacao"] == "nao_explica"
    assert c["parametro"]["situacao"] == "verificar" and c["transmissao"]["situacao"] == "verificar"
    assert c["territorio"]["situacao"] == "sem_dado"
    assert v.causas(l, v.calcular(l, 2500), {}, [l], None)[3]["situacao"] == "sem_dado"


@pytest.mark.parametrize("pop,chave", [(20000, "ate20mil"), (20001, "ate50mil"), (100001, "acima100mil"), (None, None)])
def test_porte(pop, chave):
    assert v.chave_porte(pop) == chave


async def _popular(S, mid):
    async with S() as db:
        linhas = [_l(6, 774, 234, 144, 352, 29, nota=3.25),
                  _l(2, 1770, 588, 278, 814, 70, nota=9.0, ine="0000000102", nome="EQUIPE B"),
                  _l(0, 500, 400, 0, 0, 0, ine="0000000103", nome="EQUIPE C", sigla="eAP", par=None)]
        for comp in ("2026-07", "2026-10"):
            db.add(SiapsRelatorio(municipio_id=mid, municipio_ibge="1300144", componente="cvat", competencia=comp,
                                  tipo_equipe="eAP, eSF", dado_preliminar=True, colunas="[]", linhas=json.dumps(linhas)))
        db.add(EquipeSiaps(municipio_id=mid, ine="0000000301", nome="RIBEIRINHA A", tipo="eSFR"))
        db.add(EgestorAusenciaColeta(municipio_id=mid, municipio_ibge="1300144", competencia="2026-09"))
        for comp in ("2025-10", "2025-11"):                                 # 2025-10 fica fora da janela de 12 meses
            db.add(EgestorAusencia(municipio_id=mid, municipio_ibge="1300144", competencia=comp, tipo_registro="equipe",
                                   chave="0000000101", ine="0000000101"))
        if not await db.get(RadarApsMunicipio, "130014"):
            db.add(RadarApsMunicipio(ibge6="130014", ibge7="1300144", nome="Apuí", uf="AM", populacao=21971, populacao_ano=2026))
        await db.commit()


async def test_rota_do_vinculo(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    assert (await c.get("/api/radar-aps/vinculo", headers=h)).json()["situacao_dado"] == "sem_relatorio"
    await _popular(S, ids["apui"])
    d = (await c.get("/api/radar-aps/vinculo", headers=h)).json()
    assert d["competencia"] == "2026-10" and d["conferem"] == 1 and d["com_nota"] == 2
    assert d["municipio"]["soma_parametros"] == 5000 and d["municipio"]["populacao"] == 21971
    assert [e["ine"] for e in d["fora_do_relatorio"]] == ["0000000301"]
    por = {e["nome"]: e for e in d["equipes"]}
    assert por["EQUIPE C"]["calculo"] is None                               # sem parâmetro não se estima
    assert por["EQUIPE A"]["classificacao_siaps"] == "regular"
    assert por["EQUIPE B"]["confere"] is False and por["EQUIPE A"]["abaixo_de_mil"]
    t = next(x for x in por["EQUIPE A"]["causas"] if x["id"] == "transmissao")
    assert "11/2025" in t["evidencia"] and "10/2025" not in t["evidencia"]
    p = next(x for x in por["EQUIPE A"]["causas"] if x["id"] == "parametro")
    assert p["situacao"] == "nao_explica"                                   # 21.971 hab. → 2.500
    assert (await c.get("/api/radar-aps/vinculo?competencia=2026-07", headers=h)).json()["competencia"] == "2026-07"


async def test_simulacao_livre(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    await _popular(S, ids["apui"])
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    url = "/api/radar-aps/vinculo/0000000101/simular?competencia=2026-10"
    r = (await c.get(f"{url}&cadastro_completo=200&bpc_pbf=200", headers=h)).json()
    assert r["simulacao"] and r["atual"]["nota"] == 3.25 and r["simulado"]["nota"] == 5.0
    assert (await c.get(f"{url}&parametro=2000", headers=h)).json()["simulado"]["parametro"] == 2000
    r = await c.get(f"{url}&sem_criterio=500", headers=h)
    assert r.status_code == 422 and "acompanhadas do que cadastradas" in r.json()["detail"]
    assert (await c.get(f"{url}&sem_criterio=-1", headers=h)).status_code == 422
    # nada foi gravado
    assert (await c.get("/api/radar-aps/vinculo", headers=h)).json()["municipio"]["cadastradas"] == 2552


async def test_vinculo_isolado_por_municipio(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    await _popular(S, ids["apui"])
    h = _h(await _token(c, "gestor.b@teste.gov.br"))
    r = await c.get("/api/radar-aps/vinculo", headers=h)
    assert r.json()["equipes"] == [] and "EQUIPE A" not in r.text
    url = "/api/radar-aps/vinculo/0000000101/simular?competencia=2026-10"
    assert (await c.get(url, headers=h)).status_code == 404
    assert (await c.get(url)).status_code == 401
