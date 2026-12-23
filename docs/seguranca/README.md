# Segurança e proteção de dados do ERSUS360

Programa iniciado em 23/12/2026. Regras permanentes: seção "Segurança e proteção de dados" do [CLAUDE.md](../../CLAUDE.md).

| Documento | Conteúdo |
|---|---|
| [MATRIZ-DE-PERMISSOES.md](MATRIZ-DE-PERMISSOES.md) | O que cada perfil lê e altera, conferido no servidor |
| [REVERSAO-E-RECUPERACAO.md](REVERSAO-E-RECUPERACAO.md) | Como publicar, conferir e voltar atrás |

## Documentos restritos
Diagnóstico, modelo de ameaças, relatório das fases e plano com pendências ficam em `docs/seguranca/restrito/`, que o Git ignora.
**Não versionar enquanto o repositório for público**, nem descrever falhas abertas em PR, commit ou issue. Com o repositório
privado, retirar a pasta do `.gitignore` e versionar.

## Como ler a situação de cada item

| Situação | Significado |
|---|---|
| Planejado | Só existe no plano |
| Codificado | Está no código, sem teste que comprove |
| Configurado | Ligado no provedor (Railway, Vercel, GitHub) |
| Testado | Teste executado e aprovado fora da produção |
| Em produção e conferido | Publicado e verificado no ambiente real |

Referências usadas como guia: LGPD e orientações da ANPD, OWASP Top 10, OWASP API Security Top 10, OWASP ASVS,
ISO/IEC 27001, 27002 e 27701, NIST CSF. O uso como guia **não é certificação nem declaração de conformidade integral**,
e nenhum controle elimina todo o risco.

As demais políticas pedidas (Privacidade, Resposta a Incidentes, Continuidade, Inventário e Registro das Operações de
Tratamento, Retenção e Descarte, Fornecedores, Uso de IA, RIPD) **ainda não foram escritas**: são da Fase 10 e dependem
de decisões do controlador dos dados (o município) e do encarregado.
