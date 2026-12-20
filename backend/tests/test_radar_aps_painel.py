"""Radar APS (entrega 2): painel municipal e ficha por equipe. Equipes, notas e profissionais FICTÍCIOS."""
from __future__ import annotations

import json
from datetime import datetime

import pytest

from models.cnes_retrato import CnesRetrato
from models.egestor_pagamento import EgestorPagamentoComponente, EgestorValidacaoEquipe
from models.equipe_siaps import EquipeSiaps
from models.siaps_relatorio import SiapsRelatorio
from services import siaps_faixas as fx
from services import siaps_quadrimestral as sq
from tests.test_isolamento_tenant import _h, _token, ambiente  # noqa: F401 (fixture)

ESF, ESB = "0000000101", "0000000202"


def _item(q, comp, sg, ine, nome, nota, classe, inds):
    return {"quadrimestre": q, "componente": comp, "ine": ine, "sg_equipe": sg, "equipe": nome, "cnes": "0000001",
            "ubs": "UBS FICTICIA", "nota_final": nota, "classificacao": classe, "equipe_valida": "S", "homologada": "S",
            "indicadores": inds}


async def _popular(S, mid):
    c1 = {"109": {"SG": "C1", "NOTA": .5, "PESO": 1, "CONCEITO": .5, "CLASSIFICACAO": "SUFICIENTE", "SCORE": 20.5,
                  "NM": 41, "DN": 200, "LSSCORE": {"MES1": 20, "MES2": 21}}}
    b3 = {"117": {"SG": "B3", "NOTA": .5, "PESO": 2, "CONCEITO": .25, "CLASSIFICACAO": "REGULAR", "SCORE": 1.1}}
    cv = {"101": {"SCORE": 46.6, "CLASSIFICACAO": "SUFICIENTE"}, "102": {"SCORE": 37.5, "CLASSIFICACAO": "REGULAR"}}
    async with S() as db:
        itens = [_item("2026Q1", 119, "eSF", ESF, "EQUIPE A", 5, "SUFICIENTE", cv),
                 _item("2026Q2", 119, "eSF", ESF, "EQUIPE A", 3.25, "REGULAR", cv),
                 _item("2026Q2", 120, "eSF", ESF, "EQUIPE A", 8, "ÓTIMO", c1),
                 _item("2026Q2", 120, "eSB", ESB, "BUCAL A", 6, "BOM", b3)]
        await sq.gravar(db, mid, sq.validar(itens), datetime.utcnow())
        db.add_all([EquipeSiaps(municipio_id=mid, ine=ESF, nome="EQUIPE A", tipo="eSF"),
                    EquipeSiaps(municipio_id=mid, ine=ESB, nome="BUCAL A", tipo="eSB"),
                    SiapsRelatorio(municipio_id=mid, municipio_ibge="1300144", componente="cvat", competencia="2026-10",
                                   tipo_equipe="eSF", dado_preliminar=True, colunas="[]", linhas=json.dumps([
                                       {"ine": ESF, "parametro": 2500, "A": 6, "B": 774, "C": 780, "H": 759, "K": 759,
                                        "pontuacao": 3.25}])),
                    CnesRetrato(municipio_id=mid, municipio_ibge="1300144", competencia="202611", situacao="completo",
                                totais={}, dados={"equipes": [{"ine": ESB, "nome": "BUCAL A", "sigla": "eSB", "ativa": True,
                                "estabelecimentos": [{"cnes": "0000001", "nome": "UBS FICTICIA"}], "profissionais": [
                                    {"chave": "CHAVE-SECRETA", "nome": "FULANO FICTICIO", "cbo": "223293", "ativo": True,
                                     "ds_cbo": "CIRURGIAO DENTISTA", "ch_total": 20, "dt_entrada": "2026-06-22"},
                                    {"chave": "X", "nome": "SAIU", "cbo": "223293", "ds_cbo": "CIRURGIAO DENTISTA",
                                     "ativo": False, "ch_total": 40, "dt_entrada": "2024-01-01"}]}], "pessoas": {}})])
        for par, susp in (("202611", []), ("202612", [{"rotulo": "Suspensão por duplicidade", "situacao": "SUSPENSO",
                                                       "campo": "x"}])):
            db.add(EgestorPagamentoComponente(municipio_id=mid, nu_parcela=par, nu_comp_cnes="202610", co_plano=1,
                                              ds_plano="x", co_componente=48, ds_componente="eSF"))
            db.add(EgestorValidacaoEquipe(municipio_id=mid, nu_parcela=par, co_componente=48, ine=ESF, cnes="0000001",
                                          st_pagamento="INVÁLIDO" if susp else "VÁLIDO", pendencias=json.dumps(susp)))
            db.add(EgestorValidacaoEquipe(municipio_id=mid, nu_parcela=par, co_componente=5, ine=ESB, ine_vinculada=ESF,
                                          cnes="0000001", st_pagamento="VÁLIDO", pendencias="[]"))
        await db.commit()


