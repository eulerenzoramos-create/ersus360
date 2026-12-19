"""
Radar APS — plano de ação do município (área restrita, sempre o município da sessão).

Os alertas da auditoria viram SUGESTÕES de ação; só entra no plano o que o gestor escolher. Prazo, ritmo, meta e
categoria profissional sugeridos são critério do ERSUS360, não norma, e podem ser mudados antes e depois de salvar.
As necessidades de capacitação alimentam a Academia ERSUS360.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.radar_aps_plano import RadarApsAcao, RadarApsAcompanhamento
from services import radar_aps_auditoria as auditoria
from services import radar_aps_painel as interno
from services import siaps_faixas as faixas

STATUS = {"nao_iniciada": "Não iniciada", "em_andamento": "Em andamento", "concluida": "Concluída", "cancelada": "Cancelada"}
ABERTAS = ("nao_iniciada", "em_andamento")
RITMOS = {"semanal": 7, "mensal": 31, "quadrimestral": 123}        # dias sem registro até pedir atualização
PRAZO_DIAS = {"alta": 15, "media": 30, "baixa": 60}
RITMO_POR_PRIORIDADE = {"alta": "semanal", "media": "mensal", "baixa": "quadrimestral"}

T_FIN, T_CNES, T_REG, T_IND, T_RIB = TEMAS = (
    "Financiamento da APS e repasses do FNS", "Cadastro, CNES e composição das equipes",
    "Registro no e-SUS APS, transmissão e conferência da validação", "Indicadores: leitura, metas e erros frequentes",
    "Equipes ribeirinhas e fluviais (eSFR, eSFF e UBSF)")

# regra do alerta → (categoria profissional, tema de capacitação, meta, resultado esperado). Vaga aberta não se resolve com curso.
MODELO: dict[str, tuple[str | None, str | None, str, str]] = {
    "financiamento": (None, T_FIN, "Nenhuma pendência da equipe na próxima parcela do e-Gestor.", "Pagamento da equipe sem suspensão nem desconto."),
    "sem_profissional": ("Profissional que falta na equipe", None, "Equipe mínima completa no CNES na próxima competência.", "Equipe completa e sem risco de suspensão."),
    "sem_producao": (None, T_REG, "Produção válida da equipe no próximo mês.", "Equipe fora da lista de ausência de envio."),
    "queda": (None, T_REG, "Produção do próximo mês de volta à média dos 3 meses anteriores.", "Atendimento e registro regulares."),
    "rejeitados": ("Profissionais que registram e responsável pelo envio", T_REG, "Menos de 5% de registros reprovados no próximo mês.", "Produção aceita e contada nos indicadores."),
    "divergencia": (None, T_CNES, "Mesmo INE e mesma composição no CNES, no SIAPS e no e-Gestor.", "Cadastros iguais nos três sistemas."),
    "menos_de_mil": ("Agente comunitário de saúde", None, "Território e cadastros conferidos, com o resultado registrado aqui.", "Causa do número baixo conhecida."),
    "abaixo_parametro": ("Agente comunitário de saúde", T_REG, "Pessoas que faltam para a classificação seguinte cadastradas.", "Dimensão Cadastro na classificação seguinte."),
    "inconsistencia": (None, None, "Dado capturado de novo e coerente, ou pergunta enviada ao Ministério.", "Numerador e denominador coerentes."),
    "perto": (None, T_IND, "Classificação seguinte no próximo quadrimestre.", "Equipe em uma classificação acima."),
    "indicador_baixo": (None, T_IND, "Indicador na faixa seguinte no próximo quadrimestre.", "Indicador em uma faixa acima."),
}
CATEGORIA_TIPO = {"eSB": "Cirurgião-dentista e auxiliar ou técnico em saúde bucal", "eMulti": "Profissionais da eMulti",
                  "eSF": "Médico, enfermeiro, técnico de enfermagem e ACS", "eAP": "Médico e enfermeiro",
                  "eSFR": "Médico, enfermeiro, técnico de enfermagem e ACS"}
ROTULO = {"regular": "Regular", "suficiente": "Suficiente", "bom": "Bom", "otimo": "Ótimo"}


def _sugestao(chave: str, prioridade: str, hoje: date, **k) -> dict:
    return {"chave": chave[:120], "prioridade": prioridade, "prazo": (hoje + timedelta(days=PRAZO_DIAS[prioridade])).isoformat(),
            "ritmo": RITMO_POR_PRIORIDADE[prioridade], **k}


async def _em_aberto(db: AsyncSession, municipio_id: int) -> set[str]:
    return set((await db.execute(select(RadarApsAcao.chave).where(
        RadarApsAcao.municipio_id == municipio_id, RadarApsAcao.excluido_em.is_(None), RadarApsAcao.status.in_(ABERTAS),
        RadarApsAcao.chave.is_not(None)))).scalars())


async def sugestoes(db: AsyncSession, municipio_id: int, ibge: str) -> list[dict]:
    """Uma ação por problema (regra, equipe e responsável) e, nos indicadores em Regular, uma por indicador."""
    hoje = date.today()
    aud = await auditoria.painel(db, municipio_id, ibge)
    mun = await interno.municipal(db, municipio_id, ibge)
    unidade = {e["ine"]: e["ubs"] for e in mun["equipes"]}
    saida: dict[str, dict] = {}
    for a in aud["alertas"]:
        if a["regra"] == "indicador_baixo":
            continue
        chave = f"{a['regra']}|{a['ine']}|{a['responsavel']}"
        if chave in saida:                        # dois alertas do mesmo problema: uma ação só, com as duas evidências
            saida[chave]["evidencia"] += " " + a["evidencia"]
            continue
        cat, tema, meta, res = MODELO[a["regra"]]
        saida[chave] = _sugestao(chave, a["prioridade"], hoje, ine=a["ine"], equipe=a["equipe"], tipo=a["tipo"], unidade=unidade.get(a["ine"]),
                                 indicador=None, categoria=cat or CATEGORIA_TIPO.get(a["tipo"]), problema=a["titulo"], evidencia=a["evidencia"],
                                 fonte=a["fonte"], causa=a["hipotese"], acao=a["acao"], responsavel=a["responsavel"], meta=meta,
                                 resultado_esperado=res, capacitacao=T_RIB if a["tipo"] == "eSFR" and tema else tema)
    _cat, tema, _meta, res = MODELO["indicador_baixo"]
    q = mun["quadrimestre"]
    for i in mun["indicadores_atencao"]:
        if i["codigo"] is None:
            continue
        faixa = (faixas.textos(i["codigo"], q) or {}).get("suficiente")
        for e in i["abaixo_de_bom"]:
            if e["classificacao"] != "regular":
                continue
            chave = f"indicador_baixo|{e['ine']}|{i['codigo']}"
            obtido = "" if e["resultado"] is None else f", com resultado {auditoria._nt(e['resultado'])}"
            saida[chave] = _sugestao(
                chave, "media", hoje, ine=e["ine"], equipe=e["equipe"], tipo=i["tipo"], unidade=unidade.get(e["ine"]), indicador=i["nome"],
                categoria=CATEGORIA_TIPO.get(i["tipo"]), problema=f"{i['nome']} em Regular",
                evidencia=f"Classificação Regular no {mun['quadrimestre_nome']}{obtido}.",
                fonte="SIAPS, " + mun["quadrimestre_nome"] + (" (preliminar)" if mun["preliminar"] else ""),
                causa="Boas práticas não realizadas ou não registradas.",
                acao="Conferir a ficha técnica do indicador, listar no PEC quem falta atender e organizar a busca ativa.",
                responsavel=auditoria.BUCAL if i["tipo"] == "eSB" else auditoria.APS,
                meta=f"Chegar à faixa Suficiente ({faixa}) no próximo quadrimestre." if faixa else _meta, resultado_esperado=res, capacitacao=tema)
    no_plano = await _em_aberto(db, municipio_id)
    return [s for s in saida.values() if s["chave"] not in no_plano]


def como_dict(a: RadarApsAcao, registros: list[RadarApsAcompanhamento], hoje: date | None = None) -> dict:
    hoje = hoje or date.today()
    ultimo = max([r.em for r in registros], default=None) or a.criado_em
    aberta = a.status in ABERTAS
    return {**{c: getattr(a, c) for c in ("id", "chave", "ine", "equipe", "tipo", "unidade", "indicador", "categoria", "problema", "evidencia", "fonte",
                                          "causa", "acao", "responsavel", "meta", "resultado_esperado", "prioridade", "ritmo", "capacitacao",
                                          "status", "evidencia_conclusao", "criado_por")},
            "status_nome": STATUS[a.status], "prazo": a.prazo.isoformat() if a.prazo else None,
            "concluido_em": a.concluido_em.date().isoformat() if a.concluido_em else None, "criado_em": a.criado_em.date().isoformat(),
            "atrasada": bool(aberta and a.prazo and a.prazo < hoje),
            "pedir_atualizacao": aberta and (hoje - ultimo.date()).days >= RITMOS[a.ritmo],
            "acompanhamentos": [{"em": r.em.date().isoformat(), "status": STATUS[r.status], "texto": r.texto, "por": r.por}
                                for r in sorted(registros, key=lambda r: r.id, reverse=True)]}


async def acoes(db: AsyncSession, municipio_id: int) -> list[dict]:
    regs = (await db.execute(select(RadarApsAcao).where(RadarApsAcao.municipio_id == municipio_id, RadarApsAcao.excluido_em.is_(None)))).scalars().all()
    por: dict[int, list] = {}
    for r in (await db.execute(select(RadarApsAcompanhamento).where(RadarApsAcompanhamento.municipio_id == municipio_id))).scalars():
        por.setdefault(r.acao_id, []).append(r)
    itens = [como_dict(a, por.get(a.id, [])) for a in regs]
    itens.sort(key=lambda a: (a["status"] not in ABERTAS, not a["atrasada"], auditoria.PRIORIDADES.index(a["prioridade"]), a["prazo"] or "9999", a["id"]))
    return itens


async def criar(db: AsyncSession, municipio_id: int, novas: list[dict], por: str) -> tuple[list[int], int]:
    """Grava as ações escolhidas. Problema que já tem ação em aberto não é repetido."""
    vistas = await _em_aberto(db, municipio_id)
    criadas, repetidas = [], 0
    for n in novas:
        if n.get("chave") and n["chave"] in vistas:
            repetidas += 1
            continue
        if n.get("chave"):
            vistas.add(n["chave"])
        a = RadarApsAcao(municipio_id=municipio_id, criado_por=por, atualizado_por=por,
                         **{**n, "prioridade": n.get("prioridade") or "media", "ritmo": n.get("ritmo") or "mensal"})
        db.add(a)
        criadas.append(a)
    await db.commit()
    return [a.id for a in criadas], repetidas


async def painel(db: AsyncSession, municipio_id: int) -> dict:
    itens = await acoes(db, municipio_id)
    ab = [a for a in itens if a["status"] in ABERTAS]
    return {"acoes": itens, "temas": TEMAS, "resumo": {
        "abertas": len(ab), "atrasadas": sum(a["atrasada"] for a in ab), "pedir_atualizacao": sum(a["pedir_atualizacao"] for a in ab),
        "concluidas": sum(a["status"] == "concluida" for a in itens)}}


async def capacitacao(db: AsyncSession, municipio_id: int) -> dict:
    """Necessidades de capacitação das ações em aberto, por tema. Alimenta a Academia ERSUS360."""
    por: dict[str, dict] = {}
    for a in await acoes(db, municipio_id):
        if a["status"] in ABERTAS and a["capacitacao"]:
            t = por.setdefault(a["capacitacao"], {"tema": a["capacitacao"], "acoes": 0, "equipes": set(), "categorias": set()})
            t["acoes"] += 1
            t["equipes"].add(a["equipe"] or "Município")
            if a["categoria"]:
                t["categorias"].add(a["categoria"])
    return {"temas": sorted(({**t, "equipes": sorted(t["equipes"]), "categorias": sorted(t["categorias"])} for t in por.values()),
                            key=lambda t: (-t["acoes"], t["tema"]))}


def acompanhar(a: RadarApsAcao, status: str, texto: str, por: str, evidencia: str | None = None) -> RadarApsAcompanhamento:
    """Muda a situação e deixa o registro. Concluir exige evidência; reabrir apaga a data de conclusão, não o histórico."""
    if status == "concluida" and not (evidencia or "").strip():
        raise ValueError("Informe a evidência de conclusão.")
    agora = datetime.utcnow()
    a.status, a.atualizado_por, a.atualizado_em = status, por, agora
    a.concluido_em = agora if status == "concluida" else None
    a.evidencia_conclusao = evidencia.strip() if status == "concluida" else None
    if status == "concluida":
        texto = f"{texto} Evidência: {evidencia.strip()}"
    return RadarApsAcompanhamento(municipio_id=a.municipio_id, acao_id=a.id, status=status, texto=texto, por=por, em=agora)
