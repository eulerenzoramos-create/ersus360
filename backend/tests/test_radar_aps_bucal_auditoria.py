"""Radar APS (entrega 4): saúde bucal e auditoria automatizada. Equipes, profissionais e números FICTÍCIOS."""
from __future__ import annotations

import json
from datetime import datetime

import pytest

from models.cnes_retrato import CnesRetrato
from models.egestor_ausencia import EgestorAusencia, EgestorAusenciaColeta, EgestorAusenciaEvidencia
from models.egestor_pagamento import EgestorPagamentoComponente, EgestorValidacaoEquipe
from models.equipe_siaps import EquipeSiaps
from models.indicadores_aps import ResultadoMensalSiaps
from models.siaps_relatorio import SiapsRelatorio
from services import radar_aps_auditoria as aud
from services import radar_aps_bucal as b
from services.siaps_captura import FONTE_CAPTURA
from tests.test_isolamento_tenant import _h, _token, ambiente  # noqa: F401 (fixture)
from tests.test_radar_aps_vinculo import _l

ESF, SB1, SB2 = "0000000101", "0000000201", "0000000202"
BOAS = {"B1": (20, 1000, 2.0, "otimo"), "B2": (16, 20, 80.0, "otimo"), "B3": (10, 200, 5.0, "otimo"),
        "B4": (5, 100, 5.0, "otimo"), "B5": (140, 200, 70.0, "otimo"), "B6": (5, 50, 10.0, "otimo")}
ZERO = {k: (0, 1000 if k in ("B1", "B4") else 0, 0, "regular") for k in BOAS}


def _dent(ativo=True, entrada="2026-01-10", saida=None, cbo="223293", ch=40):
    return {"chave": "CHAVE-SECRETA", "nome": "FULANO FICTICIO", "cbo": cbo, "ds_cbo": "CIRURGIAO DENTISTA", "ativo": ativo,
            "ch_total": ch, "dt_entrada": entrada, "dt_desligamento": saida}


def _retrato(**eqs):
    return {i: {"ine": i, "profissionais": p} for i, p in eqs.items()}


def _mes(comp, valores=None, dentista="sim", sisab=None):
    v = {k: dict(zip(("nm", "dn", "resultado", "classificacao"), x)) for k, x in (valores or BOAS).items()}
    prod = b._producao(v)
    return {"competencia": comp, "indicadores": v, "producao": prod, "sem_producao": b.sem_producao(prod),
            "dentista": {"situacao": dentista}, "sisab": sisab}


def _sit(meses):
    return {c["id"]: c["situacao"] for c in b.naturezas(meses)}


def test_dentista_no_mes_nunca_deduz_ausencia():
    r = {"2026-10": _retrato(E1=[_dent()], E2=[_dent(ativo=False, saida="2026-08-15")], E3=[_dent(cbo="322415")])}
    assert b.dentista_no_mes("E1", "2026-10", r) == {"situacao": "sim", "quantidade": 1, "ch": 40}
    assert b.dentista_no_mes("E2", "2026-10", r)["situacao"] == "nao"
    assert b.dentista_no_mes("E3", "2026-10", r)["situacao"] == "nao"              # só auxiliar
    assert b.dentista_no_mes("E2", "2026-08", r)["situacao"] == "datas"            # trabalhou até 15/08
    assert b.dentista_no_mes("E2", "2026-09", r)["situacao"] == "sem_dado"         # não há prova de ausência
    assert b.dentista_no_mes("E1", "2025-12", r)["situacao"] == "sem_dado"
    assert b.dentista_no_mes("E9", "2026-10", r)["situacao"] == "sem_dado"


