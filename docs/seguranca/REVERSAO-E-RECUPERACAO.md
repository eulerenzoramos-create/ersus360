# Publicação, reversão e recuperação

## 1. O que esta entrega muda no banco
Só **cria** duas tabelas: `seg_sessao_revogada` e `seg_sessao_corte`. Nenhuma tabela ou coluna existente é alterada ou apagada, e a
versão anterior do sistema ignora as duas. Por isso, voltar atrás não exige mexer no banco.

## 2. Antes de publicar (com autorização)
1. No painel do administrador-geral, gerar um backup geral e conferir se aparece como verificado.
2. Anotar a implantação ativa na Railway e na Vercel (serão o ponto de retorno).
3. Publicar em horário de pouco uso. Backend e telas podem subir em qualquer ordem: a API ainda aceita a forma antiga de conexão dos alertas.

## 3. Conferir logo depois
- Entrar, sair e entrar de novo; abrir o painel, Contas Bancárias, Folha e PMS com um administrador.
- Entrar com um perfil de consulta: não pode abrir a Folha nem as Contas.
- Abrir `/docs` da API: deve dar "não encontrado".
- Rodar a atualização do SIAPS, FNS, e-Gestor e CNES: a conferência de certificado passou a valer.
- Na auditoria, ver se a origem do login é o endereço real da pessoa, e não um endereço interno da Railway. **Se todas as origens forem iguais, reverter**:
  o limite por origem poderia atrasar o login de todos.

## 4. Como voltar atrás
| Situação | O que fazer |
|---|---|
| Falha nas telas | Vercel: promover a implantação anterior |
| Falha na API | Railway: reimplantar a versão anterior anotada |
| Reversão definitiva | GitHub: "Revert" do PR, por um novo PR |

Quem trocar a senha durante o uso da nova versão continua com a senha nova. Sessões encerradas voltariam a valer até vencer (no máximo 8 horas).
Pessoas de um perfil que perderem um acesso legítimo: ajustar `backend/tenancy/permissoes.py`, sem reverter tudo.

A situação dos backups e as metas de recuperação estão no diagnóstico, de acesso restrito.
