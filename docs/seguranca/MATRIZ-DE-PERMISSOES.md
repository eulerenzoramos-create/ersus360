# Matriz de permissões conferida no servidor

Fonte da verdade: `backend/tenancy/permissoes.py`, aplicada pelo guard a toda rota `/api/*` e `/ws/*`. Este documento acompanha o
código: mudou lá, muda aqui. O administrador-geral não passa por esta matriz, e seu acesso a um município fica registrado.

| Área | Quem lê | Quem altera |
|---|---|---|
| Folha de pagamento | administrador, gestor, financeiro, contabilidade, prefeito, auditoria | administrador, gestor, financeiro, contabilidade |
| Contas bancárias, execução e repasses FNS | os da folha e planejamento | administrador, gestor, financeiro, contabilidade |
| InvestSUS | os da folha e planejamento | administrador, gestor, financeiro, contabilidade, planejamento, prefeito |
| Convênios, cronogramas, portarias, e-mail diário | todos do município | administrador, gestor, financeiro, contabilidade, planejamento |
| FNS | todos do município | administrador, gestor, financeiro, contabilidade |
| Indicadores | todos do município | administrador, gestor, planejamento, coordenador |
| Cidadãos, visitas, mapas e localização dos ACS | administrador, gestor, coordenador, enfermeiro, médico, técnico da APS, ACS, auditoria | os mesmos, menos auditoria |
| Integrações, sincronizações e rotinas (PEC, RNDS, LEDI, gateway, monitor, telessaúde, indicadores da APS) | todos do município | administrador, gestor |
| Usuários | regra da própria rota | administrador; senha ou e-mail de quem acessa outro município, só o administrador-geral |
| Exclusão de documento | — | quem enviou, gestor ou administrador |
| Demais módulos | todos do município, salvo regra da própria rota | todos, menos os perfis de consulta |

**Perfis só de consulta** (consulta, conselho e auditoria) não alteram nada, exceto onde a própria rota decide
(ação do PMS Vivo atribuída à pessoa) e em pedidos que apenas geram relatório ou análise.

## O que ainda não existe
Os 20 perfis pedidos no programa não estão todos criados, e ainda não há regra por estabelecimento, equipe ou tipo de
informação, nem acesso excepcional temporário. São da Fase 4. Módulo novo sem linha própria cai em "Demais módulos":
por isso todo módulo com dado pessoal, de saúde ou financeiro precisa de uma regra explícita.
