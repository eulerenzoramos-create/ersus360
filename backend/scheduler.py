"""
Scheduler ERSUS 360 — Sync FNS automático diário
Usa APScheduler com AsyncIOScheduler.
Dispara todo dia às FNS_SYNC_HORA (default 06:00).
"""
from __future__ import annotations
import logging
from datetime import date

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from config import settings

logger = logging.getLogger(__name__)
scheduler = AsyncIOScheduler(timezone="America/Manaus")


async def _job_sync_fns() -> None:
    """Job: sincroniza o mês atual com o FNS."""
    from database import AsyncSessionLocal
    from services.fns_service import fns_sync

    hoje = date.today()
    logger.info("[Scheduler] Iniciando sync FNS — %s/%s", hoje.month, hoje.year)

    async with AsyncSessionLocal() as db:
        try:
            result = await fns_sync(hoje.month, hoje.year, municipio_id=1, db=db)
            logger.info(
                "[Scheduler] Sync FNS concluído: %s novos, %s atualizados, %s alertas",
                result.novos_inseridos,
                result.atualizados,
                result.alertas_gerados,
            )
        except Exception as exc:
            logger.error("[Scheduler] Erro no sync FNS: %s", exc, exc_info=True)


async def _job_score_ersus() -> None:
    """Job: recalcula Score ERSUS 360 e envia alerta WebSocket se score crítico."""
    logger.info("[Scheduler] Recalculando Score ERSUS 360...")
    try:
        from routers.score import calcular_score_completo
        from routers.ws_alertas import manager

        data = calcular_score_completo()
        score = data["score_total"]
        nivel = data["nivel"]
        logger.info("[Scheduler] Score ERSUS 360 = %.1f (%s)", score, nivel)

        # Broadcast WebSocket se score crítico ou baixo
        if score < 50:
            await manager.broadcast({
                "nivel": "CRITICO",
                "titulo": f"Score ERSUS 360 crítico: {score:.1f}/100",
                "mensagem": f"Situação {nivel}. Verifique os eixos APS, Financeiro e Epidemiologia.",
                "modulo": "Score ERSUS",
            })
        elif score < 65:
            await manager.broadcast({
                "nivel": "AVISO",
                "titulo": f"Score ERSUS 360: {score:.1f}/100 ({nivel})",
                "mensagem": "Melhore a execução financeira e cobertura do Novo Financiamento APS.",
                "modulo": "Score ERSUS",
            })
    except Exception as exc:
        logger.error("[Scheduler] Erro ao recalcular Score ERSUS: %s", exc, exc_info=True)


async def _job_sync_consultafns() -> None:
    """Job: sincroniza repasses FNS Fundo a Fundo via consultafns.saude.gov.br — 3x ao dia."""
    from database import AsyncSessionLocal
    from services.consultafns_service import buscar_repasses_fns
    from models.repasse_fns import RepasseFNS
    from sqlalchemy import select
    from datetime import datetime as dt

    logger.info("[Scheduler] Iniciando sync consultafns.saude.gov.br...")
    async with AsyncSessionLocal() as db:
        try:
            resultado = await buscar_repasses_fns(ano=2026)
            if not resultado["ok"]:
                logger.warning("[Scheduler] consultafns sem dados: %s", resultado.get("erros"))
                return
            agora = dt.utcnow()
            inseridos = atualizados = 0
            for item in resultado["repasses"]:
                res = await db.execute(select(RepasseFNS).where(RepasseFNS.id == item["id"]))
                ex  = res.scalar_one_or_none()
                if ex:
                    if ex.fonte != "manual":
                        for k, v in item.items():
                            if k != "id": setattr(ex, k, v)
                        ex.sincronizado_em = agora
                        atualizados += 1
                else:
                    db.add(RepasseFNS(sincronizado_em=agora, **item))
                    inseridos += 1
            await db.commit()
            logger.info("[Scheduler] consultafns sync: %d novos, %d atualizados", inseridos, atualizados)
        except Exception as exc:
            logger.error("[Scheduler] Erro sync consultafns: %s", exc, exc_info=True)


async def _job_portarias_varredura_apui() -> None:
    """Varredura rápida do DOU ao longo do dia: portaria nova que cita Apuí gera aviso na hora
    (sino + e-mail curto). Não envia o e-mail diário."""
    try:
        from services.portarias_dou_service import varredura_portarias_apui
        r = await varredura_portarias_apui()
        logger.info("[Scheduler] Portarias MS (varredura): %s lidas, %s citam Apuí, fonte %s",
                    r.get("total"), r.get("apui"), r.get("situacao_fonte"))
    except Exception as exc:
        logger.error("[Scheduler] Erro na varredura de portarias: %s", exc, exc_info=True)


async def _job_portarias_ms() -> None:
    """Job: busca portarias MS no DOU e envia e-mail diário."""
    logger.info("[Scheduler] Iniciando agente de portarias MS — DOU...")
    try:
        from services.portarias_dou_service import executar_envio_diario
        resultado = await executar_envio_diario()
        if resultado.get("ok"):
            logger.info("[Scheduler] Portarias MS enviadas — %d portarias", resultado.get("qtd_portarias", 0))
        else:
            logger.warning("[Scheduler] Portarias MS — falha: %s", resultado.get("erro") or resultado.get("motivo"))
    except Exception as exc:
        logger.error("[Scheduler] Erro no agente portarias MS: %s", exc, exc_info=True)


