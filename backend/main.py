"""
ERSUS 360 — FastAPI Main
FMS Apuí / AM · Gestão Inteligente do SUS
Build: 2026-08-17 — Playwright eGestor scraper
"""
from contextlib import asynccontextmanager
import logging

import os
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from database import init_db

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup ──────────────────────────────────────────────────
    logger.info("🚀 ERSUS 360 iniciando — %s/%s", settings.MUNICIPIO_NOME, settings.MUNICIPIO_UF)
    try:
        await init_db()
        await _seed_dados_iniciais()
        await _configurar_municipio_padrao()
    except Exception as exc:
        logger.error("Erro na inicialização do banco: %s", exc, exc_info=True)

    # Migração: corrige data_publicacao nos registros existentes (idempotente)
    try:
        import re as _re
        from database import AsyncSessionLocal
        from models.portaria_dou import PortariaDOU
        from sqlalchemy import select as _sel
        async with AsyncSessionLocal() as _db:
            _res = await _db.execute(_sel(PortariaDOU))
            _rows = _res.scalars().all()
            _fix = 0
            for _p in _rows:
                dp = (_p.data_publicacao or "").strip()
                if _re.match(r"^\d{2}/\d{2}/\d{4}$", dp):
                    # Formato legado DD/MM/YYYY → YYYY-MM-DD
                    _d, _m, _a = dp.split("/")
                    _p.data_publicacao = f"{_a}-{_m}-{_d}"
                    _fix += 1
                elif not dp or not _re.match(r"^\d{4}-\d{2}-\d{2}$", dp):
                    # Vazio ou formato desconhecido → usa data de captura
                    if _p.capturado_em:
                        _p.data_publicacao = _p.capturado_em.strftime("%Y-%m-%d")
                        _fix += 1
            if _fix:
                await _db.commit()
                logger.info("Migração data_publicacao: %d registros corrigidos", _fix)
    except Exception as exc:
        logger.warning("Migração data_publicacao falhou (ignorando): %s", exc)


    # Limpeza: remove portarias salvas que não são do Ministério da Saúde
    try:
        import re as _re2
        from database import AsyncSessionLocal
        from models.portaria_dou import PortariaDOU
        from sqlalchemy import select as _sel2, delete as _del2
        # Fragmentos que indicam órgão NÃO-MS no título
        _NAOOMS = (
            "rfb/", "rfb ", "sucor", "srrf", "receita federal",
            "com8", "comgex", "exercito", "marinha", "aeronautica",
            "de pessoal", "diger", "dgp/", "setad", "mcti",
            "anac", "anatel", "aneel", "anm/", "antaq", "antt",
            "ibama", "ibge", "iphan", "incra", "dpf", "inss",
            "bcb/", "bacen", "susep", "fcrb", "cgccr", "coaf",
            "mapa", "mre", "mec/", "md/", "secom", "sefic",
        )
        async with AsyncSessionLocal() as _db:
            _res2 = await _db.execute(_sel2(PortariaDOU))
            _rows2 = _res2.scalars().all()
            _ids_excluir = []
            for _p in _rows2:
                t = (_p.titulo or "").lower()
                o = (_p.orgao or "").lower()
                # Rejeita se título contém fragmento não-MS
                if any(f in t for f in _NAOOMS):
                    _ids_excluir.append(_p.id)
                    continue
                # Rejeita se orgao contém fragmento não-MS (exceto se título tem sigla MS)
                elif o and not any(ms in o for ms in ("saude", "saúde", "ms", "anvisa", "ans", "fiocruz", "fns", "inca", "into", "funasa", "sesai", "saps", "saes", "svsa", "seidigi", "sectics")):
                    if not any(ms in t for ms in ("gm/ms", "saps/ms", "saes/ms", "svsa/ms", "sesai/ms", "seidigi/ms", "sectics/ms", "fns/ms", "ministerio da saude", "ministério da saúde")):
                        _ids_excluir.append(_p.id)
            if _ids_excluir:
                await _db.execute(
                    _del2(PortariaDOU).where(PortariaDOU.id.in_(_ids_excluir))
                )
                await _db.commit()
                logger.info("Limpeza portarias não-MS: %d registros removidos", len(_ids_excluir))
    except Exception as exc:
        logger.warning("Limpeza portarias não-MS falhou (ignorando): %s", exc)

    try:
        from scheduler import start_scheduler
        start_scheduler()
    except Exception as exc:
        logger.error("Erro ao iniciar scheduler: %s", exc, exc_info=True)

    # Seed automático: SIAPS cache + e-Gestor incentivos (background, não bloqueia startup)
    try:
        import asyncio as _aio
        from scheduler import seed_siaps_cache_se_vazio, _job_egestor_incentivos
        _aio.ensure_future(seed_siaps_cache_se_vazio())
        _aio.ensure_future(_job_egestor_incentivos())
        logger.info("[Startup] Seeds automáticos agendados em background (SIAPS + e-Gestor)")
    except Exception as exc:
        logger.warning("[Startup] Seed automático falhou (não crítico): %s", exc)

    # Libera memória dos módulos carregados que não estão mais em uso
    import gc
    gc.collect()
    logger.info("GC startup: memória liberada após carregamento de routers.")

    yield

    # ── Shutdown ─────────────────────────────────────────────────
    from scheduler import stop_scheduler
    stop_scheduler()
    logger.info("ERSUS 360 encerrado.")


if settings.SECRET_KEY == "dev-secret-key-change-in-production" and not (
    settings.DEBUG or settings.DATABASE_URL.startswith("sqlite")
):
    # Com a chave padrão qualquer pessoa forjaria tokens de qualquer município.
    raise RuntimeError("SECRET_KEY não configurada — defina a variável de ambiente antes de iniciar.")

from fastapi import Depends
from tenancy.guard import tenant_guard
from tenancy.http_seguro import ProtecaoHTTP, proteger_logs

_DOCS_ABERTAS = settings.DEBUG or settings.DATABASE_URL.startswith("sqlite")
proteger_logs()

app = FastAPI(
    title="ERSUS 360 API",
    description="Gestão Inteligente do SUS — multi-município",
    version="1.0.0",
    lifespan=lifespan,
    # Documentação interativa fechada em produção: listava as rotas e parâmetros para qualquer visitante
    docs_url="/docs" if _DOCS_ABERTAS else None,
    redoc_url="/redoc" if _DOCS_ABERTAS else None,
    openapi_url="/openapi.json" if _DOCS_ABERTAS else None,
    # Autenticação + isolamento por município em TODAS as rotas /api e /ws
    dependencies=[Depends(tenant_guard)],
)

