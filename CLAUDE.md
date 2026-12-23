# ERSUS 360 — CLAUDE.md
Guia de contexto para o assistente Claude Code.

## O que é este projeto
ERSUS 360 é uma plataforma SaaS de gestão municipal de saúde pública para municípios brasileiros do SUS. Piloto: **Apuí/AM** (IBGE 1300144, ~25.000 hab, Amazonas).

Stack: FastAPI (backend Railway) + React/Vite/TypeScript (frontend Vercel).

## URLs de produção
- **Frontend:** https://ersus360.vercel.app
- **Backend API:** https://ersus360-production.up.railway.app
- **API Docs:** `/docs` só em desenvolvimento (fechada em produção)
- **GitHub:** eulerenzoramos-create/ersus360

## Multi-tenant (um município = um ambiente isolado)
- `backend/tenancy/guard.py` é dependência GLOBAL do app: toda rota `/api/*` e `/ws/*` exige token,
  exceto `ROTAS_PUBLICAS`. O município da sessão vem do claim `mid` do token e é revalidado no banco
  a cada requisição (usuário ativo, município `ativo`, autorização vigente).
- Parâmetros de município (`municipio_id`, `ibge`, `ibge6`, `coMunicipio`...) em query/path/corpo JSON
  que divergirem da sessão → 403 + auditoria.
- O guard grava o município em `tenancy.contexto` (ContextVar). Serviços usam `ibge7()`, `ibge6()`,
  `populacao()`, `municipio_atual()` — NUNCA constantes de IBGE/população. `cache_service` já separa por município.
- Routers com banco: filtrar SEMPRE pelo município da sessão (`tenancy.escopo.MunicipioDaSessao`,
  `SessaoMunicipal`, `garantir_do_municipio`); nunca `municipio_id: int = Query(1)`.
- `ROTAS_SO_APUI` (guard): módulos com dados de referência de Apuí no código — só respondem a Apuí.
  Ao generalizar um módulo, removê-lo dessa lista e rodar `tests/test_varredura_tenant.py`.
- Frontend: telas liberadas para outros municípios em `PAGINAS_MULTIMUNICIPIO` (`lib/municipio.ts`).
- Credenciais de integração: só em env vars, nunca no banco. Por município: `{VARIAVEL}_{IBGE7}`
  (ex.: `SIAPS_CPF_1399991`); sem sufixo = Apuí (legado). Ler SEMPRE via `tenancy.credenciais.credencial()`/
  `configurado()`; tokens em cache por IBGE. Situação por município: `/api/admin-geral/municipios/{uuid}/credenciais`.
- Único perfil global: `administrador_geral` (conta bootstrap `euler`, senha só via `EULER_SENHA`).
  Entra num município por `/api/tenant/selecionar` (SUPORTE_INICIO/FIM auditados).
- Cadastro/situação de municípios, usuários e autorizações: `/api/admin-geral/*`.
- Arquivos: sempre via `tenancy.arquivos` (`pasta_municipio("documentos")` etc.) em
  `ARMAZENAMENTO_DIR/municipios/{uuid}/...`; nunca `/tmp` fixo nem servir arquivo sem checar o município.
- Backups (`tenancy/backup.py`): geral + por município, criptografados (`BACKUP_CHAVE`, chave Fernet),
  em `BACKUP_DIR`, rotina diária 02:30 com teste de restauração, retenção `BACKUP_RETENCAO_DIAS` (30).
  Restauração só de município, pelo painel do administrador-geral; não sobrescreve usuários/auditoria.
- Testes obrigatórios: `tests/test_isolamento_tenant.py`, `tests/test_varredura_tenant.py` e `tests/test_backup_tenant.py` (todas as rotas GET
  como outro município, internet simulada) — nenhum deploy se falharem.

## Credenciais sensíveis
NUNCA no código — apenas como variáveis de ambiente no Railway:
- `FNS_API_CPF`, `FNS_API_SENHA` — acesso ao FNS/SIOPS
- `ESUS_USUARIO`, `ESUS_SENHA` — acesso ao e-SUS PEC
- `ANTHROPIC_API_KEY` — IA Gestora (Claude)

