"""
Base normativa do Agente Especialista em Propostas e Captação de Recursos do SUS.

Amplia a base do Agente das Portarias (services/fns_portarias_normas.py): os dispositivos daqui entram em
NORMAS/DISPOSITIVOS com tema="propostas" e são conferidos todo dia no texto oficial pela mesma rotina
(fns_portarias_agente.verificar_normas). Só entra dispositivo lido no texto.

Conferência manual em 30/11/2026:
  • Portaria GM/MS nº 10.169/2026 — Saúde Legis (redação do DOU de 20/01/2026) e republicações. A republicação
    mais recente localizada (reproduzida pelo Conass em 29/01/2026; o FNS aponta o DOU 683892376) mudou o art. 3º, II (RAG 2024),
    o art. 5º, o art. 6º, §§ 2º e 3º e o art. 7º (CIR/CIB condiciona a PUBLICAÇÃO do ato, não a aprovação). O Saúde
    Legis ainda mostra a redação de 20/01/2026; por isso o trecho de conferência usa só o que é comum às redações.
  • Portaria GM/MS nº 10.297/2026 (emendas individuais RP6, exercício 2026) — Saúde Legis
  • Portaria GM/MS nº 8.283/2025, com a Portaria GM/MS nº 10.352/2026 (bancada RP7 e comissão RP8, 2026) — Saúde Legis

Regra de ouro: regras de um exercício NÃO são aplicadas a outro. Sem regra conferida, a proposta fica
"pendente de informações" e o agente não fundamenta.
"""
from __future__ import annotations

import re

from services import fns_portarias_normas as N

CONFERIDO_EM = "30/11/2026"
TEMA = "propostas"

N.NORMAS.update({
    "PRT10169": {
        "nome": "Portaria GM/MS nº 10.169, de 19/01/2026",
        "ementa": "Procedimentos para execução de despesas em ações e serviços públicos de saúde por transferências "
                  "fundo a fundo, em parcelas suplementares, para o custeio da APS e da MAC.",
        "url": "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2026/prt10169_20_01_2026.html",
        "url_dou": "https://www.in.gov.br/en/web/dou/-/portaria-gm/ms-n-10.169-de-19-de-janeiro-de-2026-*-683892376",
        "fonte": "Saúde Legis (Ministério da Saúde)",
        "exercicio": 2026,
        "observacao": "Republicada no DOU de 28/01/2026 e de novo depois (texto reproduzido pelo Conass em 29/01/2026), por "
                      "incorreções. O link do DOU é o indicado pelo FNS.",
    },
    "PRT10297": {
        "nome": "Portaria GM/MS nº 10.297, de 27/02/2026",
        "ementa": "Regras para transferências do FNS relativas a emendas individuais (RP 6) ao SUS em 2026.",
        "url": "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2026/prt10297_02_03_2026.html",
        "fonte": "Saúde Legis (Ministério da Saúde)",
        "exercicio": 2026,
    },
    "PRT8283": {
        "nome": "Portaria GM/MS nº 8.283, de 30/09/2025 (redação da Portaria GM/MS nº 10.352/2026)",
        "ementa": "Regras de emendas de bancada (RP 7) e de comissão (RP 8) que destinarem recursos ao SUS em 2026.",
        "url": "https://bvsms.saude.gov.br/bvs/saudelegis/gm/2025/prt8283_01_10_2025.html",
        "fonte": "Saúde Legis (Ministério da Saúde)",
        "exercicio": 2026,
    },
})


def _p(norma, dispositivo, resumo, redacao, conferencia):
    return {"norma": norma, "dispositivo": dispositivo, "resumo": resumo, "redacao": redacao,
            "conferencia": conferencia, "tema": TEMA}


_R20, _R29 = "DOU 20/01/2026 (comum às republicações)", "republicação de 29/01/2026"
_O, _C = "PRT GM/MS 10.297/2026", "PRT GM/MS 10.352/2026"

