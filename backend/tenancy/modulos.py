"""
Registro dos módulos do ERSUS360 2.0 e licenciamento por município.

- MODULOS: os módulos vendáveis (mesmos nomes do menu do frontend, lib/navItems.ts).
- PREFIXOS_POR_MODULO: rotas de API que pertencem a UM único módulo. Só essas são
  bloqueadas quando o módulo não está contratado. Rotas compartilhadas (usadas pela
  página inicial, por avisos globais ou por telas de mais de um módulo) ficam fora
  da lista de propósito: nunca são bloqueadas pelo licenciamento.
- "administracao" (usuários, integrações, alertas) é sempre liberado.

Compatibilidade: município sem nenhuma linha em municipio_modulo = tudo liberado.
"""
from __future__ import annotations

import logging
import weakref
from datetime import date

from sqlalchemy import inspect, select
from sqlalchemy.ext.asyncio import AsyncSession

MODULOS: dict[str, str] = {
    "gestao": "Gestão",
    "academia": "Academia",
    "diagnostico": "Diagnóstico",
    "inteligencia": "Inteligência",
    "planos_acao": "Planos de Ação",
    "administracao": "Administração",
}

SEMPRE_LIBERADOS: frozenset[str] = frozenset({"administracao"})

PREFIXOS_POR_MODULO: dict[str, tuple[str, ...]] = {
    "gestao": (
        # financiamento
        "/api/egestor-pagamento/", "/api/repasses-aps/", "/api/repasses-fns/", "/api/contas-fms/",
        "/api/execucao-fns/", "/api/fns-origem/", "/api/fns-previsao/", "/api/investsus/", "/api/folha/",
        # atenção primária e ACS
        "/api/acs/", "/api/cidadaos/", "/api/mapa-visitas-domiciliares/", "/api/visitas-domiciliares/",
        "/api/projeto-esfr/",
        # vigilância
        "/api/vigilancia-fvs/",
        # atenção especializada (MAC)
        "/api/telessaude-apui/", "/api/urgencia-emergencia-apui/", "/api/samu/", "/api/gestao-leitos-apui/",
        "/api/hemoterapia/", "/api/seguranca-paciente-apui/", "/api/atencao-especializada/",
        "/api/regulacao-acesso-apui/", "/api/tfd-especialidades-apui/", "/api/transporte-sanitario/",
        "/api/atencao-domiciliar/", "/api/reabilitacao-apui/",
    ),
    "diagnostico": (
        "/api/diagnostico-situacional/", "/api/inconsistencias/", "/api/cnes-xml/", "/api/score-risco/",
        "/api/siaps-monitor/",
    ),
    "inteligencia": (
        "/api/ia/", "/api/fns-portarias-ia/", "/api/portarias/", "/api/radar-aps/",
    ),
    "planos_acao": (
        "/api/pms-vivo/",
    ),
    "academia": (),
    "administracao": (),
}


def _comeca(path: str, prefixo: str) -> bool:
    return path == prefixo.rstrip("/") or path.startswith(prefixo)


def modulo_da_rota(path: str) -> str | None:
    """Módulo dono da rota, ou None quando a rota é compartilhada/infraestrutura."""
    for modulo, prefixos in PREFIXOS_POR_MODULO.items():
        if any(_comeca(path, p) for p in prefixos):
            return modulo
    return None


logger = logging.getLogger(__name__)

# Bancos (engines) em que a tabela já foi encontrada: evita conferir a cada requisição.
_TABELA_CONFIRMADA: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


async def _tabela_existe(db: AsyncSession, tabela: str) -> bool:
    try:
        engine = db.get_bind()
        if _TABELA_CONFIRMADA.get(engine):
            return True
        existe = await db.run_sync(lambda s: inspect(s.connection()).has_table(tabela))
        if existe:
            _TABELA_CONFIRMADA[engine] = True
        else:
            logger.warning("Tabela %s ausente: licenciamento ignorado (todos os módulos liberados)", tabela)
        return bool(existe)
    except Exception as exc:  # noqa: BLE001 — licenciamento nunca derruba a requisição
        logger.warning("Licenciamento indisponível (%s): todos os módulos liberados", exc)
        return False


def _vigente(inicio: date | None, fim: date | None, hoje: date) -> bool:
    return (inicio is None or inicio <= hoje) and (fim is None or hoje <= fim)


async def modulos_liberados(db: AsyncSession, municipio_id: int | None,
                            hoje: date | None = None) -> list[str] | None:
    """Módulos liberados para o município. None = licenciamento não configurado
    (todos liberados). Lista = só esses módulos (sempre inclui os SEMPRE_LIBERADOS)."""
    if municipio_id is None:
        return None
    from models.licenca import MunicipioModulo
    # Banco sem a tabela (migração ainda não aplicada, startup falhou): tudo liberado,
    # nunca derruba a requisição. Conferido antes da consulta para não abortar a transação.
    if not await _tabela_existe(db, MunicipioModulo.__tablename__):
        return None
    linhas = (await db.execute(
        select(MunicipioModulo).where(MunicipioModulo.municipio_id == municipio_id)
    )).scalars().all()
    if not linhas:
        return None
    hoje = hoje or date.today()
    liberados = {l.modulo for l in linhas if l.ativo and _vigente(l.inicio, l.fim, hoje)}
    return sorted(liberados | SEMPRE_LIBERADOS)