app.add_middleware(ProtecaoHTTP)   # por dentro do CORS, que fica como a camada mais externa
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ──────────────────────────────────────────────────────────────────
from routers.auth import router as auth_router
from routers.municipios import router as municipios_router
from routers.fns import router as fns_router
from routers.convenios import router as convenios_router
from routers.repasses import router as repasses_router
from routers.aps import router as aps_router
from routers.farmacia import router as farmacia_router
from routers.planejamento import router as planejamento_router
from routers.ia import router as ia_router
from routers.municipio import router as municipio_router
from routers.portarias import router as portarias_router
from routers.execucao import router as execucao_router
from routers.obras import router as obras_router
from routers.usuarios import router as usuarios_router
from routers.documentos import router as documentos_router
from routers.relatorios import router as relatorios_router
from routers.emendas import router as emendas_router
from routers.outros import (
    cronogramas_router,
    indicadores_router,
    alertas_router,
    dashboard_router,
)
from routers.modulos import (
    vigilancia_router,
    transporte_router,
    regulacao_router,
)
from routers.pec_sync import router as pec_sync_router
from routers.pec_agente import router as pec_agente_router
from routers.integracao import router as integracao_router
from routers.auditoria import router as auditoria_router
from routers.auditoria_aps import router as auditoria_aps_router
from routers.siaps_monitor import router as siaps_monitor_router
from routers.scnes_conformidade import router as scnes_conformidade_router
from routers.cadsus_qualidade import router as cadsus_qualidade_router
from routers.rnds_gateway import router as rnds_gateway_router
from routers.linha_tempo import router as linha_tempo_router
from routers.tce_tcu import router as tce_tcu_router
from routers.cadastros import router as cadastros_router
from routers.rh import router as rh_router
from routers.folha_pagamento import router as folha_router
from routers.bi import router as bi_router
from routers.ocis import router as ocis_router
from routers.patrimonio import router as patrimonio_router
from routers.portais import router as portais_router
from routers.ws_alertas import router as ws_router
from routers.previne import router as previne_router
from routers.epidemiologia import router as epidemiologia_router
from routers.siops import router as siops_router
from routers.agenda import router as agenda_router
from routers.rdqa import router as rdqa_router
from routers.score import router as score_router
from routers.conformidade import router as conformidade_router
from routers.acs import router as acs_router
from routers.ws_acs import router as ws_acs_router
from routers.financeiro import router as financeiro_router
from routers.producao_aps import router as producao_aps_router
from routers.siaps import router as siaps_router
from routers.caf import router as caf_router
from routers.contratos import router as contratos_router
from routers.regulacao_mac import router as regulacao_mac_router
from routers.planejamento_orcamentario import router as planejamento_orc_router
from routers.absenteismo import router as absenteismo_router
from routers.vacinas import router as vacinas_router
from routers.raps import router as raps_router
from routers.manutencao import router as manutencao_router
from routers.sinan import router as sinan_router
from routers.transporte_sanitario import router as transp_san_router
from routers.producao_sisab import router as sisab_router
from routers.cms import router as cms_router
from routers.saude_bucal import router as saude_bucal_router
from routers.visa import router as visa_router
from routers.vetores import router as vetores_router
from routers.sim_sinasc import router as sim_sinasc_router
from routers.cancer_rastreio import router as cancer_router
from routers.rede_frio import router as rede_frio_router
from routers.controle_tabaco import router as controle_tabaco_router
from routers.hemoterapia import router as hemoterapia_router
from routers.ccih import router as ccih_router
from routers.sadt import router as sadt_router
from routers.pgrss import router as pgrss_router
from routers.farmacovigilancia import router as farmacovigilancia_router
from routers.gestao_qualidade import router as gestao_qualidade_router
from routers.cme import router as cme_router
from routers.blh import router as blh_router
from routers.pics import router as pics_router
from routers.frota import router as frota_router
from routers.vigiagua import router as vigiagua_router
from routers.nasf import router as nasf_router
from routers.saude_servidor import router as saude_servidor_router
from routers.acolhimento import router as acolhimento_router
from routers.judicializacao import router as judicializacao_router
from routers.spd import router as spd_router
from routers.samu import router as samu_router
from routers.pnae import router as pnae_router
from routers.siops_detalhado import router as siops_detalhado_router
from routers.siops_live     import router as siops_live_router
from routers.siops_completo import router as siops_completo_router
from routers.siconfi        import router as siconfi_router
from routers.rreo_anexo12   import router as rreo_anexo12_router
from routers.pat_saude import router as pat_saude_router
from routers.abastecimento import router as abastecimento_router
from routers.gestao_aps import router as gestao_aps_router
from routers.visa_alimentos import router as visa_alimentos_router
from routers.academia_saude import router as academia_saude_router
from routers.crie import router as crie_router
from routers.protocolo_clinico import router as protocolo_clinico_router
from routers.consultorio_rua import router as consultorio_rua_router
from routers.cerest import router as cerest_router
from routers.caps_infanto import router as caps_infanto_router
from routers.vigilancia_obito import router as vigilancia_obito_router
from routers.caps_ad import router as caps_ad_router
from routers.saude_estomia import router as saude_estomia_router
from routers.triagem_neonatal import router as triagem_neonatal_router
from routers.saude_ambiental import router as saude_ambiental_router
from routers.vig_epidem_avancada import router as vig_epidem_av_router
from routers.gestao_pessoas import router as gestao_pessoas_router
from routers.fundo_municipal import router as fundo_municipal_router
from routers.judicializacao_saude import router as judicializacao_saude_router
from routers.atencao_especializada import router as atencao_espec_router
from routers.plano_municipal_saude import router as pms_router
from routers.score_municipal import router as score_municipal_router
from routers.gestao_contratos_fms import router as contratos_fms_router
from routers.dcnt_cronicas import router as dcnt_cronicas_router
from routers.cancer_rastreio import router as cancer_rastreio_router
from routers.saude_bucal_municipal import router as saude_bucal_mun_router
from routers.malaria_endemias import router as malaria_endemias_router
from routers.vigilancia_nutricional import router as vig_nutricional_router
from routers.urgencia_emergencia_apui import router as urgencia_emergencia_router
from routers.regulacao_acesso_apui import router as regulacao_acesso_apui_router
from routers.gestao_leitos_apui import router as gestao_leitos_apui_router
from routers.visa_municipal_apui import router as visa_municipal_apui_router
from routers.saude_trabalhador_apui import router as saude_trabalhador_apui_router
from routers.educacao_permanente_apui import router as educacao_permanente_apui_router
from routers.conselho_saude_apui import router as conselho_saude_apui_router
from routers.ouvidoria_apui import router as ouvidoria_apui_router
from routers.seguranca_paciente_apui import router as seguranca_paciente_apui_router
from routers.telessaude_apui import router as telessaude_apui_router
from routers.laboratorio_apui import router as laboratorio_apui_router
from routers.farmacia_especializada_apui import router as farmacia_espec_apui_router
from routers.cuidados_paliativos_apui import router as cuidados_paliativos_apui_router
from routers.saude_ribeirinha_apui import router as saude_ribeirinha_apui_router
from routers.reabilitacao_apui import router as reabilitacao_apui_router
from routers.saude_familia_apui import router as saude_familia_apui_router
from routers.saude_mental_caps_apui import router as saude_mental_caps_apui_router
from routers.imunizacao_apui import router as imunizacao_apui_router
from routers.vigilancia_epidem_apui import router as vigilancia_epidem_apui_router
from routers.saude_mulher_apui import router as saude_mulher_apui_router
from routers.saude_crianca_apui import router as saude_crianca_apui_router
from routers.hiperdia_apui import router as hiperdia_apui_router
from routers.saude_idoso_apui import router as saude_idoso_apui_router
from routers.oncologia_apui import router as oncologia_apui_router
from routers.tuberculose_apui import router as tuberculose_apui_router
from routers.malaria_apui import router as malaria_apui_router
from routers.saude_bucal_apui import router as saude_bucal_apui_router
from routers.ist_hiv_hepatites_apui import router as ist_hiv_hepatites_apui_router
from routers.hanseniase_apui import router as hanseniase_apui_router
from routers.saude_ambiental_apui import router as saude_ambiental_apui_router
from routers.urgencia_emergencia_apui2 import router as urgencia_emergencia_apui2_router
from routers.nutricao_sisvan_apui import router as nutricao_sisvan_apui_router
from routers.regulacao_especializada_apui import router as regulacao_especializada_apui_router
from routers.saude_trabalhador_apui_sst import router as saude_trabalhador_apui_sst_router
from routers.farmacia_basica_apui import router as farmacia_basica_apui_router
from routers.saude_escolar_apui import router as saude_escolar_apui_router
from routers.vigilancia_sanitaria_apui import router as vigilancia_sanitaria_apui_router
from routers.saude_indigena_apui import router as saude_indigena_apui_router
from routers.doencas_cronicas_apui import router as doencas_cronicas_apui_router
from routers.saude_mental_apui2 import router as saude_mental_apui2_router
from routers.materno_infantil_apui import router as materno_infantil_apui_router
from routers.atencao_primaria_apui import router as atencao_primaria_apui_router
from routers.vigilancia_epidemiologica_apui import router as vigilancia_epidemiologica_apui_router
from routers.gestao_hospitalar_apui import router as gestao_hospitalar_apui_router
from routers.agua_saneamento_apui import router as agua_saneamento_apui_router
from routers.saude_digital_apui import router as saude_digital_apui_router
from routers.fundo_municipal_saude_apui import router as fundo_municipal_saude_apui_router
from routers.saude_garimpo_apui import router as saude_garimpo_apui_router
from routers.recursos_humanos_saude_apui import router as recursos_humanos_saude_apui_router
from routers.rede_logistica_apui import router as rede_logistica_apui_router
from routers.saude_pcd_apui import router as saude_pcd_apui_router
from routers.planejamento_saude_apui import router as planejamento_saude_apui_router
from routers.saude_respiratoria_apui import router as saude_respiratoria_apui_router
from routers.saude_cardiovascular_apui import router as saude_cardiovascular_apui_router
from routers.saude_renal_apui import router as saude_renal_apui_router
from routers.violencia_acidentes_apui import router as violencia_acidentes_apui_router
from routers.saude_diabetes_apui import router as saude_diabetes_apui_router
from routers.saude_quilombola_apui import router as saude_quilombola_apui_router
from routers.seguranca_alimentar_apui import router as seguranca_alimentar_apui_router
from routers.hepatites_virais_apui import router as hepatites_virais_apui_router
from routers.saude_neonatal_apui import router as saude_neonatal_apui_router
from routers.infeccoes_hospitalares_apui import router as infeccoes_hospitalares_apui_router
from routers.saude_homem_apui import router as saude_homem_apui_router
from routers.saude_ocular_apui import router as saude_ocular_apui_router
from routers.saude_auditiva_apui import router as saude_auditiva_apui_router
from routers.saude_adolescente_apui import router as saude_adolescente_apui_router
from routers.doencas_raras_apui import router as doencas_raras_apui_router
from routers.clima_saude_apui import router as clima_saude_apui_router
from routers.tfd_especialidades_apui import router as tfd_especialidades_apui_router
from routers.residuos_saude_apui import router as residuos_saude_apui_router
from routers.economia_saude_apui import router as economia_saude_apui_router
from routers.mortalidade_materna_apui import router as mortalidade_materna_apui_router
from routers.tabagismo_dpoc_apui import router as tabagismo_dpoc_apui_router
from routers.saude_lgbtqia_apui import router as saude_lgbtqia_apui_router
from routers.dengue_arboviroses_apui import router as dengue_arboviroses_apui_router
from routers.ilpi_idoso_apui import router as ilpi_idoso_apui_router
from routers.farmacia_popular_apui import router as farmacia_popular_apui_router
from routers.acidentes_transito_apui import router as acidentes_transito_apui_router
from routers.saude_mental_infantil_apui import router as saude_mental_infantil_apui_router
from routers.saneamento_basico_apui import router as saneamento_basico_apui_router
from routers.planejamento_familiar_apui import router as planejamento_familiar_apui_router
from routers.saude_prisional_apui import router as saude_prisional_apui_router
from routers.zoonoses_apui import router as zoonoses_apui_router
from routers.aleitamento_materno_apui import router as aleitamento_materno_apui_router
from routers.banco_sangue_hemoterapia_apui import router as banco_sangue_hemoterapia_apui_router
from routers.doacao_orgaos_apui import router as doacao_orgaos_apui_router
from routers.nutricao_clinica_apui import router as nutricao_clinica_apui_router
from routers.psicologia_aps_apui import router as psicologia_aps_apui_router
from routers.mortalidade_prematura_apui import router as mortalidade_prematura_apui_router
from routers.saude_financeira_apui import router as saude_financeira_apui_router
from routers.politica_prevencao_apui import router as politica_prevencao_apui_router
from routers.gestao_contratos_apui import router as gestao_contratos_apui_router
from routers.atividade_fisica_apui import router as atividade_fisica_apui_router
from routers.infraestrutura_ubs_apui import router as infraestrutura_ubs_apui_router
from routers.medicamentos_alto_custo_apui import router as medicamentos_alto_custo_apui_router
from routers.violencia_domestica_sexual_apui import router as violencia_domestica_sexual_apui_router
from routers.mercurio_garimpo_apui import router as mercurio_garimpo_apui_router
from routers.residuos_solidos_urbanos_apui import router as residuos_solidos_urbanos_apui_router
from routers.fila_cirurgica_apui import router as fila_cirurgica_apui_router
from routers.prevencao_suicidio_apui import router as prevencao_suicidio_apui_router
from routers.pcd_crianca_apui import router as pcd_crianca_apui_router
from routers.demencia_alzheimer_apui import router as demencia_alzheimer_apui_router
from routers.icsap_apui import router as icsap_apui_router
from routers.leishmaniose_visceral_apui import router as leishmaniose_visceral_apui_router
from routers.desnutricao_infantil_apui import router as desnutricao_infantil_apui_router
from routers.prenatal_risco_gestacional_apui import router as prenatal_risco_gestacional_apui_router
from routers.queimadas_respiratoria_apui import router as queimadas_respiratoria_apui_router
from routers.saude_escolar_pse_apui import router as saude_escolar_pse_apui_router
from routers.doencas_negligenciadas_apui import router as doencas_negligenciadas_apui_router
from routers.saude_mental_infantojuvenil_apui import router as saude_mental_infantojuvenil_apui_router
from routers.previsao_previne import router as previsao_previne_router
from routers.score_risco import router as score_risco_router
from routers.auditoria_auto import router as auditoria_auto_router
from routers.okr import router as okr_router
from routers.central_regulacao import router as central_regulacao_router
from routers.monitor_epidem import router as monitor_epidem_router
from routers.ras import router as ras_router
from routers.cronograma_repasses import router as cronograma_repasses_router
from routers.busca_ativa_ia import router as busca_ativa_ia_router
from routers.equipamentos import router as equipamentos_router
from routers.transparencia import router as transparencia_router
from routers.inconsistencias import router as inconsistencias_router
from routers.relatorio_ersus import router as relatorio_ersus_router
from routers.integracao_status import router as integracao_status_router
from routers.auditoria_dados import router as auditoria_dados_router
from routers.cvat_municipio import router as cvat_municipio_router
from routers.vacinacao import router as vacinacao_router
from routers.almoxarifado import router as almoxarifado_router
from routers.relatorio_gestao import router as relatorio_gestao_router
from routers.mapa_sanitario import router as mapa_sanitario_router
from routers.dashboard_exec import router as dashboard_exec_router
from routers.notificacoes import router as notificacoes_router
from routers.exportador import router as exportador_router
from routers.idsus import router as idsus_router
from routers.repasses_aps_apui import router as repasses_aps_apui_router
from routers.investsus import router as investsus_router
from routers.investsus_execucao import router as investsus_execucao_router
from routers.investsus_regularizacao import router as investsus_regularizacao_router
from routers.investsus_monitoramento import router as investsus_monitoramento_router
from routers.investsus_propostas_ia import router as investsus_propostas_ia_router
from routers.investsus_plano import router as investsus_plano_router
from routers.ledi_gateway import router as ledi_gateway_router
from routers.gateway_controle import router as gateway_controle_router
from routers.execucao_fns import router as execucao_fns_router
from routers.conta_bancaria_fms import router as conta_bancaria_fms_router
from routers.sync_historico import router as sync_historico_router
from routers.email_diario import router as email_diario_router
from routers.cnes_apui import router as cnes_apui_router
from routers.monitor_scnes import router as monitor_scnes_router