N.DISPOSITIVOS.update({
    # ── Portaria 10.169/2026 — parcela suplementar ──────────────────────────────
    "P10169_1_PU": _p("PRT10169", "art. 1º, parágrafo único",
                      "Parcela suplementar: transferência fundo a fundo de custeio, excepcional e não continuada, para "
                      "reforçar políticas e programas já existentes; vedada a aplicação em despesas de capital.", _R20,
                      "vedada a aplicação em despesas de capital"),
    "P10169_2_P1": _p("PRT10169", "art. 2º, § 1º",
                      "Aprovação e repasse organizados em ciclos periódicos, com cronograma no site do FNS.", _R20,
                      "organizados em ciclos periódicos"),
    "P10169_2_P2": _p("PRT10169", "art. 2º, § 2º",
                      "Montante por ente limitado aos arts. 9º e 11 e condicionado à disponibilidade do Ministério.", _R20,
                      "limitado aos valores estabelecidos nos arts. 9º e 11"),
    "P10169_3_I": _p("PRT10169", "art. 3º, I",
                     "Ter aplicado o mínimo constitucional em saúde (LC 141/2012), registrado no SIOPS no último "
                     "exercício aferido.", _R20, "no último exercício aferido"),
    "P10169_3_II": _p("PRT10169", "art. 3º, II",
                      "Ter apresentado o Relatório Anual de Gestão 2024 ao Conselho de Saúde (redação de 29/01/2026; a de "
                      "20/01/2026 dizia “apresentar no prazo previsto, o RAG”).", _R29, "Relatório Anual de Gestão"),
    "P10169_3_III": _p("PRT10169", "art. 3º, III",
                       "Apresentar no prazo a Programação Anual de Saúde ao Conselho de Saúde.", _R20,
                       "Programação Anual de Saúde ao Conselho de Saúde"),
    "P10169_3_IV": _p("PRT10169", "art. 3º, IV",
                      "Apresentar no prazo o Plano de Saúde vigente ao Conselho de Saúde.", _R20,
                      "Plano de Saúde vigente ao Conselho de Saúde"),
    "P10169_3_V": _p("PRT10169", "art. 3º, V e § 1º; Anexo",
                     "Saldo nas contas do Bloco de Manutenção inferior à soma dos repasses dos últimos 12 meses, pela última "
                     "competência do painel do FNS (indicador < 100% = habilitado).", _R20,
                     "inferior à soma dos valores repassados nos últimos doze meses"),
    "P10169_3_P2": _p("PRT10169", "art. 3º, § 2º",
                      "Exceção aos requisitos: entes em Emergência em Saúde Pública ou Calamidade Pública declarada.", _R20,
                      "Calamidade Pública"),
    "P10169_4_PU": _p("PRT10169", "art. 4º, parágrafo único",
                      "Propostas em análise ao fim do ciclo podem passar ao ciclo seguinte, com ajuste facultado.", _R20,
                      "automaticamente consideradas para o ciclo subsequente"),
    "P10169_6": _p("PRT10169", "art. 6º, caput e § 1º",
                   "Coerência com o Plano de Saúde, a PAS e o Planejamento Regional Integrado; comprovação da aplicação "
                   "pelo RAG.", _R20, "Planejamento Regional Integrado"),
    "P10169_7": _p("PRT10169", "art. 7º, caput",
                   "Plano de ação obrigatório. Na MAC, a publicação do ato depende do envio prévio da pactuação da CIR e, "
                   "depois, da homologação da CIB (redação de 29/01/2026).", _R29,
                   "O plano de ação é obrigatório para todas as propostas de parcela suplementar"),
    "P10169_7_PU": _p("PRT10169", "art. 7º, parágrafo único",
                      "O plano de ação traz, no mínimo: objetivo; justificativa; metas; e ações e atividades "
                      "relacionadas ao alcance das metas.", _R20, "relacionando-as ao alcance das metas"),
    "P10169_8": _p("PRT10169", "art. 8º, I a VII", "Finalidades da parcela suplementar na Atenção Primária.", _R20,
                   "estratégias de busca ativa para vacinação"),
    "P10169_9_PU": _p("PRT10169", "art. 9º, parágrafo único",
                      "Até 50% do valor pode custear outras ações da APS, com plano de ação no InvestSUS.", _R20,
                      "outras ações da Atenção Primária à Saúde, não previstas nos incisos I a VII"),
    "P10169_10": _p("PRT10169", "art. 10, I a V", "Finalidades da parcela suplementar na Média e Alta Complexidade.", _R20,
                    "elegíveis à habilitação ou qualificação"),
    "P10169_11": _p("PRT10169", "art. 11, caput e I a III",
                    "Limite MAC: até 100% da referência anual, com acréscimos de produção FAEC, 30% (Amazônia Legal) e "
                    "20% (IVS > 0,3 com capacidade instalada na MAC).", _R20, "pertencentes à Amazônia Legal"),
    "P10169_11_PU": _p("PRT10169", "art. 11, parágrafo único",
                       "Até 50% do valor pode custear outras ações da MAC não previstas no art. 10, I a V, com plano de "
                       "ação no InvestSUS.", _R20, "outras ações da média e alta complexidade, não previstas"),
    "P10169_12": _p("PRT10169", "art. 12",
                    "Valores do art. 10 podem ser pagos a prestadores contratualizados com o SUS.", _R20,
                    "prestadores contratualizados com o SUS"),
    "P10169_13": _p("PRT10169", "art. 13",
                    "Critérios de aprovação: necessidade de saúde; dimensões epidemiológica, demográfica, socioeconômica e "
                    "espacial; perfil demográfico; perfil epidemiológico; rede de saúde; cobertura e vazios.", _R20,
                    "cobertura e vazios assistenciais"),
    "P10169_14": _p("PRT10169", "art. 14",
                    "Proposta adequada às necessidades regionais e compatível com o Plano de Saúde e a PAS.", _R20,
                    "necessidades de saúde identificadas no âmbito regional"),
    "P10169_15": _p("PRT10169", "art. 15", "Programação orçamentária APS: 10.301.5119.219A.", _R29,
                    "Piso de Atenção Primária à Saúde"),
    "P10169_16": _p("PRT10169", "art. 16", "Programação orçamentária MAC: 10.302.5118.8585.", _R20, "10.302.5118.8585"),
    # ── Portaria 10.297/2026 — RP6 ──────────────────────────────────────────────
    "P10297_6": _p("PRT10297", "art. 6º, caput, I e II e § 2º",
                   "Compatibilidade com LDO/LOA e coerência com o Plano de Saúde e a PAS; se faltar, adequar o planejamento "
                   "pelo rito ordinário.", _O, "respectivos Planos de Saúde e Programações Anuais de Saúde"),
    "P10297_7": _p("PRT10297", "art. 7º, I a V",
                   "Plano de trabalho obrigatório: objeto; justificativa; metas; aplicação das despesas; e CNES dos "
                   "estabelecimentos beneficiados.", _O, "descrição da aplicação das despesas"),
    "P10297_7_PU": _p("PRT10297", "art. 7º, parágrafo único",
                      "Custeio MAC com CNES de entidade privada sem fins lucrativos exige metas quantitativas ou "
                      "qualitativas.", _O, "quantitativas, destinadas ao pagamento pelos serviços prestados"),
    "P10297_8_P2": _p("PRT10297", "art. 8º, § 2º",
                      "Equipamentos, materiais permanentes e transportes sanitários conforme RENEM/SIGEM.", _O,
                      "RENEM"),
    "P10297_9": _p("PRT10297", "art. 9º",
                   "Diligência não sanada no prazo pode caracterizar impedimento de ordem técnica.", _O,
                   "sob pena de ausência de complementação"),
    "P10297_10": _p("PRT10297", "art. 10",
                    "Execução financeira condicionada à deliberação da CIR, resolução da CIB e ajustes no Plano de Saúde e "
                    "na PAS apresentados ao Conselho.", _O, "deliberação da Comissão Intergestores Regionais"),
    "P10297_13": _p("PRT10297", "arts. 13 e 14",
                    "Execução só pela conta específica; vedado mudar o domicílio bancário.", _O,
                    "alteração do domicílio bancário"),
    "P10297_17": _p("PRT10297", "art. 17",
                    "Incremento PAP: até 100% dos incentivos de PAP e ACS repassados em 2025 (+20% se IVS > 0,3).", _O,
                    "Piso da Atenção Primária - PAP e Agentes Comunitários de Saúde"),
    "P10297_19": _p("PRT10297", "art. 19", "Prioridade a ações estruturantes e prioritárias na APS.", _O,
                    "Serão priorizadas a análise e a execução das propostas"),
    "P10297_21": _p("PRT10297", "art. 21", "Incremento PAP: funcional 10.301.5119.2E89, GND 3.", _O, "10.301.5119.2E89"),
    "P10297_23": _p("PRT10297", "art. 23",
                    "Limite MAC: SAMU + Teto MAC, com acréscimos FAEC, 30% (Amazônia Legal) e 20% (IVS > 0,3 com capacidade "
                    "instalada), cumulativos.", _O, "serão aplicados cumulativamente"),
    "P10297_24": _p("PRT10297", "art. 24",
                    "Incremento MAC: informar o CNES da secretaria (conjunto da rede própria) ou do estabelecimento.", _O,
                    "selecionará como componente o Incremento MAC"),
    "P10297_27": _p("PRT10297", "art. 27, I a IV e §§ 2º a 5º",
                    "Incremento MAC: manutenção de unidades públicas, contratualização, expansão e qualificação da MAC e "
                    "Agora Tem Especialistas; plano de trabalho publicado no site oficial do ente.", _O,
                    "expansão e qualificação das ações e serviços de média e alta complexidade"),
    "P10297_32": _p("PRT10297", "art. 32", "Incremento MAC: funcional 10.302.5118.2E90, GND 3.", _O, "10.302.5118.2E90"),
    "P10297_33": _p("PRT10297", "arts. 33 e 34",
                    "Investimento na APS: veículo para equipe, construção/ampliação/reforma de UBS, equipamentos, embarcação, "
                    "UBS Fluvial e ponto de apoio; funcional 10.301.5119.8581.", _O, "Unidade Básica de Saúde Fluvial"),
    "P10297_35": _p("PRT10297", "arts. 35 e 38",
                    "Investimento na atenção especializada (SAMU, transporte sanitário, ambulância tipo A, CAPS, CER, CPN "
                    "etc.); funcional 10.302.5118.8535.", _O, "10.302.5118.8535"),
    "P10297_93": _p("PRT10297", "art. 93",
                    "Vedado usar emenda individual para pagar pessoal da saúde, encargos e vantagens remuneratórias.", _O,
                    "pagamento de pessoal da saúde, incluindo encargos sociais"),
    "P10297_94": _p("PRT10297", "art. 94",
                    "Vedada a aglutinação de emendas individuais em plano de “Outras Despesas Correntes”.", _O,
                    "vedada a aglutinação de emendas individuais"),
    "P10297_98": _p("PRT10297", "art. 98", "Vedado o repasse a entidades privadas com fins lucrativos.", _O,
                    "entidades privadas com fins lucrativos"),
    "P10297_97": _p("PRT10297", "arts. 97 e 105",
                    "Comprovação pelo RAG e atualização da situação de execução no InvestSUS Gestão.", _O,
                    "InvestSUS Gestão"),
    # ── Portaria 8.283/2025 (red. 10.352/2026) — RP7/RP8 ────────────────────────
    "P8283_7": _p("PRT8283", "art. 7º, I e II",
                  "Coerência com Plano de Saúde, PAS, LDO e LOA.", "PRT GM/MS 8.283/2025",
                  "respectivos Planos de Saúde e Programações Anuais de Saúde"),
    "P8283_8_P1": _p("PRT8283", "art. 8º, § 1º, I a V",
                     "Plano de trabalho: objeto; justificativa da proposta; metas; aplicação das despesas; CNES.", _C,
                     "indicação da aplicação das despesas"),
    "P8283_8_P2": _p("PRT8283", "art. 8º, § 2º",
                     "Custeio MAC de entidade sem fins lucrativos exige metas quantitativas ou qualitativas.", _C,
                     "avaliação da satisfação do usuário"),
    "P8283_8_P3": _p("PRT8283", "art. 8º, § 3º, III",
                     "Equipamentos e transportes sanitários conforme RENEM e SIGEM.", _C, "RENEM"),
    "P8283_8_P4": _p("PRT8283", "art. 8º, § 4º",
                     "Diligência não sanada no prazo pode caracterizar impedimento de ordem técnica.", "PRT GM/MS 8.283/2025",
                     "poderá caracterizar impedimento de ordem técnica"),
    "P8283_8_P5": _p("PRT8283", "art. 8º, § 5º",
                     "Execução condicionada à CIR, à resolução da CIB e a ajustes no Plano de Saúde e na PAS.", _C,
                     "deliberação da Comissão Intergestores Regionais"),
    "P8283_8A": _p("PRT8283", "art. 8º-A, I e II",
                   "Impedimentos: comissão sem autor solicitante; objeto fora das ações estruturantes/prioritárias (RP 7) ou "
                   "de interesse nacional/regional (RP 8).", _C, "ausência da identificação do autor solicitante"),
    "P8283_20_28": _p("PRT8283", "arts. 20 e 28",
                      "Proposta fora do rol de ações é impedimento de ordem técnica.", _C,
                      "serão objeto de impedimento de ordem técnica"),
    "P8283_30": _p("PRT8283", "art. 30, parágrafo único",
                   "Custeio APS: até 100% dos incentivos do PAP repassados em 2025.", _C,
                   "somatório dos incentivos financeiros repassados"),
    "P8283_31": _p("PRT8283", "art. 31, § 1º",
                   "Custeio MAC: até 100% do Teto MAC, com FAEC, 30% (Amazônia Legal) e 20% (IVS > 0,3).",
                   "PRT GM/MS 8.283/2025", "pertencentes à Amazônia Legal"),
    "P8283_35": _p("PRT8283", "art. 35",
                   "Vedada a aglutinação de emendas de bancada ou comissão em outras despesas correntes.",
                   "PRT GM/MS 8.283/2025", "vedada a aglutinação de emendas de bancada ou comissão"),
    "P8283_37": _p("PRT8283", "art. 37", "Comprovação pelo RAG.", "PRT GM/MS 8.283/2025", "será realizada por meio do RAG"),
    "P8283_38": _p("PRT8283", "art. 38", "Vedado o repasse a entidades com fins lucrativos.", "PRT GM/MS 8.283/2025",
                   "entidades com fins lucrativos"),
    "P8283_40B": _p("PRT8283", "art. 40-B",
                    "Custeio de APS/MAC pode pagar pessoal ativo que atue diretamente na assistência, com conta única e "
                    "publicação mensal da relação nominal (CPF mascarado).", _C, "pagamento de despesas com pessoal ativo"),
})

