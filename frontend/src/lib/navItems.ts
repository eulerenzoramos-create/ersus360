/**
 * Cadastro único de navegação — ERSUS 360
 * Todas as rotas, categorias, palavras-chave e permissões em um único lugar.
 * NÃO editar rotas em App.tsx — alterar somente aqui.
 */
import type { LucideIcon } from "lucide-react";

// ── Perfis que podem acessar módulos financeiros
export const ROLES_FIN  = ["administrador_geral","superadmin","admin","gestor","financeiro","contabilidade","prefeito"];
export const ROLES_RH   = ["administrador_geral","superadmin","admin","gestor"];
export const ROLES_USR  = ["administrador_geral","superadmin","admin"];
// Dado nominal de cidadão ou de visita — igual a _NOMINAL em backend/tenancy/permissoes.py
export const ROLES_NOMINAL = ["administrador_geral","superadmin","admin","gestor","coordenador","enfermeiro","medico","tecnico_aps","acs","auditoria"];
export const ROLES_AUD  = ["administrador_geral","superadmin","admin","gestor","auditoria"];

export interface NavItem {
  id: string;
  title: string;
  shortTitle?: string;
  description: string;
  route: string;
  category: string;          // módulo do ERSUS360 2.0 (ver MODULOS)
  subcategory?: string;      // grupo dentro do módulo
  semDados?: boolean;        // tela cuja API só responde "não disponível": fica fora do menu e da busca,
                             // mas a rota continua funcionando. Para voltar ao menu, basta remover a marca.
  iconName: string;          // nome do ícone lucide — mapeado no Sidebar
  keywords: string[];
  roles?: string[];          // undefined = qualquer perfil autenticado
  order: number;
  isNew?: boolean;
  highlight?: boolean;
  altRoute?: string;         // rota alternativa legada
  parent?: string;           // id do painel principal: a tela vira subaba dele e sai da lista do menu
  tabOrder?: number;         // ordem da subaba dentro do painel principal
}

// ── Ícone temporário — preenchido em runtime pelo Sidebar
export type NavItemWithIcon = NavItem & { Icon: LucideIcon };