app.include_router(auth_router)
from routers.tenant import router as tenant_router
from routers.admin_geral import router as admin_geral_router
from routers.fns_previsao import router as fns_previsao_router
app.include_router(fns_previsao_router)
from routers.fns_origem import router as fns_origem_router
app.include_router(fns_origem_router)
from routers.cnes_xml import router as cnes_xml_router
app.include_router(cnes_xml_router)
from routers.esus_pec_teste import router as esus_pec_teste_router
app.include_router(esus_pec_teste_router)
from routers.siaps_relatorios import router as siaps_relatorios_router
app.include_router(siaps_relatorios_router)
from routers.egestor_ausencia import router as egestor_ausencia_router
app.include_router(egestor_ausencia_router)
from routers.egestor_diagnostico import router as egestor_diagnostico_router
app.include_router(egestor_diagnostico_router)
from routers.egestor_pagamento import router as egestor_pagamento_router
app.include_router(egestor_pagamento_router)
from routers.aps_simulador import router as aps_simulador_router
app.include_router(aps_simulador_router)
from routers.siaps_publico import router as siaps_publico_router, router_ia as siaps_ia_router
app.include_router(siaps_publico_router)
app.include_router(siaps_ia_router)
from routers.radar_aps import router as radar_aps_router
from routers.radar_aps_publico import router as radar_aps_publico_router
app.include_router(radar_aps_publico_router)   # sem login; desligado até RADAR_APS_PUBLICO=1
app.include_router(radar_aps_router)   # Radar APS — comparação pública entre municípios
from routers.projeto_esfr import router as projeto_esfr_router
app.include_router(projeto_esfr_router)   # Projeto da equipe ribeirinha (eSFR) com mapa
from routers.fns_portarias_ia import router as fns_portarias_ia_router  # noqa: E402
app.include_router(fns_portarias_ia_router)
from routers.vigilancia_fvs import router as vigilancia_fvs_router
app.include_router(vigilancia_fvs_router)   # Vigilância em Saúde — dados públicos da FVS-RCP/AM
from routers.diagnostico_situacional import router as diagnostico_situacional_router
app.include_router(diagnostico_situacional_router)   # Diagnóstico Situacional da Saúde Municipal
from routers.pms_vivo import router as pms_vivo_router
app.include_router(pms_vivo_router)   # PMS Vivo — Gestão, Execução e Resultados do PMS
app.include_router(tenant_router)
app.include_router(admin_geral_router)
app.include_router(municipios_router)
app.include_router(municipio_router)
app.include_router(fns_router)
app.include_router(convenios_router)
app.include_router(repasses_router)
app.include_router(execucao_router)
app.include_router(portarias_router)
app.include_router(obras_router)
app.include_router(usuarios_router)
app.include_router(documentos_router)
app.include_router(relatorios_router)
app.include_router(aps_router)
app.include_router(farmacia_router)
app.include_router(planejamento_router)
app.include_router(ia_router)
app.include_router(emendas_router)
app.include_router(investsus_router)
app.include_router(investsus_execucao_router)
app.include_router(investsus_regularizacao_router)
app.include_router(investsus_monitoramento_router)
app.include_router(investsus_propostas_ia_router)
app.include_router(investsus_plano_router)
app.include_router(ledi_gateway_router)
app.include_router(gateway_controle_router)
app.include_router(execucao_fns_router)
app.include_router(conta_bancaria_fms_router)
app.include_router(sync_historico_router)
app.include_router(email_diario_router)
app.include_router(cnes_apui_router)
app.include_router(monitor_scnes_router)
app.include_router(pec_sync_router)
app.include_router(pec_agente_router)
# integracao_status ANTES de integracao: as duas usam /api/integracao/status e o painel espera a versão nova
app.include_router(integracao_status_router)
app.include_router(integracao_router)
app.include_router(auditoria_router)
app.include_router(auditoria_aps_router)
app.include_router(siaps_monitor_router)
app.include_router(scnes_conformidade_router)
app.include_router(cadsus_qualidade_router)
app.include_router(rnds_gateway_router)
app.include_router(linha_tempo_router)
app.include_router(tce_tcu_router)
app.include_router(cadastros_router)
app.include_router(rh_router)
app.include_router(folha_router)
app.include_router(bi_router)
app.include_router(ocis_router)
app.include_router(patrimonio_router)
app.include_router(portais_router)
app.include_router(ws_router)
app.include_router(previne_router)
app.include_router(epidemiologia_router)
app.include_router(siops_router)
app.include_router(agenda_router)
app.include_router(rdqa_router)
app.include_router(score_router)
app.include_router(conformidade_router)
app.include_router(acs_router)
app.include_router(ws_acs_router)
app.include_router(financeiro_router)
app.include_router(producao_aps_router)
app.include_router(siaps_router)
app.include_router(caf_router)
app.include_router(contratos_router)
app.include_router(planejamento_orc_router)
app.include_router(absenteismo_router)
app.include_router(vacinas_router)
app.include_router(raps_router)
app.include_router(manutencao_router)
app.include_router(sinan_router)
app.include_router(transp_san_router)
app.include_router(regulacao_mac_router)
app.include_router(sisab_router)
app.include_router(cms_router)
app.include_router(visa_router)
app.include_router(vetores_router)
app.include_router(sim_sinasc_router)
app.include_router(cancer_router)
app.include_router(rede_frio_router)
app.include_router(controle_tabaco_router)
app.include_router(hemoterapia_router)
app.include_router(ccih_router)
app.include_router(sadt_router)
app.include_router(pgrss_router)
app.include_router(farmacovigilancia_router)
app.include_router(gestao_qualidade_router)
app.include_router(cme_router)
app.include_router(blh_router)
app.include_router(pics_router)
app.include_router(frota_router)
app.include_router(vigiagua_router)
app.include_router(nasf_router)
app.include_router(saude_servidor_router)
app.include_router(acolhimento_router)
app.include_router(judicializacao_router)
app.include_router(spd_router)
app.include_router(samu_router)
app.include_router(pnae_router)
app.include_router(siops_detalhado_router)
app.include_router(siops_live_router)
app.include_router(siops_completo_router)
app.include_router(siconfi_router)
app.include_router(rreo_anexo12_router)
app.include_router(pat_saude_router)
app.include_router(abastecimento_router)
app.include_router(gestao_aps_router)
app.include_router(visa_alimentos_router)
app.include_router(academia_saude_router)
app.include_router(crie_router)
app.include_router(protocolo_clinico_router)
app.include_router(consultorio_rua_router)
app.include_router(cerest_router)
app.include_router(caps_infanto_router)
app.include_router(vigilancia_obito_router)
app.include_router(caps_ad_router)
app.include_router(saude_estomia_router)
app.include_router(triagem_neonatal_router)
app.include_router(saude_ambiental_router)
app.include_router(vig_epidem_av_router)
app.include_router(gestao_pessoas_router)
app.include_router(fundo_municipal_router)
app.include_router(judicializacao_saude_router)
app.include_router(atencao_espec_router)
app.include_router(pms_router)
app.include_router(score_municipal_router)
app.include_router(contratos_fms_router)
app.include_router(dcnt_cronicas_router)
app.include_router(cancer_rastreio_router)
app.include_router(saude_bucal_mun_router)
app.include_router(malaria_endemias_router)
app.include_router(vig_nutricional_router)
app.include_router(urgencia_emergencia_router)
app.include_router(regulacao_acesso_apui_router)
app.include_router(gestao_leitos_apui_router)
app.include_router(visa_municipal_apui_router)
app.include_router(saude_trabalhador_apui_router)
app.include_router(educacao_permanente_apui_router)
app.include_router(conselho_saude_apui_router)
app.include_router(ouvidoria_apui_router)
app.include_router(seguranca_paciente_apui_router)
app.include_router(telessaude_apui_router)
app.include_router(laboratorio_apui_router)
app.include_router(farmacia_espec_apui_router)
app.include_router(cuidados_paliativos_apui_router)
app.include_router(saude_ribeirinha_apui_router)
app.include_router(reabilitacao_apui_router)
app.include_router(saude_familia_apui_router)
app.include_router(saude_mental_caps_apui_router)
app.include_router(imunizacao_apui_router)
app.include_router(vigilancia_epidem_apui_router)
app.include_router(saude_mulher_apui_router)
app.include_router(saude_crianca_apui_router)
app.include_router(hiperdia_apui_router)
app.include_router(saude_idoso_apui_router)
app.include_router(oncologia_apui_router)
app.include_router(tuberculose_apui_router)
app.include_router(malaria_apui_router)
app.include_router(saude_bucal_apui_router)
app.include_router(ist_hiv_hepatites_apui_router)
app.include_router(hanseniase_apui_router)
app.include_router(saude_ambiental_apui_router)
app.include_router(urgencia_emergencia_apui2_router)
app.include_router(nutricao_sisvan_apui_router)
app.include_router(regulacao_especializada_apui_router)
app.include_router(saude_trabalhador_apui_sst_router)
app.include_router(farmacia_basica_apui_router)
app.include_router(saude_escolar_apui_router)
app.include_router(vigilancia_sanitaria_apui_router)
app.include_router(saude_indigena_apui_router)
app.include_router(doencas_cronicas_apui_router)
app.include_router(saude_mental_apui2_router)
app.include_router(materno_infantil_apui_router)
app.include_router(atencao_primaria_apui_router)
app.include_router(vigilancia_epidemiologica_apui_router)
app.include_router(gestao_hospitalar_apui_router)
app.include_router(agua_saneamento_apui_router)
app.include_router(saude_digital_apui_router)
app.include_router(fundo_municipal_saude_apui_router)
app.include_router(saude_garimpo_apui_router)
app.include_router(recursos_humanos_saude_apui_router)
app.include_router(rede_logistica_apui_router)
app.include_router(saude_pcd_apui_router)
app.include_router(planejamento_saude_apui_router)
app.include_router(saude_respiratoria_apui_router)
app.include_router(saude_cardiovascular_apui_router)
app.include_router(saude_renal_apui_router)
app.include_router(violencia_acidentes_apui_router)
app.include_router(saude_diabetes_apui_router)
app.include_router(saude_quilombola_apui_router)
app.include_router(seguranca_alimentar_apui_router)
app.include_router(hepatites_virais_apui_router)
app.include_router(saude_neonatal_apui_router)
app.include_router(infeccoes_hospitalares_apui_router)
app.include_router(saude_homem_apui_router)
app.include_router(saude_ocular_apui_router)
app.include_router(saude_auditiva_apui_router)
app.include_router(saude_adolescente_apui_router)
app.include_router(doencas_raras_apui_router)
app.include_router(clima_saude_apui_router)
app.include_router(tfd_especialidades_apui_router)
app.include_router(residuos_saude_apui_router)
app.include_router(economia_saude_apui_router)
app.include_router(mortalidade_materna_apui_router)
app.include_router(tabagismo_dpoc_apui_router)
app.include_router(saude_lgbtqia_apui_router)
app.include_router(dengue_arboviroses_apui_router)
app.include_router(ilpi_idoso_apui_router)
app.include_router(farmacia_popular_apui_router)
app.include_router(acidentes_transito_apui_router)
app.include_router(saude_mental_infantil_apui_router)
app.include_router(saneamento_basico_apui_router)
app.include_router(planejamento_familiar_apui_router)
app.include_router(saude_prisional_apui_router)
app.include_router(zoonoses_apui_router)
app.include_router(aleitamento_materno_apui_router)
app.include_router(banco_sangue_hemoterapia_apui_router)
app.include_router(doacao_orgaos_apui_router)
app.include_router(nutricao_clinica_apui_router)
app.include_router(psicologia_aps_apui_router)
app.include_router(mortalidade_prematura_apui_router)
app.include_router(saude_financeira_apui_router)
app.include_router(politica_prevencao_apui_router)
app.include_router(gestao_contratos_apui_router)
app.include_router(atividade_fisica_apui_router)
app.include_router(infraestrutura_ubs_apui_router)
app.include_router(medicamentos_alto_custo_apui_router)
app.include_router(violencia_domestica_sexual_apui_router)
app.include_router(mercurio_garimpo_apui_router)
app.include_router(residuos_solidos_urbanos_apui_router)
app.include_router(fila_cirurgica_apui_router)
app.include_router(prevencao_suicidio_apui_router)
app.include_router(pcd_crianca_apui_router)
app.include_router(demencia_alzheimer_apui_router)
app.include_router(icsap_apui_router)
app.include_router(leishmaniose_visceral_apui_router)
app.include_router(desnutricao_infantil_apui_router)
app.include_router(prenatal_risco_gestacional_apui_router)
app.include_router(queimadas_respiratoria_apui_router)
app.include_router(saude_escolar_pse_apui_router)
app.include_router(doencas_negligenciadas_apui_router)
app.include_router(saude_mental_infantojuvenil_apui_router)
from routers.regulacao_referencia_apui import router as regulacao_referencia_apui_router
app.include_router(regulacao_referencia_apui_router)
from routers.integracao_fns_apui import router as integracao_fns_apui_router
from routers.integracao_egestor_apui import router as integracao_egestor_apui_router
from routers.integracao_esuspec_apui import router as integracao_esuspec_apui_router
from routers.integracao_siaps_apui import router as integracao_siaps_apui_router
from routers.integracao_pec import router as integracao_pec_router
from routers.mapa_visitas_domiciliares import router as mapa_visitas_domiciliares_router
from routers.visitas_domiciliares import router as visitas_domiciliares_router
from routers.cidadaos import router as cidadaos_router
from routers.integracao_status import router as integracao_status_router
app.include_router(integracao_fns_apui_router)
from routers.repasses_fns_apui import router as _rfns_router
app.include_router(_rfns_router)
app.include_router(integracao_egestor_apui_router)
app.include_router(integracao_esuspec_apui_router)
app.include_router(integracao_siaps_apui_router)
app.include_router(integracao_pec_router)
from routers.auditoria_dados import router as auditoria_dados_router
from routers.cvat_municipio import router as cvat_municipio_router
app.include_router(auditoria_dados_router)
app.include_router(cvat_municipio_router)
app.include_router(mapa_visitas_domiciliares_router)
app.include_router(visitas_domiciliares_router)
app.include_router(cidadaos_router)
from routers.saude_populacao_rua_apui import router as saude_populacao_rua_apui_router
from routers.gestao_riscos_saude_apui import router as gestao_riscos_saude_apui_router
from routers.acesso_especialidades_apui import router as acesso_especialidades_apui_router
app.include_router(saude_populacao_rua_apui_router)
app.include_router(gestao_riscos_saude_apui_router)
app.include_router(acesso_especialidades_apui_router)
from routers.saude_sexual_reprodutiva_apui import router as saude_sexual_reprodutiva_apui_router
from routers.auditoria_interna_apui import router as auditoria_interna_apui_router
from routers.monitoramento_metas_apui import router as monitoramento_metas_apui_router
from routers.monitoramento_rt_apui import router as monitoramento_rt_apui_router
from routers.relatorio_producao import router as relatorio_producao_router
from routers.relatorio_producao_pdf import router as relatorio_producao_pdf_router
from routers.parametros_ms import router as parametros_ms_router
from routers.fichas_tecnicas import router as fichas_tecnicas_router
app.include_router(relatorio_producao_router)
app.include_router(relatorio_producao_pdf_router)
app.include_router(parametros_ms_router)
app.include_router(fichas_tecnicas_router)
app.include_router(saude_sexual_reprodutiva_apui_router)
app.include_router(auditoria_interna_apui_router)
app.include_router(monitoramento_metas_apui_router)
app.include_router(monitoramento_rt_apui_router)
from routers.controle_vetorial_apui import router as controle_vetorial_apui_router
from routers.comite_mortalidade_apui import router as comite_mortalidade_apui_router
from routers.suas_sus_apui import router as suas_sus_apui_router
app.include_router(controle_vetorial_apui_router)
app.include_router(comite_mortalidade_apui_router)
app.include_router(suas_sus_apui_router)
from routers.cadeia_frio_apui import router as cadeia_frio_apui_router
from routers.matriciamento_nasf_apui import router as matriciamento_nasf_apui_router
from routers.ceac_ambulatorial_apui import router as ceac_ambulatorial_apui_router
app.include_router(cadeia_frio_apui_router)
app.include_router(matriciamento_nasf_apui_router)
app.include_router(ceac_ambulatorial_apui_router)
from routers.farmacovigilancia_apui import router as farmacovigilancia_apui_router
from routers.banco_leite_apui import router as banco_leite_apui_router
from routers.judicializacao_saude_apui import router as judicializacao_saude_apui_router
from routers.triagem_neonatal_apui import router as triagem_neonatal_apui_router
from routers.absenteismo_apui import router as absenteismo_apui_router
from routers.pics_apui import router as pics_apui_router
app.include_router(farmacovigilancia_apui_router)
app.include_router(banco_leite_apui_router)
app.include_router(judicializacao_saude_apui_router)
app.include_router(triagem_neonatal_apui_router)
app.include_router(absenteismo_apui_router)
app.include_router(pics_apui_router)
app.include_router(previsao_previne_router)
app.include_router(score_risco_router)
app.include_router(auditoria_auto_router)
app.include_router(okr_router)
app.include_router(central_regulacao_router)
app.include_router(monitor_epidem_router)
app.include_router(ras_router)
app.include_router(cronograma_repasses_router)
app.include_router(busca_ativa_ia_router)
app.include_router(equipamentos_router)
app.include_router(transparencia_router)
app.include_router(vacinacao_router)
app.include_router(almoxarifado_router)
app.include_router(relatorio_gestao_router)
app.include_router(mapa_sanitario_router)
app.include_router(saude_bucal_router)
app.include_router(dashboard_exec_router)
app.include_router(alertas_router)
app.include_router(dashboard_router)
app.include_router(notificacoes_router)
app.include_router(exportador_router)
app.include_router(idsus_router)
app.include_router(repasses_aps_apui_router)
app.include_router(inconsistencias_router)
app.include_router(relatorio_ersus_router)