# Atos correlatos lidos em reprodução de terceiros: servem de alerta, não de fundamento.
ATOS_CORRELATOS = [
    {"nome": "Portaria GM/MS nº 12.498, de 10/11/2026",
     "resumo": "Autorizou repasse de parcela suplementar MAC (São Bernardo do Campo/SP); condiciona a transferência às "
               "resoluções da CIB. Mostra que ainda houve publicação de parcela suplementar em novembro de 2026. "
               "Só esse município consta do anexo.",
     "url": "https://www.in.gov.br/web/dou/-/portaria-gm/ms-n-12.498-de-10-de-novembro-de-2026-743558458",
     "situacao": "lida em reprodução do DOU; confirmar no link oficial"},
    {"nome": "Portaria GM/MS nº 12.252, de 29/09/2026",
     "resumo": "Regras das emendas RP 6, RP 7 e RP 8 para o exercício de 2027. Não se aplica a propostas de 2026.",
     "url": "https://www.conass.org.br/?p=58635", "situacao": "regras de 2027 ainda não conferidas neste módulo"},
    {"nome": "Nota Técnica nº 33/2026-DRAC/CGOF/DRAC/SAES/MS",
     "resumo": "Parcelas suplementares de 2026 do Agora Tem Especialistas entram no encontro de contas com a produção "
               "SIA/SIH aprovada, a partir da transferência.",
     "url": "https://www.gov.br/saude/pt-br/centrais-de-conteudo/publicacoes/notas-tecnicas/2026/"
            "nota-tecnica-no-33-2026-drac-cgof-drac-saes-ms.pdf", "situacao": "lida no documento oficial"},
]

