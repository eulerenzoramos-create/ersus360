"""Agente Especialista em Propostas (InvestSUS › Elaborar proposta com IA).
Piloto: proposta 63000829386202600 (Apuí/AM, CUSTEIO MAC — parcela suplementar, rascunho, R$ 670.027,00).
A IA é simulada: estes testes garantem as travas em volta dela."""
from datetime import date, datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from models.cnes_retrato import CnesRetrato
from models.diagnostico_situacional import DiagDiagnostico, DiagItem
from models.investsus import AlertaInvestSUS, LimiteInvestSUS, PropostaInvestSUS, SituacaoNormalizada, TipoEmenda
from models.municipio import Municipio
from models.fns_portaria_analise import FnsNormaVerificacao
from models.pms_vivo import PmsAcao, PmsDiretriz, PmsMeta, PmsMetaAnual, PmsObjetivo, PmsPas, PmsPlano
from models.proposta_ia import PropostaIA, PropostaIAVersao
from models.transferencia_fns import TransferenciaFns
from routers import investsus_propostas_ia as rt
from services import investsus_federal as fed
from services import investsus_scraper as sc
from services import propostas_documentos as docs
from services import propostas_ia as ag
from services import propostas_normas as P

VALOR = 670027.0
LIMITE = "CUSTEIO MAC - PARCELA SUPLEMENTAR - PORT. 10.169/2026"
REQ = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={})


def _usuario(mid, role="admin"):
    from routers.auth import UserOut
    return UserOut(username="t", nome="Técnico Teste", role=role, municipio_id=mid, municipio_ibge="1300144")


async def _piloto(db, mun, **kw):
    base = dict(municipio_id=mun.id, numero_proposta="63000829386202600", exercicio=2026, modalidade="programa",
                tipo_emenda=TipoEmenda.PROGRAMA, componente="MAC", tipo_financiamento="custeio",
                objeto="CUSTEIO DA MÉDIA E ALTA COMPLEXIDADE À SAÚDE - PARCELA SUPLEMENTAR", valor_indicado=VALOR,
                valor_proposta=VALOR, valor_aprovado=VALOR, situacao_original="Proposta em Rascunho",
                situacao_normalizada=SituacaoNormalizada.PROPOSTA_ELABORACAO, fonte_dado="investsus",
                payload_original={"numero": "63000829386202600", "valor": VALOR, "tipoProposta": {"descricao": "CUSTEIO MAC"}})
    p = PropostaInvestSUS(**{**base, **kw})
    db.add(p)
    await db.commit()
    return p


async def _base_municipal(db, mun):
    mun.cnpj_fundo, mun.populacao = "12834320000126", None
    db.add(CnesRetrato(municipio_id=mun.id, municipio_ibge="1300144", competencia="202610", situacao="completo", totais={"equipes": 1},
                       dados={"estabelecimentos": [{"cnes": "6820662", "nome": "SMS APUI", "atende_sus": True}], "equipes": []}))
    d = DiagDiagnostico(municipio_id=mun.id, exercicio=2026, periodo_tipo="quadrimestre", periodo=2, situacao="em_elaboracao")
    db.add(d)
    await db.flush()
    for cod, cl in (("G01", "regular"), ("A04", "regular"), ("A02", "regular"), ("A01", "regular")):
        db.add(DiagItem(diagnostico_id=d.id, municipio_id=mun.id, codigo=cod, area=cod[0], classificacao=cl, origem="declarado",
                        natureza="comprovado", validacao="confirmado", evidencia=f"evidência {cod}", fonte="teste"))
    pl = PmsPlano(municipio_id=mun.id, titulo="PMS 2026-2029", vigencia_inicio=2026, vigencia_fim=2029, situacao="aprovado")
    db.add(pl)
    await db.flush()
    di = PmsDiretriz(plano_id=pl.id, municipio_id=mun.id, codigo="1", descricao="D")
    db.add(di)
    await db.flush()
    ob = PmsObjetivo(diretriz_id=di.id, plano_id=pl.id, municipio_id=mun.id, codigo="1.1", descricao="O")
    db.add(ob)
    await db.flush()
    me = PmsMeta(objetivo_id=ob.id, plano_id=pl.id, municipio_id=mun.id, uid="u1", codigo="1.1.1", unidade="exames", linha_base=100,
                 descricao="Ampliar exames especializados", indicador="Exames realizados")
    db.add(me)
    await db.flush()
    db.add(PmsMetaAnual(meta_id=me.id, municipio_id=mun.id, ano=2026, meta_prevista=480))
    pas = PmsPas(plano_id=pl.id, municipio_id=mun.id, exercicio=2026, situacao="aprovada", resolucao_cms="Resolução de teste")
    db.add(pas)
    await db.flush()
    db.add(PmsAcao(pas_id=pas.id, municipio_id=mun.id, codigo="A1", descricao="Contratar exames especializados"))
    db.add(LimiteInvestSUS(municipio_id=mun.id, exercicio=2026, descricao=LIMITE, limite=5670310.0, valor_indicado=VALOR,
                           limite_a_indicar=5000283.0, linhas=[{"limite": 5670310.0}]))
    hoje = date.today()
    db.add(TransferenciaFns(chave_unica="k1", municipio_ibge="1300144", exercicio=hoje.year, mes=hoje.month, data_pagamento=hoje,
                            bloco="Manutenção das Ações e Serviços Públicos de Saúde (CUSTEIO)", grupo="MAC", valor_liquido=1000000,
                            fonte="consultafns", ativo=True))
    await db.commit()


