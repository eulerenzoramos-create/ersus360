"""
Radar APS — gerador de documentos técnicos (área restrita, sempre o município da sessão).

Reúne o que as abas do Radar já mostram. O que falta sai como [INFORMAR: …] ou "Indisponível", com a fonte a consultar;
nunca é preenchido por suposição. Todo documento sai como MINUTA, para conferência e assinatura do município.
LGPD: só totais por equipe. Não entra nome de profissional nem qualquer dado de paciente.
"""
from __future__ import annotations

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from models.municipio import Municipio
from services import radar_aps_auditoria as auditoria
from services import radar_aps_bucal as bucal
from services import radar_aps_financeiro as financeiro
from services import radar_aps_painel as interno
from services import radar_aps_plano as plano
from services import radar_aps_vinculo as vinculo
from services.radar_aps_saida import Documento, Secao, Tabela

TIPOS = {
    "executivo": ("Relatório executivo para o secretário", "Resumo da situação, do dinheiro e do que decidir primeiro."),
    "diagnostico": ("Relatório de diagnóstico municipal", "Resultados, alertas e financiamento de todas as equipes."),
    "equipe": ("Relatório individualizado por equipe", "Notas, indicadores, população, composição, pagamento e ações de uma equipe."),
    "plano_acao": ("Plano de ação", "As ações registradas na aba Plano de ação."),
    "impacto_financeiro": ("Relatório de impacto financeiro", "Pago, previsto, máximo, recursos em risco e projeções."),
    "nota_tecnica": ("Nota técnica sobre o vínculo", "Método de cálculo da nota e o resultado encontrado no município."),
    "esclarecimento": ("Solicitação de esclarecimento metodológico", "Ofício à SAPS sobre os denominadores do vínculo, com anexo por equipe."),
    "inconsistencias": ("Solicitação de análise de inconsistências", "Ofício à SAPS com as divergências encontradas na auditoria."),
    "oficio_ms": ("Ofício ao Ministério da Saúde", "Modelo com o assunto e o texto que você escrever."),
}
OFICIOS = ("esclarecimento", "inconsistencias", "oficio_ms")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
SITUACAO_CAUSA = {"contribui": "Contribui", "nao_explica": "Não explica", "verificar": "A verificar", "sem_dado": "Sem dado"}
IND = "Indisponível"


def _falta(o_que: str) -> str:
    return f"[INFORMAR: {o_que}]"


def _mil(v) -> str:
    return f"{int(v):,}".replace(",", ".")


def brl(v: float | None) -> str:
    return IND if v is None else ("−" if v < 0 else "") + "R$ " + f"{abs(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _n(v) -> str:
    return IND if v is None else vinculo._nt(v)


def _nome_municipio(nome: str) -> str:
    """O cadastro guarda alguns nomes em maiúsculas: APUÍ → Apuí, SÃO GABRIEL DA CACHOEIRA → São Gabriel da Cachoeira."""
    if not nome.isupper():
        return nome
    return " ".join(p.lower() if i and p in ("DE", "DA", "DO", "DAS", "DOS", "E") else p.capitalize() for i, p in enumerate(nome.split()))


def _data(iso: str | None) -> str | None:
    return "/".join(reversed(iso.split("-"))) if iso else None


def _rot(classe: str | None) -> str:
    return plano.ROTULO.get(classe or "", "Sem avaliação")


def _classe(x: dict | None) -> str:
    return "Sem avaliação" if not x else _rot(x["classificacao"]) + (f" ({_n(x['nota'])})" if x["nota"] is not None else "")


# ── Partes reaproveitadas ─────────────────────────────────────────────────────

