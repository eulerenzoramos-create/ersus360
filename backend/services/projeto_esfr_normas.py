"""
Base normativa do projeto da eSFR: matriz de requisitos, passos por tipo de solicitação, limites por território,
contagem dos dias de atendimento e a folha de dados para o Gerência APS.

Textos lidos nas fontes oficiais em CONFERIDO_EM. A NT 282/2023 (modelo do Anexo VIII) foi revogada pela NT 53/2026, item 6.10.
Ao mudar a norma: reler a fonte, corrigir aqui e atualizar CONFERIDO_EM.
"""
from __future__ import annotations

import re
from datetime import date

CONFERIDO_EM = date(2026, 12, 22)

U_PRC2 = "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2017/prc0002_03_10_2017.html"
U_PRC6 = "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2017/prc0006_03_10_2017.html"
U_8994 = "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2025/prt8994_01_12_2025.html"
U_5850 = "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2025/prt5850_06_02_2025_REP.html"
_NT = "https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/notas-tecnicas/2026/"
U_NT53 = _NT + "nota-tecnica-no-53-2026-cohc-cgfap-deaps-saps-ms.pdf"
U_NT2 = _NT + "nota-tecnica-no-2-2026-coasv-cgaeq-desf-saps-ms.pdf"
U_FLUXO = "https://sisaps.saude.gov.br/sistemas/gerenciaaps/fluxocredenciamento"
U_MANUAL = "https://sisaps.saude.gov.br/sistemas/gerenciaaps/docs/modulo-de-solicitacoes/equipes/2esfr/"

BASE_CURTA = "PRT GM/MS nº 8.994/2025 e NT nº 53/2026"
BASE_NORMATIVA = [
    "Portaria de Consolidação GM/MS nº 2/2017, Anexo XXII, arts. 16 a 31 (equipes ribeirinha e fluvial).",
    "Portaria de Consolidação GM/MS nº 6/2017, arts. 69 a 72 (custeio da eSFR).",
    "Portaria GM/MS nº 5.850/2024, republicada (custeio, profissionais adicionais e logística).",
    "Portaria GM/MS nº 8.994/2025 (territórios, limites e fluxo de credenciamento).",
    "Portaria GM/MS nº 9.584/2025 (equipes eMulti).",
    "Nota Técnica nº 53/2026-COHC/CGFAP/DEAPS/SAPS/MS (fluxo de solicitação).",
]

_837, _5850, _8994, _9584 = (("PRT GM/MS 837/2014", "2014-05-09"), ("PRT GM/MS 5.850/2024", "2024-12-06"),
                             ("PRT GM/MS 8.994/2025", "2025-11-28"), ("PRT GM/MS 9.584/2025", "2025-12-22"))
_A2 = "PRC 2/2017, Anexo XXII, "


def _r(dispositivo, requisito, documento, redacao, url=U_PRC2):
    return {"dispositivo": dispositivo, "requisito": requisito, "documento": documento, "redacao": redacao[0],
            "redacao_em": redacao[1], "url": url, "conferido_em": CONFERIDO_EM.isoformat()}