from routers.indicadores_aps import router as indicadores_aps_router
app.include_router(indicadores_aps_router)


# ── Catch-all: responde /api/* não cobertos por nenhum router ─────────────────
# Deve vir DEPOIS de todos os include_router para não interceptar rotas reais.
from fastapi import Request
from fastapi.responses import JSONResponse as _JSON
from datetime import datetime as _dt

@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def api_catchall(path: str, request: Request):
    """Retorna nao_disponivel para endpoints ainda não implementados."""
    # Extrai o prefixo /api/modulo para usar como nome do módulo
    segmentos = path.split("/")
    modulo = segmentos[0].replace("-", " ").title() if segmentos else path
    # "dados": None faz o apiGet do frontend devolver undefined (e os `= []` das telas valem); sem ele,
    # telas que esperam lista recebiam este objeto e quebravam em .map/.filter.
    return _JSON({
        "situacao_dado": "nao_disponivel",
        "dados": None,
        "modulo": modulo,
        "endpoint": f"/api/{path}",
        "mensagem": (
            f"Módulo '{modulo}' ainda não possui integração ativa com fontes de dados públicas. "
            "Os dados serão exibidos quando a integração for implementada."
        ),
        "verificado_em": _dt.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }, status_code=200)


@app.get("/health")
async def health():
    from datetime import datetime
    from database import AsyncSessionLocal
    from sqlalchemy import text
    db_ok = False
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        pass
    return JSONResponse({
        "status": "ok" if db_ok else "degraded",
        "version": "1.0.0",
        "municipio": f"{settings.MUNICIPIO_NOME}/{settings.MUNICIPIO_UF}",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "services": {
            "database": "ok" if db_ok else "error",
            "scheduler": "ok",
            "ws": "ok",
        },
    })