def _resultados(p: dict) -> Secao:
    if not p["equipes"]:
        return Secao("Resultado das equipes", ["Sem avaliação do quadrimestre capturada. Fonte: SIAPS, área restrita."])
    linhas = [[e["nome"], e["tipo"], e["ine"], _classe(e["vinculo"]) if e["tipo"] in ("eSF", "eAP", "eSFR") else "Não se aplica",
               _classe(e["qualidade"]), e["vinculadas"], e["parametro"],
               IND if not e["pagamento"] else "Sem pendência" if e["pagamento"]["ok"] else "Com pendência"] for e in p["equipes"]]
    return Secao("Resultado das equipes", [f"Quadrimestre: {p['quadrimestre_nome'] or IND}{' (preliminar)' if p['preliminar'] else ''}. "
                                           "O número entre parênteses é a nota, que é pontuação, e não percentual."],
                 tabela=Tabela(["Equipe", "Tipo", "INE", "Vínculo", "Qualidade", "Vinculadas", "Parâmetro", "Pagamento"], linhas,
                               [2, .9, 1.6, 1.5, 1.5, 1.3, 1.3, 1.4], "Equipes"))


def _alertas(a: dict, so: set[str] | None = None, ine: str | None = None, titulo: str = "Alertas da auditoria") -> Secao:
    al = [x for x in a["alertas"] if (so is None or x["regra"] in so) and (ine is None or x["ine"] == ine)]
    if not al:
        return Secao(titulo, ["Nenhum alerta com os dados disponíveis."])
    conf = {"media": "média"}
    if so:                      # anexo de ofício: com INE e sem a orientação interna da equipe
        return Secao(titulo, ["Alerta é ponto de investigação, e não irregularidade."], paisagem=True, tabela=Tabela(
            ["Equipe", "INE", "Divergência", "Evidência", "Hipótese", "Fonte"],
            [[x["equipe"], x["ine"], x["titulo"], x["evidencia"], x["hipotese"], x["fonte"]] for x in al], [1.1, .9, 1.4, 2.4, 1.8, 1.4], "Anexo I"))
    return Secao(titulo, ["Alerta é ponto de investigação, e não irregularidade."], paisagem=True, tabela=Tabela(
        ["Equipe", "Alerta", "Evidência", "Hipótese e confiança", "O que fazer", "Fonte"],
        [[x["equipe"], x["titulo"], x["evidencia"], f"{x['hipotese']} Confiança {conf.get(x['confianca'], x['confianca'])}.", x["acao"], x["fonte"]] for x in al],
        [1.1, 1.2, 2.2, 1.6, 1.8, 1.2], "Alertas"))


def _sem_dado(a: dict) -> Secao | None:
    f = [[r["nome"], r["sem_dado"]] for r in a["regras"] if r["sem_dado"]]
    return Secao("O que não pôde ser verificado", tabela=Tabela(["Verificação", "Motivo e onde obter"], f, [1, 2], "Sem dado")) if f else None


def _acoes(itens: list[dict]) -> Secao:
    if not itens:
        return Secao("Plano de ação", ["Nenhuma ação registrada. As ações são criadas na aba Plano de ação do Radar APS."])

    def junta(*v) -> str:
        return " · ".join(x for x in v if x)
    linhas = [[junta(a["equipe"] or "Município", a["unidade"]), f"{a['problema']}. {a['evidencia'] or ''}".strip(), a["causa"], a["acao"],
               junta(a["responsavel"] or _falta("responsável"), a["categoria"]), _data(a["prazo"]) or _falta("prazo"),
               " ".join(x for x in (a["meta"], a["resultado_esperado"]) if x),
               a["status_nome"] + (" (atrasada)" if a["atrasada"] else "") + (f". {a['evidencia_conclusao']}" if a["evidencia_conclusao"] else "")] for a in itens]
    return Secao("Plano de ação", paisagem=True, tabela=Tabela(
        ["Equipe e unidade", "Problema e evidência", "Causa provável", "Ação corretiva", "Responsável e categoria", "Prazo", "Meta e resultado esperado",
         "Situação e evidência de conclusão"], linhas, [1.2, 1.9, 1.3, 1.7, 1.5, 1.05, 1.7, 1.3], "Ações"))


