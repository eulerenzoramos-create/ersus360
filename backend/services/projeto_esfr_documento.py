"""
Projeto da eSFR em Word ou PDF, com o conteúdo do plano de implantação do fluxo
oficial (Gerência APS; NT 53/2026 e art. 28 do Anexo XXII da PRC 2/2017). Mantém a ordem dos capítulos usada até a NT 282/2023, revogada.

O que falta sai como [INFORMAR: …]. As somas vêm de projeto_esfr.soma, iguais em todas as tabelas.
"""
from __future__ import annotations

from services import projeto_esfr as E
from services import projeto_esfr_normas as N
from services.projeto_esfr_geo import cobertura
from services.radar_aps_documentos import brl
from services.radar_aps_saida import Documento, Secao, Tabela


def _f(v, o_que: str) -> str:
    return str(v) if v not in (None, "") else f"[INFORMAR: {o_que}]"


def titulo(d: E.Dados) -> str:
    e = d.equipe
    pre = {"nova": "Projeto de credenciamento de equipe de Saúde da Família Ribeirinha",
           "mudanca": "Projeto de mudança da modalidade Estratégia Saúde da Família para Estratégia Saúde da Família Ribeirinha",
           "ampliacao": "Projeto de ampliação de equipe de Saúde da Família Ribeirinha"}[e.solicitacao]
    ampliada = e.solicitacao != "ampliacao" and any(p.grupo == "ampliada" and p.quantidade for p in d.profissionais)
    return (pre + (" Ampliada" if ampliada else "") + (f" com Saúde Bucal Modalidade {e.saude_bucal}" if e.saude_bucal != "nao" else "")
            + (f" – {e.unidade}" if e.unidade else ""))


