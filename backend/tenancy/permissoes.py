"""
Autorização por perfil NO SERVIDOR (aplicada pelo guard global).

Antes, os perfis só escondiam itens do menu: qualquer usuário do município chamava a API direto e lia
folha, contas e cidadãos ou alterava registros. As listas seguem o que já valia no menu
(frontend/src/lib/navItems.ts, ROLES_*) e em models.usuario.PERMISSOES. O administrador-geral não passa por
aqui (acesso de suporte é auditado). Checagens mais específicas dos routers continuam valendo.
"""
from __future__ import annotations

METODOS_ESCRITA = {"POST", "PUT", "PATCH", "DELETE"}

_GESTAO = frozenset({"admin", "gestor"})
_FIN_EDITA = _GESTAO | {"financeiro", "contabilidade"}
_FIN_PLANEJA = _FIN_EDITA | {"planejamento"}
_FIN_LE = _FIN_PLANEJA | {"prefeito", "auditoria"}
_FOLHA_LE = _FIN_EDITA | {"prefeito", "auditoria"}
# Dado nominal de cidadão ou localização de profissional: perfis com o módulo "acs" em PERMISSOES
_NOMINAL = _GESTAO | {"coordenador", "enfermeiro", "medico", "tecnico_aps", "acs", "auditoria"}

# prefixo → (quem lê, quem escreve). None = sem restrição aqui (vale a checagem do router).
REGRAS: tuple[tuple[str, frozenset | None, frozenset | None], ...] = (
    # financeiro
    ("/api/folha/", _FOLHA_LE, _FIN_EDITA),
    ("/api/contas-fms/", _FIN_LE, _FIN_EDITA),
    ("/api/execucao-fns/", _FIN_LE, _FIN_EDITA),
    ("/api/repasses-fns/", _FIN_LE, _FIN_EDITA),
    ("/api/investsus/", _FIN_LE, _FIN_PLANEJA | {"prefeito"}),
    ("/api/convenios/", None, _FIN_PLANEJA),
    ("/api/cronogramas/", None, _FIN_PLANEJA),
    ("/api/fns/", None, _FIN_EDITA),
    ("/api/portarias/", None, _FIN_PLANEJA),
    ("/api/email-diario/", None, _FIN_PLANEJA),
    ("/api/indicadores/", None, _GESTAO | {"planejamento", "coordenador"}),
    # cidadãos, visitas e localização
    ("/api/cidadaos/", _NOMINAL, _NOMINAL),
    ("/api/visitas-domiciliares/", _NOMINAL, _NOMINAL),
    ("/api/mapa-visitas-domiciliares/", _NOMINAL, _NOMINAL),
    ("/ws/acs-geo", _NOMINAL, _NOMINAL),
    # integrações e rotinas que mudam o funcionamento do sistema ou disparam mensagens
    ("/api/gateway/", None, _GESTAO),
    ("/api/integracao/", None, _GESTAO),
    ("/api/integracao-pec/", None, _GESTAO),
    ("/api/ledi/", None, _GESTAO),
    ("/api/rnds/", None, _GESTAO),
    ("/api/sync/", None, _GESTAO),
    ("/api/auditoria-auto/", None, _GESTAO),
    ("/api/indicadores-aps/", None, _GESTAO),
    ("/api/telessaude-apui/", None, _GESTAO),
    ("/api/monitor/", None, _GESTAO),
)

# Perfis que só consultam: nenhuma escrita, exceto perguntas/relatórios enviados por POST e módulos em que
# a própria rota decide (no PMS Vivo, qualquer pessoa pode ser responsável por uma ação).
SOMENTE_LEITURA = frozenset({"consulta", "conselho", "auditoria"})
_POST_QUE_NAO_ALTERA = (
    "/api/pms-vivo/", "/api/projeto-esfr/", "/api/vigilancia-fvs/", "/api/radar-aps/documentos",
    "/api/siaps-ia/analisar", "/api/fns-portarias-ia/consultar", "/api/exportador/gerar",
)


def _comeca(path: str, prefixo: str) -> bool:
    return path == prefixo.rstrip("/") or path.startswith(prefixo)


def perfil_autorizado(role: str, metodo: str | None, path: str) -> bool:
    escrita = metodo in METODOS_ESCRITA
    if escrita and role in SOMENTE_LEITURA and not any(_comeca(path, p) for p in _POST_QUE_NAO_ALTERA):
        return False
    for prefixo, le, escreve in REGRAS:
        if _comeca(path, prefixo):
            permitidos = escreve if escrita else le
            return permitidos is None or role in permitidos
    return True