def _resposta_ia(**kw):
    r = {k: f"Texto de {k} para o município." for k in ag._CAMPOS_IA}
    r["metas"] = [
        {"tipo": "quantitativa", "descricao": "Ampliar exames especializados", "indicador": "Exames realizados",
         "forma_apuracao": "SIA/SUS", "acoes": "Contratar exames", "codigo_meta_pms": "1.1.1"},
        {"tipo": "quantitativa", "descricao": "Realizar cirurgias", "indicador": "Cirurgias", "forma_apuracao": "SIH",
         "acoes": "Mutirão", "codigo_meta_pms": "9.9.9"}]
    r["pendencias"] = ["Produção hospitalar"]
    return {**r, **kw}


def _ia(monkeypatch, resposta):
    chamadas = []

    async def falso(system, texto, schema, api_key):
        chamadas.append(texto)
        return resposta, "modelo-teste"
    monkeypatch.setattr(ag, "_chamar_ia", falso)
    return chamadas


# ── Valor aprovado × situação oficial ─────────────────────────────────────────

def test_lista_do_investsus_nao_transforma_indicado_em_aprovado():
    raw = {"numero": "63000829386202600", "valor": VALOR, "anoExercicio": 2026, "situacao": {"descricao": "Proposta em Rascunho"},
           "tipoProposta": {"descricao": "CUSTEIO MAC"}, "tipoRecurso": {"descricao": "PROGRAMA"}}
    assert sc._normalizar_proposta(raw, "1")["valor_aprovado"] == 0
    assert sc._normalizar_proposta({**raw, "situacao": {"descricao": "Proposta Paga"}}, "1")["valor_aprovado"] == VALOR
    assert sc._normalizar_proposta({**raw, "valorAprovado": 500.0}, "1")["valor_aprovado"] == 500.0
    assert sc.normalizar_item_tela({"numero_proposta": "1", "valor": VALOR, "situacao_raw": "Proposta em Análise"}, "1")["valor_aprovado"] == 0


async def test_registro_antigo_em_rascunho_mostra_aprovado_zero_e_avisa(db_session, municipio):
    p = await _piloto(db_session, municipio)
    assert fed.valor_aprovado_efetivo(p) == 0
    s = fed.situacao_valor_aprovado(p)
    assert s["codigo"] == "sem_aprovacao" and s["valor_gravado"] == VALOR and "Rascunho" in s["texto"]
    from routers.investsus import detalhe_proposta
    d = await detalhe_proposta(p.id, db_session, _usuario(municipio.id))
    assert d["valor_aprovado"] == 0 and d["valor_indicado"] == VALOR
    assert any(v["tipo"] == "valor_aprovado" for v in d["verificacoes"])
    p.fonte_dado = "manual"                                  # valor digitado pelo técnico não é mexido
    assert fed.valor_aprovado_efetivo(p) == VALOR
    p.fonte_dado, p.situacao_normalizada = "investsus", SituacaoNormalizada.TOTALMENTE_PAGA
    assert fed.valor_aprovado_efetivo(p) == VALOR