MATRIZ: list[dict] = [
    _r(_A2 + "art. 17, I", "A eSFR trabalha a maior parte do tempo em UBS do território, com acesso fluvial, ou em território costeiro ou marítimo.",
       "Mapa e relação das comunidades, com o rio de acesso", _8994),
    _r(_A2 + "art. 17, II", "A equipe fluvial (eSFF) atua em UBS Fluvial, só na Amazônia Legal e no Pantanal Sul-Mato-Grossense. É outra modalidade, com projeto próprio.",
       "Projeto da UBS Fluvial", _8994),
    _r(_A2 + "art. 18", "Equipe mínima: 1 médico, 1 enfermeiro e 1 auxiliar ou técnico de enfermagem.", "Equipe cadastrada no CNES", _837),
    _r(_A2 + "art. 19", "Saúde Bucal vinculada à eSFR: 1 cirurgião-dentista e 1 técnico ou auxiliar em saúde bucal.", "Equipe de Saúde Bucal no CNES", _8994),
    _r(_A2 + "art. 20", "Na grande dispersão populacional: até 24 ACS, 12 microscopistas (região endêmica), 11 auxiliares ou técnicos de enfermagem, "
       "1 auxiliar ou técnico de saúde bucal e 2 profissionais de nível superior.", "Quantidades e justificativa da ampliação", _8994),
    _r(_A2 + "art. 20, parágrafo único", "Profissionais adicionais: até 50% do limite fora da Amazônia Legal e do Pantanal Sul-Mato-Grossense, ou em território costeiro ou marítimo.",
       "Tipo de território informado", _8994),
    _r(_A2 + "art. 22", "Atendimento por, no mínimo, 14 dias por mês, 8 horas por dia, e 2 dias para educação permanente, registro da produção e planejamento. "
       "Vale para a equipe mínima e a de Saúde Bucal.", "Cronograma mensal de viagens", _837),
    _r(_A2 + "art. 23", "ACS e auxiliares ou técnicos extras: até 40 horas semanais e residência na área de atuação.", "Comprovação pelo município", _837),
    _r(_A2 + "art. 24", "Atendimento de todas as comunidades distantes ao menos a cada 60 dias.", "Programação anual de viagens", _837),
    _r(_A2 + "art. 25", "Até 4 unidades de apoio, 4 embarcações de pequeno porte e 2 pick-ups 4x4, identificadas com a programação visual do SUS.",
       "Relação das unidades e dos transportes", _5850),
    _r(_A2 + "art. 25, § 2º", "Unidade de apoio não pode ter outra equipe de Saúde da Família vinculada.", "Consulta ao CNES", _837),
    _r(_A2 + "art. 25, parágrafo único", "Logística: até 50% do limite fora da Amazônia Legal e do Pantanal Sul-Mato-Grossense.", "Tipo de território informado", _8994),
    _r(_A2 + "art. 27, § 1º", "Unidades de apoio e meios de transporte informados no cadastro da UBS da equipe.", "CNES da UBS atualizado", _5850),
    _r(_A2 + "art. 28, § 1º, I", "Proposta de implantação aprovada na CIB ou na CIR.", "Resolução da CIB ou da CIR", _8994),
    _r(_A2 + "art. 28, § 1º, II e III", "Pedido no sistema vigente, com a região, o território, as comunidades, os rios e o número de pessoas.",
       "Registro no Gerência APS", _8994),
    _r(_A2 + "art. 28, § 3º", "Diretrizes no Plano de Saúde aprovado pelo Conselho Municipal de Saúde.", "Plano Municipal de Saúde e resolução do Conselho", _8994),
    _r(_A2 + "art. 30", "Atendimento a mais de um município exige instrumento formal, aprovado na CIR e na CIB.", "Acordo entre os municípios", _837),
    _r(_A2 + "arts. 40-F e 40-G", "A eMulti pode ser vinculada à eSFR. Cada equipe só pode ter uma eMulti. A Estratégica atende de 1 a 4 equipes; a Complementar, de 5 a 9; a Ampliada, de 10 a 12.",
       "Vínculo da eMulti no CNES", _9584),
    _r("PRC 6/2017, arts. 69 a 72", "Custeio mensal da eSFR, parcela de implantação, profissionais adicionais e logística.", "Portaria e pagamento no e-Gestor", _5850, U_5850),
    _r("NT 53/2026, item 4.6.6", "Antes do pedido: incluir a ação no Plano ou na Programação Anual de Saúde, aprovar no Conselho e enviar ofício à Secretaria Estadual e à CIB.",
       "PMS ou PAS, ata ou resolução do Conselho e ofícios", ("NT 53/2026", "2026-04-15"), U_NT53),
    _r("NT 53/2026, item 4.6.8", "Depois da portaria, 3 competências para cadastrar a equipe no CNES, sob pena de descredenciamento.", "Equipe no CNES dentro do prazo",
       ("NT 53/2026", "2026-04-15"), U_NT53),
    _r("NT 2/2026", "Municípios elegíveis à eSFR: 784 da Amazônia Legal e do Pantanal e os novos da lista, 2.690 ao todo.", "Lista de municípios elegíveis", ("NT 2/2026", "2026-01-07"), U_NT2),
]

_PLANO = "Plano ou Programação Anual de Saúde com a ação de qualificação ou ampliação das equipes"
_OFICIOS = "Ofícios ao Conselho Municipal de Saúde, à Secretaria Estadual de Saúde e à CIB, informando a solicitação"
_PASSOS = {
    "nova": ["Plano de implantação da eSFR (este projeto), com comunidades, logística, periodicidade, equipe, unidades de apoio e itinerários",
             "Resolução da CIB ou da CIR que aprova o plano de implantação",
             _PLANO + ", aprovado no Conselho Municipal de Saúde", _OFICIOS,
             "Equipe cadastrada no CNES, com INE: sem isso ela não aparece no Gerência APS",
             "Solicitação concluída no Gerência APS, em “Novo credenciamento” da eSFR"],
    "mudanca": [_PLANO + ", aprovado no Conselho Municipal de Saúde", _OFICIOS,
                "Resolução da CIB ou da CIR: o art. 28 a exige para implantar eSFR, e o fluxo do Ministério não a cita na mudança de tipo. Confirme com a Secretaria Estadual",
                "INE da equipe de Saúde da Família que vai mudar de tipo",
                "Solicitação de mudança de tipo de eSF para eSFR concluída no Gerência APS"],
    "ampliacao": ["eSFR já homologada: sem ela o Gerência APS não abre a ampliação",
                  _PLANO + ", aprovado no Conselho Municipal de Saúde", _OFICIOS,
                  "Unidades de apoio e meios de transporte informados no CNES da UBS",
                  "Solicitação concluída no Gerência APS, em “Ampliação de equipe e componentes extras”, uma equipe por pedido"],
}


