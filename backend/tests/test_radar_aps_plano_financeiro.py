"""Radar APS (entrega 5): financeiro, plano de ação e documentos. O pagamento é o público do e-Gestor (Apuí, 10ª parcela/2026);
classificações, equipes do plano, textos e nomes são FICTÍCIOS."""
from __future__ import annotations

import io
import json
import zipfile
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from models.egestor_pagamento import EgestorValidacaoEquipe
from models.radar_aps import RadarApsMunicipio
from models.radar_aps_plano import RadarApsAcao, RadarApsAcompanhamento
from models.siaps_relatorio import SiapsRelatorio
from services import radar_aps_auditoria as aud
from services import radar_aps_documentos as docs
from services import radar_aps_financeiro as fin
from services import radar_aps_plano as plano
from services import radar_aps_saida as saida
from tests.test_aps_simulador import ESB, ESF, _semear
from tests.test_isolamento_tenant import _auditoria, _h, _token, ambiente  # noqa: F401 (fixture)
from tests.test_radar_aps_bucal_auditoria import ESF as ESF_A
from tests.test_radar_aps_bucal_auditoria import _popular
from tests.test_radar_aps_vinculo import _l

GESTOR = "gestor.apui@teste.gov.br"


def _eq(**k):
    return {"ine": "1", "equipe": "E", "tipo": "eSF", "pagamento_ok": True, "pendencias": [], "atual": {"fixo": 100, "vinculo": 30, "qualidade": 30}, "atual_total": 160,
            "norma": {"fixo": 100, "vinculo": 30, "qualidade": 20}, "vinculo": {"classificacao": "regular"}, "qualidade": {"classificacao": "suficiente"},
            "tabela": {c: {"otimo": 40, "bom": 30, "suficiente": 20, "regular": 10} for c in ("vinculo", "qualidade")}, "observacoes": [], **k}


def test_equipe_separa_avaliacao_de_transicao():
    e = fin.equipe(_eq(), [])
    assert (e["pago"], e["previsto"], e["pela_classificacao"], e["maximo"]) == (160, 150, 130, 180)
    assert (e["efeito_avaliacao"], e["efeito_transicao"]) == (-10, -20)


def test_equipe_sem_dado_nao_vira_zero():
    e = fin.equipe(_eq(vinculo=None), [])
    assert e["pela_classificacao"] is None and e["efeito_transicao"] is None and e["maximo"] == 180
    sem_tabela = fin.equipe(_eq(tabela={"vinculo": {"otimo": 40, "bom": None, "suficiente": 20, "regular": 10}}), [])
    assert sem_tabela["maximo"] is None and sem_tabela["tabela"] == {}
    suspensa = _eq(tipo="eSB", pagamento_ok=False, atual={}, atual_total=None, norma={"qualidade": 20}, vinculo=None, tabela={"qualidade": _eq()["tabela"]["qualidade"]})
    assert fin.equipe(suspensa, [suspensa])["base"] is None                       # sem outra do tipo, não inventa a parte fixa
    paga = _eq(tipo="eSB", atual={"custeio": 60, "qualidade": 30})
    e = fin.equipe(suspensa, [suspensa, paga])
    assert (e["pago"], e["base"], e["base_estimada"], e["previsto"]) == (None, 60, True, 80)