# Cronograma publicado no portal do FNS, lido em 30/11/2026 (página modificada em 22/07/2026).
CICLOS_10169 = {
    "fonte": "Portal FNS — Portaria GM/MS nº 10.169",
    "url": "https://portalfns.saude.gov.br/portaria-gm-ms-no-10-169-ministerio-da-saude-estabelece-procedimentos-para-"
           "execucao-de-despesas-em-acoes-e-servicos-publicos-de-saude/",
    "lido_em": CONFERIDO_EM,
    "ciclos": [("Janeiro/Março", "2026-02-02", "2026-03-31"), ("Abril/Maio", "2026-04-14", "2026-05-29"),
               ("Junho", "2026-06-01", "2026-06-20"), ("Junho/Julho", "2026-06-23", "2026-07-01")],
}

FINALIDADES_MAC_10169 = [
    ("10_I", "Programa Agora Tem Especialistas — Componente Ambulatorial", "art. 10, I"),
    ("10_II", "Programa Agora Tem Especialistas — Componente Cirúrgico", "art. 10, II"),
    ("10_III", "Rede Alyne", "art. 10, III"),
    ("10_IV", "PNPCC e Rede de Prevenção e Controle de Câncer (RPCC)", "art. 10, IV"),
    ("10_V", "Atenção especializada elegível à habilitação ou qualificação (com aprovação técnica)", "art. 10, V"),
    ("outras", "Outras ações da MAC (até 50% do valor)", "art. 11, parágrafo único"),
]
FINALIDADES_PAP_10169 = [
    ("8_I", "Fortalecimento ou credenciamento de serviços e equipes da APS", "art. 8º, I"),
    ("8_II", "Busca ativa para vacinação e controle de doenças transmissíveis", "art. 8º, II"),
    ("8_III", "Rastreamento e controle de condições crônicas, incluindo deslocamento de usuários", "art. 8º, III"),
    ("8_IV", "Instrumentos e dispositivos de navegação do cuidado", "art. 8º, IV"),
    ("8_V", "Atenção integral à saúde da mulher", "art. 8º, V"),
    ("8_VI", "Envelhecimento e saúde da pessoa idosa", "art. 8º, VI"),
    ("8_VII", "Equipes em acesso fluvial, costeiras, marítimas e comunidades quilombolas", "art. 8º, VII"),
    ("outras", "Outras ações da APS (até 50% do valor)", "art. 9º, parágrafo único"),
]
FINALIDADES_MAC_RP6 = [
    ("27_I", "Manutenção de unidades públicas sob gestão municipal", "art. 27, I"),
    ("27_II", "Contratualização com entidades privadas sem fins lucrativos", "art. 27, II"),
    ("27_III", "Expansão e qualificação da média e alta complexidade", "art. 27, III"),
    ("27_IV", "Programa Agora Tem Especialistas", "art. 27, IV"),
]