def _fin_resumo(f: dict) -> Secao:
    if f["situacao_dado"] != "oficial_validado":
        return Secao("Financiamento", ["Sem parcela do e-Gestor coletada. Atualizar o Relatório de Pagamento em eGestor."])
    m = f["municipio"]
    return Secao("Financiamento", [
        f"Na {f['parcela_rotulo']}, o e-Gestor calculou repasse de {brl(m['pago'])} ao município, já com desconto de {brl(abs(m['desconto']))}."
        + (f" Desse valor, {brl(m['implantacao'])} são de implantação e não se repetem." if m["implantacao"] else ""),
        "Só a primeira linha vem do e-Gestor. As outras são projeções do ERSUS360, e não valores garantidos."],
        tabela=Tabela(["Cenário", "Por mês", "Por quadrimestre", "Por ano", "Diferença mensal", "Como ler"],
                      [[c["nome"], brl(c["mensal"]), brl(c["quadrimestre"]), brl(c["ano"]), brl(c["diferenca"]), c["explica"]] for c in f["cenarios"]],
                      [1.4, 1.25, 1.4, 1.4, 1.25, 1.9], "Cenários"))


def _fin_riscos(f: dict) -> Secao:
    if not f.get("riscos"):
        return Secao("Recursos em risco", ["Nenhum desconto, pendência ou queda de classificação com os dados disponíveis."])
    return Secao("Recursos em risco", ["Os valores não se somam: a mesma equipe pode aparecer em mais de um motivo."], paisagem=True, tabela=Tabela(
        ["Motivo", "Equipe ou plano", "Valor mensal", "Natureza", "Detalhe", "Fonte"],
        [[r["motivo"], r["equipe"], brl(r["valor"]), "Oficial" if r["natureza"] == "oficial" else "Estimado", r["detalhe"], r["fonte"]] for r in f["riscos"]],
        [1.5, 1.4, 1.1, .9, 2.2, 1.3], "Riscos"))


# ── Ofícios ───────────────────────────────────────────────────────────────────

def _carta(mun: Municipio, o: dict, assunto: str, corpo: list[Secao]) -> list[Secao]:
    h, cidade = date.today(), _nome_municipio(mun.nome)
    inicio = [
        Secao(paragrafos=[f"PREFEITURA MUNICIPAL DE {mun.nome.upper()}/{mun.uf}", "SECRETARIA MUNICIPAL DE SAÚDE"], alinhamento="centro"),
        Secao(paragrafos=[f"Ofício nº {o.get('numero') or _falta('número do ofício')}"]),
        Secao(paragrafos=[f"{cidade}/{mun.uf}, {h.day} de {MESES[h.month - 1]} de {h.year}."], alinhamento="direita"),
        Secao(paragrafos=["À Secretaria de Atenção Primária à Saúde (SAPS)", "Ministério da Saúde", "", f"Assunto: {assunto}", "", "Senhor(a) Secretário(a),"])]
    fim = [Secao(paragrafos=["Este ofício não contém dados que identifiquem pacientes.", "", "Atenciosamente,"]),
           Secao(paragrafos=["", "______________________________________", o.get("assinante") or _falta("nome de quem assina"),
                             o.get("cargo") or f"Secretário(a) Municipal de Saúde de {cidade}/{mun.uf}"], alinhamento="centro")]
    return inicio + [s for s in corpo if not s.paisagem] + fim + [s for s in corpo if s.paisagem]      # anexos depois da assinatura