def test_naturezas_separam_rh_registro_e_assistencia():
    boa = {"recebidos": 100, "pct_reprovados": 1.0, "motivos": ["CBO"]}
    assert _sit([_mes("2026-09", sisab=boa)]) == {"rh": "nao_explica", "registro": "nao_explica", "assistencia": "nao_explica"}
    # sem dentista e parada: recursos humanos, e não assistência
    assert _sit([_mes("2026-09", ZERO, "nao")]) == {"rh": "contribui", "registro": "sem_dado", "assistencia": "sem_dado"}
    # com dentista e parada: registro a verificar; vira evidência forte quando o SISAB não recebeu nada
    assert _sit([_mes("2026-09", ZERO)])["registro"] == "verificar"
    vazio = {"recebidos": 0, "pct_reprovados": None, "motivos": []}
    c = b.naturezas([_mes("2026-09", ZERO, sisab=vazio)])[1]
    assert (c["situacao"], c["confianca"]) == ("contribui", "alta")
    assert _sit([_mes("2026-09", sisab={"recebidos": 50, "pct_reprovados": 12.0, "motivos": ["INE"]})])["registro"] == "contribui"
    # produção sem dentista no CNES não vira falta de dentista
    assert _sit([_mes("2026-09", dentista="nao")])["rh"] == "verificar"
    assert _sit([_mes("2026-09", dentista="sem_dado")])["rh"] == "sem_dado"


def test_resultado_baixo_com_dentista_e_producao_nao_e_atribuido_a_falta_de_dentista():
    ruim = {**BOAS, "B2": (2, 20, 10.0, "regular")}
    assert _sit([_mes("2026-09", ruim), _mes("2026-10", ruim)]) == {
        "rh": "nao_explica", "registro": "sem_dado", "assistencia": "contribui"}
    so_zero = b.naturezas([_mes("2026-09", {**BOAS, "B4": (0, 100, 0, "regular")})])[2]
    assert so_zero["situacao"] == "verificar" and "não registrada" in so_zero["evidencia"]


def test_comparacao_exclui_o_mes_do_treinamento_e_limita_a_janela():
    serie = [(f"2026-{m:02d}", {"B1": {"nm": m, "dn": 100, "resultado": float(m)}}) for m in range(1, 11)]
    c = b.comparar(serie, "2026-08")
    assert c["antes"] == ["2026-04", "2026-05", "2026-06", "2026-07"] and c["depois"] == ["2026-09", "2026-10"]
    assert (c["producao"][0]["antes"], c["producao"][0]["depois"]) == (5.5, 9.5)
    assert c["indicadores"][1]["antes"] is None                                     # sem B2, sem média inventada