def montar(d: E.Dados, municipio: str, uf: str, params: dict, mapa: bytes | None, fotos: list[tuple[str, bytes, str]]) -> Documento:
    i, e, t = d.identificacao, d.equipe, d.textos
    nome = {c.id: c.nome or "[INFORMAR: nome]" for c in d.comunidades}
    lst = lambda ids: ", ".join(nome[x] for x in ids if x in nome) or "[INFORMAR: comunidades]"     # noqa: E731
    tot = E.soma(d)
    atende = lambda p: E.soma(d, p.comunidades)                                                     # noqa: E731
    onde = lambda p: "Todas as comunidades do item 3" if p.comunidades is None else lst(p.comunidades)   # noqa: E731
    prof = lambda p: E.CATEGORIAS[p.categoria] + (f" ({p.descricao})" if p.descricao else "")       # noqa: E731
    por = lambda grupo: [p for p in d.profissionais if p.grupo == grupo]                            # noqa: E731
    imagens = lambda alvos: [(img, leg) for a, img, leg in fotos if a in alvos]                     # noqa: E731
    texto = lambda v, o: [x for x in _f(v, o).split("\n") if x.strip()]                             # noqa: E731
    s: list[Secao] = []

    def sec(tit=None, **k):
        s.append(Secao(titulo=tit, **k))
    sec("Identificação da gestão municipal", tabela=Tabela(["Campo", "Informação"], [
        ["Prefeitura Municipal", municipio],
        ["Endereço e CEP", _f(" – CEP ".join(x for x in (i.prefeitura_endereco, i.prefeitura_cep) if x), "endereço da prefeitura")],
        ["Gestor municipal", _f(i.prefeito, "nome do prefeito")], ["Contato", _f(i.prefeitura_contato, "telefone e e-mail")],
        ["Secretaria Municipal de Saúde", _f(" – CEP ".join(x for x in (i.secretaria_endereco, i.secretaria_cep) if x), "endereço da secretaria")],
        ["CNPJ do Fundo Municipal de Saúde", _f(i.cnpj_fms, "CNPJ do FMS")],
        ["Secretário(a) Municipal de Saúde", _f(i.secretario, "nome")], ["Contato", _f(i.secretaria_contato, "telefone e e-mail")],
        ["Responsável pela elaboração", _f(i.responsavel, "nome") + (f" – {i.responsavel_cargo}" if i.responsavel_cargo else "")],
        ["Contato", _f(i.responsavel_contato, "telefone e e-mail")]], [2, 4]))
    ine = "\n".join(x for x in (f"eSF: {e.ine_esf}" if e.ine_esf else "", f"eSB: {e.ine_esb}" if e.ine_esb else "") if x)
    sec("1. Tipo de solicitação de credenciamento", tabela=Tabela(["Tipo de solicitação", "Quantidade", "INE"], [
        [n, 1 if k == e.solicitacao else "—", (ine or ("A gerar no CNES" if k == "nova" else "[INFORMAR: INE]")) if k == e.solicitacao else "—"]
        for k, n in E.SOLICITACOES.items()], [4, 1, 2]))
    sec("2. Informações básicas da equipe", tabela=Tabela(["Campo", "Informação"], [
        ["Nome da equipe", _f(e.nome, "nome")], ["UBS", _f(e.unidade, "nome da UBS")], ["CNES da UBS", _f(e.cnes, "CNES")],
        ["INE da equipe de Saúde da Família", e.ine_esf or ("A gerar no CNES" if e.solicitacao == "nova" else "[INFORMAR: INE]")],
        *([["INE da equipe de Saúde Bucal", e.ine_esb or ("A gerar no CNES" if e.solicitacao == "nova" else "[INFORMAR: INE]")]] if e.saude_bucal != "nao" else []),
        ["Número de comunidades atendidas", tot["comunidades"]], ["Número de pessoas atendidas", tot["pessoas"]],
        ["Número de famílias atendidas", tot["familias"]]], [3, 3]))
    sec("3. Rios e comunidades atendidas", tabela=Tabela(["INE", "Nome da comunidade", "Localização", "Rio", "Pessoas", "Famílias"], [
        [e.ine_esf or "—", nome[c.id], _f(c.localizacao, "margem, subindo/descendo, km"), c.rio or "—", _f(c.pessoas, "nº"), _f(c.familias, "nº")]
        for c in d.comunidades] + [["Total", "", "", "", tot["pessoas"], tot["familias"]]], [1.5, 2, 3.4, 1.5, 1, 1]))
    sec("4. Composição da equipe")
    sec("4.1 Equipe mínima", tabela=Tabela(["Categoria profissional", "Qtd.", "Carga horária", "Comunidades atendidas", "Pessoas", "Famílias"], [
        [prof(p), p.quantidade, p.carga, onde(p), atende(p)["pessoas"], atende(p)["familias"]] for p in por("minima")]
        or [["[INFORMAR: equipe mínima]", "", "", "", "", ""]], [2, .6, 1, 3, 1, 1]))
    if por("ampliada"):
        sec("4.2 Equipe ampliada", paragrafos=["Justificativa:", *texto(t.justificativa_ampliacao, "justificativa da ampliação")],
            tabela=Tabela(["Categoria profissional", "Qtd.", "Atividades desenvolvidas", "Comunidades", "Pessoas"], [
                [prof(p), p.quantidade, _f(p.atividades, "atividades"), atende(p)["comunidades"], atende(p)["pessoas"]] for p in por("ampliada")], [2, .6, 3.6, 1.3, 1]))
    vistos, contr = set(), []
    for p in d.profissionais:
        ln = [prof(p), _f(p.selecao, "seleção"), _f(p.contratacao, "contratação"), _f(p.regime, "regime"), p.carga]
        if tuple(ln) not in vistos:
            vistos.add(tuple(ln))
            contr.append(ln)
    if contr:
        sec("4.2.1 Recrutamento, seleção e contratação dos profissionais",
            tabela=Tabela(["Profissional", "Forma de seleção", "Forma de contratação", "Regime de trabalho", "Carga horária"], contr, [2, 2, 2, 2, 1]))
    cob = cobertura(d)
    com_mapa = Secao("5. Mapa da região atendida", paisagem=True)
    if mapa:
        com_mapa.imagens = [(mapa, "")]
        if cob["km2"]:
            com_mapa.notas = [f"Área coberta: {cob['km2']:,.0f} km²".replace(",", ".") + (" (contorno informado pelo município)." if cob["informada"]
                              else " (menor contorno que reúne a UBS e as comunidades marcadas).")]
    else:
        com_mapa.paragrafos = ["[INFORMAR: coordenadas da UBS e das comunidades]"]
    s.append(com_mapa)
    km = lambda v: "—" if v is None else f"{v:.1f}".replace(".", ",")                                # noqa: E731
    sec("Coordenadas das comunidades", tabela=Tabela(["Nº", "Comunidade", "Latitude", "Longitude", "Distância da UBS em linha reta (km)", "Origem da coordenada"], [
        [str(n), nome[c.id], _f(c.ponto.lat, "latitude").replace(".", ","), _f(c.ponto.lon, "longitude").replace(".", ","), km(cob["distancias"].get(c.id)),
         _f(c.ponto.origem, "origem") + ("" if c.ponto.conferido else " (a conferir)")] for n, c in enumerate(d.comunidades, 1)], [.5, 2, 1.4, 1.4, 1.6, 2.4]),
        notas=["Datum WGS 84. A distância em linha reta não é a distância percorrida pelo rio ou pela estrada."])
    sec("6. Programação de viagens")
    dias = N.dias_do_cronograma(d.viagens)
    sec("6.1 Cronograma mensal", tabela=Tabela(["Dias", "Percurso", "Distância/tempo", "Comunidades atendidas", "Permanência", "Pessoas", "Famílias"], [
        [_f(v.dias, "dias"), _f(v.percurso, "percurso"), _f(v.deslocamento, "tempo"), lst(v.comunidades) + (f"\n{v.atividade}" if v.atividade else ""),
         _f(v.permanencia, "período"), E.soma(d, v.comunidades)["pessoas"], E.soma(d, v.comunidades)["familias"]] if v.comunidades
        else [_f(v.dias, "dias"), v.percurso or "—", v.deslocamento or "—", _f(v.atividade, "atividade"), v.permanencia or "—", "—", "—"]
        for v in d.viagens] or [["[INFORMAR: cronograma]"] + [""] * 6], [1, 1.5, 1.3, 2.6, 1.4, .9, .9]),
        notas=[] if not d.viagens or dias["nao_lidos"] else [f"Dias de atendimento no mês: {dias['atendimento']}. Dias de educação permanente, registro e planejamento: {dias['planejamento']}."])
    sec("7. Infraestrutura da UBS", paragrafos=texto(t.infraestrutura, "estrutura física e equipamentos") if t.infraestrutura or not d.infraestrutura else [],
        tabela=Tabela(["Ambiente", "Equipamento", "Quantidade"], [[x.a, x.b, x.c] for x in d.infraestrutura], [2, 3, 1]) if d.infraestrutura else None,
        imagens=imagens({"ubs"}))
    sec("8. Componentes extras")
    if d.apoios:
        sec("8.1 Unidades de apoio para o atendimento descentralizado", paragrafos=["Justificativa:", *texto(t.justificativa_apoio, "justificativa")],
            tabela=Tabela(["Nome da unidade de apoio", "CNES/INEP", "Comunidades atendidas", "Localização", "Rio", "Pessoas"], [
                [_f(a.nome, "nome"), f"{a.codigo_tipo} {_f(a.codigo, 'código')}", lst(a.comunidades),
                 (f"{nome[a.sede]}: " if a.sede in nome else "") + _f(a.localizacao, "localização detalhada"), a.rio or "—", E.soma(d, a.comunidades)["pessoas"]]
                for a in d.apoios], [2, 1.3, 2.4, 2.6, 1.2, .9]))
        f = imagens({a.id for a in d.apoios})
        if f:
            sec("8.1.1 Fotos das unidades de apoio", imagens=f)
    for tipo, num, nt, just in (("embarcacao", "8.2", "Embarcações de pequeno porte exclusivas para deslocamento da equipe", t.justificativa_embarcacao),
                                ("pickup", "8.3", "Veículo pick-up com cabine dupla e tração 4x4 exclusivo para deslocamento da equipe", t.justificativa_pickup)):
        v = [x for x in d.transportes if x.tipo == tipo]
        if not v:
            continue
        sec(f"{num} {nt}", paragrafos=["Justificativa:", *texto(just, "justificativa")],
            tabela=Tabela(["Nome", "Comunidades atendidas", "Localização", "Rio", "Pessoas"], [
                [_f(x.nome, "nome"), lst(x.comunidades), _f(x.localizacao, "localização detalhada"), x.rio or "—", E.soma(d, x.comunidades)["pessoas"]] for x in v],
                [1.8, 2.8, 2.6, 1.2, .9]))
        f = imagens({x.id for x in v})
        if f:
            sec(f"{num}.1 Fotos " + ("das embarcações" if tipo == "embarcacao" else "dos veículos"), imagens=f)
    sec("9. Rede de atenção à saúde", paragrafos=texto(t.rede, "serviços disponíveis e referências"))
    sec("10. Ações desenvolvidas", paragrafos=texto(t.acoes, "ações da equipe") if t.acoes or not d.acoes else [],
        tabela=Tabela(["Atividades", "Ações", "Programa"], [[x.a, x.b, x.c] for x in d.acoes], [3, 3, 1.4]) if d.acoes else None)
    sec("11. Gestão do processo de trabalho", paragrafos=texto(t.gestao, "planejamento, educação permanente e sistema de informação"))
    sec("12. Monitoramento e avaliação", paragrafos=texto(t.monitoramento, "acompanhamento dos indicadores"))
    est = E.estimativa(d, params, uf)
    sec("Anexo – Estimativa do incentivo federal mensal", tabela=Tabela(["Item", "Qtd.", "Valor unitário", "Total mensal", "Norma"], [
        [x["item"], x["quantidade"], brl(x["unitario"]), brl(x["total"]), x["norma"]] for x in est["linhas"]]
        + [["Total mensal estimado", "", "", brl(est["total_mensal"]), ""]], [2.4, .6, 1.3, 1.3, 2.6]),
        notas=["Estimativa pelos valores da norma; o repasse depende do credenciamento, do cadastro no CNES e da manutenção dos requisitos.",
               *([f"Implantação, em parcela única: {brl(est['implantacao']['valor'])} ({est['implantacao']['norma']})."] if est["implantacao"] else []),
               *(f"Não somado — {x}" for x in est["nao_somado"])])
    sec("Base normativa", itens=N.BASE_NORMATIVA)
    sec("Etapas e documentos da solicitação", itens=N.passos(e.solicitacao, documento=True))
    sec(alinhamento="centro", paragrafos=["", "", "_" * 40, _f(i.secretario, "nome de quem assina"), "Secretário(a) Municipal de Saúde"])
    return Documento(titulo(d), f"{municipio}/{uf} – {_f(i.mes_ano, 'mês e ano')}", s,
                     f"Secretaria Municipal de Saúde de {municipio}/{uf} · Projeto eSFR conforme a {N.BASE_CURTA} · MINUTA para conferência e assinatura")