def _anexo_vinculo(v: dict) -> Secao:
    if v["situacao_dado"] != "oficial":
        return Secao("Anexo I: dados por equipe", [f"{IND}. Importar o relatório CVAT, Visão por Competência, do SIAPS."], paisagem=True)
    linhas = []
    for e in v["equipes"]:
        c = e["calculo"]
        meio = [IND] * 8 if not c else [
            c["cadastradas"], e["vinculadas"], c["acompanhadas"], c["parametro"], c["cadastro"]["soma"], f"{_n(c['cadastro']['resultado'])}%",
            c["acompanhamento"]["soma"], f"{_n(c['acompanhamento']['resultado'])}%"]
        classe = e.get("classificacao_siaps")
        linhas.append([e["nome"], e["ine"], e["cnes"] or IND, e["tipo"], *meio, _n(e["nota_siaps"]), _rot(classe) if classe else IND])
    linhas += [[x["nome"], x["ine"], IND, x["tipo"], *[IND] * 10] for x in v["fora_do_relatorio"]]
    notas = [f"Fonte: SIAPS, relatório CVAT, Visão por Competência{', marcado como preliminar' if v['preliminar'] else ''}. População, parâmetro e nota são os "
             f"publicados. Numeradores e resultados foram calculados pelo município com a regra da {vinculo.NORMA}.",
             "Numerador do cadastro: só cadastro individual × 0,75 + individual e domiciliar × 1,5. Numerador do acompanhamento: pessoas sem critério × 1,0 + "
             "criança ou idoso × 1,2 + PBF ou BPC × 1,3 + os dois × 2,5.",
             "O resultado mensal é de monitoramento. A classificação para pagamento é a do quadrimestre."]
    if any(IND in ln for ln in linhas):
        linhas = [["n/d" if x == IND else x for x in ln] for ln in linhas]      # a palavra inteira não cabe nas colunas estreitas
        notas.append("n/d: dado indisponível. Os campos não constam no relatório CVAT do SIAPS ou vieram sem parâmetro. Podem ser informados pelo Ministério da Saúde.")
    return Secao("Anexo I: dados por equipe", [f"Competência {bucal.mes_br(v['competencia'])}."], notas=notas, paisagem=True, tabela=Tabela(
        ["Equipe", "INE", "CNES", "Tipo", "Cadastradas", "Vinculadas", "Acompanhadas", "Parâmetro (denominador)", "Cadastro: numerador", "Cadastro: resultado",
         "Acomp.: numerador", "Acomp.: resultado", "Nota", "Classificação"],
        linhas, [2.3, 1.95, 1.5, 1.15, 2.1, 1.95, 2.4, 2.3, 1.95, 1.85, 1.95, 1.85, 1.1, 2.3], "Anexo I"))


def _situacao_vinculo(v: dict) -> list[str]:
    if v["situacao_dado"] != "oficial":
        return [f"Os dados por equipe estão indisponíveis no sistema municipal. {_falta('relatório CVAT do SIAPS')}"]
    m, com, out = v["municipio"], [e for e in v["equipes"] if e["calculo"]], []
    por: dict[int, int] = {}
    for e in com:
        por[int(e["calculo"]["parametro"])] = por.get(int(e["calculo"]["parametro"]), 0) + 1
    if por:
        out.append(f"Em {bucal.mes_br(v['competencia'])}, o relatório do SIAPS informa o parâmetro de "
                   + "; ".join(f"{_mil(p)} pessoas para {n} {'equipe' if n == 1 else 'equipes'}" for p, n in sorted(por.items(), reverse=True)) + ".")
    poucas = [f"{e['nome']} ({_mil(e['vinculadas'] or 0)})" for e in com if e["abaixo_de_mil"]]
    if poucas:
        out.append("Com menos de 1.000 pessoas vinculadas: " + ", ".join(poucas) + ".")
    if m["populacao"] and por:
        out.append(f"A estimativa do IBGE{' para ' + str(m['populacao_ano']) if m['populacao_ano'] else ''} é de {_mil(m['populacao'])} habitantes. "
                   f"A soma dos parâmetros é de {_mil(m['soma_parametros'])} pessoas."
                   + (" Assim, nem a vinculação de todos os habitantes alcançaria a soma dos parâmetros." if m["soma_parametros"] > m["populacao"] else ""))
    if v["com_nota"]:
        out.append(f"O município recalculou a nota e reproduziu {v['conferem']} de {v['com_nota']} {'publicada' if v['com_nota'] == 1 else 'publicadas'}.")
    return out