// ============================================================
// Catálogo completo
// ============================================================
export const NAV_ITEMS: NavItem[] = [

  // ══════════ Inteligência / Academia (novos atalhos para telas existentes) ══════════
  { id:"radar-aps",           category:"Inteligência", subcategory:"Comparação entre municípios", order:149, iconName:"BarChart3", isNew:true, highlight:true,
    title:"Radar APS", route:"/radar-aps",
    description:"Ranking, mapa e evolução dos municípios do Amazonas pelos resultados públicos da Atenção Primária (SIAPS)",
    keywords:["radar","ranking","comparação","municípios","amazonas","posição","índice","desempenho","siaps","vínculo","qualidade","saúde bucal","emulti","mapa"] },

  { id:"ia-gestora",          category:"Inteligência", subcategory:"Assistente de IA", order:150, iconName:"Bot",
    title:"Assistente de IA (IA Gestora)", shortTitle:"Assistente de IA", route:"/ia",
    description:"Assistente de IA para perguntas sobre gestão, financiamento e indicadores do município",
    keywords:["ia","inteligência artificial","assistente","chat","pergunta","gestora","claude"] },

  { id:"matriz-normativa-aps", category:"Inteligência", subcategory:"Legislação", order:151, iconName:"BookOpen",
    title:"Matriz Normativa APS", route:"/matriz-normativa-aps",
    description:"Normas de composição e financiamento por tipo de equipe (eSF, eAP, eSB, eSFR, eMulti), com fonte e vigência",
    keywords:["norma","portaria","legislação","composição","equipe","esf","eap","esb","esfr","ribeirinha","emulti","financiamento","vigência"] },

  { id:"academia",            category:"Academia", order:160, iconName:"School", isNew:true,
    title:"Academia ERSUS360", shortTitle:"Academia", route:"/academia",
    description:"Capacitação em gestão do SUS: trilhas, UBS Escola e materiais de treinamento (em construção)",
    keywords:["academia","capacitação","treinamento","curso","trilha","ubs escola","formação","educação permanente"] },

  // ══════════ Financiamento ══════════
  { id:"siaps",               category:"Gestão", subcategory:"Financiamento", order:101, iconName:"Globe",
    title:"eGestor / SIAPS", shortTitle:"eGestor", route:"/siaps",
    description:"eGestor APS — SIAPS — financiamento federal da Atenção Primária por competência",
    keywords:["egestor","siaps","aps","financiamento","competência","parcela","equipe","esf","eap","saúde bucal","nasf","emulti","acs","cofinanciamento","federal"] },

  { id:"repasses-aps",        category:"Gestão", subcategory:"Financiamento", order:102, iconName:"TrendingUp", highlight:true,
    title:"Controle Financeiro FNS", shortTitle:"Controle Financeiro FNS", route:"/repasses-aps-apui", roles:ROLES_FIN,
    description:"Transferências mensais do FNS para APS — Apuí/AM — OBs, portarias e contas bancárias",
    keywords:["repasse","fns","fundo nacional saúde","transferência","ordem bancária","ob","portaria","conta","agência","banco","fundo a fundo","apuí","recurso","parcela","mensal","aps","financeiro","cofinanciamento"] },

  { id:"portarias-fns",       category:"Inteligência", subcategory:"Legislação", order:103, iconName:"FileText",
    title:"Portarias FNS", route:"/portarias", roles:ROLES_FIN,
    description:"Portarias ministeriais que regulamentam transferências do FNS",
    keywords:["portaria","fns","ministerial","regulamentação","norma","legislação","número portaria"] },

  { id:"investsus",           category:"Gestão", subcategory:"Financiamento", order:104, iconName:"TrendingUp",
    title:"InvestSUS — Propostas/Execução", shortTitle:"InvestSUS", route:"/investsus", roles:ROLES_FIN,
    description:"Propostas, emendas e execução financeira via InvestSUS (Ministério da Saúde)",
    keywords:["investsus","proposta","emenda","execução","ministério saúde","ms","convênio","instrumento","parlamentar","recurso","indicado","aprovado","pago"] },

  { id:"folha-pagamento",     category:"Gestão", subcategory:"Financiamento", order:108, iconName:"DollarSign",
    title:"Folha de Pagamento", route:"/folha-pagamento", roles:ROLES_FIN,
    description:"Gestão da folha de pagamento do setor saúde",
    keywords:["folha","pagamento","salário","remuneração","proventos","desconto","contracheque"] },

  // ══════════ Gestão e Qualidade ══════════
  { id:"inconsistencias",     category:"Diagnóstico", order:201, iconName:"AlertTriangle", highlight:true,
    title:"Central de Inconsistências", route:"/inconsistencias",
    description:"Alertas de divergências, erros, riscos e pendências que podem causar perda de recursos",
    keywords:["inconsistência","erro","divergência","alerta","pendência","risco","perda recurso","rejeição","auditoria","divergência","validação","conformidade","irregularidade"] },

  { id:"pec-inconsistencias", category:"Diagnóstico", order:202, iconName:"AlertTriangle", isNew:true,
    title:"Inconsistências de envio do PEC", shortTitle:"Inconsistências PEC", route:"/pec-inconsistencias",
    description:"Relatório de inconsistências do recebimento de fichas no e-SUS PEC (CDS, aplicativos e sistemas de terceiros), por tipo de ficha, unidade e erro",
    keywords:["pec","esus","e-sus","inconsistência","inconsistencias","envio","recebimento","lote","ficha","cds","ledi","validação","rejeitada","inválido","incompleto","integração"] },

  { id:"diagnostico-situacional", category:"Diagnóstico", order:203, iconName:"ClipboardCheck", isNew:true, highlight:true,
    title:"Diagnóstico Situacional da Saúde Municipal", shortTitle:"Diagnóstico Situacional", route:"/diagnostico-situacional",
    description:"Checklist das 9 áreas da gestão municipal com fonte, evidência e validação técnica; painel executivo, relatório PDF, plano de ação 5W2H e comparação entre períodos",
    keywords:["diagnóstico","situacional","checklist","gestão","pms","pas","rdqa","rag","conselho","5w2h","plano de ação","validação","relatório executivo","prioridades"] },

  { id:"pms-vivo", category:"Planos de Ação", order:204, iconName:"Target", isNew:true, highlight:true,
    title:"PMS Vivo — Gestão, Execução e Resultados", shortTitle:"PMS Vivo", route:"/pms-vivo",
    description:"Plano Municipal de Saúde como ferramenta de gestão: PMS com versões, PAS, Minhas Ações, execução validada e evidências",
    keywords:["pms","plano municipal de saúde","pas","programação anual","metas","ações","minhas ações","execução","validação","responsável","planejamento","dgmp"] },

  { id:"relatorios",          category:"Diagnóstico", order:205, iconName:"FileText",
    title:"Relatórios", route:"/relatorios",
    description:"Central de relatórios consolidados do sistema de saúde municipal",
    keywords:["relatório","central","consolidado","saúde","dados","exportar","impressão","pdf"] },

  // ══════════ Atenção Primária e ACS ══════════
  // ACS
  { id:"projeto-ribeirinha",  category:"Gestão", subcategory:"Atenção Primária e ACS", order:300, iconName:"Map", isNew:true,
    title:"Projeto da equipe ribeirinha", shortTitle:"Projeto ribeirinha", route:"/projeto-ribeirinha",
    description:"Projeto de credenciamento da eSFR pelas normas vigentes, com mapa das comunidades e da área coberta",
    keywords:["ribeirinha","esfr","projeto","credenciamento","mapa","comunidades","território","embarcação","unidade de apoio","gps","kml"] },

  { id:"acs-painel",          category:"Gestão", subcategory:"Atenção Primária e ACS", order:301, iconName:"BarChart3",
    title:"Painel do ACS", route:"/acs/painel",
    description:"Painel de monitoramento dos Agentes Comunitários de Saúde em tempo real",
    keywords:["acs","agente comunitário","saúde","painel","monitoramento","visita","esus pec","microárea"] },

  { id:"acs-cadastros",       category:"Gestão", subcategory:"Atenção Primária e ACS", order:302, iconName:"Users",
    title:"Cadastros do Cidadão", route:"/acs/cadastros-cid", roles:ROLES_NOMINAL,
    description:"Fichas de cadastro individual dos cidadãos cadastrados pelos ACS",
    keywords:["acs","cadastro","cidadão","individual","ficha","esus","cns","cpf"] },

  { id:"acs-visitas",         parent:"acs-painel", tabOrder:3, category:"Gestão", subcategory:"Atenção Primária e ACS", order:303, iconName:"MapPin",
    title:"Visitas Domiciliares", route:"/acs/visitas-cidadao", roles:ROLES_NOMINAL,
    description:"Registro e acompanhamento de visitas domiciliares dos ACS",
    keywords:["acs","visita","domiciliar","domicílio","registro","esus","agente"] },

  { id:"acs-mapa",            parent:"acs-painel", tabOrder:1, category:"Gestão", subcategory:"Atenção Primária e ACS", order:304, iconName:"Map",
    title:"Mapa de Visitas ACS", route:"/acs/mapa-visitas", roles:ROLES_NOMINAL,
    description:"Mapa georreferenciado de visitas domiciliares dos ACS",
    keywords:["acs","mapa","visita","georreferenciado","microárea","território"] },

  { id:"acs-registrar",       parent:"acs-painel", tabOrder:2, category:"Gestão", subcategory:"Atenção Primária e ACS", order:305, iconName:"ClipboardCheck",
    title:"Registrar Visita ACS", route:"/acs/registrar-visita", roles:ROLES_NOMINAL,
    description:"Formulário de registro de visita domiciliar pelo ACS",
    keywords:["acs","registrar","visita","formulário","domiciliar","novo registro"] },

  // Equipes e Indicadores
  { id:"indicadores-equipe",  category:"Diagnóstico", subcategory:"Equipes e Indicadores", order:306, iconName:"Users", isNew:true, highlight:true,
    title:"Indicadores por Equipe", shortTitle:"Indicadores por Equipe", route:"/indicadores-equipe",
    description:"Resultado oficial de cada equipe (INE) por indicador, meta, GAP, evolução e atenção necessária",
    keywords:["indicador","equipe","ine","meta","gap","esf","esfr","esb","emulti","qualidade","vínculo","resultado","atenção"] },

  { id:"cnes-xml",            category:"Diagnóstico", subcategory:"Equipes e Indicadores", order:307, iconName:"ClipboardCheck", isNew:true,
    title:"Equipes do CNES (XML SISAB)", shortTitle:"Equipes CNES", route:"/cnes-xml",
    description:"Importa o XML-CNES do SISAB e confere a composição mínima das equipes (eSF, eSB, eMulti)",
    keywords:["cnes","xml","sisab","equipe","ine","lotação","composição","acs","esf","esb","emulti","ribeirinha","scnes","importar"] },

  { id:"siaps-relatorios",    category:"Diagnóstico", subcategory:"Equipes e Indicadores", order:308, iconName:"BarChart3", isNew:true,
    title:"Relatórios do SIAPS (importação)", shortTitle:"Relatórios SIAPS", route:"/siaps-relatorios",
    description:"Importa os relatórios de Vínculo (CVAT) e Qualidade baixados no SIAPS, incluindo eSFR",
    keywords:["siaps","cvat","vínculo","qualidade","mais acesso","esfr","ribeirinha","relatório","importar","csv","pontuação"] },

  { id:"score-risco-esf",     category:"Diagnóstico", subcategory:"Equipes e Indicadores", order:309, iconName:"ShieldAlert",
    title:"Score de Risco ESF", route:"/score-risco-esf",
    description:"Score de risco por Equipe de Saúde da Família — priorização de correções",
    keywords:["score","risco","esf","equipe","priorização","inconsistência","alerta","vulnerabilidade"] },

  // ══════════ Vigilância em Saúde ══════════
  { id:"vigilancia-painel",   category:"Gestão", subcategory:"Vigilância em Saúde", order:401, iconName:"Activity", isNew:true, highlight:true,
    title:"Painel de Vigilância (FVS-AM)", shortTitle:"Painel de Vigilância", route:"/vigilancia-saude",
    description:"Painel executivo com os dados públicos da FVS-RCP/AM: alertas, mapa do Amazonas, comparativo, PQA-VS, relatórios e Agente IA",
    keywords:["fvs","vigilância","painel","mapa","amazonas","alerta","pqa-vs","relatório","ia","epidemiológico","municípios"] },

  // Doenças e Agravos
  { id:"epidemiologia",       parent:"vigilancia-painel", tabOrder:4, category:"Gestão", subcategory:"Vigilância em Saúde", order:402, iconName:"Activity",
    title:"Epidemiologia / SINAN", route:"/epidemiologia",
    description:"Vigilância epidemiológica — SINAN — Sistema de Informação de Agravos de Notificação",
    keywords:["epidemiologia","sinan","agravo","notificação","surto","investigação","doenças","compulsória"] },

  { id:"monitor-epid",        category:"Gestão", subcategory:"Vigilância em Saúde", order:403, iconName:"Activity",
    title:"Monitor Epidemiológico", route:"/monitor-epidemiologico",
    description:"Painel em tempo real de monitoramento epidemiológico municipal",
    keywords:["monitor","epidemiológico","tempo real","vigilância","painel","surto","tendência"] },

  { id:"ist-hiv",             parent:"vigilancia-painel", tabOrder:5, category:"Gestão", subcategory:"Vigilância em Saúde", order:404, iconName:"ShieldCheck",
    title:"IST / HIV / Hepatites", route:"/ist-hiv",
    description:"Vigilância de Infecções Sexualmente Transmissíveis, HIV/AIDS e Hepatites Virais",
    keywords:["ist","hiv","aids","hepatites","sexualmente transmissíveis","sifilis","gonorréia","prevenção"] },

  { id:"tb-hanseniase",       category:"Gestão", subcategory:"Vigilância em Saúde", order:405, iconName:"ShieldCheck",
    title:"TB / Hanseníase", route:"/tb-hanseniase",
    description:"Vigilância e controle da Tuberculose e Hanseníase",
    keywords:["tb","tuberculose","hanseníase","lepra","controle","tratamento","dots","pauci","multi"] },

  { id:"arboviroses",         parent:"vigilancia-painel", tabOrder:1, category:"Gestão", subcategory:"Vigilância em Saúde", order:406, iconName:"Bug",
    title:"Arboviroses / Dengue", route:"/arboviroses",
    description:"Vigilância de arboviroses — Dengue, Chikungunya e Zika",
    keywords:["dengue","chikungunya","zika","arbovirose","aedes","mosquito","vetor","febre"] },

  { id:"malaria",             parent:"vigilancia-painel", tabOrder:6, category:"Gestão", subcategory:"Vigilância em Saúde", order:407, iconName:"Bug",
    title:"Malária / Endemias", route:"/malaria-apui",
    description:"Vigilância e controle da Malária e doenças endêmicas em Apuí",
    keywords:["malária","endemia","plasmodium","ivp","api","notificação","amazônia","apuí"] },

  { id:"vetores",             parent:"vigilancia-painel", tabOrder:3, category:"Gestão", subcategory:"Vigilância em Saúde", order:408, iconName:"Bug",
    title:"Controle de Vetores", route:"/vetores",
    description:"Controle de vetores e animais peçonhentos",
    keywords:["vetor","controle","mosquito","borrifação","lw","larval","roedor","animal peçonhento"] },

  { id:"zoonoses",            category:"Gestão", subcategory:"Vigilância em Saúde", order:409, iconName:"Bug",
    title:"Zoonoses", route:"/zoonoses-apui",
    description:"Vigilância de zoonoses e doenças transmitidas por animais",
    keywords:["zoonose","animal","raiva","leptospirose","brucelose","leishmaniose","transmissível"] },

  { id:"cancer-rastreio",     category:"Gestão", subcategory:"Vigilância em Saúde", order:410, iconName:"Activity",
    title:"Rastreio de Câncer", route:"/cancer-rastreio",
    description:"Rastreamento de câncer de mama e colo de útero na atenção primária",
    keywords:["câncer","rastreio","mama","colo útero","citopatológico","mamografia","prevenção","inca"] },

  // Imunização e Sistemas
  { id:"vacinas",             category:"Gestão", subcategory:"Vigilância em Saúde", order:411, iconName:"Syringe",
    title:"Sala de Vacinas / SIPNI", shortTitle:"Vacinas / SIPNI", route:"/sala-vacinas",
    description:"Sala de Vacinas — cobertura vacinal e SIPNI — Sistema de Informações do Programa Nacional de Imunizações",
    keywords:["vacinas","sipni","vacinação","imunização","sala","cobertura","imuno","esquema","campanha","influenza","covid","polio"] },

  { id:"sim-sinasc",          category:"Gestão", subcategory:"Vigilância em Saúde", order:412, iconName:"FileText",
    title:"SIM / SINASC", route:"/sim-sinasc",
    description:"Sistema de Informações sobre Mortalidade e Sistema de Informações de Nascidos Vivos",
    keywords:["sim","sinasc","mortalidade","óbito","nascidos vivos","declaração","do","dn","dnv"] },

  { id:"sisvan",              category:"Gestão", subcategory:"Vigilância em Saúde", order:413, iconName:"ShoppingBag",
    title:"SISVAN / Nutrição", shortTitle:"SISVAN", route:"/sisvan",
    description:"Sistema de Vigilância Alimentar e Nutricional — SISVAN",
    keywords:["sisvan","nutrição","alimentar","vigilância","imc","peso","altura","anemia","desnutrição","obesidade"] },

  // Sanitária e Ambiental
  { id:"visa",                category:"Gestão", subcategory:"Vigilância em Saúde", order:414, iconName:"Shield",
    title:"VISA / Vigilância Sanitária", shortTitle:"Vigilância Sanitária", route:"/visa",
    description:"Vigilância Sanitária — inspeção, licenciamento e controle de riscos sanitários",
    keywords:["visa","vigilância sanitária","inspeção","licenciamento","sanitária","alimento","medicamento","estabelecimento","auto de infração","vig sanit"] },

  { id:"ccih",                parent:"vigilancia-painel", tabOrder:2, category:"Gestão", subcategory:"Vigilância em Saúde", order:415, iconName:"Shield",
    title:"CCIH / Infecções", shortTitle:"CCIH", route:"/ccih",
    description:"Comissão de Controle de Infecção Hospitalar — IRAS",
    keywords:["ccih","iras","infecção","hospitalar","controle","resistência","bacteremia","sepse"] },

  { id:"vigiagua",            category:"Gestão", subcategory:"Vigilância em Saúde", order:416, iconName:"Droplets",
    title:"VigiÁgua", route:"/vigiagua",
    description:"Vigilância da qualidade da água para consumo humano — VigiÁgua",
    keywords:["vigiágua","água","qualidade","consumo","potabilidade","cloro","turbidez","fluoreto"] },

  // ══════════ Atenção Especializada e Regulação ══════════
  // Urgência e Hospitalar
  { id:"urgencia",            semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:501, iconName:"Activity",
    title:"Urgência / Emergência", route:"/urgencia-emergencia-apui",
    description:"Serviço de Urgência e Emergência — UPA e pronto-atendimento",
    keywords:["urgência","emergência","upa","pronto atendimento","pa","hospital","plantão","samu"] },

  { id:"samu",                semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:502, iconName:"Radio",
    title:"SAMU 192", route:"/samu",
    description:"Serviço de Atendimento Móvel de Urgência — SAMU 192",
    keywords:["samu","192","móvel","urgência","ambulância","remoção","atendimento","pré-hospitalar"] },

  { id:"leitos",              semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:503, iconName:"Building2",
    title:"Gestão de Leitos", route:"/gestao-leitos-apui",
    description:"Monitoramento e gestão de leitos hospitalares SUS",
    keywords:["leitos","hospitalar","internação","ocupação","disponibilidade","UTI","enfermaria","regulação"] },

  { id:"hemoterapia",         semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:504, iconName:"Droplets",
    title:"Hemoterapia / BLH", route:"/hemoterapia",
    description:"Serviços de hemoterapia e Banco de Leite Humano",
    keywords:["hemoterapia","sangue","transfusão","banco","leite","humano","blh","hemocentro","doação"] },

  { id:"seguranca-paciente",  semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:505, iconName:"Shield",
    title:"Segurança do Paciente", route:"/seguranca-paciente-apui",
    description:"Programa de Segurança do Paciente — notificações e incidentes hospitalares",
    keywords:["segurança","paciente","incidente","notificação","evento adverso","hospital","psp","vigipós"] },

  // Regulação e Acesso
  { id:"especializada",       semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:506, iconName:"Stethoscope",
    title:"Atenção Especializada", route:"/atencao-especializada",
    description:"Atenção ambulatorial especializada — consultas e procedimentos especializados",
    keywords:["especializada","ambulatorial","consulta","especialidade","referência","encaminhamento","mac"] },

  { id:"regulacao-acesso",    semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:507, iconName:"Network",
    title:"Regulação e Acesso", route:"/regulacao-acesso-apui",
    description:"Regulação do acesso a serviços especializados — central de regulação",
    keywords:["regulação","acesso","central","fila","espera","especialidade","consulta","encaminhamento"] },

  { id:"tfd",                 semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:508, iconName:"ArrowLeftRight",
    title:"TFD — Tratamento Fora do Dom.", shortTitle:"TFD", route:"/tfd-especialidades-apui",
    description:"Tratamento Fora do Domicílio — TFD — para procedimentos de alta complexidade",
    keywords:["tfd","tratamento fora","domicílio","deslocamento","diária","regulação","alta complexidade"] },

  { id:"transporte-sanitario",semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:509, iconName:"Truck",
    title:"Transporte Sanitário", route:"/transporte-sanitario",
    description:"Transporte sanitário de pacientes para serviços de saúde",
    keywords:["transporte","sanitário","paciente","ambulância","veículo","deslocamento","tfd","remoção"] },

  { id:"telessaude",          category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:510, iconName:"Monitor",
    title:"TeleSaúde", route:"/telessaude-apui",
    description:"Teleconsultas e telediagnóstico — TeleSaúde Brasil Redes",
    keywords:["telessaúde","teleconsulta","telediagnóstico","telecardio","telepatologia","digital","remoto"] },

  // Cuidado Continuado
  { id:"sad",                 semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:511, iconName:"Home",
    title:"Atenção Domiciliar (SAD)", shortTitle:"SAD", route:"/atencao-domiciliar",
    description:"Serviço de Atenção Domiciliar — SAD — cuidados em domicílio",
    keywords:["sad","domiciliar","atenção domiciliar","home care","internação domiciliar","cuidado","equipe"] },

  { id:"reabilitacao",        semDados:true, category:"Gestão", subcategory:"Atenção Especializada (MAC)", order:512, iconName:"Activity",
    title:"Reabilitação", route:"/reabilitacao-apui",
    description:"Serviço de reabilitação física, auditiva, intelectual e visual",
    keywords:["reabilitação","fisioterapia","fonoaudiologia","terapia ocupacional","deficiência","cir","caps"] },

  // ══════════ Sistemas e Integrações ══════════
  { id:"integracoes",         category:"Administração", subcategory:"Integrações", order:601, iconName:"Plug", highlight:true,
    title:"Painel de Integrações", shortTitle:"Integrações", route:"/integracoes",
    description:"Painel de status e configuração de integrações com sistemas externos",
    keywords:["integração","api","webhook","sistema","externo","rnds","esus","sisab","sinan","conectividade"] },

  { id:"gateway-rnds",        category:"Administração", subcategory:"Integrações", order:602, iconName:"Network",
    title:"Gateway RNDS · FHIR R4", route:"/gateway-rnds", roles:ROLES_AUD,
    description:"Gateway de integração com a Rede Nacional de Dados em Saúde — FHIR R4",
    keywords:["rnds","rede nacional","dados","saúde","fhir","r4","gateway","prontuário","interoperabilidade"] },

  { id:"integracao-pec",      category:"Administração", subcategory:"Integrações", order:603, iconName:"Plug",
    title:"Integração PEC e-SUS", route:"/integracao-pec", roles:ROLES_AUD,
    description:"Configuração da integração com o Prontuário Eletrônico do Cidadão — e-SUS PEC",
    keywords:["pec","esus","integração","prontuário","configuração","ledi","mivdt","graphql"] },

  { id:"pec-simulacao",       category:"Administração", subcategory:"Integrações", order:605, iconName:"FlaskConical", isNew:true,
    title:"Simulação com o PEC de treinamento", shortTitle:"Simulação PEC", route:"/pec-simulacao", roles:ROLES_AUD,
    description:"Atendimentos, visitas, procedimentos, vacinação e cadastros simulados no e-SUS PEC de treinamento, por equipe e CBO, e inconsistências de cadastro — dados fictícios",
    keywords:["pec","esus","e-sus","simulação","simular","treinamento","produção","atendimento","relatório","cadastro","inconsistência","cbo","equipe","teste"] },

  { id:"esus-pec-teste",      category:"Administração", subcategory:"Integrações", order:604, iconName:"FlaskConical", isNew:true,
    title:"e-SUS PEC — Servidor de Teste", shortTitle:"e-SUS PEC Teste", route:"/esus-pec-teste", roles:ROLES_AUD,
    description:"Versão de treinamento do e-SUS APS PEC, padrão do Ministério da Saúde (credenciada no DF, dados fictícios) — verifica se responde e abre no navegador",
    keywords:["pec","esus","e-sus","esus pec","esuspec","pec teste","esus pec teste","teste","homologação","treinamento","ambiente de teste","prontuário","ministério","df","distrito federal"] },

];