async def test_financeiro_do_municipio(ambiente, monkeypatch):
    c, S, mid = ambiente["client"], ambiente["Session"], ambiente["ids"]["apui"]
    h = _h(await _token(c, GESTOR))
    assert (await c.get("/api/radar-aps/financeiro", headers=h)).json()["situacao_dado"] == "nao_disponivel"
    await _semear(S, mid, monkeypatch)
    d = (await c.get("/api/radar-aps/financeiro", headers=h)).json()
    m = d["municipio"]
    assert (m["pago"], m["desconto"], m["implantacao"]) == (648752.75, -42174, 0)
    assert round(m["equipes_pago"] + m["outros_pago"] + m["desconto"], 2) == m["recorrente"]
    hoje, prev, trans, maximo = d["cenarios"]
    assert hoje["mensal"] == 648752.75 and prev["diferenca"] == -4000 + 750          # iguais ao Simulador
    assert trans["diferenca"] < prev["diferenca"] < 0 < maximo["diferenca"]
    for x in d["cenarios"]:
        assert x["quadrimestre"] == round(x["mensal"] * 4, 2) and x["ano"] == round(x["mensal"] * 12, 2)
    e1 = next(e for e in d["equipes"] if e["ine"] == ESF[0])
    assert (e1["pago"], e1["previsto"], e1["pela_classificacao"], e1["maximo"]) == (30000, 26000, 26000, 32000)
    riscos = {(r["motivo"], r["natureza"]): r["valor"] for r in d["riscos"]}
    assert riscos["Desconto já aplicado na parcela", "oficial"] == 42174
    assert riscos["Classificação caiu na avaliação mais recente", "estimado"] == 4000
    assert d["riscos"][0]["natureza"] == "oficial" and len(d["historico"]) == 1
    assert all(abs(x["pago"] - x["pela_norma"]) < 1 for x in d["conferencia"]) and all(x["norma"] for x in d["conferencia"])
    assert (await c.get("/api/radar-aps/financeiro?parcela=202601", headers=h)).json()["situacao_dado"] == "nao_publicada"

    async with S() as db:                                                          # equipe com pendência entra como risco, e não como paga
        v = (await db.execute(select(EgestorValidacaoEquipe).where(EgestorValidacaoEquipe.ine == ESB[0]))).scalars().first()
        v.pendencias = json.dumps([{"campo": "x", "rotulo": "Suspensão por duplicidade", "situacao": "SUSPENSO"}])
        await db.commit()
    d = (await c.get("/api/radar-aps/financeiro", headers=h)).json()
    x = next(e for e in d["equipes"] if e["ine"] == ESB[0])
    assert x["pago"] is None and x["pagamento_ok"] is False
    assert any(r["motivo"] == "Equipe com pendência no pagamento" and r["ine"] == ESB[0] for r in d["riscos"])


def test_todo_alerta_tem_modelo_de_acao():
    assert set(plano.MODELO) == set(aud.REGRAS) - {"cadastro", "pec"}              # as duas regras que nunca geram alerta
    assert all(t is None or t in plano.TEMAS for _c, t, _m, _r in plano.MODELO.values())
    assert plano.MODELO["sem_profissional"][1] is None                             # vaga aberta não se resolve com curso