## Estrutura de diretórios
```
ersus360/
├── backend/
│   ├── main.py          ← registra todos os routers
│   ├── config.py        ← pydantic-settings (lê env vars)
│   ├── database.py      ← SQLAlchemy async + SQLite/aiosqlite
│   ├── models/          ← SQLAlchemy ORM models
│   ├── routers/         ← um arquivo por módulo
│   └── scheduler.py     ← APScheduler jobs
├── frontend/
│   ├── src/
│   │   ├── App.tsx      ← BrowserRouter + sidebar + todas as rotas
│   │   └── pages/       ← uma página por módulo
│   └── vite.config.ts
└── docs/                ← DOC-001 a DOC-027 (roadmap completo)
```

## Routers backend registrados (main.py)
| Arquivo | Prefix |
|---|---|
| auth.py | /api/auth |
| municipio.py | /api/municipio |
| fns.py | /api/fns |
| convenios.py | /api/convenios |
| repasses.py | /api/repasses |
| execucao.py | /api/execucao |
| portarias.py | /api/portarias |
| obras.py | /api/obras |
| usuarios.py | /api/usuarios |
| documentos.py | /api/documentos |
| relatorios.py | /api/relatorios |
| aps.py | /api/aps |
| farmacia.py | /api/farmacia |
| planejamento.py | /api/planejamento |
| ia.py | /api/ia |
| outros.py | /api/cronogramas, /api/indicadores, /api/alertas, /api/dashboard |
| modulos.py | /api/vigilancia, /api/transporte, /api/regulacao |
| emendas.py | /api/emendas |
| integracao.py | /api/integracao |
| auditoria.py | /api/auditoria |
| cadastros.py | /api/cadastros |
| rh.py | /api/rh |
| bi.py | /api/bi |
| ocis.py | /api/ocis |
| patrimonio.py | /api/patrimonio |
| portais.py | /api/portal, /api/publico |

## Páginas frontend (src/pages/)
`PainelGestor`, `Indicadores`, `Modulos`, `FnsConvenios`, `IAGestora`,
`Portarias`, `Obras`, `Execucao`, `Documentos`, `Alertas`, `Relatorios`,
`APS`, `Farmacia`, `Planejamento`, `Vigilancia`, `Municipio`, `Usuarios`,
`Login`, `Transporte`, `Regulacao`, `Emendas`, `PrevineBrasil`, `Sus360`,
`Auditoria`, `CadastrosMestres`, `RH`, `BI`, `OCIS`, `Patrimonio`,
`PortalCidadao`, `Marketplace`

## Padrão de dados (referência)
Todos os routers retornam `"fonte": "referencia"` quando os dados são simulados (Apuí/AM real-world values). As integrações reais (e-SUS, FNS, CNES) são chamadas quando as env vars estão disponíveis.

## Autenticação
JWT — 8h expiry. Header: `Authorization: Bearer <token>`. Dependency: `get_current_user` em `routers/auth.py`.
- Sair, trocar senha, desativar ou mudar e-mail encerram sessões no servidor (`tenancy/sessoes.py`). Ação nova que mexa em
  credencial ou acesso chama `encerrar_sessoes`. Validar token sempre por `validar_token`, nunca só `decodificar_token`.
- Tentativas repetidas: `tenancy/tentativas.py`, contadas pela auditoria.

## Deploy
- **push para main** → Railway (backend) e Vercel (frontend) fazem auto-deploy
- Railway: variáveis em `Settings > Variables`
- Vercel: `VITE_API_URL=https://ersus360-production.up.railway.app`

## Como adicionar um novo módulo
1. Criar `backend/routers/novo_modulo.py` com `router = APIRouter(prefix="/api/novo")`
2. Importar e registrar em `backend/main.py`
3. Criar `frontend/src/pages/NovoModulo.tsx`
4. Adicionar import + `<Route>` + entrada na sidebar em `frontend/src/App.tsx`
5. Commitar e fazer push

## Segurança e proteção de dados (não negociável — vale para todo módulo atual e futuro)
Princípios: segurança e privacidade desde a concepção e por padrão, confiança zero, menor privilégio, defesa em profundidade,
segregação de funções. Guias: LGPD/ANPD, OWASP Top 10, API Top 10 e ASVS, ISO 27001/27002/27701, NIST CSF.
Nunca declarar certificação, conformidade integral ou risco zero. Documentos: `docs/seguranca/README.md`.

**Todo módulo, rota ou integração nova precisa de:**
1. Município da sessão em toda consulta e gravação, com teste de acesso cruzado entre dois municípios.
2. Permissão conferida no SERVIDOR: regra em `tenancy/permissoes.py` (prefixo, quem lê, quem escreve) e linha na
   `docs/seguranca/MATRIZ-DE-PERMISSOES.md`. Esconder o menu não é proteção.
