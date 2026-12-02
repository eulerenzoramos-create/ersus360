"""Plano de trabalho lido do InvestSUS e simulação ação × natureza.
Formato conferido com a leitura real da proposta em 01/12/2026; nomes e valores do catálogo são de teste."""
import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from models.investsus import (
    AcaoServico, NaturezaDespesa, PlanoTrabalho, PropostaInvestSUS, SituacaoNormalizada, TipoEmenda, UnidadeBeneficiada,
)
from models.investsus_plano import PlanoInvestSUSLeitura, PlanoSimulacao
from models.municipio import Municipio
from routers import investsus_plano as rt
from services import investsus_plano as pl

NUMERO, VALOR, CNPJ = "63000829386202600", 670027.0, "12834320000126"
REQ = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"), headers={})


def _user(mid, role="admin"):
    from routers.auth import UserOut
    return UserOut(username="t", nome="Técnico Teste", role=role, municipio_id=mid, municipio_ibge="1300144")


async def _proposta(db, mun, numero=NUMERO, **kw):
    mun.cnpj_fundo = CNPJ
    p = PropostaInvestSUS(**{**dict(
        municipio_id=mun.id, numero_proposta=numero, exercicio=2026, modalidade="programa", tipo_emenda=TipoEmenda.PROGRAMA,
        componente="MAC", tipo_financiamento="custeio", valor_indicado=VALOR, valor_proposta=VALOR,
        objeto="CUSTEIO DA MÉDIA E ALTA COMPLEXIDADE À SAÚDE - PARCELA SUPLEMENTAR",
        situacao_original="Proposta em Rascunho", situacao_normalizada=SituacaoNormalizada.PROPOSTA_ELABORACAO,
        payload_original={"numero": numero, "coProposta": 1915951}), **kw})
    db.add(p)
    await db.commit()
    return p


def _payload(catalogo=True, planos=(), **kw):
    acoes = [{"id": 0, "descricao": "Selecione"},
             {"id": 11, "descricao": "Manutenção do hospital", "vlMinimo": 1000, "vlMaximo": 600000, "stPortaria": True},
             {"id": 12, "descricao": "Outras ações", "stPortaria": False, "vlPercentualPortaria": 50}]
    cat = [{"cnes": "6820662", "naturezas": [{"codigo": 0, "descricao": "Selecione"}, {"codigo": "339030", "descricao": "Material de consumo"},
                                             {"codigo": "339039", "descricao": "Serviços PJ"}],
            "programas": [{"programa": {"id": 5, "descricao": "PROGRAMA A"}, "limite": {"vlTeto": 900000, "vlUtilizado": 100000, "vlLimite": 800000},
                           "quadros": [{"quadro": {"id": 6, "descricao": "AÇÕES E SERVIÇOS"},
                                        "grupos": [{"grupo": {"id": 7, "descricao": "HOSPITALAR"}, "acoes": acoes}]}]}]}]
    return {"numero": NUMERO, "cadastro": {
        "projeto": {"id": 1915951, "nuSubprojeto": NUMERO, "vlProposta": VALOR, "cnpjFundo": CNPJ, "sgUf": "AM",
                    "coTipoRecurso": "PROGRAMA", "coTipoProjeto": "CUSTEIO MAC", "nuCpfResponsavel": "11122233344"},  # dado-ficticio
        "situacao": {"id": 1, "descricao": "Proposta em Rascunho"}, "objeto": {"descricaoObjeto": "CUSTEIO MAC", "descricaoGnd": "CORRENTE"},
        "indicacoes": [{"cnes": "6820662", "nomeEstabelecimento": "SMS APUI", "valorDisponivel": VALOR, "idPlanoTrabalho": None,
                        "indicacoes": [{"id": 1}]}]},
        "planos": list(planos), "anexos": [], "catalogos": cat if catalogo else [], "falhas": [], **kw}


def _linhas(**v):
    return [{"id_oficial": "11", "valores": v or {"339030": 300000.0, "339039": 300000.0}}]


def test_leitura_rascunho_sem_plano_traz_so_o_catalogo_e_sem_dado_pessoal():
    c = pl.normalizar_leitura(_payload(), CNPJ)
    assert c["plano_lancado"] == [] and c["valor"] == VALOR and c["situacao"] == "Proposta em Rascunho"
    assert [a["id"] for a in c["catalogo"]["acoes"]] == ["11", "12"]            # "Selecione" não é ação
    assert [n["codigo"] for n in c["catalogo"]["naturezas"]] == ["339030", "339039"]
    assert c["catalogo"]["acoes"][0]["grupo"] == "HOSPITALAR" and c["catalogo"]["programas"][0]["limite"] == 800000
    assert c["secoes"]["unidades"] == [{"cnes": "6820662", "nome": "SMS APUI", "valor": VALOR, "tem_plano": False}]
    assert "11122233344" not in json.dumps(c)                                   # dado-ficticio
    limpo = pl.sem_dado_pessoal(_payload()["cadastro"])
    assert "nuCpfResponsavel" not in limpo["projeto"]
    assert pl.sem_dado_pessoal({"obs": "doc 111.222.333-44"}) == {"obs": "doc ***"}  # dado-ficticio