async def _job_monitor_scnes() -> None:
    """Job: envia relatório semanal SCNES/Sprint toda segunda às 07:00 (Manaus)."""
    logger.info("[Scheduler] Enviando relatório semanal SCNES/Sprint...")
    try:
        from services.monitor_scnes_service import enviar_relatorio_semanal
        resultado = await enviar_relatorio_semanal()
        if resultado.get("ok"):
            logger.info("[Scheduler] Monitor SCNES enviado para %s", resultado.get("destinatario"))
        else:
            logger.warning("[Scheduler] Monitor SCNES — falha: %s", resultado.get("erro") or resultado.get("motivo"))
    except Exception as exc:
        logger.error("[Scheduler] Erro no monitor SCNES: %s", exc, exc_info=True)


async def _job_diagnostico_cobertura() -> None:
    """Job: atualiza o cache do Diagnóstico/Cobertura (e-Gestor, API pública) às 05:00 (Manaus)."""
    logger.info("[Scheduler] Atualizando cache Diagnóstico/Cobertura eGestor...")
    try:
        from services.egestor_diagnostico_scraper import buscar_diagnostico_cobertura
        resultado = await buscar_diagnostico_cobertura(None, forcar_atualizacao=True)
        logger.info("[Scheduler] Diagnóstico/Cobertura: %s parcela %s",
                    resultado.get("situacao_dado"), resultado.get("parcela_code"))
    except Exception as exc:
        logger.error("[Scheduler] Erro no job Diagnóstico/Cobertura: %s", exc, exc_info=True)


async def _job_siaps_publico() -> None:
    """
    Job: atualiza o cache SIAPS (qualidade + vínculo) via API pública — sem credenciais.
    Roda dia 1 de cada mês às 03:00 e também sob demanda via /api/sync/extrair-historico.
    Popula /tmp/ersus_pec_cache/ com dados 2026Q1 e 2026Q2 (quando disponível).
    """
    logger.info("[Scheduler] Iniciando extração automática SIAPS público...")
    try:
        from routers.sync_historico import _job_extrator, COMPETENCIAS_2026
        await _job_extrator(COMPETENCIAS_2026, incluir_rnds=False)
        logger.info("[Scheduler] SIAPS público: extração automática concluída")
    except Exception as exc:
        logger.error("[Scheduler] Erro na extração SIAPS público: %s", exc, exc_info=True)


async def _job_egestor_incentivos() -> None:
    """Job: série histórica de incentivos (total oficial de cada parcela, e-Gestor AGRUPADO) — domingo 04:00."""
    logger.info("[Scheduler] Atualizando histórico e-Gestor incentivos...")
    try:
        import httpx
        from services.egestor_diagnostico_scraper import serie_historica
        async with httpx.AsyncClient(timeout=30) as c:
            serie = await serie_historica(c, forcar=True)
        logger.info("[Scheduler] e-Gestor incentivos: %d parcelas publicadas (última %s)",
                    len(serie), serie[-1]["parcela_code"] if serie else "—")
    except Exception as exc:
        logger.error("[Scheduler] Erro no job e-Gestor incentivos: %s", exc, exc_info=True)


async def _job_cvat_equipes() -> None:
    """
    Job: atualiza vinculadas CVAT por equipe via API pública SIAPS — toda segunda às 04:30.
    Atualiza _EQUIPES.vinculadas em monitor_scnes_service sem alterar scores (SCNES autenticado).
    """
    logger.info("[Scheduler] Atualizando vinculadas CVAT por equipe (SIAPS público)...")
    try:
        import httpx
        from services.monitor_scnes_service import _EQUIPES

        url = "https://apisiaps.saude.gov.br/api/public/componente/indicador-quadrimestre/filtro"
        hdrs = {"Accept": "application/json", "Content-Type": "application/json",
                "User-Agent": "ERSUS360/2.0"}

        # Quadrimestre atual (2026Q1=Jan-Abr, 2026Q2=Mai-Ago, 2026Q3=Set-Dez)
        from datetime import date as _d
        mes = _d.today().month
        quad = f"2026Q{(mes - 1) // 4 + 1}"

        async with httpx.AsyncClient(timeout=20, verify=False) as c:
            r = await c.post(url,
                             json={"coMunicipioIbge": ["130014"], "nuQuadrimestre": [quad]},
                             headers=hdrs)
        if r.status_code != 200:
            logger.warning("[Scheduler] CVAT SIAPS HTTP %d", r.status_code)
            return
        data = r.json()
        items = data if isinstance(data, list) else data.get("content") or []
        if not items:
            logger.info("[Scheduler] CVAT: sem dados para %s", quad)
            return

        # Tenta extrair total de vinculadas por nome de equipe
        total_novo = 0
        for item in items:
            nome_raw = (
                item.get("nomeEquipe") or item.get("nome") or
                item.get("ds_equipe") or item.get("nmEquipe") or ""
            ).upper().strip()
            vinc = item.get("qtVinculadas") or item.get("vinculadas") or item.get("qt_vinculadas")
            if nome_raw and vinc is not None:
                try:
                    v = int(vinc)
                except (TypeError, ValueError):
                    continue
                for eq in _EQUIPES:
                    if eq["nome"] in nome_raw or nome_raw in eq["nome"]:
                        eq["vinculadas"] = v
                        total_novo += v
                        break
        if total_novo:
            logger.info("[Scheduler] CVAT atualizado: total %d vinculadas (%s)", total_novo, quad)
        else:
            logger.info("[Scheduler] CVAT: estrutura de resposta sem campo vinculadas — mantidos valores anteriores")
    except Exception as exc:
        logger.error("[Scheduler] Erro no job CVAT equipes: %s", exc, exc_info=True)