def _perguntas(v: dict) -> list[str]:
    rib = [f"{x['nome']} (INE {x['ine']})" for x in v.get("fora_do_relatorio", []) if x["tipo"] == "eSFR"]
    return [
        "Qual denominador foi usado, por equipe (INE), na Dimensão Cadastro e na Dimensão Acompanhamento, em cada mês do quadrimestre? É o mesmo nas duas dimensões?",
        "Qual base e ano de população do IBGE definiram a faixa de porte do município, e em que data ela é atualizada?",
        "A substituição do parâmetro pela população do IBGE, prevista no parágrafo único do art. 12 da Portaria SAPS/MS nº 161/2024, compara a população municipal "
        "com o parâmetro de uma equipe ou com a soma dos parâmetros?",
        "Há regra de ajuste quando a população municipal é menor que a soma dos parâmetros das equipes homologadas?",
        "Existe parâmetro diferenciado ou possibilidade de revisão para equipe de território rural, disperso ou de difícil acesso com menos de 1.000 pessoas?",
        *([f"Qual parâmetro, metodologia e norma se aplicam à equipe de Saúde da Família Ribeirinha? Em qual relatório pode ser consultado o resultado de {', '.join(rib)}?"]
          if rib else []),
        "Quantos cadastros de cada equipe foram desconsiderados, por motivo: cadastro com mais de 24 meses, ausência de cadastro domiciliar, fora de área, mudança de "
        "território, inconsistência com o CADSUS e vínculo atribuído a outra equipe?",
        "A partir de qual competência e parcela a classificação Suficiente ou Regular será paga pelo valor da própria faixa?"]


# ── Um montador por tipo ──────────────────────────────────────────────────────

async def _equipe(db: AsyncSession, municipio_id: int, ibge: str, e: dict) -> list[Secao]:
    secoes = []
    for c in e["componentes"]:
        secoes.append(Secao("Vínculo e acompanhamento" if c["componente"] == "CVAT" else "Qualidade",
                            [f"{e['quadrimestre_nome']}{' (preliminar)' if e['preliminar'] else ''}: {_classe(c)}. A nota é pontuação, e não percentual."],
                            tabela=Tabela(["Indicador", "Resultado", "Numerador", "Denominador", "Classificação", "Peso", "Nota"],
                                          [[i["nome"], _n(i["resultado"]), _n(i["numerador"]), _n(i["denominador"]),
                                            _rot(i["classificacao"]), _n(i["peso"]), _n(i["nota"])] for i in c["indicadores"]],
                                          [2.4, 1.2, 1.3, 1.5, 1.5, .8, .8]) if c["indicadores"] else None))
    if not e["componentes"]:
        secoes.append(Secao("Resultado", ["Sem avaliação do quadrimestre. Fonte: SIAPS, área restrita."]))
    if e["cvat"]:
        secoes.append(Secao("População da equipe", tabela=Tabela(
            ["Mês", "Cadastradas", "Acompanhadas", "Vinculadas", "Parâmetro", "Nota mensal"],
            [[bucal.mes_br(c["competencia"]), c["cadastradas"], c["acompanhadas"], c["vinculadas"], c["parametro"], _n(c["nota"])] for c in e["cvat"][-12:]])))
    if e["composicao"]:
        secoes.append(Secao("Composição no CNES", [f"Competência {e['composicao']['competencia']}."], tabela=Tabela(
            ["Ocupação", "Profissionais", "Horas semanais"], [[x["ocupacao"], x["quantidade"], x["ch_total"]] for x in e["composicao"]["ocupacoes"]], [3, 1, 1])))
    if e["pagamentos"]:
        secoes.append(Secao("Pagamento", tabela=Tabela(
            ["Parcela", "Situação", "Pendências"],
            [[x["parcela_rotulo"], x["situacao"], "; ".join(f"{y['rotulo']}: {y['situacao']}" for y in x["pendencias"]) or "Nenhuma"] for x in e["pagamentos"]], [1, 1, 2])))
    f = await financeiro.painel(db, municipio_id)
    v = next((x for x in f.get("equipes", []) if x["ine"] == e["ine"]), None)
    if v:
        secoes.append(Secao("Valores mensais da equipe", ["Só o valor pago tem base no e-Gestor. Os outros são projeções."], tabela=Tabela(
            ["Pago, antes de descontos", "Previsto", "Pela própria classificação", "Máximo, em Ótimo"],
            [[brl(v["pago"]), brl(v["previsto"]), brl(v["pela_classificacao"]), brl(v["maximo"])]])))
    return [*secoes, _alertas(await auditoria.painel(db, municipio_id, ibge), ine=e["ine"]),
            _acoes([a for a in await plano.acoes(db, municipio_id) if a["ine"] == e["ine"]])]