@pytest.mark.parametrize("muda", [lambda c: c["projeto"].update(cnpjFundo="00000000000191"),
                                  lambda c: c["projeto"].update(nuSubprojeto="1"), lambda c: c.pop("projeto")])
def test_leitura_recusa_outra_proposta_ou_outro_fundo(muda):
    p = _payload()
    muda(p["cadastro"])
    with pytest.raises(ValueError):
        pl.normalizar_leitura(p, CNPJ)


def test_linhas_bloqueiam_excesso_negativo_repetida_e_natureza_fora_da_lista():
    of = pl.oficiais_por_id(pl.normalizar_leitura(_payload(), CNPJ))
    nat = {"339030", "339039"}
    ok = pl.normalizar_linhas([{"id_oficial": "11", "acao": "nome forjado", "valores": {"339030": 0.1, "339039": 0.2}}], nat, 0.3, of)
    assert ok[0]["acao"] == "Manutenção do hospital" and ok[0]["origem"] == "oficial"
    # id que não está no catálogo nunca vira "oficial"
    assert pl.normalizar_linhas([{"id_oficial": "99", "acao": "X", "origem": "oficial", "valores": {}}], nat, 1, of)[0]["origem"] == "municipio"
    # ação digitada cai no quadro do catálogo: não abre outro quadro para furar o total
    mista = [{"id_oficial": "11", "valores": {"339030": 60}}, {"acao": "Y", "quadro": "Outro", "valores": {"339030": 41}}]
    with pytest.raises(ValueError):
        pl.normalizar_linhas(mista, nat, 100.0, of)
    for ruim in ([{"acao": "X", "valores": {"339030": 100.01}}], [{"acao": "X", "valores": {"339030": -1}}],
                 [{"acao": "X", "valores": {"449052": 1}}], [{"acao": "", "valores": {}}], [{"acao": "X", "valores": {"339030": float("nan")}}],
                 [{"acao": "X", "valores": {}}, {"acao": "x ", "valores": {}}], [{"acao": "X"}], ["x"]):
        with pytest.raises(ValueError):
            pl.normalizar_linhas(ruim, nat, 100.0, of)


def test_resumo_aplica_regras_do_portal():
    c = pl.normalizar_leitura(_payload(), CNPJ)
    of, nat = pl.oficiais_por_id(c), {"339030", "339039"}
    cheio = pl.normalizar_linhas([{"id_oficial": "11", "valores": {"339030": 400000}}, {"id_oficial": "12", "valores": {"339039": 270027}}], nat, VALOR, of)
    r = pl.resumir(cheio, VALOR, c, nat)
    assert r["fechada"] and r["avisos"] == [] and r["quadros"][0]["saldo"] == 0
    assert r["quadros"][0]["naturezas"] == {"339030": 400000, "339039": 270027}
    demais = pl.normalizar_linhas([{"id_oficial": "12", "valores": {"339030": 400000}}, {"id_oficial": "11", "valores": {"339030": 500}}], nat, VALOR, of)
    r = pl.resumir(demais, VALOR, c, nat)
    assert not r["fechada"] and any("fora da portaria" in a for a in r["avisos"]) and any("mínimo" in a for a in r["avisos"])
    r = pl.resumir(pl.normalizar_linhas([{"acao": "Própria", "valores": {"339030": 1}}], nat, VALOR, of), VALOR, c, nat)
    assert any("não está no catálogo" in a for a in r["avisos"])
    assert not pl.resumir([], VALOR, c, nat)["fechada"]


def test_rateio_fecha_no_centavo():
    r = pl.ratear([{"acao": "A", "pesos": {"339030": 1, "339039": 1}}, {"acao": "B", "pesos": {"339030": 1}}], VALOR)
    assert sum(pl.cent(v) for x in r for v in x["valores"].values()) == pl.cent(VALOR)
    assert pl.ratear([{"acao": "A", "pesos": {"339030": -1}}], VALOR) == []