async def test_sincronizacao_corrige_o_registro_antigo(db_session, municipio):
    from routers.investsus import aplicar_propostas_federais
    p = await _piloto(db_session, municipio)
    raw = {"numero": p.numero_proposta, "valor": VALOR, "anoExercicio": 2026, "situacao": {"descricao": "Proposta em Rascunho"},
           "tipoProposta": {"descricao": "CUSTEIO MAC"}, "tipoRecurso": {"descricao": "PROGRAMA"}}
    await aplicar_propostas_federais({"propostas": [sc._normalizar_proposta(raw, "1")]}, municipio.id, db_session, "teste")
    await db_session.refresh(p)
    assert p.valor_aprovado == 0 and p.valor_indicado == VALOR


# ── Norma ─────────────────────────────────────────────────────────────────────

def test_regra_por_modalidade_componente_e_exercicio():
    def i(**kw):
        return P.identificar_regra(**{**dict(modalidade="programa", componente="MAC", financiamento="custeio", exercicio=2026,
                                             textos="CUSTEIO MAC PARCELA SUPLEMENTAR"), **kw})[0]
    assert i() == "suplementar_mac"
    assert i(componente=None, textos="Custeio PAP - Parcela Suplementar") == "suplementar_pap"
    assert i(textos="CUSTEIO MAC") == "sem_regra"                       # programa sem "parcela suplementar"
    assert i(modalidade="rp6") == "rp6_mac" and i(modalidade="rp8", componente="PAP") == "coletiva_pap"
    assert i(modalidade="rp6", componente=None, financiamento="investimento", textos="aquisição de ambulância") == "rp6_investimento"
    assert i(exercicio=2027) == "sem_regra" and i(exercicio=2025) == "sem_regra" and i(exercicio=None) == "sem_regra"
    assert i(modalidade="a_classificar") == "sem_regra"


def test_toda_regra_cita_so_dispositivo_da_base():
    for k, r in P.REGRAS.items():
        usados = [*r["dispositivos"], *(x["dispositivo"] for x in r["documentos"]), *(v[2] for v in r["vedacoes"]),
                  *(r[c] for c in ("disp_cib", "disp_limite", "disp_plano", "disp_outras", "disp_finalidade") if r.get(c))]
        for u in usados:
            c = P.citar(u)
            assert c["url"].startswith("https://"), (k, u)
        assert r["norma"] in P.N.NORMAS and r["exercicio"] == 2026


async def test_programa_custeio_mac_vira_suplementar_pelo_limite_oficial(db_session, municipio):
    p = await _piloto(db_session, municipio, objeto="CUSTEIO MAC")
    assert (await ag.regra_da(db_session, p))[0] == "sem_regra"
    db_session.add(LimiteInvestSUS(municipio_id=municipio.id, exercicio=2026, descricao=LIMITE, limite=1.0, linhas=[{}]))
    await db_session.commit()
    chave, _, lims = await ag.regra_da(db_session, p)
    assert chave == "suplementar_mac" and lims == [LIMITE]


# ── Piloto: geração, travas e validação ───────────────────────────────────────

async def _gerar(db, p, u):
    p = await ag.carregar(db, p.municipio_id, p.id)
    el = await ag.obter(db, p.municipio_id, p, u.nome)
    await ag.gerar(db, p, el, u, "chave")
    await db.commit()
    return p, el