async def seed_siaps_cache_se_vazio() -> None:
    """
    Chamado no startup do FastAPI: popula cache SIAPS imediatamente se estiver vazio.
    Usa a API pública SIAPS (sem credenciais). Roda uma única vez em background.
    """
    try:
        from pathlib import Path as _P
        cache_dir = _P("/tmp/ersus_pec_cache")
        arquivos = list(cache_dir.glob("indicadores_*.json")) if cache_dir.exists() else []
        if arquivos:
            logger.info("[Startup] SIAPS cache já tem %d arquivo(s) — seed ignorado", len(arquivos))
            return
        logger.info("[Startup] SIAPS cache vazio — iniciando seed automático via API pública...")
        from routers.sync_historico import _job_extrator, COMPETENCIAS_2026
        await _job_extrator(COMPETENCIAS_2026, incluir_rnds=False)
        logger.info("[Startup] SIAPS cache seed concluído")
    except Exception as exc:
        logger.error("[Startup] Erro no seed SIAPS cache: %s", exc, exc_info=True)


async def _encerrar_alertas_siaps_vencidos(db, titulos_hoje: list[str]) -> int:
    """Avisos de prazo/relatório do SIAPS de dias anteriores ("termina HOJE", "amanhã", "em 3 dias"...)
    deixam de valer no dia seguinte: marca-os como resolvidos para não acumularem no painel.
    Mantém só os avisos gerados para hoje (titulos_hoje). Não apaga nada do histórico."""
    from datetime import datetime
    from sqlalchemy import or_, update
    from models.alerta import Alerta

    stmt = (update(Alerta)
            .where(Alerta.modulo == "SIAPS", Alerta.resolvido.is_(False),
                   or_(Alerta.titulo.like("SIAPS: prazo de envio da competência %"),
                       Alerta.titulo.like("SIAPS: extrair hoje os relatórios da competência %")))
            .values(resolvido=True, resolvido_em=datetime.utcnow())
            .execution_options(synchronize_session=False))
    if titulos_hoje:
        stmt = stmt.where(Alerta.titulo.notin_(titulos_hoje))
    n = (await db.execute(stmt)).rowcount or 0
    if n:
        logger.info("[Scheduler] %s alerta(s) do SIAPS vencidos encerrados.", n)
    return n


async def _job_encerrar_alertas_siaps_vencidos() -> None:
    """Roda ao subir o servidor: limpa avisos vencidos sem esperar o job das 07:00."""
    try:
        from database import AsyncSessionLocal
        from services.siaps_calendario import alertas_do_dia
        async with AsyncSessionLocal() as db:
            await _encerrar_alertas_siaps_vencidos(db, [a["titulo"] for a in alertas_do_dia(date.today())])
            await db.commit()
    except Exception as exc:
        logger.error("[Scheduler] Erro ao encerrar alertas vencidos do SIAPS: %s", exc, exc_info=True)


async def _job_alertas_automaticos() -> None:
    """Job: alertas do calendário oficial do SIAPS (prazo de envio 7/3/1/0 dias antes e dia de
    extrair os relatórios = dia seguinte ao prazo). Grava na tabela de alertas de cada município
    ativo (página Alertas) sem duplicar, e avisa quem estiver conectado (sino)."""
    logger.info("[Scheduler] Verificando alertas automáticos (calendário SIAPS)...")
    try:
        from sqlalchemy import select
        from models.alerta import Alerta, SeveridadeAlerta
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from routers.ws_alertas import manager
        from services.siaps_calendario import alertas_do_dia

        alertas = alertas_do_dia(date.today())
        async with AsyncSessionLocal() as db:
            await _encerrar_alertas_siaps_vencidos(db, [a["titulo"] for a in alertas])
            if not alertas:
                await db.commit()
                logger.info("[Scheduler] Nenhum prazo do SIAPS hoje.")
                return
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            criados = 0
            for mun in municipios:
                for a in alertas:
                    ja = (await db.execute(select(Alerta.id).where(Alerta.municipio_id == mun.id,
                                                                 Alerta.titulo == a["titulo"]))).first()
                    if ja:
                        continue
                    db.add(Alerta(municipio_id=mun.id, titulo=a["titulo"], descricao=a["descricao"],
                                  modulo="SIAPS", severidade=SeveridadeAlerta(a["severidade"])))
                    criados += 1
            await db.commit()
        for a in alertas:
            await manager.broadcast({"nivel": {"critico": "CRITICO", "atencao": "AVISO"}.get(a["severidade"], "INFO"),
                                     "titulo": a["titulo"], "mensagem": a["descricao"], "modulo": "SIAPS"})
        logger.info("[Scheduler] %s alerta(s) do SIAPS gravados em %s município(s).", criados, len(municipios))
    except Exception as exc:
        logger.error("[Scheduler] Erro nos alertas automáticos: %s", exc, exc_info=True)