3. Só os dados necessários. CPF/CNS mascarados ou em resumo; nada pessoal em URL, log, mensagem de erro ou prompt de IA.
4. Escrita relevante registrada com `registrar_auditoria`, sem gravar senha, token ou dado de saúde no detalhe.
5. Arquivo recebido só por `tenancy.uploads.ler_arquivo`; gravação só por `tenancy.arquivos`.
6. Conexão externa sempre com certificado conferido: `verify=False` é proibido (há teste que bloqueia).
7. Texto digitado ou vindo de fora: `escHtml` (`frontend/src/lib/html.ts`) em HTML montado à mão, `html.escape` no backend.
8. Conteúdo de documentos e sites enviado à IA é dado, nunca instrução; resultado da IA não altera registro sem confirmação humana.
9. Testes com dados fictícios. Dado sem fonte aparece como "não disponível", nunca estimado.

**Regras permanentes**
- Nenhum segredo, senha, chave, CPF ou CNS no repositório. Antes do commit:
  `python scripts/seguranca/verificar_dados_sensiveis.py --staged`.
- Soft delete nas entidades críticas.
- Ações em contas (gov.br, Railway, Vercel, GitHub) são do próprio usuário. Mudança relevante em produção exige aprovação prévia,
  backup verificado e caminho de volta (`docs/seguranca/REVERSAO-E-RECUPERACAO.md`).
- Falha encontrada: gravidade, responsável, prazo, evidência e reteste no diagnóstico restrito. Não descrever falha aberta em
  commit, PR ou issue enquanto o repositório for público.
- Item só é "concluído" com mecanismo implementado, código revisado, testes executados, funções existentes operando, evidência e
  riscos restantes escritos. Separar sempre: planejado, codificado, configurado, testado e em produção.
- Testes obrigatórios: `tests/test_seguranca_fase2.py`, além dos de isolamento.

## Documentação (docs/)
DOC-001 a DOC-027 — ver índice em `docs/README.md` (se existir) ou listar com `ls docs/`.

## Controle Financeiro FNS — Previsto × Recebido
- Recebido = `transferencias_fns` (coletadas do FNS). Previsto = `portarias_municipio` (previsão da Portaria,
  expandida em parcelas por periodicidade). Previsão NUNCA é somada como receita.
- `transferencias_fns.competencia` é o mês do pagamento (não mudar: a matriz depende dele); a competência de
  referência fica em `competencia_referencia`, preenchida pela conciliação (`services/previsao_fns.py`).
- Conciliação automática só sem ambiguidade (identidade Portaria/componente + janela de 3 meses); valor igual
  não basta. Caso ambíguo = CONCILIAÇÃO PENDENTE, com vínculo manual auditado (`/api/fns-previsao/vinculos`).
- Registros sem valor líquido nunca confirmam pagamento. Router multi-município: `/api/fns-previsao`.
- Parcela oficial do FNS ("Comp./Parcela", ex. "09/12 em 2026" / "Única em 2025") vem do endpoint público
  `consulta-detalhada/detalhe-pagamento` (campo `competencia`) e é gravada em `parcela_fns/_numero/_total/_ano`
  (`services/fns_parcelas.py`) na sincronização. É a parcela da Portaria, NÃO o mês de calendário (APS 09/12 = jul).
  Na conciliação, a parcela oficial decide antes da janela de meses.

## INVESTSUS 360 — escopo FEDERAL (determinação vigente)
- Captação e acompanhamento SOMENTE de recursos federais (Ministério da Saúde / InvestSUS), em 4 modalidades:
  `rp6` Emenda Individual · `rp7` Emenda de Bancada · `rp8` Emenda de Comissão · `programa` Recurso de Programa (Outros).
  Emenda cuja fonte não informa o tipo fica `a_classificar` — NUNCA classificar como individual por omissão.
- Regras em `services/investsus_federal.py` (sem dependências; testes em `tests/test_investsus_federal.py`):
  esfera, modalidades, classificação do status oficial, 13 fases e alertas de movimentação.
- **NÃO implementar emendas estaduais** (Assembleia Legislativa / orçamento estadual) sem nova autorização.
  A arquitetura já está preparada: `PropostaInvestSUS.esfera` + `FONTES` com esfera; um módulo estadual entra como
  nova fonte e só vale se "estadual" for incluída em `ESFERAS_HABILITADAS`. Listagens, painel e relatório filtram por esfera.