async def test_plano_do_alerta_ate_a_conclusao(ambiente):
    c, S, mid = ambiente["client"], ambiente["Session"], ambiente["ids"]["apui"]
    await _popular(S, mid)
    h = _h(await _token(c, GESTOR))
    sug = (await c.get("/api/radar-aps/plano/sugestoes", headers=h)).json()["sugestoes"]
    campos = ("problema", "evidencia", "causa", "acao", "responsavel", "prazo", "meta", "resultado_esperado", "fonte")
    assert len(sug) > 8 and all(s[k] for s in sug for k in campos) and len({s["chave"] for s in sug}) == len(sug)
    assert (await c.get("/api/radar-aps/plano", headers=h)).json()["acoes"] == []      # sugestão não é gravada sozinha

    rej = next(s for s in sug if s["chave"].startswith("rejeitados"))
    assert rej["capacitacao"] == plano.T_REG and rej["ritmo"] == "semanal" and rej["prazo"] == (date.today() + timedelta(days=15)).isoformat()
    vaga = next(s for s in sug if s["chave"].startswith("sem_profissional"))
    r = await c.post("/api/radar-aps/plano", headers=h, json={"acoes": [rej, vaga, rej]})
    assert r.status_code == 201 and r.json() == {"criadas": 2, "ja_no_plano": 1}
    assert rej["chave"] not in {s["chave"] for s in (await c.get("/api/radar-aps/plano/sugestoes", headers=h)).json()["sugestoes"]}
    cap = (await c.get("/api/radar-aps/capacitacao", headers=h)).json()["temas"]
    assert [(t["tema"], t["acoes"], t["equipes"]) for t in cap] == [(plano.T_REG, 1, ["BUCAL A"])]

    a = next(x for x in (await c.get("/api/radar-aps/plano", headers=h)).json()["acoes"] if x["chave"] == rej["chave"])
    url = f"/api/radar-aps/plano/{a['id']}"
    assert (await c.put(url, headers=h, json={"responsavel": "Coordenação", "prazo": "2026-01-10"})).status_code == 200
    assert (await c.put(url, headers=h, json={"status": "concluida"})).status_code == 422      # situação só pelo acompanhamento
    assert (await c.put(url, headers=h, json={"acao": None})).status_code == 422
    assert (await c.put(url, headers=h, json={"capacitacao": "Tema inventado"})).status_code == 422
    d = (await c.get("/api/radar-aps/plano", headers=h)).json()
    assert d["resumo"] == {"abertas": 2, "atrasadas": 1, "pedir_atualizacao": 0, "concluidas": 0} and d["acoes"][0]["id"] == a["id"]

    sem = await c.post(url + "/acompanhamento", headers=h, json={"status": "concluida", "texto": "Feito"})
    assert sem.status_code == 422 and "evidência" in sem.json()["detail"]
    for corpo in ({"status": "em_andamento", "texto": "Cadastro conferido"},
                  {"status": "concluida", "texto": "Reenviado", "evidencia_conclusao": "SISAB de 11/2026 com 1% reprovado"}):
        assert (await c.post(url + "/acompanhamento", headers=h, json=corpo)).status_code == 201
    a = next(x for x in (await c.get("/api/radar-aps/plano", headers=h)).json()["acoes"] if x["id"] == a["id"])
    assert a["status"] == "concluida" and not a["atrasada"] and len(a["acompanhamentos"]) == 2 and "1% reprovado" in a["evidencia_conclusao"]
    assert (await c.get("/api/radar-aps/capacitacao", headers=h)).json()["temas"] == []
    # problema que continua depois de concluído volta a ser sugerido
    assert rej["chave"] in {s["chave"] for s in (await c.get("/api/radar-aps/plano/sugestoes", headers=h)).json()["sugestoes"]}
    assert (await c.delete(url, headers=h)).json() == {"ok": True} and (await c.delete(url, headers=h)).status_code == 404
    assert {"RADAR_APS_ACAO_CRIADA", "RADAR_APS_ACAO_EDITADA", "RADAR_APS_ACAO_ACOMPANHADA", "RADAR_APS_ACAO_EXCLUIDA"} <= {x.acao for x in await _auditoria(S)}
    async with S() as db:
        assert (await db.get(RadarApsAcao, a["id"])).excluido_em                       # exclusão guarda o registro
        assert len((await db.execute(select(RadarApsAcompanhamento))).scalars().all()) == 2


def test_ritmo_pede_atualizacao():
    a = RadarApsAcao(id=1, problema="P", acao="A", prioridade="alta", ritmo="semanal", status="em_andamento", criado_em=datetime(2026, 12, 1), prazo=date(2026, 12, 31))
    assert not plano.como_dict(a, [], date(2026, 12, 7))["pedir_atualizacao"]
    assert plano.como_dict(a, [], date(2026, 12, 8))["pedir_atualizacao"]
    reg = RadarApsAcompanhamento(id=1, acao_id=1, status="em_andamento", texto="t", em=datetime(2026, 12, 7))
    assert not plano.como_dict(a, [reg], date(2026, 12, 8))["pedir_atualizacao"]