async def test_piloto_gera_com_dado_oficial_e_meta_do_pms(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    chamadas = _ia(monkeypatch, _resposta_ia())
    p, el = await _gerar(db_session, p, _usuario(municipio.id))
    assert el.regra == "suplementar_mac" and el.estado == "em_revisao" and el.versao == 1
    assert "63000829386202600" in el.campos["identificacao"]["texto"] and "12834320000126" in el.campos["municipio_fundo"]["texto"]
    assert "10.169" in el.campos["fundamentacao"]["texto"]
    m1, m2 = el.metas
    assert m1["quantidade"] == 480 and m1["linha_base"] == 100 and m1["fonte"] == "PMS — meta 1.1.1"
    assert m2["quantidade"] is None and m2["codigo_meta_pms"] is None    # código inexistente não vira fonte
    assert '"valor_aprovado": 0' in chamadas[0] and "APUI" in chamadas[0].upper()
    v = (await db_session.execute(select(PropostaIAVersao))).scalar_one()
    assert v.origem == "ia" and any(f["tipo"] == "norma" for f in v.fontes) and v.conteudo["metas"]
    # sem finalidade, plano, CIR/CIB e ciclo aberto, não pode estar apto
    assert el.validacao["resultado"] != ag.APTO
    cod = {c["codigo"]: c["situacao"] for c in el.validacao["checagens"]}
    assert cod["finalidade"] == "pendente" and cod["doc_cir"] == "pendente" and cod["siops"] == "ok" and cod["limite"] == "ok"
    assert cod["prazo"] == "pendente"


async def test_numero_e_norma_sem_fonte_sao_apontados(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    _ia(monkeypatch, _resposta_ia(justificativa="São 98.765 internações, conforme a Portaria nº 4.321/2019. Valor de R$ 670.027,00.",
                                  publico="População de [INFORMAR: 55555 habitantes]."))
    p, el = await _gerar(db_session, p, _usuario(municipio.id))
    av = " ".join(el.campos["justificativa"]["avisos"])
    assert "98765" in av and "4321" in av and "670027" not in av
    assert el.campos["publico"]["avisos"] == []
    cod = {c["codigo"]: c["situacao"] for c in el.validacao["checagens"]}
    assert cod["avisos"] == "ajuste" and cod["lacunas"] == "pendente"


async def test_sem_norma_a_ia_nao_e_chamada_mas_dados_ficam(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio, exercicio=2027)
    chamadas = _ia(monkeypatch, _resposta_ia())
    p = await ag.carregar(db_session, municipio.id, p.id)
    el = await ag.obter(db_session, municipio.id, p, "x")
    with pytest.raises(ag.IAIndisponivel, match="não são aplicadas a outro"):
        await ag.gerar(db_session, p, el, _usuario(municipio.id), "chave")
    assert not chamadas and el.campos["identificacao"]["texto"]


async def test_sem_chave_da_ia_falha_com_mensagem_clara():
    with pytest.raises(ag.IAIndisponivel, match="ANTHROPIC_API_KEY"):
        await ag._chamar_ia("s", "t", {}, "")


def test_dado_pessoal_nao_vai_para_a_ia():
    cpf = "529.982.247-25"  # dado-ficticio
    assert cpf not in ag.sem_dado_pessoal(f"Paciente {cpf}") and "removido" in ag.sem_dado_pessoal(cpf)


async def test_edicao_da_pessoa_nao_e_sobrescrita_pela_ia(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    await rt.editar(p.id, rt.EdicaoIn(campos={"justificativa": {"texto": "Minha redação."}}), REQ, db_session, u)
    _ia(monkeypatch, _resposta_ia())
    p, el = await _gerar(db_session, p, u)
    j = el.campos["justificativa"]
    assert j["texto"] == "Minha redação." and j["origem"] == "pessoa" and j["sugestao_ia"].startswith("Texto de")


async def _preencher(db, p, u, plano=None, **decl):
    return await rt.editar(p.id, rt.EdicaoIn(
        plano=plano or [{"natureza": "339039", "descricao": "Serviços", "finalidade": "10_I", "valor": VALOR / 2},
                        {"natureza": "339030", "descricao": "Material", "finalidade": "outras", "valor": VALOR / 2}],
        declaracoes={"finalidades": ["10_I", "outras"], "metas_pms": ["1.1.1"], "acoes_pas": ["A1"], "saldo_bloco_manutencao": 250000.0,
                     "saldo_bloco_competencia": "10/2026", "capacidade_confirmada": True,
                     "cnes_beneficiados": [{"cnes": "6820662", "nome": "SMS APUI"}], **decl},
        documentos={"cir": {"situacao": "apresentado", "referencia": "Pactuação de teste"},
                    "cib": {"situacao": "apresentado", "referencia": "Resolução de teste"}},
        campos={"cronograma_execucao": {"texto": "12 meses"}, "cronograma_financeiro": {"texto": "Parcela única"}}), REQ, db, u)


async def test_vedacoes_e_teto_de_50_por_cento(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    r = await _preencher(db_session, p, u, plano=[{"natureza": "449052", "descricao": "Equipamento", "finalidade": "10_I", "valor": 170027.0},
                                                  {"natureza": "339039", "descricao": "S", "finalidade": "outras", "valor": 500000.0}])
    cod = {c["codigo"]: c["situacao"] for c in r["elaboracao"]["validacao"]["checagens"]}
    assert cod["vedacao_capital"] == "impedimento" and cod["outras_50"] == "impedimento" and cod["plano_soma"] == "ok"
    assert r["elaboracao"]["validacao"]["resultado"] == ag.IMPEDIMENTOS
    r = await _preencher(db_session, p, u, plano=[{"natureza": "339039", "descricao": "S", "finalidade": "10_I", "valor": 1.0}])
    cod = {c["codigo"]: c["situacao"] for c in r["elaboracao"]["validacao"]["checagens"]}
    assert cod["plano_soma"] == "ajuste"


async def test_aprovacao_humana_so_quando_apto_e_edicao_derruba(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    _ia(monkeypatch, _resposta_ia(metas=_resposta_ia()["metas"][:1]))
    await _gerar(db_session, p, u)
    r = await _preencher(db_session, p, u)
    val = r["elaboracao"]["validacao"]
    faltam = [c["codigo"] for c in val["checagens"] if c["situacao"] != "ok"]
    assert faltam == ["prazo"], faltam                       # só o ciclo do FNS segue sem confirmação
    with pytest.raises(HTTPException) as e:
        await rt.aprovar(p.id, rt.AprovacaoIn(confirmo_revisao=True, versao=r["elaboracao"]["versao"]), REQ, db_session, u)
    assert e.value.status_code == 409 and ag.PENDENTE in e.value.detail
    for cod in ("limite", "doc_cib", "vedacao_capital"):       # só pontos sem fonte podem ser confirmados à mão
        with pytest.raises(HTTPException) as e:
            await rt.editar(p.id, rt.EdicaoIn(confirmar={cod: True}), REQ, db_session, u)
        assert e.value.status_code == 422
    r = await rt.editar(p.id, rt.EdicaoIn(confirmar={"prazo": True}), REQ, db_session, u)
    prazo = next(c for c in r["elaboracao"]["validacao"]["checagens"] if c["codigo"] == "prazo")
    assert prazo["situacao"] == "ok" and u.nome in prazo["detalhe"] and r["elaboracao"]["validacao"]["resultado"] == ag.APTO
    versao = r["elaboracao"]["versao"]
    with pytest.raises(HTTPException):                        # sem confirmar a revisão
        await rt.aprovar(p.id, rt.AprovacaoIn(versao=versao), REQ, db_session, u)
    with pytest.raises(HTTPException) as e:                   # versão que a pessoa não leu
        await rt.aprovar(p.id, rt.AprovacaoIn(confirmo_revisao=True, versao=versao - 1), REQ, db_session, u)
    assert e.value.status_code == 409
    with pytest.raises(HTTPException) as e:                   # perfil sem poder de aprovação
        await rt.aprovar(p.id, rt.AprovacaoIn(confirmo_revisao=True, versao=versao), REQ, db_session, _usuario(municipio.id, "planejamento"))
    assert e.value.status_code == 403
    a = await rt.aprovar(p.id, rt.AprovacaoIn(confirmo_revisao=True, versao=versao), REQ, db_session, u)
    assert a["elaboracao"]["estado"] == "aprovada" and a["elaboracao"]["aprovado_por"] == u.nome
    with pytest.raises(HTTPException):                        # aprovada não regera
        await rt.gerar(p.id, REQ, db_session, u)
    e2 = await rt.editar(p.id, rt.EdicaoIn(campos={"objeto": {"texto": "Outro"}}), REQ, db_session, u)
    assert e2["elaboracao"]["estado"] == "em_revisao" and e2["elaboracao"]["aprovado_por"] is None
    assert len(await rt.versoes(p.id, db_session, u)) == 5


async def test_conflito_de_edicao_e_perfil(db_session, municipio):
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    r = await rt.editar(p.id, rt.EdicaoIn(campos={"objeto": {"texto": "A"}}), REQ, db_session, u)
    with pytest.raises(HTTPException) as e:
        await rt.editar(p.id, rt.EdicaoIn(campos={"objeto": {"texto": "B"}}, versao=r["elaboracao"]["versao"] - 1), REQ, db_session, u)
    assert e.value.status_code == 409
    with pytest.raises(HTTPException) as e:
        await rt.editar(p.id, rt.EdicaoIn(campos={"objeto": {"texto": "B"}}), REQ, db_session, _usuario(municipio.id, "leitura"))
    assert e.value.status_code == 403
    for corpo in ({"campos": {"xyz": {"texto": "a"}}}, {"declaracoes": {"hack": 1}}, {"plano": [{"valor": -1}]}, {"plano": [{"valor": "abc"}]}):
        with pytest.raises(HTTPException) as e:
            await rt.editar(p.id, rt.EdicaoIn(**corpo), REQ, db_session, u)
        assert e.value.status_code == 422


async def test_isolamento_por_municipio(db_session, municipio):
    p = await _piloto(db_session, municipio)
    outro = Municipio(nome="Outro", uf="AM", codigo_ibge="1399991")
    db_session.add(outro)
    await db_session.commit()
    u2 = _usuario(outro.id)
    for chamada in (rt.detalhe(p.id, db_session, u2), rt.gerar(p.id, REQ, db_session, u2), rt.versoes(p.id, db_session, u2),
                    rt.validar(p.id, db_session, u2), rt.documento(p.id, "proposta_tecnica", REQ, db_session, u2, "pdf"),
                    rt.editar(p.id, rt.EdicaoIn(campos={}), REQ, db_session, u2)):
        with pytest.raises(HTTPException) as e:
            await chamada
        assert e.value.status_code == 404
    o = await rt.oportunidades(db_session, u2, 2026)
    assert o["oportunidades"] == [] and o["em_elaboracao"] == []


async def test_duplicidade_exige_justificativa(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    await _piloto(db_session, municipio, numero_proposta="63000758539202600", valor_proposta=1000.0)
    u = _usuario(municipio.id)
    r = await _preencher(db_session, p, u)
    assert {c["codigo"]: c["situacao"] for c in r["elaboracao"]["validacao"]["checagens"]}["duplicidade"] == "ajuste"
    r = await _preencher(db_session, p, u, duplicidade_justificada="Finalidades diferentes.")
    assert {c["codigo"]: c["situacao"] for c in r["elaboracao"]["validacao"]["checagens"]}["duplicidade"] == "ok"


async def test_saldo_do_bloco_acima_dos_repasses_impede(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    r = await _preencher(db_session, p, _usuario(municipio.id), saldo_bloco_manutencao=1000000.0)
    assert {c["codigo"]: c["situacao"] for c in r["elaboracao"]["validacao"]["checagens"]}["saldo_bloco"] == "impedimento"


# ── Aba Ações ─────────────────────────────────────────────────────────────────

def _acao(**kw):
    return {**dict(id="a1", acao="exame_esp", forma="prestador", cnes=["6820662"], quantidade=40, unidade="exames",
                   periodicidade="mes", inicio="2026-12", meses=3, meta_pms="1.1.1", desembolso="mensal",
                   despesas=[{"natureza": "339039", "valor": 335013.5}]), **kw}


def _duas():
    return [_acao(), _acao(id="a2", acao="manutencao_hospital", forma="direta", unidade="meses de manutenção", quantidade=3,
                           periodicidade="total", meta_pms=None, desembolso="unica",
                           despesas=[{"natureza": "339030", "valor": 335013.5}])]


async def _acoes(db, p, u, itens, montar=True):
    return await rt.editar(p.id, rt.EdicaoIn(acoes=itens, montar_pelas_acoes=montar), REQ, db, u)


async def test_acoes_montam_plano_metas_e_cronogramas(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    e = (await _acoes(db_session, p, u, _duas()))["elaboracao"]
    assert {(x["natureza"], x["finalidade"], x["valor"]) for x in e["plano"]} == \
        {("339039", "10_I", 335013.5), ("339030", "outras", 335013.5)}
    m = e["metas"][0]
    assert m["quantidade"] == 120 and m["unidade"] == "exames" and m["codigo_meta_pms"] == "1.1.1"   # 40/mês × 3
    assert "12/2026 a 02/2027 (3 meses)" in e["campos"]["cronograma_execucao"]["texto"]
    fin = e["campos"]["cronograma_financeiro"]["texto"]
    assert "3 parcela(s) de R$ 111.671,17 (a última de R$ 111.671,16)" in fin and "R$ 670.027,00" in fin
    d = e["declaracoes"]
    assert d["finalidades"] == ["10_I", "outras"] and d["metas_pms"] == ["1.1.1"] and d["cnes_beneficiados"][0]["cnes"] == "6820662"
    cod = {c["codigo"]: c["situacao"] for c in e["validacao"]["checagens"]}
    assert cod["acoes"] == "ok" and cod["plano_soma"] == "ok" and cod["outras_50"] == "ok" and "acoes_plano" not in cod
    # refazer não duplica metas e mantém a meta de outra origem
    e = (await rt.editar(p.id, rt.EdicaoIn(metas=[*e["metas"], {"tipo": "qualitativa", "descricao": "Outra", "origem": "pessoa"}]),
                         REQ, db_session, u))["elaboracao"]
    e = (await _acoes(db_session, p, u, _duas()))["elaboracao"]
    assert len(e["metas"]) == 3 and sum(1 for x in e["metas"] if x.get("acao_id")) == 2
    # a IA recebe a decisão do município e os documentos trazem a execução
    chamadas = _ia(monkeypatch, _resposta_ia(metas=[]))
    p2, el = await _gerar(db_session, p, u)
    assert "Exames e diagnósticos especializados" in chamadas[0] and '"quantidade_total": 120.0' in chamadas[0]
    assert len(el.metas) == 3
    import io
    from docx import Document
    doc = Document(io.BytesIO(docs.gerar("plano_trabalho", "docx", p2, el, municipio)[0]))
    assert any("Execução das ações" in x.text for x in doc.paragraphs)
    assert docs.gerar("proposta_tecnica", "pdf", p2, el, municipio)[0][:4] == b"%PDF"


async def test_acoes_incompletas_ou_divergentes_aparecem_na_validacao(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    e = (await _acoes(db_session, p, u, [{"id": "x", "acao": "cirurgia_eletiva"}], montar=False))["elaboracao"]
    ck = {c["codigo"]: c for c in e["validacao"]["checagens"]}
    assert ck["acoes"]["situacao"] == "pendente" and "forma de execução" in ck["acoes"]["detalhe"]
    assert ck["acoes_valor"]["situacao"] == "ajuste" and "[INFORMAR" in e["campos"]["cronograma_execucao"]["texto"]
    await _acoes(db_session, p, u, _duas())
    e = (await rt.editar(p.id, rt.EdicaoIn(plano=[{"natureza": "339039", "finalidade": "10_I", "valor": VALOR}]), REQ, db_session, u))["elaboracao"]
    assert {c["codigo"]: c["situacao"] for c in e["validacao"]["checagens"]}["acoes_plano"] == "ajuste"
    # limpar as ações limpa o cronograma automático; texto da equipe fica
    e = (await rt.editar(p.id, rt.EdicaoIn(acoes=[], campos={"cronograma_financeiro": {"texto": "Meu texto"}}), REQ, db_session, u))["elaboracao"]
    assert e["campos"]["cronograma_execucao"]["texto"] == "" and e["campos"]["cronograma_financeiro"]["texto"] == "Meu texto"


async def test_acao_da_pas_e_forma_descrita(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    e = (await _acoes(db_session, p, _usuario(municipio.id), [_acao(
        acao="pas:A1", finalidade="10_I", forma="outra", forma_descricao="Carreta de exames")]))["elaboracao"]
    assert e["metas"][0]["descricao"] == "Contratar exames especializados" and "Carreta de exames" in e["metas"][0]["acoes"]
    assert e["declaracoes"]["acoes_pas"] == ["A1"]


@pytest.mark.parametrize("ruim,erro", [
    (dict(acao="inexistente"), "opção desconhecida"), (dict(acao="pas:ZZ"), "PAS não encontrada"),
    (dict(finalidade="8_I"), "finalidade"), (dict(forma="xx"), "forma de execução"), (dict(unidade="caixas"), "unidade"),
    (dict(inicio="2026-13"), "início"), (dict(meta_pms="9.9"), "meta do PMS"), (dict(cnes=["0000000"]), "CNES"),
    (dict(quantidade=-1), "quantidade"), (dict(meses=0), "prazo"), (dict(quantidade="abc"), "número"),
    (dict(despesas=[{"natureza": "449052", "valor": 10}]), "natureza"),           # capital é vedado na parcela suplementar
    (dict(despesas=[{"natureza": "339039", "valor": -5}]), "valor"), (dict(despesas=["x"]), "número"),
    (dict(cnes=5), "número"), (dict(quantidade=float("nan")), "quantidade"),
])
async def test_acoes_so_aceitam_opcao_da_lista(db_session, municipio, ruim, erro):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    with pytest.raises(HTTPException) as e:
        await _acoes(db_session, p, _usuario(municipio.id), [_acao(**ruim)])
    assert e.value.status_code == 422 and erro in e.value.detail


async def test_montar_sem_acoes_nao_apaga_o_plano(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    u = _usuario(municipio.id)
    await _preencher(db_session, p, u)
    with pytest.raises(HTTPException) as e:
        await rt.editar(p.id, rt.EdicaoIn(montar_pelas_acoes=True), REQ, db_session, u)
    assert e.value.status_code == 422
    el = (await db_session.execute(select(PropostaIA))).scalar_one()
    assert len(el.plano) == 2


def test_catalogo_de_acoes_cabe_nas_finalidades_da_regra():
    from services import propostas_acoes as A
    for chave, itens in A._POR_REGRA.items():
        fins = {k for k, _, _ in P.regra(chave)["finalidades"]}
        assert {f for _, _, f in itens} == fins, chave
        assert len({c for c, _, _ in itens}) == len(itens)
    for _, _, d in A._FORMAS:
        for chave, disp in d.items():
            assert disp in P.regra(chave)["dispositivos"]
    assert all(n["codigo"].startswith("33") for n in A.opcoes("suplementar_mac")["naturezas"])
    assert all(n["codigo"].startswith("44") for n in A.opcoes("rp6_investimento")["naturezas"])
    assert A.opcoes("sem_regra")["acoes"] == []


# ── Documentos, diligência, oportunidades e normas ────────────────────────────

async def test_documentos_word_e_pdf(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    _ia(monkeypatch, _resposta_ia())
    p, el = await _gerar(db_session, p, _usuario(municipio.id))
    disp = {x["codigo"]: x for x in docs.disponiveis(p, el)}
    assert not disp["oficio_parlamentar"]["disponivel"] and not disp["resposta_diligencia"]["disponivel"]
    for cod, x in disp.items():
        if not x["disponivel"]:
            continue
        d, _, nome = docs.gerar(cod, "docx", p, el, municipio)
        f, _, _ = docs.gerar(cod, "pdf", p, el, municipio)
        assert d[:2] == b"PK" and f[:4] == b"%PDF" and nome.endswith(".docx"), cod
    import io
    from docx import Document
    d = Document(io.BytesIO(docs.gerar("proposta_tecnica", "docx", p, el, municipio)[0]))
    txt = "\n".join(x.text for x in d.paragraphs)
    assert "Justificativa técnica" in txt and "63000829386202600" in txt
    assert "MINUTA" in d.sections[0].footer.paragraphs[0].text


async def test_diligencia_so_cita_base_da_regra(db_session, municipio, monkeypatch):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    _ia(monkeypatch, {"motivo": "m", "exigencia": "e", "informacoes_incorretas_ou_ausentes": [], "correcoes": ["c"], "documentos": [],
                      "resposta": "Resposta com 777.777 casos.", "pendencias": [],
                      "base_legal": [{"chave": "P10169_7", "como_se_aplica": "x"}, {"chave": "INVENTADA", "como_se_aplica": "y"}]})
    r = await rt.diligencia(p.id, rt.DiligenciaIn(teor="Enviar resolução CIB"), REQ, db_session, _usuario(municipio.id))
    assert [b["chave"] for b in r["base_legal"]] == ["P10169_7"] and any("777777" in a for a in r["avisos"])
    with pytest.raises(HTTPException) as e:
        await rt.diligencia(p.id, rt.DiligenciaIn(parecer_id=999), REQ, db_session, _usuario(municipio.id))
    assert e.value.status_code == 404


async def test_oportunidades_separam_limite_de_recurso(db_session, municipio):
    await _base_municipal(db_session, municipio)
    await _piloto(db_session, municipio)
    o = await rt.oportunidades(db_session, _usuario(municipio.id), 2026)
    x = o["oportunidades"][0]
    assert x["regra"] == "suplementar_mac" and x["valor_disponivel_limite"] == 5000283.0 and x["portaria"] == "10.169/2026"
    assert x["elegibilidade"] == ag.A_CONFIRMAR                # saldo do bloco não informado
    assert "não recurso garantido" in o["aviso"] and o["em_elaboracao"][0]["numero"] == "63000829386202600"


async def test_norma_alterada_gera_impedimento_e_alerta(db_session, municipio):
    await _base_municipal(db_session, municipio)
    p = await _piloto(db_session, municipio)
    r = await _preencher(db_session, p, _usuario(municipio.id))
    db_session.add(FnsNormaVerificacao(dispositivo="P10169_10", confere=False, verificado_em=datetime.utcnow()))
    await db_session.commit()
    r = await rt.validar(p.id, db_session, _usuario(municipio.id))
    assert {c["codigo"]: c["situacao"] for c in r["elaboracao"]["validacao"]["checagens"]}["vigencia"] == "impedimento"
    assert await ag.alertar_mudancas_normativas(db_session, municipio.id) == 1
    assert await ag.alertar_mudancas_normativas(db_session, municipio.id) == 0      # não duplica
    assert (await db_session.execute(select(AlertaInvestSUS))).scalar_one().tipo_alerta == "norma_alterada"