async def test_leitura_grava_secoes_e_fotografia(db_session, municipio):
    p = await _proposta(db_session, municipio)
    u = _user(municipio.id)
    antes = await rt.ver(p.id, db_session, u)
    assert antes["leitura"] is None and not antes["naturezas"]["oficial"] and antes["proposta"]["co_proposta"] == "1915951"
    assert all(n["codigo"].startswith("33") for n in antes["naturezas"]["itens"])
    r = await rt.gravar_leitura(p.id, _payload(), REQ, db_session, u)
    assert r["leitura"]["lida_por"] == "Técnico Teste" and r["naturezas"]["oficial"]
    uni = (await db_session.execute(select(UnidadeBeneficiada))).scalars().one()
    assert (uni.cnes, uni.valor_destinado) == ("6820662", VALOR)
    foto = (await db_session.execute(select(PlanoInvestSUSLeitura))).scalars().one()
    assert "11122233344" not in json.dumps([foto.bruto, foto.conteudo])          # dado-ficticio
    with pytest.raises(HTTPException) as e:
        await rt.gravar_leitura(p.id, _payload(numero="1"), REQ, db_session, u)
    assert e.value.status_code == 422
    with pytest.raises(HTTPException) as e:
        await rt.gravar_leitura(p.id, _payload(), REQ, db_session, _user(municipio.id, "acs"))
    assert e.value.status_code == 403


async def test_cenarios_criar_editar_concorrencia_e_arquivar(db_session, municipio):
    p = await _proposta(db_session, municipio)
    u = _user(municipio.id)
    await rt.gravar_leitura(p.id, _payload(), REQ, db_session, u)
    r = await rt.criar(p.id, rt.SimulacaoIn(nome="Cenário 1", linhas=_linhas()), REQ, db_session, u)
    sid = r["id"]
    assert r["simulacoes"][0]["resumo"]["quadros"][0]["saldo"] == 70027
    for corpo, cod in ((rt.SimulacaoIn(nome="Cenário 1", linhas=[]), 409),
                       (rt.SimulacaoIn(nome="Outro", linhas=_linhas(**{"339030": VALOR + 0.01})), 422)):
        with pytest.raises(HTTPException) as e:
            await rt.criar(p.id, corpo, REQ, db_session, u)
        assert e.value.status_code == cod
    r = await rt.alterar(p.id, sid, rt.SimulacaoIn(nome="Cenário 1", linhas=_linhas(**{"339030": 600000}), versao=1), REQ, db_session, u)
    assert r["simulacoes"][0]["versao"] == 2
    with pytest.raises(HTTPException) as e:
        await rt.alterar(p.id, sid, rt.SimulacaoIn(nome="Cenário 1", linhas=[], versao=1), REQ, db_session, u)
    assert e.value.status_code == 409
    with pytest.raises(HTTPException) as e:
        await rt.criar(p.id, rt.SimulacaoIn(nome="X", linhas=[]), REQ, db_session, _user(municipio.id, "acs"))
    assert e.value.status_code == 403
    assert (await rt.arquivar(p.id, sid, REQ, db_session, u))["simulacoes"] == []
    assert (await db_session.execute(select(PlanoSimulacao))).scalars().one().arquivada   # nada é apagado
    # a simulação não mexe na proposta oficial
    assert (await db_session.execute(select(NaturezaDespesa))).scalars().all() == []


async def test_isolamento_entre_municipios(db_session, municipio):
    p = await _proposta(db_session, municipio)
    s = (await rt.criar(p.id, rt.SimulacaoIn(nome="C", linhas=[]), REQ, db_session, _user(municipio.id)))["id"]
    outro = Municipio(nome="Outro", uf="AM", codigo_ibge="1300001")
    db_session.add(outro)
    await db_session.commit()
    alheio = _user(outro.id)
    for chamada in (rt.ver(p.id, db_session, alheio), rt.sugestao(p.id, db_session, alheio, "planos", None),
                    rt.gravar_leitura(p.id, _payload(), REQ, db_session, alheio), rt.arquivar(p.id, s, REQ, db_session, alheio)):
        with pytest.raises(HTTPException) as e:
            await chamada
        assert e.value.status_code == 404