async def _job_equipes_siaps() -> None:
    """Job: equipes de cada município ativo pela API pública do SIAPS (sem login)."""
    logger.info("[Scheduler] Sincronizando equipes pela API pública do SIAPS...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from services import siaps_equipes as se
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            from services.indicadores_motor import reprocessar_municipio
            for mun in municipios:
                try:
                    n = await reprocessar_municipio(db, mun.id)      # relatórios já importados → motor
                    if n:
                        logger.info("[Scheduler] Motor de indicadores %s: %s relatório(s)", mun.codigo_ibge, n)
                except Exception as exc:                            # não impede a sincronização de equipes
                    logger.error("[Scheduler] Motor de indicadores %s: %s", mun.codigo_ibge, exc, exc_info=True)
                try:
                    r = await se.sincronizar(db, mun.id, mun.codigo_ibge)
                    logger.info("[Scheduler] Equipes SIAPS %s: %s", mun.codigo_ibge, r)
                except se.SiapsIndisponivel as exc:
                    logger.warning("[Scheduler] Equipes SIAPS %s: %s", mun.codigo_ibge, exc)
    except Exception as exc:
        logger.error("[Scheduler] Erro na sincronização de equipes SIAPS: %s", exc, exc_info=True)


async def _job_egestor_pagamento() -> None:
    """Job: pagamento por componente e validação por equipe no e-Gestor (API pública, sem login)."""
    logger.info("[Scheduler] Sincronizando pagamento/validação por equipe do e-Gestor...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from services import egestor_pagamento as ep
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            for mun in municipios:
                try:
                    r = await ep.sincronizar(db, mun.id, mun.codigo_ibge)
                    logger.info("[Scheduler] e-Gestor pagamento %s: %s", mun.codigo_ibge, r)
                except ep.EgestorIndisponivel as exc:
                    logger.warning("[Scheduler] e-Gestor pagamento %s: %s", mun.codigo_ibge, exc)
    except Exception as exc:
        logger.error("[Scheduler] Erro na sincronização do e-Gestor: %s", exc, exc_info=True)


async def _job_cnes_retrato() -> None:
    """Job: retrato do CNES de cada município ativo pela API pública (recoleta se o último tiver > 7 dias)."""
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from services import cnes_publico as cp
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            for mun in municipios:
                try:
                    logger.info("[Scheduler] CNES retrato %s: iniciando", mun.codigo_ibge)
                    r = await cp.sincronizar(db, mun.id, mun.codigo_ibge, "agendador")
                    logger.info("[Scheduler] CNES retrato %s: %s", mun.codigo_ibge, r)
                    from services import cnes_relatorio as rel
                    from services import cnes_validacao as cv
                    v = await cv.montar(db, mun.id)
                    if v is not None:   # alertas também acompanham a nova parcela do e-Gestor
                        logger.info("[Scheduler] CNES alertas %s: %s", mun.codigo_ibge,
                                    await rel.sincronizar_alertas(db, mun.id, v))
                except cp.CnesIndisponivel as exc:
                    logger.warning("[Scheduler] CNES retrato %s: %s", mun.codigo_ibge, exc)
    except Exception as exc:
        logger.error("[Scheduler] Erro no retrato CNES: %s", exc, exc_info=True)


async def _job_egestor_ausencia_diagnostico() -> None:
    """Job: Monitoramento SIAPS — lista pública de ausência (3 últimas competências) e evidências oficiais do
    diagnóstico (SISAB validação + e-Gestor pagamento) das competências com ausência ainda sem evidência válida
    ou recentes. Fontes públicas, sem login; só o recorte do município é guardado."""
    logger.info("[Scheduler] Monitoramento SIAPS: ausência de envio e diagnóstico...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from routers.egestor_diagnostico import competencias_para_verificar
        from services import egestor_ausencia as ea
        from services import egestor_diagnostico as dg
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            try:
                na_fonte = await ea.listar_competencias()
            except ea.FonteIndisponivel as exc:
                logger.warning("[Scheduler] Ausência de envio: %s", exc)
                return
            for mun in municipios:
                try:
                    await ea.coletar(db, mun.id, mun.codigo_ibge, na_fonte[-3:], "agendador",
                                     ultima_na_fonte=na_fonte[-1] if na_fonte else None)
                    comps = await competencias_para_verificar(db, mun.id)
                    ev = await dg.evidencias(db, mun.id)
                    recentes = set(na_fonte[-3:])
                    ultima = na_fonte[-1] if na_fonte else None
                    alvo = [c for c in comps if c in recentes or (ultima and c > ultima)
                            or any((ev.get((f, c)) is None or ev[(f, c)].situacao != "ok")
                                   for f in (dg.FONTE_SISAB, dg.FONTE_PAGAMENTO))]
                    if alvo:
                        r = await dg.coletar_evidencias(db, mun.id, mun.codigo_ibge, alvo, "agendador")
                        logger.info("[Scheduler] Diagnóstico %s: %d consultas, %d erros, %d alteradas",
                                    mun.codigo_ibge, len(r["consultas"]), len(r["erros"]), len(r["alteradas"]))
                except Exception as exc:  # noqa: BLE001
                    logger.warning("[Scheduler] Monitoramento SIAPS %s: %s", mun.codigo_ibge, exc)
    except Exception as exc:
        logger.error("[Scheduler] Erro no Monitoramento SIAPS: %s", exc, exc_info=True)


async def _job_pec_territorio() -> None:
    """Job: território do e-SUS PEC (imóveis e domicílios visitados por equipe/microárea) pela API web do PEC.
    Só municípios com ESUS_PEC_URL/ESUS_USUARIO/ESUS_SENHA configurados; só contadores. A cada 4 h."""
    logger.info("[Scheduler] Sincronizando território do e-SUS PEC...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from routers.pec_agente import acesso_pec_web, sincronizar_territorio_municipio
        from tenancy.contexto import MunicipioContexto
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            for mun in municipios:
                ctx = MunicipioContexto(id=mun.id, uuid=mun.uuid, ibge=mun.codigo_ibge, nome=mun.nome, uf=mun.uf)
                if not acesso_pec_web(ctx):
                    continue
                r = await sincronizar_territorio_municipio(db, mun, automatica=True)
                logger.info("[Scheduler] Território PEC %s: %s", mun.codigo_ibge, {k: v for k, v in r.items() if k != "detalhe"})
    except Exception as exc:
        logger.error("[Scheduler] Erro na sincronização do território do PEC: %s", exc, exc_info=True)


async def _job_radar_aps(intervalo_h: float = 0.2) -> None:
    """Job: Radar APS — resultados públicos do SIAPS de todos os municípios das UFs habilitadas."""
    logger.info("[Scheduler] Radar APS: coleta pública por UF...")
    from database import AsyncSessionLocal
    from datetime import timedelta
    from services import radar_aps_coleta as rc
    for uf in rc.ufs_habilitadas():
        try:
            async with AsyncSessionLocal() as db:
                r = await rc.sincronizar_uf(db, uf, intervalo=timedelta(hours=intervalo_h))
            logger.info("[Scheduler] Radar APS %s: %s", uf, r)
        except rc.ColetaRecente:
            logger.info("[Scheduler] Radar APS %s: já atualizado há pouco", uf)
        except Exception as exc:  # fonte fora do ar — não para as demais UFs
            logger.warning("[Scheduler] Radar APS %s: %s", uf, exc)


async def _job_siaps_publico_oficial() -> None:
    """Job: Avaliação do Quadrimestre e IED de cada município ativo pela área pública do SIAPS (sem login)."""
    logger.info("[Scheduler] Sincronizando resultados públicos oficiais do SIAPS...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from services import siaps_publico as sp
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
            for mun in municipios:
                try:
                    r = await sp.sincronizar(db, mun.id, mun.codigo_ibge)
                    logger.info("[Scheduler] SIAPS público %s: %s", mun.codigo_ibge, r)
                except sp.SiapsIndisponivel as exc:
                    logger.warning("[Scheduler] SIAPS público %s: %s", mun.codigo_ibge, exc)
    except Exception as exc:
        logger.error("[Scheduler] Erro na sincronização SIAPS público: %s", exc, exc_info=True)


async def _job_vigilancia_fvs() -> None:
    """Job: verifica se a FVS-RCP/AM republicou os painéis públicos e, se sim, atualiza a série (dado estadual)."""
    logger.info("[Scheduler] Vigilância FVS-AM: verificando publicações...")
    try:
        from database import AsyncSessionLocal
        from services import fvs_coleta
        async with AsyncSessionLocal() as db:
            for r in await fvs_coleta.sincronizar_todas(db, "agendada"):
                logger.info("[Scheduler] FVS %s: %s", r.get("fonte"), r.get("situacao"))
    except Exception as exc:
        logger.error("[Scheduler] Erro na sincronização FVS: %s", exc, exc_info=True)


async def _job_backup_diario() -> None:
    from database import AsyncSessionLocal, engine
    from tenancy.backup import rotina_diaria
    try:
        await rotina_diaria(AsyncSessionLocal, engine)
    except Exception as exc:
        logger.error("[Scheduler] Rotina de backup falhou: %s", exc, exc_info=True)


async def _job_reverificar_backups() -> None:
    """Teste periódico de restauração dos backups guardados."""
    from sqlalchemy import select
    from database import AsyncSessionLocal
    from models.backup import BackupExecucao
    from tenancy.backup import verificar_registro
    try:
        async with AsyncSessionLocal() as db:
            regs = (await db.execute(select(BackupExecucao).where(BackupExecucao.status == "ok"))).scalars().all()
            for reg in regs:
                await verificar_registro(db, reg)
    except Exception as exc:
        logger.error("[Scheduler] Reverificação de backups falhou: %s", exc, exc_info=True)


async def _job_pms_vivo_alertas() -> None:
    """PMS Vivo: ações atrasadas e metas em risco dos PMS aprovados → central de alertas (sem duplicar)."""
    logger.info("[Scheduler] PMS Vivo: alertas de ações atrasadas e metas em risco...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from services.pms_monitoramento import registrar_alertas_centrais
        from services.pms_checklist import registrar_monitoramento_execucao
        from tenancy.contexto import MunicipioContexto, contexto_municipio
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
        for mun in municipios:
            ctx = MunicipioContexto(id=mun.id, uuid=mun.uuid, ibge=mun.codigo_ibge, nome=mun.nome, uf=mun.uf)
            try:
                with contexto_municipio(ctx):
                    async with AsyncSessionLocal() as db:
                        n = await registrar_alertas_centrais(db, mun.id)
                    async with AsyncSessionLocal() as db:   # agente: resumo semanal e fechamento de quadrimestre
                        n += await registrar_monitoramento_execucao(db, mun.id)
                if n:
                    logger.info("[Scheduler] PMS Vivo %s: %s alerta(s) novo(s)", mun.codigo_ibge, n)
            except Exception as exc:  # um município com erro não para os demais
                logger.error("[Scheduler] PMS Vivo %s: %s", mun.codigo_ibge, exc, exc_info=True)
    except Exception as exc:
        logger.error("[Scheduler] Erro no job PMS Vivo: %s", exc, exc_info=True)


async def _job_investsus_federal() -> None:
    """Job INVESTSUS 360 (escopo federal): para cada município ativo, sincroniza as propostas
    federais e o Monitoramento de Execução do InvestSUS quando o município tem acesso configurado (INVESTSUS_*_{IBGE7}) e
    o CNPJ do Fundo cadastrado, e escala os alertas de prazo de diligência."""
    logger.info("[Scheduler] INVESTSUS 360: sincronização federal e prazos de diligência...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from tenancy.contexto import MunicipioContexto, contexto_municipio
        from tenancy.credenciais import configurado
        from routers.investsus import (
            _credenciais_investsus, executar_sincronizacao, verificar_prazos_diligencia,
        )
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
        for mun in municipios:
            ctx = MunicipioContexto(id=mun.id, uuid=mun.uuid, ibge=mun.codigo_ibge, nome=mun.nome, uf=mun.uf)
            with contexto_municipio(ctx):
                if configurado("INVESTSUS", ctx):
                    try:
                        r = await executar_sincronizacao(mun.id, "investsus", _credenciais_investsus(ctx))
                        logger.info("[Scheduler] InvestSUS %s: %s criadas, %s atualizadas, %s movimentações, %s alertas",
                                    mun.codigo_ibge, r["criadas"], r["atualizadas"], r["movimentacoes"], r["alertas"])
                    except Exception as exc:  # sessão expirada, portal fora do ar etc. — não para o job
                        logger.warning("[Scheduler] InvestSUS %s: %s", mun.codigo_ibge, exc)
                    try:
                        from routers.investsus_monitoramento import sincronizar_pelo_servidor
                        r = await sincronizar_pelo_servidor(mun.id, _credenciais_investsus(ctx))
                        logger.info("[Scheduler] InvestSUS monitoramento %s: %s lidas, %s alteradas, %s alertas",
                                    mun.codigo_ibge, r["lidas"], r["alteradas"], r["alertas"])
                    except Exception as exc:
                        logger.warning("[Scheduler] InvestSUS monitoramento %s: %s", mun.codigo_ibge, exc)
                try:
                    async with AsyncSessionLocal() as db:
                        n = await verificar_prazos_diligencia(db, mun.id)
                    if n:
                        logger.info("[Scheduler] InvestSUS %s: %s alerta(s) de prazo de diligência", mun.codigo_ibge, n)
                except Exception as exc:
                    logger.error("[Scheduler] Prazos de diligência %s: %s", mun.codigo_ibge, exc, exc_info=True)
    except Exception as exc:
        logger.error("[Scheduler] Erro no job INVESTSUS 360: %s", exc, exc_info=True)


async def _job_investsus_regularizacao_contas() -> None:
    """Regularização de Contas de Emendas (ADPF 854): lê o painel público do InvestSUS para cada município
    ativo, grava a situação de cada conta e gera/encerra alertas de pendência. Painel sem login."""
    logger.info("[Scheduler] InvestSUS: regularização de contas de emendas...")
    try:
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from tenancy.contexto import MunicipioContexto, contexto_municipio
        from routers.investsus_regularizacao import sincronizar
        async with AsyncSessionLocal() as db:
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
        for mun in municipios:
            ctx = MunicipioContexto(id=mun.id, uuid=mun.uuid, ibge=mun.codigo_ibge, nome=mun.nome, uf=mun.uf)
            with contexto_municipio(ctx):
                try:
                    async with AsyncSessionLocal() as db:
                        r = await sincronizar(db, mun.id, "agendado", "agente-regularizacao-contas")
                    logger.info("[Scheduler] Regularização contas %s: %s contas, %s pendente(s), %s alerta(s) encerrado(s)",
                                mun.codigo_ibge, r["resumo"]["total_contas"], r["resumo"]["total_pendentes"],
                                r["alertas_encerrados"])
                except Exception as exc:  # painel fora do ar etc. — não para os demais municípios
                    logger.warning("[Scheduler] Regularização contas %s: %s", mun.codigo_ibge, exc)
    except Exception as exc:
        logger.error("[Scheduler] Erro no job de regularização de contas: %s", exc, exc_info=True)


async def _job_fns_portarias_ia() -> None:
    """Agente das Portarias FNS: confere a vigência dos dispositivos no texto oficial e reanalisa as portarias
    do exercício atual e do anterior de cada município ativo (só regrava o que mudou)."""
    logger.info("[Scheduler] Portarias FNS: verificação normativa e análise em lote...")
    try:
        from datetime import date as _date
        from sqlalchemy import select
        from database import AsyncSessionLocal
        from models.municipio import Municipio
        from services import fns_portarias_agente as ag
        async with AsyncSessionLocal() as db:
            r = await ag.verificar_normas(db)
            logger.info("[Scheduler] Portarias FNS: %s dispositivos conferem, divergem %s, indisponíveis %s",
                        r["conferem"], r["nao_conferem"], len(r["indisponiveis"]))
            municipios = (await db.execute(select(Municipio).where(Municipio.situacao == "ativo"))).scalars().all()
        from services import propostas_ia
        for mun in municipios:
            try:
                async with AsyncSessionLocal() as db:
                    n = await propostas_ia.alertar_mudancas_normativas(db, mun.id)
                if n:
                    logger.info("[Scheduler] Propostas IA %s: %s alerta(s) normativo(s)", mun.codigo_ibge, n)
            except Exception as exc:
                logger.error("[Scheduler] Propostas IA %s: %s", mun.codigo_ibge, exc, exc_info=True)
        ano = _date.today().year
        for mun in municipios:
            for exercicio in (ano, ano - 1):
                try:
                    async with AsyncSessionLocal() as db:
                        r = await ag.analisar_lote(db, mun.id, mun.codigo_ibge, exercicio)
                    if r["novas"] or r["atualizadas"]:
                        logger.info("[Scheduler] Portarias FNS %s/%s: %s novas, %s atualizadas", mun.codigo_ibge,
                                    exercicio, r["novas"], r["atualizadas"])
                except Exception as exc:  # um município com erro não para os demais
                    logger.error("[Scheduler] Portarias FNS %s/%s: %s", mun.codigo_ibge, exercicio, exc, exc_info=True)
    except Exception as exc:
        logger.error("[Scheduler] Erro no job Portarias FNS: %s", exc, exc_info=True)


def start_scheduler() -> None:
    """Registra e inicia o scheduler."""
    hora_str = settings.FNS_SYNC_HORA  # "06:00"
    try:
        hora, minuto = hora_str.split(":")
    except ValueError:
        hora, minuto = "6", "0"

    # Backup geral + por município, com teste de restauração (02:30)
    scheduler.add_job(
        _job_backup_diario,
        CronTrigger(hour=2, minute=30, timezone="America/Manaus"),
        id="backup_diario",
        replace_existing=True,
        misfire_grace_time=6 * 3600,
    )

    # Reverificação semanal dos backups ainda guardados (domingo 04:00)
    scheduler.add_job(
        _job_reverificar_backups,
        CronTrigger(day_of_week="sun", hour=4, minute=0, timezone="America/Manaus"),
        id="backup_reverificacao",
        replace_existing=True,
        misfire_grace_time=6 * 3600,
    )

    # Território do e-SUS PEC pela API web (06:20, 10:20, 14:20, 18:20 — Manaus)
    for h in [6, 10, 14, 18]:
        scheduler.add_job(
            _job_pec_territorio,
            CronTrigger(hour=h, minute=20, timezone="America/Manaus"),
            id=f"pec_territorio_{h}h",
            replace_existing=True,
            misfire_grace_time=3600,
        )

    # Job 1: Sync FNS diário (06:00)
    scheduler.add_job(
        _job_sync_fns,
        CronTrigger(hour=int(hora), minute=int(minuto), timezone="America/Manaus"),
        id="fns_daily_sync",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 2: Recálculo Score ERSUS 360 (01:00)
    scheduler.add_job(
        _job_score_ersus,
        CronTrigger(hour=1, minute=0, timezone="America/Manaus"),
        id="score_ersus_daily",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 3: Alertas automáticos (07:00 — antes do expediente)
    scheduler.add_job(
        _job_alertas_automaticos,
        CronTrigger(hour=7, minute=0, timezone="America/Manaus"),
        id="alertas_automaticos",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(_job_encerrar_alertas_siaps_vencidos, id="alertas_siaps_vencidos_startup",
                      replace_existing=True)          # sem gatilho = roda uma vez ao iniciar

    # Job 4: Sync consultafns.saude.gov.br — 3x ao dia (08:00, 13:00, 18:00)
    for h in [8, 13, 18]:
        scheduler.add_job(
            _job_sync_consultafns,
            CronTrigger(hour=h, minute=0, timezone="America/Manaus"),
            id=f"consultafns_sync_{h}h",
            replace_existing=True,
            misfire_grace_time=3600,
        )

    # Job 5: Agente de Portarias MS — envio diário 06:00 (America/Manaus)
    import os as _os
    _email_hora = _os.getenv("EMAIL_SEND_HOUR", "06:00")
    try:
        _eh, _em = map(int, _email_hora.split(":"))
    except ValueError:
        _eh, _em = 6, 0
    scheduler.add_job(
        _job_portarias_ms,
        CronTrigger(hour=_eh, minute=_em, timezone="America/Manaus"),
        id="portarias_ms_email",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 5b: varredura rápida do DOU para portaria que cita Apuí (aviso imediato), várias vezes ao dia
    scheduler.add_job(
        _job_portarias_varredura_apui,
        CronTrigger(hour="6,8,11,15", minute=15, day_of_week="mon-fri", timezone="America/Manaus"),
        id="portarias_ms_varredura_apui",
        replace_existing=True,
        misfire_grace_time=1800,
    )

    # Job 6: Monitor SCNES/Sprint — toda segunda-feira às 07:00 (America/Manaus)
    scheduler.add_job(
        _job_monitor_scnes,
        CronTrigger(day_of_week="mon", hour=7, minute=0, timezone="America/Manaus"),
        id="monitor_scnes_semanal",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 7: Diagnóstico/Cobertura eGestor — atualização diária às 05:00 (America/Manaus)
    scheduler.add_job(
        _job_diagnostico_cobertura,
        CronTrigger(hour=5, minute=0, timezone="America/Manaus"),
        id="diagnostico_cobertura_daily",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 8: SIAPS público — extração mensal (dia 1 às 03:00) e também no 16 (quinzenal)
    for dia in [1, 16]:
        scheduler.add_job(
            _job_siaps_publico,
            CronTrigger(day=dia, hour=3, minute=0, timezone="America/Manaus"),
            id=f"siaps_publico_mensal_{dia}",
            replace_existing=True,
            misfire_grace_time=7200,
        )

    # Job 9: e-Gestor histórico de incentivos — toda domingo às 04:00
    scheduler.add_job(
        _job_egestor_incentivos,
        CronTrigger(day_of_week="sun", hour=4, minute=0, timezone="America/Manaus"),
        id="egestor_incentivos_semanal",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 10: CVAT vinculadas por equipe — toda segunda às 04:30 (junto com Monitor SCNES)
    scheduler.add_job(
        _job_cvat_equipes,
        CronTrigger(day_of_week="mon", hour=4, minute=30, timezone="America/Manaus"),
        id="cvat_equipes_semanal",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Job 11: equipes pela API pública do SIAPS — toda segunda 04:45 e 3 min após subir o servidor
    scheduler.add_job(
        _job_equipes_siaps,
        CronTrigger(day_of_week="mon", hour=4, minute=45, timezone="America/Manaus"),
        id="equipes_siaps_semanal",
        replace_existing=True,
        misfire_grace_time=3600,
    )
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    # data com fuso: datetime ingênuo seria lido no fuso do agendador (Manaus) e atrasaria 4 h
    scheduler.add_job(_job_equipes_siaps, "date", run_date=_dt.now(_tz.utc) + _td(minutes=3),
                      id="equipes_siaps_inicial", replace_existing=True)
    # e-Gestor publica as parcelas ao longo do mês: confere todo dia às 05:15 e logo após o deploy
    scheduler.add_job(_job_egestor_pagamento, CronTrigger(hour=5, minute=15, timezone="America/Manaus"),
                      id="egestor_pagamento_diario", replace_existing=True, misfire_grace_time=3600)
    scheduler.add_job(_job_egestor_pagamento, "date", run_date=_dt.now(_tz.utc) + _td(minutes=6),
                      id="egestor_pagamento_inicial", replace_existing=True)
    # Monitoramento CNES: retrato por competência (API pública) — todo dia às 04:40, recoleta semanal
    scheduler.add_job(_job_cnes_retrato, CronTrigger(hour=4, minute=40, timezone="America/Manaus"),
                      id="cnes_retrato_diario", replace_existing=True, misfire_grace_time=3600)
    # misfire_grace_time: o padrão do APScheduler para job "date" é 1 s — com o loop ocupado pelos jobs de
    # partida (SIAPS/e-Gestor), a execução única era descartada sem rodar.
    scheduler.add_job(_job_cnes_retrato, "date", run_date=_dt.now(_tz.utc) + _td(minutes=9),
                      id="cnes_retrato_inicial", replace_existing=True, misfire_grace_time=1800)
    # Monitoramento SIAPS: lista de ausência e evidências do diagnóstico (SISAB/e-Gestor) — todo dia às 06:40
    scheduler.add_job(_job_egestor_ausencia_diagnostico, CronTrigger(hour=6, minute=40, timezone="America/Manaus"),
                      id="egestor_ausencia_diagnostico_diario", replace_existing=True, misfire_grace_time=3600)
    # Agente das Portarias FNS: depois da sincronização do FNS (06:00) — vigência das normas + análise em lote
    scheduler.add_job(_job_fns_portarias_ia, CronTrigger(hour=7, minute=10, timezone="America/Manaus"),
                      id="fns_portarias_ia_diario", replace_existing=True, misfire_grace_time=3600)

    # SIAPS público: o MS publica o quadrimestre sem data fixa — confere todo dia às 05:30 e após o deploy
    scheduler.add_job(_job_siaps_publico_oficial, CronTrigger(hour=5, minute=30, timezone="America/Manaus"),
                      id="siaps_publico_diario", replace_existing=True, misfire_grace_time=3600)
    scheduler.add_job(_job_siaps_publico_oficial, "date", run_date=_dt.now(_tz.utc) + _td(minutes=8),
                      id="siaps_publico_inicial", replace_existing=True)

    # Radar APS: ranking público por UF (SIAPS + IBGE) — todo dia às 05:45 e após o deploy
    scheduler.add_job(_job_radar_aps, CronTrigger(hour=5, minute=45, timezone="America/Manaus"),
                      id="radar_aps_diario", replace_existing=True, misfire_grace_time=3600)
    # ao subir: só busca o que está velho, para cada publicação não repetir a coleta de todos os estados
    scheduler.add_job(_job_radar_aps, "date", run_date=_dt.now(_tz.utc) + _td(minutes=4), args=[20],
                      id="radar_aps_inicial", replace_existing=True)

    # PMS Vivo: alertas de ações atrasadas e metas em risco — todo dia às 07:30
    scheduler.add_job(_job_pms_vivo_alertas, CronTrigger(hour=7, minute=30, timezone="America/Manaus"),
                      id="pms_vivo_alertas", replace_existing=True, misfire_grace_time=3600)

    # Vigilância em Saúde — FVS-RCP/AM: a FVS republica os painéis em dias úteis pela manhã
    scheduler.add_job(_job_vigilancia_fvs, CronTrigger(hour="7,14", minute=10, timezone="America/Manaus"),
                      id="vigilancia_fvs", replace_existing=True, misfire_grace_time=3600)
    scheduler.add_job(_job_vigilancia_fvs, "date", run_date=_dt.now(_tz.utc) + _td(minutes=10),
                      id="vigilancia_fvs_inicial", replace_existing=True)

    # INVESTSUS 360 (federal): duas passagens por dia — início da manhã e início da tarde
    scheduler.add_job(_job_investsus_federal,
                      CronTrigger(hour="6,13", minute=40, timezone="America/Manaus"),
                      id="investsus_federal", replace_existing=True, misfire_grace_time=3600)

    # InvestSUS — Regularização de Contas (Painéis InvestSUS, atualizado semanalmente pelo BB/CEF): 1x/dia
    scheduler.add_job(_job_investsus_regularizacao_contas,
                      CronTrigger(hour=6, minute=50, timezone="America/Manaus"),
                      id="investsus_regularizacao_contas", replace_existing=True, misfire_grace_time=3600)

    scheduler.start()
    logger.info(
        "[Scheduler] 10 jobs agendados — FNS %s, Score 01:00, DiagCobertura 05:00, Alertas 07:00, "
        "Portarias MS %s, Monitor SCNES seg 07:00, SIAPS público dia 1+16 às 03:00, "
        "e-Gestor incentivos dom 04:00, CVAT equipes seg 04:30 (America/Manaus)",
        hora_str, _email_hora,
    )


def stop_scheduler() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("[Scheduler] Scheduler encerrado.")