async def test_plano_isolado_e_so_perfil_de_edicao(ambiente):
    c = ambiente["client"]
    ha, hb, hc = [_h(await _token(c, u)) for u in (GESTOR, "gestor.b@teste.gov.br", "ana.consulta@apui.gov.br")]
    nova = {"acoes": [{"problema": "SEGREDO DE APUI", "acao": "Fazer algo"}]}
    assert (await c.post("/api/radar-aps/plano", headers=ha, json=nova)).status_code == 201
    ida = (await c.get("/api/radar-aps/plano", headers=ha)).json()["acoes"][0]["id"]
    assert (await c.get("/api/radar-aps/plano", headers=hb)).json()["acoes"] == []
    ac = {"status": "em_andamento", "texto": "teste"}
    for h, cod in ((hb, 404), (hc, 403)):
        assert (await c.put(f"/api/radar-aps/plano/{ida}", headers=h, json={"acao": "outra"})).status_code == cod
        assert (await c.post(f"/api/radar-aps/plano/{ida}/acompanhamento", headers=h, json=ac)).status_code == cod
        assert (await c.delete(f"/api/radar-aps/plano/{ida}", headers=h)).status_code == cod
    assert (await c.post("/api/radar-aps/plano", headers=hc, json=nova)).status_code == 403
    assert (await c.get("/api/radar-aps/plano", headers=hc)).status_code == 200
    for rota in ("plano", "plano/sugestoes", "financeiro", "capacitacao", "documentos"):
        assert (await c.get(f"/api/radar-aps/{rota}")).status_code == 401
    r = await c.post("/api/radar-aps/documentos", headers=hb, json={"tipo": "plano_acao", "formato": "xlsx"})
    assert "SEGREDO DE APUI" not in _texto_zip(r.content)


# ── Documentos ────────────────────────────────────────────────────────────────

def _texto_zip(b: bytes) -> str:
    z = zipfile.ZipFile(io.BytesIO(b))
    return " ".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml"))


def _tudo(d: saida.Documento) -> str:
    return " ".join([d.titulo, d.subtitulo, d.rodape, *(saida._txt(v) for s in d.secoes for v in (
        s.titulo, *s.paragrafos, *s.itens, *s.notas, *([*s.tabela.colunas, *(x for ln in s.tabela.linhas for x in ln)] if s.tabela else [])))])


@pytest.mark.parametrize("tipo", list(docs.TIPOS))
async def test_documentos_com_e_sem_dado(ambiente, tipo):
    c, S, mid = ambiente["client"], ambiente["Session"], ambiente["ids"]["apui"]
    h = _h(await _token(c, GESTOR))
    corpo = {"tipo": tipo, **({"ine": ESF_A} if tipo == "equipe" else {})}
    r = await c.post("/api/radar-aps/documentos", headers=h, json={**corpo, "formato": "pdf"})       # município sem dado nenhum
    assert r.status_code == (404 if tipo == "equipe" else 200)
    await _popular(S, mid)
    for f, inicio in (("pdf", b"%PDF"), ("xlsx", b"PK")):
        r = await c.post("/api/radar-aps/documentos", headers=h, json={**corpo, "formato": f})
        assert r.status_code == 200 and r.content.startswith(inicio) and r.headers["content-type"] == saida.MIME[f]
        assert f".{f}" in r.headers["content-disposition"]
    async with S() as db:
        d = await docs.montar(db, mid, "1300144", tipo, corpo)
    t = _tudo(d)
    assert "MINUTA" in d.rodape and d.oficio == (tipo in docs.OFICIOS)
    for proibido in ("FULANO", "CHAVE-SECRETA", "OUTRA-CHAVE", "None", "PREVINE"):
        assert proibido not in t
    assert all(len(ln) == len(s.tabela.colunas) == len(s.tabela.pesos or s.tabela.colunas) for s in d.secoes if s.tabela for ln in s.tabela.linhas)
    assert [x for x in await _auditoria(S) if x.acao == "RADAR_APS_DOCUMENTO"]