# ── Frontend estático (build Vite) ───────────────────────────────────────────
# O Dockerfile copia o dist do frontend para /app/frontend_dist
_FRONTEND_DIST = Path(__file__).parent / "frontend_dist"

_NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate",
    "Pragma": "no-cache",
    "Expires": "0",
}

if _FRONTEND_DIST.exists():
    # Serve assets (JS/CSS/imagens) com cache longo (nomes têm hash)
    app.mount("/assets", StaticFiles(directory=str(_FRONTEND_DIST / "assets")), name="assets")

    @app.get("/")
    async def root_spa():
        return FileResponse(str(_FRONTEND_DIST / "index.html"), headers=_NO_CACHE_HEADERS)

    # SPA catch-all: qualquer rota não-API retorna o index.html
    @app.get("/{full_path:path}")
    async def spa_catchall(full_path: str):
        if full_path.startswith("api/") or full_path in ("health", "docs", "openapi.json", "redoc"):
            from fastapi.responses import JSONResponse as _JR
            return _JR({"detail": "Not Found"}, status_code=404)
        index = _FRONTEND_DIST / "index.html"
        if index.exists():
            return FileResponse(str(index), headers=_NO_CACHE_HEADERS)
        return FileResponse(str(_FRONTEND_DIST / "index.html"), headers=_NO_CACHE_HEADERS)