async def _popular(S, mid, ibge="1300144"):
    async with S() as db:
        db.add_all([EquipeSiaps(municipio_id=mid, ine=ESF, nome="EQUIPE A", tipo="eSF"),
                    EquipeSiaps(municipio_id=mid, ine=SB1, nome="BUCAL A", tipo="eSB"),
                    EquipeSiaps(municipio_id=mid, ine=SB2, nome="BUCAL B", tipo="eSB")])
        for m in ("2026-07", "2026-08", "2026-09", "2026-10"):
            for ine, nome in ((SB1, "BUCAL A"), (SB2, "BUCAL B")):
                vals = ZERO if ine == SB2 and m == "2026-10" else BOAS
                for cod, (nm, dn, res, cl) in vals.items():
                    db.add(ResultadoMensalSiaps(municipio_ibge=ibge, competencia=m, equipe_ine=ine, equipe_nome=nome, equipe_tipo="eSB",
                                                indicador_codigo=cod, numerador=nm, denominador=dn, resultado_pct=res, classificacao=cl,
                                                fonte=FONTE_CAPTURA))
            db.add(ResultadoMensalSiaps(municipio_ibge=ibge, competencia=m, equipe_ine=ESF, equipe_nome="EQUIPE A", equipe_tipo="eSF",
                                        indicador_codigo="C1", numerador=150 if m == "2026-10" else 200, denominador=100 if m == "2026-10" else 400,
                                        resultado_pct=50, classificacao="bom", fonte=FONTE_CAPTURA))

        def eq(ine, nome, tp, profs, **k):
            return {"ine": ine, "nome": nome, "tp_equipe": tp, "sigla": {"70": "ESF", "71": "ESB"}[tp], "ativa": True, "dt_ativacao": None,
                    "dt_desativacao": None, "estabelecimentos": [{"cnes": "0000001", "nome": "UBS FICTICIA"}], "n_profissionais": len(profs),
                    "ch_total": 40, "profissionais": [{"equipe_minima": True, **p} for p in profs], **k}
        db.add(CnesRetrato(municipio_id=mid, municipio_ibge=ibge, competencia="202610", situacao="completo", totais={}, dados={
            "competencia": "202610", "pessoas": {}, "estabelecimentos": [], "equipes": [
                eq(ESF, "EQUIPE A", "70", [_dent(cbo="225142")]),
                eq(SB1, "BUCAL A", "71", [_dent(), {**_dent(cbo="322415"), "chave": "OUTRA-CHAVE"}], equipes_vinculadas=[
                    {"ine": ESF, "nome": "EQUIPE A", "tipo_cnes": "70", "cnes": "0000001"}]),
                eq(SB2, "BUCAL B", "71", [], equipes_vinculadas=[])]}))
        db.add(SiapsRelatorio(municipio_id=mid, municipio_ibge=ibge, componente="cvat", competencia="2026-10", tipo_equipe="eSF",
                              dado_preliminar=True, colunas="[]", linhas=json.dumps([_l(6, 774, 234, 144, 352, 29, 3.25)])))
        db.add(EgestorAusenciaColeta(municipio_id=mid, municipio_ibge=ibge, competencia="2026-09"))
        db.add(EgestorAusencia(municipio_id=mid, municipio_ibge=ibge, competencia="2026-09", tipo_registro="equipe", chave=ESF, ine=ESF,
                               qt_consecutivas=2))
        tot = [{"cnes": "0000001", "ine": SB1, "tp_equipe": "71", "validacao": "Aprovado", "motivo": None, "total": 80},
               {"cnes": "0000001", "ine": SB1, "tp_equipe": "71", "validacao": "Reprovado", "motivo": "CBO", "total": 20}]
        db.add(EgestorAusenciaEvidencia(municipio_id=mid, fonte="sisab_validacao", competencia="2026-10", situacao="ok",
                                        payload=json.dumps({"total": tot, "no_prazo": tot}), consultado_em=datetime(2026, 12, 1)))
        db.add(EgestorPagamentoComponente(municipio_id=mid, nu_parcela="202612", nu_comp_cnes="202610", co_plano=1, ds_plano="x",
                                          co_componente=48, ds_componente="eSF", resumo="{}"))
        db.add(EgestorValidacaoEquipe(municipio_id=mid, nu_parcela="202612", co_componente=48, ine=ESF, cnes="0000001", st_pagamento="INVÁLIDO",
                                      pendencias=json.dumps([{"campo": "x", "rotulo": "Suspensão por duplicidade", "situacao": "SUSPENSO"}])))
        await db.commit()