async def test_oficio_de_esclarecimento_traz_o_anexo_e_nao_completa_lacuna(ambiente):
    S, mid = ambiente["Session"], ambiente["ids"]["apui"]
    async with S() as db:
        db.add(SiapsRelatorio(municipio_id=mid, municipio_ibge="1300144", componente="cvat", competencia="2026-10", tipo_equipe="eSF", dado_preliminar=True, colunas="[]",
                              linhas=json.dumps([_l(6, 774, 234, 144, 352, 29, 3.25), _l(2, 1770, 588, 278, 814, 70, 10.0, ine="0000000102", nome="EQUIPE B")])))
        db.add(RadarApsMunicipio(ibge6="130014", ibge7="1300144", nome="Apuí", uf="AM", populacao=4000, populacao_ano=2026))
        await db.commit()
        d = await docs.montar(db, mid, "1300144", "esclarecimento", {"numero": "12/2026"})
        sem = await docs.montar(db, mid, "1300144", "oficio_ms", {})
    t = _tudo(d)
    assert "Ofício nº 12/2026" in t and "[INFORMAR: nome de quem assina]" in t
    assert "EQUIPE A (759)" in t and "nem a vinculação de todos os habitantes" in t and "reproduziu 2 de 2" in t
    anexo = d.secoes[-1]
    assert anexo.paisagem and anexo.tabela.linhas[0][4:12] == [780, 759, 759, 2500, 1165.5, "46,62%", 936.9, "37,48%"]
    assert "Ribeirinha" not in t                                                    # só pergunta da eSFR quando existe eSFR
    assert "[INFORMAR: assunto]" in _tudo(sem) and "[INFORMAR: texto do ofício]" in _tudo(sem)


def _doc(texto: str = "Olá & <b>") -> saida.Documento:
    return saida.Documento("Título", "Sub", [saida.Secao("Parte 1", [texto], ["item"]),
                                             saida.Secao("Anexo", tabela=saida.Tabela(["Nome", "Valor"], [["=1+1", 1234.5], [None, 7]]), paisagem=True)], "MINUTA")


def test_excel_guarda_numero_e_nao_vira_formula():
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(saida.gerar(_doc("=HYPERLINK(1)"), "xlsx")))
    ws = wb["Anexo"]
    assert ws["A2"].data_type == "s" and ws["A2"].value == "'=1+1" and ws["B2"].value == 1234.5 and ws["A3"].value == "—"
    assert all(cel.data_type != "f" for p in wb for ln in p.iter_rows() for cel in ln)


def test_word_tem_pagina_deitada_e_texto_protegido():
    docx = pytest.importorskip("docx")
    w = docx.Document(io.BytesIO(saida.gerar(_doc(), "docx")))
    assert [s.page_width > s.page_height for s in w.sections] == [False, True]
    assert "Olá & <b>" in [p.text for p in w.paragraphs] and w.tables[0].cell(1, 1).text == "1.234,50"


@pytest.mark.parametrize("formato", ["docx", "pdf", "xlsx"])
def test_texto_colado_do_word_e_celula_longa(formato):
    """Caractere de controle recusado pelo Word e pelo Excel, e linha de tabela maior que a página no PDF."""
    if formato == "docx":
        pytest.importorskip("docx")
    d = saida.Documento("T\x07", "s", [saida.Secao("x", ["um\x0bdois\x00"], paisagem=True, tabela=saida.Tabela(
        list("abcdefgh"), [["palavra\x0b " * 450] * 8, [1, 2.5, None, True, "=1", "", "a", "b"]]))], "r")
    assert len(saida.gerar(d, formato)) > 1000
    assert saida._limpo("um\x0bdois\x00") == "um\ndois" and saida._limpo([1, None, 2.5]) == [1, None, 2.5]


async def test_equipe_que_o_simulador_nao_detalha_e_avisada(ambiente, monkeypatch):
    c, S, mid = ambiente["client"], ambiente["Session"], ambiente["ids"]["apui"]
    await _semear(S, mid, monkeypatch)
    original = fin.sim.simular

    async def com_eap(*a, **k):
        s = await original(*a, **k)
        s["por_equipe"].append({"ine": "0000000009", "equipe": "EAP FICTICIA", "tipo": "eAP", "pagamento_ok": True})
        return s
    h = _h(await _token(c, GESTOR))
    assert (await c.get("/api/radar-aps/financeiro", headers=h)).json()["sem_detalhe"] == []
    monkeypatch.setattr(fin.sim, "simular", com_eap)
    assert (await c.get("/api/radar-aps/financeiro", headers=h)).json()["sem_detalhe"] == ["EAP FICTICIA (eAP)"]