else:
    # Sem build do frontend: retorna JSON (comportamento anterior)
    @app.get("/")
    async def root():
        return {
            "app": settings.APP_NAME,
            "municipio": f"{settings.MUNICIPIO_NOME}/{settings.MUNICIPIO_UF}",
            "status": "online",
        }


@app.get("/api/sistema/info")
async def sistema_info():
    """Informações do sistema e do município da sessão."""
    from tenancy.contexto import municipio_atual
    mun = municipio_atual()
    return {
        "app": "ERSUS 360",
        "versao": "1.0.0",
        "municipio": mun.nome,
        "uf": mun.uf,
        "ibge": mun.ibge,
        "modulos": [
            "FNS/Convênios", "Novo Financiamento APS", "APS", "Farmácia",
            "Vigilância", "RH", "Obras", "Patrimônio",
            "BI", "OCIS", "Portais", "Marketplace",
        ],
        "fns_sync_hora": settings.FNS_SYNC_HORA,
    }


# ── Município dos jobs sem sessão (scheduler/seeds) ─────────────────────────

async def _configurar_municipio_padrao():
    """Jobs agendados e seeds rodam fora de requisições: operam sobre Apuí/AM,
    como antes do multi-tenant, agora com o id real do banco (registros novos
    recebem municipio_id)."""
    from database import AsyncSessionLocal
    from sqlalchemy import select
    from models import Municipio
    from tenancy.contexto import IBGE_LEGADO, MunicipioContexto, configurar_municipio_padrao

    async with AsyncSessionLocal() as db:
        mun = (await db.execute(select(Municipio).where(Municipio.codigo_ibge == IBGE_LEGADO))).scalar_one_or_none()
    if mun:
        configurar_municipio_padrao(MunicipioContexto(
            id=mun.id, uuid=mun.uuid, ibge=mun.codigo_ibge, nome=mun.nome, uf=mun.uf, populacao=mun.populacao))