async def test_sugestao_usa_so_planos_oficiais_do_mesmo_tipo(db_session, municipio):
    p = await _proposta(db_session, municipio)
    u = _user(municipio.id)
    assert (await rt.sugestao(p.id, db_session, u, "planos", None))["linhas"] == []     # sem base, não inventa
    for numero, comp in (("63000758539202600", "MAC"), ("63000740301202600", "PAP")):
        q = await _proposta(db_session, municipio, numero, componente=comp, valor_proposta=100.0,
                            objeto="CUSTEIO", payload_original=None)
        t = PlanoTrabalho(proposta_id=q.id, id_externo="9")
        db_session.add(t)
        await db_session.flush()
        db_session.add_all([AcaoServico(plano_id=t.id, id_externo="1", descricao=f"Manutenção do hospital {comp}", categoria="G", valor=100),
                            NaturezaDespesa(proposta_id=q.id, codigo="339030", valor_previsto=25),
                            NaturezaDespesa(proposta_id=q.id, codigo="339039", valor_previsto=75),
                            AcaoServico(plano_id=t.id, descricao="Digitada à mão", valor=100)])
    await db_session.commit()
    r = await rt.sugestao(p.id, db_session, u, "planos", None)
    assert r["fontes"] == ["63000758539202600"] and [x["acao"] for x in r["linhas"]] == ["Manutenção do hospital MAC"]
    assert r["linhas"][0]["valores"] == {"339030": 167506.75, "339039": 502520.25} and r["linhas"][0]["origem"] == "historico"
    assert (await rt.sugestao(p.id, db_session, u, "gastos", None))["linhas"] == []
    assert (await rt.sugestao(p.id, db_session, u, "elaboracao", None))["linhas"] == []


def test_nome_repetido_no_portal_e_mesmo_nome_em_dois_programas():
    p = _payload()
    prog = p["catalogos"][0]["programas"]
    prog[0]["quadros"][0]["grupos"][0]["acoes"].append({"id": 14, "descricao": "Outras ações", "stPortaria": True})
    prog.append({"programa": {"id": 50, "descricao": "PROGRAMA B"}, "limite": None, "quadros": [
        {"quadro": {"id": 60, "descricao": "AÇÕES E SERVIÇOS"}, "grupos": [
            {"grupo": {"id": 70, "descricao": "HOSPITALAR"}, "acoes": [{"id": 71, "descricao": "Manutenção do hospital"}]}]}]})
    c = pl.normalizar_leitura(p, CNPJ)
    of = pl.oficiais_por_id(c)
    assert len(of) == 4 and c["catalogo"]["programas"][0]["teto"] == 900000
    dois = pl.normalizar_linhas([{"id_oficial": "12", "valores": {"339030": 1}}, {"id_oficial": "14", "valores": {"339030": 1}}], {"339030"}, 10, of)
    assert [x["id_oficial"] for x in dois] == ["12", "14"]
    linha = [{"acao": "manutencao do hospital", "grupo": "HOSPITALAR", "quadro": "x", "origem": "historico", "id_oficial": None, "valores": {}}]
    assert pl.casar_oficial(linha, c)[0]["id_oficial"] is None                 # dois programas: não escolhe sozinho
    assert pl.casar_oficial(linha, c, "PROGRAMA B")[0]["id_oficial"] == "71"
    mista = pl.normalizar_linhas([{"id_oficial": i, "valores": {"339030": 1000}} for i in ("11", "71")], {"339030"}, VALOR, of)
    assert any("um programa só" in a for a in pl.resumir(mista, VALOR, c, {"339030"})["avisos"])


def test_estimativa_so_com_acoes_do_programa_e_limite_da_portaria():
    c = pl.normalizar_leitura(_payload(), CNPJ)
    linhas = [{"acao": "Manutenção do hospital", "id_oficial": "11", "grupo": "HOSPITALAR", "quadro": "AÇÕES E SERVIÇOS",
               "origem": "oficial", "valores": {"339030": 100.0, "339039": 100.0}},
              {"acao": "Outras ações", "id_oficial": "12", "grupo": "HOSPITALAR", "quadro": "AÇÕES E SERVIÇOS",
               "origem": "oficial", "valores": {"339030": 600.0}},
              {"acao": "CAPS", "id_oficial": None, "grupo": None, "quadro": "AÇÕES E SERVIÇOS", "origem": "historico",
               "valores": {"339039": 300.0}}]
    r = pl.restringir_ao_programa(linhas, c, "PROGRAMA A", 1000.0)
    assert r["fora_do_programa"] == [{"acao": "CAPS", "valor": 300.0}] and r["sem_destino"] == 0
    por = {x["id_oficial"]: x["valores"] for x in r["linhas"]}
    assert por["12"] == {"339030": 500.0}                                   # 75% cortado para o limite de 50%
    assert por["11"] == {"339030": 250.0, "339039": 250.0} and "limitadas" in r["ajuste"]
    so_excecao = pl.restringir_ao_programa(linhas[1:], c, "PROGRAMA A", 1000.0)
    assert so_excecao["sem_destino"] == 500.0 and so_excecao["linhas"][0]["valores"] == {"339030": 500.0}
    assert pl.restringir_ao_programa(linhas[2:], c, "PROGRAMA A", 1000.0)["linhas"] == []