# ── Campos da proposta ──────────────────────────────────────────────────────────
# (chave, rótulo, quem preenche: dado = montado pelo ERSUS360 com dado registrado | ia = redação | municipio = só o município)
_CAMPO = {
    "identificacao": ("Identificação da proposta", "dado"),
    "municipio_fundo": ("Município e Fundo Municipal de Saúde", "dado"),
    "objeto": ("Objeto da proposta", "ia"),
    "diagnostico": ("Diagnóstico situacional", "ia"),
    "justificativa": ("Justificativa técnica", "ia"),
    "objetivo_geral": ("Objetivo geral", "ia"),
    "objetivos_especificos": ("Objetivos específicos", "ia"),
    "publico": ("Público beneficiário", "ia"),
    "estabelecimentos": ("Estabelecimentos beneficiados (CNES)", "dado"),
    "acoes": ("Ações e atividades relacionadas às metas", "ia"),
    "resultados": ("Resultados esperados", "ia"),
    "aplicacao_despesas": ("Descrição da aplicação das despesas", "ia"),
    "cronograma_execucao": ("Cronograma de execução", "municipio"),
    "cronograma_financeiro": ("Cronograma financeiro", "municipio"),
    "fundamentacao": ("Fundamentação legal", "dado"),
    "vinculo_pms": ("Vinculação ao Plano Municipal de Saúde", "dado"),
    "vinculo_pas": ("Vinculação à Programação Anual de Saúde", "dado"),
    "documentos": ("Documentação complementar obrigatória", "dado"),
}