# ── Seed de dados iniciais ───────────────────────────────────────────────────

async def _seed_dados_iniciais():
    """Insere município e dados de exemplo se o banco estiver vazio."""
    from database import AsyncSessionLocal
    from sqlalchemy import select
    from models import Municipio, BlocoPacto, Indicador, Convenio
    from models.convenio import SituacaoConvenio
    from models.indicador import SituacaoIndicador

    async with AsyncSessionLocal() as db:
        # Município
        res = await db.execute(select(Municipio).where(Municipio.codigo_ibge == "1300144"))
        mun = res.scalar_one_or_none()
        if not mun:
            mun = Municipio(
                nome="APUÍ", uf="AM", codigo_ibge="1300144",
                populacao=20647,  # IBGE Censo 2022 — oficial confirmado via API
                cnpj_fundo="12.834.320/0001-26",
            )
            db.add(mun)
            await db.flush()
            logger.info("Município Apuí/AM criado (id=%s, pop=20647 IBGE Censo 2022)", mun.id)
        elif not mun.populacao:
            mun.populacao = 20647  # atualiza se estava sem população

        # Blocos de pacto
        blocos_nomes = [
            "Atenção Básica", "MAC", "Vigilância em Saúde",
            "Farmácia", "Custeio e investimento",
        ]
        for nome in blocos_nomes:
            res = await db.execute(select(BlocoPacto).where(BlocoPacto.nome == nome))
            if not res.scalar_one_or_none():
                db.add(BlocoPacto(nome=nome))

        await db.flush()

        # Indicadores PAS de exemplo (se não houver)
        res = await db.execute(select(Indicador).where(Indicador.municipio_id == mun.id))
        if not res.scalars().first():
            indicadores_seed = [
                ("Proporção de parto normal", "Saúde da Mulher", 95.0, SituacaoIndicador.ATINGIDO),
                ("Cobertura vacinal BCG", "Imunização", 92.0, SituacaoIndicador.ATINGIDO),
                ("Pré-natal 7+ consultas", "Saúde da Mulher", 85.0, SituacaoIndicador.ATINGIDO),
                ("Razão de exames citopatológicos", "Saúde da Mulher", 80.0, SituacaoIndicador.ATINGIDO),
                ("Cobertura da Estratégia de Saúde da Família", "APS", 68.0, SituacaoIndicador.EM_ANDAMENTO),
                ("Acompanhamento ICSAP", "APS", 63.0, SituacaoIndicador.EM_ANDAMENTO),
                ("Execução financeira MAC", "Financeiro", 41.0, SituacaoIndicador.NAO_ATINGIDO),
                ("Dispensação Farmácia Popular", "Farmácia", 28.0, SituacaoIndicador.NAO_ATINGIDO),
            ]
            for nome, eixo, valor, sit in indicadores_seed:
                db.add(Indicador(
                    municipio_id=mun.id,
                    indicador=nome,
                    eixo=eixo,
                    meta_prevista=100.0,
                    valor_alcancado=valor,
                    situacao=sit,
                    competencia="2026-06",
                ))

        # Convênios de exemplo
        res = await db.execute(select(Convenio).where(Convenio.municipio_id == mun.id))
        if not res.scalars().first():
            convs_seed = [
                ("793456/2024", "Atenção Básica — PAB Variável", SituacaoConvenio.VIGENTE, 890_000),
                ("793457/2024", "Média e Alta Complexidade — MAC", SituacaoConvenio.VIGENTE, 480_000),
                ("793458/2024", "Vigilância em Saúde", SituacaoConvenio.VIGENTE, 320_000),
                ("793459/2024", "Assistência Farmacêutica Básica", SituacaoConvenio.EM_EXECUCAO, 610_000),
            ]
            for num, obj, sit, valor in convs_seed:
                db.add(Convenio(
                    municipio_id=mun.id,
                    numero=num,
                    objeto=obj,
                    situacao=sit,
                    valor_contrato=float(valor),
                ))

        await db.commit()
        logger.info("Seed de dados concluído.")

    # Auto-seed repasses se a tabela estiver vazia
    from models import Repasse

    async with AsyncSessionLocal() as db2:
        res_rep = await db2.execute(select(Repasse))
        if not res_rep.scalars().first():
            from services.fns_service import fns_sync
            res_mun = await db2.execute(select(Municipio).where(Municipio.codigo_ibge == "1300144"))
            mun2 = res_mun.scalar_one_or_none()
            if mun2:
                try:
                    res = await fns_sync(mes=6, ano=2026, municipio_id=mun2.id, db=db2)
                    logger.info(
                        "Seed repasses FNS 2026/06: %s encontrados, %s novos, %s atualizados (%s).",
                        res.total_encontrados, res.novos_inseridos, res.atualizados, res.status,
                    )
                except Exception as exc:
                    logger.error("Erro ao seed repasses FNS: %s", exc, exc_info=True)