def _impacto(f: dict) -> list[Secao]:
    if f["situacao_dado"] != "oficial_validado":
        return [_fin_resumo(f)]
    return [_fin_resumo(f),
            Secao("Valores mensais por equipe", ["Pago antes de descontos. Previsto, própria classificação e máximo são projeções."], paisagem=True, tabela=Tabela(
                ["Equipe", "Tipo", "Pago", "Previsto", "Pela própria classificação", "Máximo", "Pendência"],
                [[e["nome"], e["tipo"], brl(e["pago"]), brl(e["previsto"]), brl(e["pela_classificacao"]), brl(e["maximo"]), "; ".join(e["pendencias"]) or ("Nenhuma" if e["pagamento_ok"] else "Fora do pagamento do e-Gestor")]
                 for e in f["equipes"]], [1.6, .8, 1.2, 1.2, 1.3, 1.2, 2], "Valores por equipe")),
            _fin_riscos(f),
            Secao("Conferência com as portarias", paisagem=True, tabela=Tabela(
                ["Componente", "Equipes", "Pago", "Pela norma", "Regra aplicada", "Norma"],
                [[c["componente"], c["equipes"], brl(c["pago"]), brl(c["pela_norma"]), c["regra"], c["norma"]] for c in f["conferencia"]],
                [1.7, .8, 1.2, 1.2, 2.3, 1.8], "Conferência"))]


def _executivo(p: dict, a: dict, f: dict, itens: list[dict]) -> list[Secao]:
    baixas = [f"{e['nome']} ({nome} {_rot(e[k]['classificacao'])})" for k, nome in (("vinculo", "vínculo"), ("qualidade", "qualidade"))
              for e in p["equipes"] if e[k] and e[k]["classificacao"] in ("regular", "suficiente")]
    sit = []
    geral = next((r for r in (p["comparativo"] or {}).get("recortes", []) if r["id"] == "geral"), None)
    if geral and geral["posicao_uf"]:
        sit.append(f"No índice próprio do ERSUS360, o município está em {geral['posicao_uf']}º entre {geral['avaliados_uf']} do estado, com {_n(geral['indice'])} de 100.")
    sit.append("Sem avaliação do quadrimestre capturada do SIAPS." if not p["quadrimestre"] else
               f"{p['quadrimestre_nome']}, equipes abaixo de Bom: " + (", ".join(baixas) or "nenhuma") + ".")
    n = a["por_prioridade"]
    sit.append(f"Alertas da auditoria: {n['alta']} de prioridade alta e {n['media']} de prioridade média.")
    din = ["Sem parcela do e-Gestor coletada."]
    if f["situacao_dado"] == "oficial_validado":
        m = f["municipio"]
        din = [f"{f['parcela_rotulo']}: {brl(m['pago'])} calculados pelo e-Gestor, já com {brl(abs(m['desconto']))} de desconto.",
               *[f"{c['nome']}: {brl(c['mensal'])} por mês. Diferença para hoje: {brl(c['diferenca'])}." for c in f["cenarios"][1:]],
               "Só o primeiro valor é do e-Gestor. Os outros são projeções."]
    altas = [x for x in a["alertas"] if x["prioridade"] == "alta"]
    ab = [x for x in itens if x["status"] in plano.ABERTAS]
    return [Secao("Situação", sit), Secao("Dinheiro", din),
            Secao("O que decidir primeiro", [] if altas else ["Nenhum alerta de prioridade alta."],
                  itens=[f"{x['equipe']}: {x['evidencia']} {x['acao']} Responsável sugerido: {x['responsavel']}." for x in altas[:6]],
                  notas=[f"Há mais {len(altas) - 6} alertas de prioridade alta na aba Auditoria."] if len(altas) > 6 else []),
            Secao("Plano de ação", [f"Ações em aberto: {len(ab)}. Atrasadas: {sum(x['atrasada'] for x in ab)}." if itens else "Nenhuma ação registrada ainda."])]