@pytest.mark.parametrize("cod,v,esperado", [
    ("C1", 50, "bom"), ("C1", 70, "otimo"), ("C1", 70.01, "regular"), ("C5", 75, "bom"), ("C5", 75.1, "otimo"),
    ("B3", 2.99, "regular"), ("B3", 3, "otimo"), ("B3", 10, "bom"), ("B3", 14, "regular"), ("B5", 85, "otimo"),
    ("B5", 85.1, "regular"), ("B5", 55, "bom"), ("M2", 5, "bom"), ("C5", None, None), ("ZZ", 1, None)])
def test_faixas_oficiais_nos_limites(cod, v, esperado):
    assert fx.classificar(cod, v) == esperado


def test_faixas_cobrem_o_catalogo_e_nao_valem_para_o_passado():
    from services.siaps_catalogo import _INDICADORES
    assert set(fx.FAIXAS) == set(_INDICADORES)
    assert fx.textos("B3", "2026Q2")["regular"] == "menos de 3 ou 14 ou mais"
    assert fx.textos("B3", "2026Q1") is None


async def test_painel_municipal(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    vazio = (await c.get("/api/radar-aps/painel", headers=h)).json()
    assert vazio["equipes"] == [] and vazio["comparativo"] is None and all(f["ate"] is None for f in vazio["fontes"])

    await _popular(S, ids["apui"])
    p = (await c.get("/api/radar-aps/painel", headers=h)).json()
    assert p["quadrimestre"] == "2026Q2" and p["preliminar"]          # não publicado na área pública do teste
    a, b = p["equipes"]
    assert a["nome"] == "EQUIPE A" and a["vinculo"]["nota"] == 3.25 and a["vinculo_anterior"]["nota"] == 5
    assert a["vinculadas"] == 759 and a["parametro"] == 2500
    assert not a["pagamento"]["ok"] and a["pagamento"]["pendencias"][0]["rotulo"] == "Suspensão por duplicidade"
    assert b["tipo"] == "eSB" and b["profissionais"] == 1 and b["vinculo"] is None
    nomes = [i["nome"] for i in p["indicadores_atencao"]]
    assert "Taxa de exodontia" in nomes and "Mais acesso à APS" in nomes
    assert p["indicadores_atencao"][0]["regular"] == 1
    q1 = (await c.get("/api/radar-aps/painel?quadrimestre=2026Q1", headers=h)).json()
    assert q1["equipes"][0]["vinculo"]["nota"] == 5 and q1["equipes"][0]["vinculo_anterior"] is None


async def test_ficha_da_equipe_com_memoria_e_sem_dado_pessoal(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    await _popular(S, ids["apui"])
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    r = await c.get(f"/api/radar-aps/equipe/{ESF}", headers=h)
    e = r.json()
    assert [(x["quadrimestre"], x["componente"]) for x in e["historico"]] == [
        ("2026Q1", "CVAT"), ("2026Q2", "CVAT"), ("2026Q2", "QUALIDADE")]
    c1 = next(x for x in e["componentes"] if x["componente"] == "QUALIDADE")["indicadores"][0]
    assert (c1["numerador"], c1["denominador"], c1["conceito"], c1["peso"], c1["nota"]) == (41, 200, .5, 1, .5)
    assert c1["faixas"]["bom"] == "mais de 30 até 50" and c1["ficha_tecnica"].startswith("https://www.gov.br/saude")
    assert c1["mensal"] == [20, 21]
    assert e["cvat"][0]["cadastradas"] == 780 and [p["ok"] for p in e["pagamentos"]] == [False, True]
    assert e["bucal_vinculadas"] == [{"ine": ESB, "nome": "BUCAL A"}]

    r = await c.get(f"/api/radar-aps/equipe/{ESB}", headers=h)
    assert r.json()["composicao"]["ocupacoes"] == [{"ocupacao": "CIRURGIAO DENTISTA", "quantidade": 1, "ch_total": 20,
                                                    "entrada_mais_recente": "2026-06-22"}]
    assert r.json()["equipe_de_referencia"]["nome"] == "EQUIPE A"
    for proibido in ("FULANO", "CHAVE-SECRETA", "SAIU"):
        assert proibido not in r.text


async def test_outro_municipio_nao_ve_equipe_nem_painel(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    await _popular(S, ids["apui"])
    h = _h(await _token(c, "gestor.b@teste.gov.br"))
    assert (await c.get(f"/api/radar-aps/equipe/{ESF}", headers=h)).status_code == 404
    r = await c.get("/api/radar-aps/painel", headers=h)
    assert r.json()["equipes"] == [] and "EQUIPE A" not in r.text
    for rota in ("painel", f"equipe/{ESF}"):
        assert (await c.get(f"/api/radar-aps/{rota}")).status_code == 401