_TODOS = list(_CAMPO)


def campos(obrigatorios: set[str]) -> list[dict]:
    return [{"chave": k, "rotulo": _CAMPO[k][0], "origem": _CAMPO[k][1], "obrigatorio": k in obrigatorios}
            for k in _TODOS]


# ── Documentos ──────────────────────────────────────────────────────────────────
_DOC_CIR = {"codigo": "cir", "nome": "Pactuação da Comissão Intergestores Regional (CIR)"}
_DOC_CIB = {"codigo": "cib", "nome": "Homologação/resolução da Comissão Intergestores Bipartite (CIB)"}
_DOC_CMS = {"codigo": "cms_pas", "nome": "PAS do exercício apresentada ao Conselho Municipal de Saúde"}
_DOC_PMS = {"codigo": "cms_pms", "nome": "Plano Municipal de Saúde apresentado ao Conselho Municipal de Saúde"}
_DOC_RAG = {"codigo": "rag", "nome": "RAG 2024 apresentado ao Conselho Municipal de Saúde"}
_DOC_PLANO = {"codigo": "plano", "nome": "Plano de ação/trabalho preenchido no InvestSUS"}


def _docs(*pares):
    return [{**d, "dispositivo": chave} for d, chave in pares]


REGRAS: dict[str, dict] = {
    "suplementar_mac": {
        "nome": "Parcela suplementar — custeio da Média e Alta Complexidade", "norma": "PRT10169", "exercicio": 2026,
        "componente": "MAC", "natureza": "custeio", "plano": "Plano de ação",
        "dispositivos": ["P10169_1_PU", "P10169_2_P1", "P10169_2_P2", "P10169_3_I", "P10169_3_II", "P10169_3_III",
                         "P10169_3_IV", "P10169_3_V", "P10169_6", "P10169_7", "P10169_7_PU", "P10169_10", "P10169_11",
                         "P10169_11_PU", "P10169_12", "P10169_13", "P10169_14", "P10169_16"],
        "obrigatorios": {"objeto", "justificativa", "objetivo_geral", "acoes", "vinculo_pms", "vinculo_pas"},
        "finalidades": FINALIDADES_MAC_10169, "teto_outras": 0.5, "disp_finalidade": "P10169_10",
        "disp_outras": "P10169_11_PU", "disp_limite": "P10169_11", "disp_plano": "P10169_7_PU",
        "vedacoes": [("capital", "Despesas de capital (GND 4)", "P10169_1_PU")],
        "permitidas": "Custeio das finalidades do art. 10, I a V, e até 50% em outras ações da MAC.",
        "documentos": _docs((_DOC_PLANO, "P10169_7"), (_DOC_CIR, "P10169_7"), (_DOC_CIB, "P10169_7"),
                            (_DOC_RAG, "P10169_3_II"), (_DOC_CMS, "P10169_3_III"), (_DOC_PMS, "P10169_3_IV")),
        "requisitos": ["siops", "rag", "pas_cms", "pms_cms", "saldo_bloco"], "ciclos": True,
        "cib": "Publicação do ato condicionada à pactuação da CIR e à homologação da CIB.", "disp_cib": "P10169_7",
    },
    "suplementar_pap": {
        "nome": "Parcela suplementar — custeio da Atenção Primária", "norma": "PRT10169", "exercicio": 2026,
        "componente": "PAP", "natureza": "custeio", "plano": "Plano de ação",
        "dispositivos": ["P10169_1_PU", "P10169_2_P1", "P10169_2_P2", "P10169_3_I", "P10169_3_II", "P10169_3_III",
                         "P10169_3_IV", "P10169_3_V", "P10169_6", "P10169_7", "P10169_7_PU", "P10169_8", "P10169_9_PU",
                         "P10169_13", "P10169_14", "P10169_15"],
        "obrigatorios": {"objeto", "justificativa", "objetivo_geral", "acoes", "vinculo_pms", "vinculo_pas"},
        "finalidades": FINALIDADES_PAP_10169, "teto_outras": 0.5, "disp_finalidade": "P10169_8",
        "disp_outras": "P10169_9_PU", "disp_limite": "P10169_2_P2", "disp_plano": "P10169_7_PU",
        "vedacoes": [("capital", "Despesas de capital (GND 4)", "P10169_1_PU")],
        "permitidas": "Custeio das finalidades do art. 8º, I a VII, e até 50% em outras ações da APS.",
        "documentos": _docs((_DOC_PLANO, "P10169_7"), (_DOC_RAG, "P10169_3_II"), (_DOC_CMS, "P10169_3_III"),
                            (_DOC_PMS, "P10169_3_IV")),
        "requisitos": ["siops", "rag", "pas_cms", "pms_cms", "saldo_bloco"], "ciclos": True, "cib": None,
    },
    "rp6_mac": {
        "nome": "Emenda individual (RP 6) — incremento temporário MAC", "norma": "PRT10297", "exercicio": 2026,
        "componente": "MAC", "natureza": "custeio", "plano": "Plano de trabalho",
        "dispositivos": ["P10297_6", "P10297_7", "P10297_7_PU", "P10297_10", "P10297_13", "P10297_23", "P10297_24",
                         "P10297_27", "P10297_32", "P10297_93", "P10297_94", "P10297_97", "P10297_98"],
        "obrigatorios": {"objeto", "justificativa", "aplicacao_despesas", "estabelecimentos", "vinculo_pms", "vinculo_pas"},
        "finalidades": FINALIDADES_MAC_RP6, "disp_finalidade": "P10297_27", "disp_limite": "P10297_23",
        "disp_plano": "P10297_7",
        "vedacoes": [("capital", "Despesas de capital em recurso de GND 3", "P10297_32"),
                     ("pessoal", "Pessoal da saúde, encargos e vantagens", "P10297_93")],
        "permitidas": "Aplicações do art. 27, I a IV.",
        "documentos": _docs((_DOC_PLANO, "P10297_7"), (_DOC_CIR, "P10297_10"), (_DOC_CIB, "P10297_10")),
        "requisitos": [], "cib": "Execução financeira condicionada à CIR e à resolução da CIB.", "disp_cib": "P10297_10",
    },
    "rp6_pap": {
        "nome": "Emenda individual (RP 6) — incremento temporário PAP", "norma": "PRT10297", "exercicio": 2026,
        "componente": "PAP", "natureza": "custeio", "plano": "Plano de trabalho",
        "dispositivos": ["P10297_6", "P10297_7", "P10297_10", "P10297_13", "P10297_17", "P10297_19", "P10297_21",
                         "P10297_93", "P10297_94", "P10297_97", "P10297_98"],
        "obrigatorios": {"objeto", "justificativa", "aplicacao_despesas", "estabelecimentos", "vinculo_pms", "vinculo_pas"},
        "finalidades": [], "disp_limite": "P10297_17", "disp_plano": "P10297_7",
        "vedacoes": [("capital", "Despesas de capital em recurso de GND 3", "P10297_21"),
                     ("pessoal", "Pessoal da saúde, encargos e vantagens", "P10297_93")],
        "permitidas": "Custeio dos serviços da Atenção Primária para cumprimento de metas.",
        "documentos": _docs((_DOC_PLANO, "P10297_7"), (_DOC_CIR, "P10297_10"), (_DOC_CIB, "P10297_10")),
        "requisitos": [], "cib": "Execução financeira condicionada à CIR e à resolução da CIB.", "disp_cib": "P10297_10",
    },
    "rp6_investimento": {
        "nome": "Emenda individual (RP 6) — investimento (obra, equipamento, veículo)", "norma": "PRT10297",
        "exercicio": 2026, "componente": None, "natureza": "investimento", "plano": "Plano de trabalho",
        "dispositivos": ["P10297_6", "P10297_7", "P10297_8_P2", "P10297_10", "P10297_13", "P10297_33", "P10297_35",
                         "P10297_93", "P10297_97", "P10297_98"],
        "obrigatorios": {"objeto", "justificativa", "aplicacao_despesas", "estabelecimentos", "vinculo_pms", "vinculo_pas"},
        "finalidades": [], "disp_plano": "P10297_7",
        "vedacoes": [("pessoal", "Pessoal da saúde, encargos e vantagens", "P10297_93")],
        "permitidas": "Objetos dos arts. 33 (APS) e 35 (atenção especializada); itens conforme RENEM/SIGEM.",
        "documentos": _docs((_DOC_PLANO, "P10297_7"), (_DOC_CIR, "P10297_10"), (_DOC_CIB, "P10297_10")),
        "requisitos": [], "cib": "Execução financeira condicionada à CIR e à resolução da CIB.", "disp_cib": "P10297_10",
        "observacao": "Obras seguem também a PRC 6/2017, Título IX, e o SISMOB; confirme os anexos do objeto na cartilha "
                      "PLOA 2026 do FNS.",
    },
    "coletiva_mac": {
        "nome": "Emenda de bancada/comissão (RP 7/RP 8) — custeio MAC", "norma": "PRT8283", "exercicio": 2026,
        "componente": "MAC", "natureza": "custeio", "plano": "Plano de trabalho",
        "dispositivos": ["P8283_7", "P8283_8_P1", "P8283_8_P2", "P8283_8_P5", "P8283_8A", "P8283_20_28", "P8283_31",
                         "P8283_35", "P8283_37", "P8283_38", "P8283_40B"],
        "obrigatorios": {"objeto", "justificativa", "aplicacao_despesas", "estabelecimentos", "vinculo_pms", "vinculo_pas"},
        "finalidades": [], "disp_limite": "P8283_31", "disp_plano": "P8283_8_P1",
        "vedacoes": [("capital", "Despesas de capital em recurso de custeio", "P8283_31")],
        "permitidas": "Ações do rol dos arts. 13/18 (bancada) ou 22/27 (comissão); pessoal ativo só nas condições do art. 40-B.",
        "documentos": _docs((_DOC_PLANO, "P8283_8_P1"), (_DOC_CIR, "P8283_8_P5"), (_DOC_CIB, "P8283_8_P5")),
        "requisitos": [], "cib": "Execução financeira condicionada à CIR e à resolução da CIB.", "disp_cib": "P8283_8_P5",
    },
    "coletiva_investimento": {
        "nome": "Emenda de bancada/comissão (RP 7/RP 8) — investimento", "norma": "PRT8283", "exercicio": 2026,
        "componente": None, "natureza": "investimento", "plano": "Plano de trabalho",
        "dispositivos": ["P8283_7", "P8283_8_P1", "P8283_8_P3", "P8283_8_P5", "P8283_8A", "P8283_20_28", "P8283_37",
                         "P8283_38"],
        "obrigatorios": {"objeto", "justificativa", "aplicacao_despesas", "estabelecimentos", "vinculo_pms", "vinculo_pas"},
        "finalidades": [], "disp_plano": "P8283_8_P1", "vedacoes": [],
        "permitidas": "Investimentos do rol da portaria; itens conforme RENEM/SIGEM.",
        "documentos": _docs((_DOC_PLANO, "P8283_8_P1"), (_DOC_CIR, "P8283_8_P5"), (_DOC_CIB, "P8283_8_P5")),
        "requisitos": [], "cib": "Execução financeira condicionada à CIR e à resolução da CIB.", "disp_cib": "P8283_8_P5",
    },
}
REGRAS["coletiva_pap"] = {
    **REGRAS["coletiva_mac"], "nome": "Emenda de bancada/comissão (RP 7/RP 8) — custeio PAP", "componente": "PAP",
    "dispositivos": ["P8283_7", "P8283_8_P1", "P8283_8_P5", "P8283_8A", "P8283_20_28", "P8283_30", "P8283_35", "P8283_37",
                     "P8283_38", "P8283_40B"],
    "disp_limite": "P8283_30", "vedacoes": [("capital", "Despesas de capital em recurso de custeio", "P8283_30")],
}