def _nota_tecnica(local: str, v: dict) -> list[Secao]:
    causas = [[e["nome"], c["nome"], SITUACAO_CAUSA.get(c["situacao"], c["situacao"]), c["evidencia"]]
              for e in v["equipes"] for c in e.get("causas") or [] if c["situacao"] != "nao_explica"]
    return [
        Secao("Objeto", [f"Explicar como é calculada a nota do Componente de Vínculo e Acompanhamento Territorial e o resultado das equipes de {local}."]),
        Secao("Método", [f"Regra: {vinculo.NORMA}, que detalha a Portaria SAPS/MS nº 161/2024 e a Portaria GM/MS nº 3.493/2024."], itens=[
            "Cadastro: pessoas só com cadastro individual × 0,75, mais pessoas com cadastro individual e domiciliar × 1,5. A soma é dividida pelo parâmetro da equipe.",
            "Acompanhamento: pessoas sem critério × 1,0, criança ou idoso × 1,2, PBF ou BPC × 1,3 e os dois × 2,5. A soma é dividida pelo mesmo parâmetro.",
            "Cada resultado dá pontos: até 3 no cadastro e até 7 no acompanhamento. Acima de 85% é Ótimo, de 65% a 85% é Bom, de 45% a menos de 65% é Suficiente e "
            "abaixo de 45% é Regular.",
            "Nota final: mais de 8,5 é Ótimo, de 7 a 8,5 é Bom, de 5 a menos de 7 é Suficiente e menos de 5 é Regular. A nota é pontuação, e não percentual."]),
        Secao("Resultado no município", _situacao_vinculo(v)),
        Secao("Causas examinadas", [] if causas else ["Sem causa apontada com os dados disponíveis."],
              tabela=Tabela(["Equipe", "Causa", "Resultado do teste", "Evidência"], causas, [1.2, 1.5, 1.1, 3], "Causas") if causas else None),
        Secao("Conclusão", [_falta("conclusão do responsável técnico")]), _anexo_vinculo(v)]


def _esclarecimento(mun: Municipio, local: str, ibge: str, o: dict, v: dict) -> list[Secao]:
    return _carta(mun, o, "pedido de esclarecimento sobre os denominadores do Componente de Vínculo e Acompanhamento Territorial. "
                          f"Município de {local} (IBGE {ibge}).", [
        Secao(paragrafos=[f"A Secretaria Municipal de Saúde de {_nome_municipio(mun.nome)} solicita esclarecimentos sobre os denominadores aplicados às equipes do município no Componente "
                          "de Vínculo e Acompanhamento Territorial, tratado na Portaria GM/MS nº 3.493/2024, na Portaria SAPS/MS nº 161/2024 e na "
                          f"{vinculo.NORMA}."]),
        Secao("Situação do município", _situacao_vinculo(v)), Secao("Esclarecimentos solicitados", itens=_perguntas(v)),
        Secao("Pedido", ["Solicitamos resposta por escrito, com a memória de cálculo por INE em dados agregados, e a indicação de um ponto focal técnico.",
                         "O Anexo I traz os dados por equipe."]), _anexo_vinculo(v)])