async def test_painel_bucal(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    assert (await c.get("/api/radar-aps/bucal", headers=h)).json()["situacao_dado"] == "sem_captura"
    await _popular(S, ids["apui"])
    r = await c.get("/api/radar-aps/bucal?treinamento=2026-08", headers=h)
    d = r.json()
    assert d["periodo_recente"] == ["2026-09", "2026-10"] and d["retratos"] == ["2026-10"] == d["sisab"]
    a, z = d["equipes"]
    assert a["cnes"]["dentistas"] == 1 and a["cnes"]["referencia"] == ["EQUIPE A"] and a["meses"][-1]["sisab"]["pct_reprovados"] == 20
    assert a["meses"][0]["dentista"]["situacao"] == "datas" and a["continuidade"]["iniciados"] == 80
    assert z["continuidade"]["parados"] == ["2026-10"] and z["naturezas"][0]["situacao"] == "contribui"
    assert d["municipio"][-1]["producao"]["procedimentos"] == 200 and d["municipio"][0]["producao"]["procedimentos"] == 400
    assert d["comparacao"]["antes"] == ["2026-07"] and d["comparacao"]["depois"] == ["2026-09", "2026-10"]
    assert [x["equipe"] for x in d["indicadores"][0]["comprometem"]] == ["BUCAL B"]
    for proibido in ("FULANO", "CHAVE-SECRETA"):
        assert proibido not in r.text
    assert (await c.get("/api/radar-aps/bucal?treinamento=2026-13", headers=h)).status_code == 422


async def test_auditoria_completa_sem_dado_pessoal(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    vazio = (await c.get("/api/radar-aps/auditoria", headers=h)).json()
    assert vazio["alertas"] == [] and sum(bool(x["sem_dado"]) for x in vazio["regras"]) == len(aud.REGRAS)

    await _popular(S, ids["apui"])
    r = await c.get("/api/radar-aps/auditoria", headers=h)
    d = r.json()
    por = {(x["regra"], x["equipe"]): x for x in d["alertas"]}
    assert por["sem_producao", "EQUIPE A"]["evidencia"] == "Ausência de produção válida em 09/2026, no 2º mês seguido."
    assert por["sem_producao", "BUCAL B"]["hipotese"] == "Falta de dentista."
    assert "Cirurgião" in por["sem_profissional", "BUCAL B"]["evidencia"] and ("sem_profissional", "BUCAL A") not in por
    assert "Suspensão por duplicidade" in next(x["evidencia"] for x in d["alertas"] if x["fonte"] == "e-Gestor, 12ª parcela/2026")
    assert "queda de 75%" in por["queda", "EQUIPE A"]["evidencia"] and "queda de 100%" in por["queda", "BUCAL B"]["evidencia"]
    assert por["rejeitados", "BUCAL A"]["prioridade"] == "alta"
    assert "maior que o denominador" in por["inconsistencia", "EQUIPE A"]["evidencia"]
    mil = por["menos_de_mil", "EQUIPE A"]
    assert mil["confianca"] == "baixa" and "Não é irregularidade" in mil["hipotese"]
    assert "132 pessoas" in por["abaixo_parametro", "EQUIPE A"]["acao"] and ("perto", "EQUIPE A") in por
    campos = ("evidencia", "fonte", "hipotese", "confianca", "acao", "responsavel")
    assert all(x[k] for x in d["alertas"] for k in campos)
    ordem = [aud.PRIORIDADES.index(x["prioridade"]) for x in d["alertas"]]
    assert ordem == sorted(ordem) and sum(d["por_prioridade"].values()) == len(d["alertas"])
    assert {x["id"] for x in d["regras"] if x["sem_dado"]} == {"indicador_baixo", "perto", "cadastro", "pec"}
    for proibido in ("FULANO", "CHAVE-SECRETA", "OUTRA-CHAVE"):
        assert proibido not in r.text


@pytest.mark.parametrize("cod,nm,dn,res,erro", [
    ("B1", 5, 4, 125, "maior que o denominador"), ("B1", 5, 100, 5, None), ("B1", 5, 100, 9, "foi publicado com 9%"),
    ("B2", 30, 20, 150, None), ("C5", 900, 20, 45, None), ("B3", 2, 0, None, "denominador zero"), ("B3", 0, 0, 0, None),
    ("B1", None, 10, None, None)])
def test_razoes(cod, nm, dn, res, erro):
    t = aud._razoes(ResultadoMensalSiaps(indicador_codigo=cod, numerador=nm, denominador=dn, resultado_pct=res))
    assert t is None if erro is None else erro in t


async def test_outro_municipio_nao_ve_nada(ambiente):
    c, S, ids = ambiente["client"], ambiente["Session"], ambiente["ids"]
    await _popular(S, ids["apui"])
    h = _h(await _token(c, "gestor.b@teste.gov.br"))
    for rota in ("bucal", "auditoria"):
        r = await c.get(f"/api/radar-aps/{rota}", headers=h)
        assert r.status_code == 200 and "EQUIPE A" not in r.text and "BUCAL" not in r.text
        assert (await c.get(f"/api/radar-aps/{rota}")).status_code == 401