SEM_REGRA = {
    "nome": "Sem norma conferida para esta modalidade/exercício", "norma": None, "exercicio": None, "componente": None,
    "natureza": None, "plano": "Plano de trabalho", "dispositivos": [], "finalidades": [], "vedacoes": [],
    "obrigatorios": {"objeto", "justificativa", "vinculo_pms", "vinculo_pas"}, "documentos": [], "requisitos": [],
    "cib": None, "permitidas": None,
}


def identificar_regra(*, modalidade: str | None, componente: str | None, financiamento: str | None,
                      exercicio: int | None, textos: str) -> tuple[str, str]:
    """→ (chave da regra ou "sem_regra", motivo). Só aplica regra do mesmo exercício da norma."""
    t = N.normalizar(textos).lower()
    comp = (componente or "").upper()
    if comp not in ("PAP", "MAC"):
        comp = "MAC" if re.search(r"\bmac\b|media e alta|especializada", t) else \
            "PAP" if re.search(r"\bpap\b|\baps\b|atencao primaria|atencao basica", t) else ""
    invest = "invest" in N.normalizar(financiamento).lower() or bool(
        re.search(r"equipamento|construcao|ampliacao|reforma|veiculo|ambulancia|obra|estruturacao", t)
        and "custeio" not in t and "incremento" not in t)
    chave = None
    if modalidade == "programa":
        if comp and not invest and "suplementar" in t:
            chave = f"suplementar_{comp.lower()}"
    elif modalidade == "rp6":
        chave = "rp6_investimento" if invest else f"rp6_{comp.lower()}" if comp else None
    elif modalidade in ("rp7", "rp8"):
        chave = "coletiva_investimento" if invest else f"coletiva_{comp.lower()}" if comp else None
    if chave is None or chave not in REGRAS:
        return "sem_regra", ("A modalidade, o componente ou o objeto desta proposta não tem norma conferida na base. "
                             "Classifique a proposta ou inclua a norma antes de fundamentar.")
    if exercicio != REGRAS[chave]["exercicio"]:
        return "sem_regra", (f"A norma conferida ({N.NORMAS[REGRAS[chave]['norma']]['nome']}) vale para "
                             f"{REGRAS[chave]['exercicio']}; a proposta é de {exercicio or 'exercício não informado'}. "
                             "Regras de um exercício não são aplicadas a outro.")
    return chave, REGRAS[chave]["nome"]


def regra(chave: str) -> dict:
    return REGRAS.get(chave, SEM_REGRA)


def citar(chave: str) -> dict:
    c = N.citar(chave)
    n = N.NORMAS[N.DISPOSITIVOS[chave]["norma"]]
    return {**c, "redacao": N.DISPOSITIVOS[chave]["redacao"], "url": n["url"], "url_dou": n.get("url_dou")}