def _inconsistencias(mun: Municipio, local: str, ibge: str, o: dict, a: dict, v: dict) -> list[Secao]:
    alvo = {"divergencia", "inconsistencia"}
    n = sum(x["regra"] in alvo for x in a["alertas"])
    dif = [f"{e['nome']} (INE {e['ine']}): nota publicada {_n(e['nota_siaps'])}, nota recalculada {_n(e['calculo']['nota'])}."
           for e in v["equipes"] if e.get("confere") is False]
    achado = (f"O Anexo I detalha {n} {'divergência encontrada' if n == 1 else 'divergências encontradas'}." if n else
              "Na data deste ofício, a comparação entre as fontes não encontrou divergência com os dados disponíveis." if not dif else
              "A comparação encontrou as diferenças de nota listadas abaixo.")
    return _carta(mun, o, f"pedido de análise de inconsistências nos dados da Atenção Primária. Município de {local} (IBGE {ibge}).", [
        Secao(paragrafos=[f"A Secretaria Municipal de Saúde de {_nome_municipio(mun.nome)} comparou os dados do SIAPS, do e-Gestor e do CNES e solicita a análise do resultado. {achado}"]),
        *([Secao("Notas de vínculo que não conferem com a regra publicada", itens=dif)] if dif else []),
        Secao("Pedido", itens=["Verificar cada item e informar a fonte e a data dos dados usados.", "Informar o prazo de reprocessamento, se houver correção.",
                               "Informar se há efeito em pagamento já feito."]),
        *([_alertas(a, alvo, titulo="Anexo I: inconsistências por equipe")] if n else [])])


async def montar(db: AsyncSession, municipio_id: int, ibge: str, tipo: str, o: dict) -> Documento | None:
    """None quando a equipe pedida não existe no município."""
    mun = await db.get(Municipio, municipio_id)
    nome, hoje, local = TIPOS[tipo][0], f"{date.today():%d/%m/%Y}", f"{_nome_municipio(mun.nome)}/{mun.uf}"
    sub = f"{local} · IBGE {ibge} · {hoje}"
    if tipo == "equipe":
        e = await interno.equipe(db, municipio_id, o.get("ine") or "")
        if e is None:
            return None
        nome = f"Relatório da equipe {e['nome']}"
        sub = f"{local} · {e['tipo'] or 'Tipo não informado'} · INE {e['ine']} · CNES {e['cnes'] or IND} · {hoje}"
        secoes = await _equipe(db, municipio_id, ibge, e)
    elif tipo == "plano_acao":
        itens = await plano.acoes(db, municipio_id)
        ab = [a for a in itens if a["status"] in plano.ABERTAS]
        secoes = [Secao("Situação", [f"Em aberto: {len(ab)}. Atrasadas: {sum(a['atrasada'] for a in ab)}. Concluídas: {sum(a['status'] == 'concluida' for a in itens)}."]),
                  _acoes(itens)]
    elif tipo == "impacto_financeiro":
        secoes = _impacto(await financeiro.painel(db, municipio_id))
    elif tipo in ("diagnostico", "executivo"):
        p, a = await interno.municipal(db, municipio_id, ibge), await auditoria.painel(db, municipio_id, ibge)
        f = await financeiro.painel(db, municipio_id)
        if tipo == "executivo":
            secoes = _executivo(p, a, f, await plano.acoes(db, municipio_id))
        else:
            secoes = [_resultados(p), _fin_resumo(f), _alertas(a), *([_fin_riscos(f)] if f["situacao_dado"] == "oficial_validado" else []), _sem_dado(a),
                      Secao("Fontes", tabela=Tabela(["Fonte", "Dados até", "Como obter ou atualizar"],
                                                    [[x["fonte"], x["ate"] or IND, x["como_obter"]] for x in p["fontes"]], [1.5, 1, 2]))]
    elif tipo == "nota_tecnica":
        secoes = _nota_tecnica(local, await vinculo.painel(db, municipio_id, ibge))
    elif tipo == "esclarecimento":
        secoes = _esclarecimento(mun, local, ibge, o, await vinculo.painel(db, municipio_id, ibge))
    elif tipo == "inconsistencias":
        secoes = _inconsistencias(mun, local, ibge, o, await auditoria.painel(db, municipio_id, ibge), await vinculo.painel(db, municipio_id, ibge))
    else:
        texto = [p for p in (o.get("texto") or _falta("texto do ofício")).split("\n") if p.strip()]
        secoes = _carta(mun, o, o.get("assunto") or _falta("assunto"), [Secao(paragrafos=texto)])
    oficio = tipo in OFICIOS
    return Documento(nome, sub, [s for s in secoes if s], "MINUTA para conferência do município" + (" antes da assinatura." if oficio else ".")
                     + f" Gerado pelo ERSUS360, Radar APS, em {hoje}.", oficio)