// ── Utilitários de busca ──────────────────────────────────────────────────────

/** Remove acentos e converte para minúsculas */
export function normalizeText(t: string): string {
  return t.toLowerCase()
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^\w\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

/** Subabas (telas-filhas) de um painel principal, na ordem das abas */
export function subabasDe(parentId: string): NavItem[] {
  return NAV_ITEMS
    .filter(i => i.parent === parentId)
    .sort((a, b) => (a.tabOrder ?? 0) - (b.tabOrder ?? 0));
}

/** Retorna true se o item passa no filtro de perfil */
export function itemAllowed(item: NavItem, perfil: string): boolean {
  if (!item.roles) return true;
  return item.roles.includes(perfil);
}

/** Score de relevância do item para a query (0 = não encontrado) */
export function scoreItem(item: NavItem, normQuery: string): number {
  if (!normQuery) return 1;
  const words = normQuery.split(" ").filter(Boolean);
  const text = normalizeText([
    item.title, item.shortTitle ?? "", item.description,
    item.category, item.subcategory ?? "", item.route,
    ...item.keywords,
  ].join(" "));

  let score = 0;
  for (const w of words) {
    if (!text.includes(w)) return 0; // all words must match
    if (normalizeText(item.title).includes(w)) score += 10;
    else if (normalizeText(item.category).includes(w)) score += 4;
    else if (normalizeText(item.description).includes(w)) score += 3;
    else score += 1;
  }
  return score;
}

/** Módulos do ERSUS360 2.0, na ordem de exibição do menu (cada item tem category = um destes) */
export const MODULOS = [
  "Gestão",
  "Academia",
  "Diagnóstico",
  "Inteligência",
  "Planos de Ação",
  "Administração",
] as const;

/** Chave de licenciamento de cada módulo (igual a backend/tenancy/modulos.py) */
export const MODULO_CHAVE: Record<string, string> = {
  "Gestão": "gestao",
  "Academia": "academia",
  "Diagnóstico": "diagnostico",
  "Inteligência": "inteligencia",
  "Planos de Ação": "planos_acao",
  "Administração": "administracao",
};

/**
 * Módulo contratado pelo município da sessão.
 * licenciados null/undefined = sem licenciamento configurado = tudo liberado.
 * Administração e o administrador-geral nunca são bloqueados.
 */
export function moduloLiberado(category: string, licenciados: string[] | null | undefined,
                               administradorGeral = false): boolean {
  if (administradorGeral || licenciados == null) return true;
  const chave = MODULO_CHAVE[category];
  if (!chave || chave === "administracao") return true;
  return licenciados.includes(chave);
}

/** Módulo (category) da tela, pelo cadastro do menu; null se a tela não está no menu */
export function moduloDaPagina(pathname: string): string | null {
  const item = NAV_ITEMS
    .filter(i => pathname === i.route || (i.route !== "/" && pathname.startsWith(i.route + "/")))
    .sort((a, b) => b.route.length - a.route.length)[0];
  return item ? item.category : null;
}

/** Mantido com o nome antigo: o menu agrupa os itens por módulo */
export const CATEGORIES = MODULOS;

/** Item aparece no menu e na busca (telas sem dados ficam fora até terem fonte oficial) */
export function itemVisivel(item: NavItem): boolean {
  return !item.semDados;
}

export type Category = (typeof CATEGORIES)[number];