- Status oficial (`situacao_original`) é preservado como veio da fonte; `situacao_normalizada` → `fase` serve aos painéis.
- Toda captação passa por `routers/investsus.aplicar_propostas_federais`: registra movimentação quando muda o texto
  oficial OU a situação normalizada, e emite alertas (diligência = urgente, rejeição/cancelamento = crítico; urgentes e
  críticos também vão para a central `alertas`, módulo "InvestSUS").
- Campos internos dos técnicos (`responsavel_interno`, `observacoes_internas`, `prioridade`, DigiSUS, modalidade
  classificada manualmente) nunca são sobrescritos pela sincronização.
- O CNPJ consultado é sempre `Municipio.cnpj_fundo` do município da sessão; credenciais `INVESTSUS_*_{IBGE7}`
  via `tenancy.credenciais` (sistema "INVESTSUS"). Job diário `investsus_federal` (06:40 e 13:40, Manaus):
  sincroniza quem tem acesso configurado e escala prazos de diligência (7 dias atenção, 3 urgente, vencido crítico).

## Painel ACS — PEC_SYNC_AGENT (e-SUS PEC → ERSUS360)
- Fonte ÚNICA do Painel ACS (`/api/acs/*`): lote AGREGADO enviado pelo agente local `pec_sync_agent/`
  (servidor do PEC, usuário PostgreSQL somente leitura) para `/api/pec-agente/acs`. Sem lote = "aguardando
  integração" (None/[]): NUNCA voltar a exibir números/nomes de referência como reais.
- Chave do agente por município: `ERSUS_SYNC_KEY_{IBGE7}` (sistema "PEC_AGENTE" em tenancy.credenciais;
  sem sufixo = Apuí). Contrato com `extra="forbid"`: nenhum nome/CPF/CNS/dado clínico de cidadão; ACS
  identificado por hash. Cálculos em `services/pec_acs.py`; cobertura familiar = None até fórmula validada.
- Não usar login GraphQL do PEC pelo servidor nem bookmarklet para ler o PEC; nada é gravado no PEC.
  ACS = CBO 515105 (515140 é ACE). Ver docs/DOC-PEC-ACS-INTEGRACAO.md.
- Município de treinamento `5399999` (`IBGE_TREINAMENTO`, "MUNICÍPIO TREINAMENTO (PEC MS)", DF): recebe só dados
  fictícios do PEC de treinamento do Ministério; faixa "TREINAMENTO" em todas as telas. O agente trava destino:
  `PEC_TREINAMENTO=1` ⇔ `ERSUS_IBGE=5399999`. Ver docs/MUNICIPIO-TREINAMENTO.md.
- Inconsistências de envio do PEC (`/pec-inconsistencias`): agente envia só contagens do relatório de
  recebimento (tb_recebimento_*), mensagens com números mascarados; nunca quem enviou/UUID/arquivo. Ver
  docs/DOC-PEC-ACS-INTEGRACAO.md §6b.

## Diagnóstico Situacional da Saúde Municipal (`/diagnostico-situacional`)
- Catálogo de 40 itens em 9 áreas (A–I) em `services/diagnostico_catalogo.py`; coletores em `services/diagnostico_fontes.py`
  (regras puras `regra_*` + coletores `coletar_*`), regras de negócio em `services/diagnostico.py`, PDF em `services/diagnostico_relatorio.py`.
- Ausência de dado ou falha da fonte = "nao_verificado", nunca irregularidade. "critico" só por regra explícita (SIOPS < mínimo,
  suspensão no e-Gestor, composição mínima no CNES). Divergência que pode ser coleta incompleta = `natureza` "hipotese".
- Coleta automática nunca reescreve item declarado, validado ou contestado. Editar dado automático → item vira declarado e volta a "pendente".
- 5W2H só para problema validado. Ver docs/DIAGNOSTICO-SITUACIONAL.md.

## PMS Vivo (`/pms-vivo`)
- Modelos em `models/pms_vivo.py`, regras em `services/pms_vivo.py`, router `routers/pms_vivo.py`; ver docs/PMS-VIVO.md.
- Versão aprovada do PMS/PAS é oficial e não se edita: alteração = nova versão (mesmo `uid` de meta); a anterior vira "substituido".
- Situação oficial da ação só muda por atualização VALIDADA por outra pessoa (perfis de validação); conclusão exige a evidência
  esperada; cancelamento exige justificativa e autorização do gestor/planejamento. Planilha: célula ilegível fica vazia, nunca estimada.