def passos(solicitacao: str, documento: bool = False) -> list[str]:
    """No documento oficial, a orientação ao gestor (depois dos dois-pontos) da etapa da CIB/CIR não entra."""
    return [x.split(":")[0] if documento and x.startswith("Resolução da CIB ou da CIR:") else x for x in _PASSOS[solicitacao]]


# As quatro características de território do Gerência APS (manual da eSFR, passo 2)
TERRITORIOS = {
    "rio_al": "Rios (Amazônia Legal e Pantanal Sul-Mato-Grossense)",
    "costa_al": "Costeiro ou marítimo (Amazônia Legal e Pantanal Sul-Mato-Grossense)",
    "rio_fora": "Rios (fora da Amazônia Legal e do Pantanal Sul-Mato-Grossense)",
    "costa_fora": "Costeiro ou marítimo (fora da Amazônia Legal e do Pantanal Sul-Mato-Grossense)",
}
UF_TODA_AMAZONIA = {"AC", "AM", "AP", "MT", "PA", "RO", "RR", "TO"}
UF_PARTE = {"MA", "MS"}        # só parte do estado: não dá para deduzir pela UF


def territorio(informado: str, uf: str | None) -> str | None:
    """Território informado no projeto; sem ele, deduz pela UF só quando não há dúvida (rio). None = precisa informar."""
    if informado:
        return informado
    if uf in UF_TODA_AMAZONIA:
        return "rio_al"
    return None if not uf or uf in UF_PARTE else "rio_fora"


def ajusta_limites(profissionais: dict[str, int], logistica: dict[str, int], terr: str | None) -> tuple[dict, dict]:
    """Arts. 20 e 25, parágrafos únicos: até 50% do limite; número quebrado é arredondado para baixo."""
    meio = lambda x: {k: v // 2 for k, v in x.items()}     # noqa: E731
    return (profissionais if terr in (None, "rio_al") else meio(profissionais),
            logistica if terr in (None, "rio_al", "costa_al") else meio(logistica))


_N = r"(\d{1,2})\s*[º°ªo]?"
_INTERVALO = re.compile(rf"^(?:dias?\s*)?{_N}\s*(?:ao|a|até|-|–)\s*{_N}(?:\s*dias?)?$", re.I)
_UM_DIA = re.compile(r"^(?:dia\s*(\d{1,2})\s*[º°]?|(\d{1,2})\s*[º°ª](?:\s*dia)?)$", re.I)


def dias_de(permanencia: str) -> set[int] | None:
    """“03º ao 06º dia” → {3,4,5,6}. None quando o texto não diz quais são os dias do mês."""
    t = permanencia.strip().rstrip(".")
    if m := _INTERVALO.match(t):
        a, b = int(m[1]), int(m[2])
    elif m := _UM_DIA.match(t):
        a = b = int(m[1] or m[2])
    else:
        return None
    return set(range(a, b + 1)) if 1 <= a <= b <= 31 else None


def dias_do_cronograma(viagens) -> dict:
    """Dias do mês com atendimento e dias sem comunidade (educação permanente, registro e planejamento)."""
    atende, outros, sem = set(), set(), 0
    for v in viagens:
        dd = dias_de(v.permanencia)
        if dd is None:
            sem += 1
        elif v.comunidades:
            atende |= dd
        else:
            outros |= dd
    return {"atendimento": len(atende), "planejamento": len(outros - atende), "nao_lidos": sem}


def folha(d, uf: str | None) -> dict:
    """O que o Gerência APS pede, na ordem das telas. Falta de dado fica em branco, para a tela mostrar."""
    terr = territorio(d.equipe.territorio, uf)
    quantos = lambda c: sum(p.quantidade for p in d.profissionais if p.grupo == "ampliada" and p.categoria == c)      # noqa: E731
    return {
        "territorio": TERRITORIOS.get(terr or "", ""), "ine": d.equipe.ine_esf,
        "comunidades": [{"nome": c.nome, "pessoas": c.pessoas, "hidrografia": c.rio} for c in d.comunidades],
        "componentes": [
            {"nome": "Embarcações de pequeno porte", "quantidade": sum(t.tipo == "embarcacao" for t in d.transportes)},
            {"nome": "Unidades de apoio", "quantidade": len(d.apoios)},
            {"nome": "Transporte terrestre", "quantidade": sum(t.tipo == "pickup" for t in d.transportes)},
            {"nome": "Agente comunitário de saúde", "quantidade": quantos("acs")},
            {"nome": "Auxiliar ou técnico de saúde bucal", "quantidade": quantos("aux_tec_saude_bucal")},
            {"nome": "Auxiliar ou técnico de enfermagem", "quantidade": quantos("aux_tec_enfermagem")},
            {"nome": "Profissional de nível superior", "quantidade": quantos("nivel_superior")},
            {"nome": "Microscopista", "quantidade": quantos("microscopista")}],
        "manual": U_MANUAL, "fluxo": U_FLUXO}
