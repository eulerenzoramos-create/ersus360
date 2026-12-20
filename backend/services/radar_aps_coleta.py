"""
Radar APS — coleta pública em lote, por UF (sem login).

  SIAPS  POST apisiaps.saude.gov.br/api/public/componente/indicador-quadrimestre/filtro
         aceita a lista de municípios; em 19/12/2026 os 62 do Amazonas vieram em uma chamada por quadrimestre.
  SUS    apidadosabertos.saude.gov.br — região e macrorregião de saúde de cada município.
  IBGE   servicodados.ibge.gov.br — localidades, estimativa de população (tabela 6579) e malha municipal.

A API do SIAPS é a usada pelo portal público; não há documentação oficial localizada, então pode mudar.
Regras: resposta vazia ou falha nunca apaga o que já foi guardado; município ausente da resposta mantém a
última versão conhecida; só nasce versão nova quando o conteúdo muda.
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta

import httpx
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models.radar_aps import RadarApsColeta, RadarApsMalha, RadarApsMunicipio, RadarApsRegiaoSaude, RadarApsResultado
from services import siaps_publico as sp

logger = logging.getLogger(__name__)

IBGE = "https://servicodados.ibge.gov.br/api"
REGIOES = "https://apidadosabertos.saude.gov.br/macrorregiao-e-regiao-de-saude/municipio"
TIMEOUT = 60
LOTE = 100                         # municípios por chamada (o AM inteiro cabe em uma)
SIMULTANEAS = 3
INTERVALO_MINIMO = timedelta(minutes=10)
COD_UF = {"RO": 11, "AC": 12, "AM": 13, "RR": 14, "PA": 15, "AP": 16, "TO": 17, "MA": 21, "PI": 22, "CE": 23,
          "RN": 24, "PB": 25, "PE": 26, "AL": 27, "SE": 28, "BA": 29, "MG": 31, "ES": 32, "RJ": 33, "SP": 35,
          "PR": 41, "SC": 42, "RS": 43, "MS": 50, "MT": 51, "GO": 52, "DF": 53}


NOME_UF = {"RO": "Rondônia", "AC": "Acre", "AM": "Amazonas", "RR": "Roraima", "PA": "Pará", "AP": "Amapá", "TO": "Tocantins",
           "MA": "Maranhão", "PI": "Piauí", "CE": "Ceará", "RN": "Rio Grande do Norte", "PB": "Paraíba", "PE": "Pernambuco",
           "AL": "Alagoas", "SE": "Sergipe", "BA": "Bahia", "MG": "Minas Gerais", "ES": "Espírito Santo", "RJ": "Rio de Janeiro",
           "SP": "São Paulo", "PR": "Paraná", "SC": "Santa Catarina", "RS": "Rio Grande do Sul", "MS": "Mato Grosso do Sul",
           "MT": "Mato Grosso", "GO": "Goiás", "DF": "Distrito Federal"}


class ColetaIndisponivel(RuntimeError):
    pass


class ColetaRecente(RuntimeError):
    pass


def ufs_habilitadas() -> list[str]:
    """UFs do Radar. Padrão: Amazonas (piloto). Ampliar com RADAR_APS_UFS="AM,RO,…" ou "BR" (as 27)."""
    if os.getenv("RADAR_APS_UFS", "").strip().upper() == "BR":
        return list(COD_UF)
    return [u for u in (x.strip().upper() for x in os.getenv("RADAR_APS_UFS", "AM").split(",")) if u in COD_UF]


def _contagem(i: dict) -> dict:
    return {"otimo": i.get("qtdClassificacaoOtimo") or 0, "bom": i.get("qtdClassificacaoBom") or 0,
            "suficiente": i.get("qtdClassificacaoSuficiente") or 0, "regular": i.get("qtdClassificacaoRegular") or 0}


def separar_por_municipio(dados: dict) -> dict[str, dict]:
    """Resposta em lote do SIAPS → {ibge6: {componentes, indicadores, dimensoes}}, em ordem estável."""
    saida: dict[str, dict] = {}

    def de(i: dict) -> dict:
        return saida.setdefault(str(i["coMunicipioIbge"])[:6], {"componentes": [], "indicadores": [], "dimensoes": []})

    for i in dados.get("classificacaoFinalComponente") or []:
        de(i)["componentes"].append({"origem": i["tipoOrigem"], "equipe": i["sgEquipe"], **_contagem(i)})
    for i in dados.get("conceitoPorIndicadorQualidade") or []:
        de(i)["indicadores"].append({"co": i["coTipoIndicador"], "nome": i["noIndicador"], "equipe": i["sgEquipe"],
                                     **_contagem(i)})
    for i in dados.get("classificacaoFinalPorDimensaoCvat") or []:
        de(i)["dimensoes"].append({"co": i["coTipoIndicador"], "nome": i["noDimensao"], "equipe": i["sgEquipe"],
                                   **_contagem(i)})
    for m in saida.values():
        m["componentes"].sort(key=lambda x: (x["origem"], x["equipe"]))
        m["indicadores"].sort(key=lambda x: (x["co"], x["equipe"]))
        m["dimensoes"].sort(key=lambda x: (x["co"], x["equipe"]))
    return {k: v for k, v in saida.items() if v["componentes"]}


async def _municipios(client: httpx.AsyncClient, db: AsyncSession, uf: str) -> list[str]:
    cod = COD_UF[uf]
    r = await client.get(f"{IBGE}/v1/localidades/estados/{uf}/municipios")
    r.raise_for_status()
    lista = r.json()
    if not lista:
        raise ColetaIndisponivel("IBGE não devolveu os municípios da UF")
    pop: dict[str, tuple[int, int]] = {}
    r = await client.get(f"{IBGE}/v3/agregados/6579/periodos/-1/variaveis/9324",
                         params={"localidades": f"N6[N3[{cod}]]"})
    r.raise_for_status()
    for s in r.json()[0]["resultados"][0]["series"]:
        for ano, v in s["serie"].items():
            if str(v).isdigit():
                pop[str(s["localidade"]["id"])] = (int(v), int(ano))
    existentes = {m.ibge6: m for m in (await db.execute(
        select(RadarApsMunicipio).where(RadarApsMunicipio.uf == uf))).scalars()}
    for i in lista:
        ibge7 = str(i["id"])
        imed = i.get("regiao-imediata") or {}
        inter = imed.get("regiao-intermediaria") or {}
        m = existentes.get(ibge7[:6])
        if m is None:
            m = RadarApsMunicipio(ibge6=ibge7[:6], ibge7=ibge7, uf=uf, nome=i["nome"])
            db.add(m)
        m.nome, m.regiao_imediata, m.regiao_intermediaria = i["nome"], imed.get("nome"), inter.get("nome")
        m.regiao = ((inter.get("UF") or {}).get("regiao") or {}).get("nome")
        if ibge7 in pop:
            m.populacao, m.populacao_ano = pop[ibge7]
        m.atualizado_em = datetime.utcnow()
    return [str(i["id"])[:6] for i in lista]


async def _malha(client: httpx.AsyncClient, db: AsyncSession, uf: str) -> None:
    """A malha muda raramente: busca uma vez. Falha aqui não derruba a coleta (só fica sem mapa)."""
    if await db.get(RadarApsMalha, uf):
        return
    try:
        r = await client.get(f"{IBGE}/v3/malhas/estados/{COD_UF[uf]}", params={
            "formato": "application/vnd.geo+json", "qualidade": "minima", "intrarregiao": "municipio"})
        r.raise_for_status()
        g = r.json()
        if g.get("features"):
            db.add(RadarApsMalha(uf=uf, geojson=g))
    except (httpx.HTTPError, ValueError) as e:
        logger.warning("Radar APS: malha do IBGE indisponível para %s: %s", uf, e)


async def _regioes_saude(client: httpx.AsyncClient, db: AsyncSession, uf: str) -> None:
    """Falha aqui não derruba a coleta: ficam as regiões já guardadas (ou só a região do IBGE)."""
    try:
        r = await client.get(REGIOES, params={"sigla_uf": uf, "limit": 860, "offset": 0})      # MG, a maior, tem 853
        r.raise_for_status()
        linhas = [{"ibge6": str(i["codigo_municipio"])[:6], "uf": uf,
                   "regiao_co": str(i["codigo_regiao_saude"]), "regiao_nome": i["regiao_saude"].strip(),
                   "macro_co": str(i["codigo_macrorregiao_saude"]), "macro_nome": i["macrorregiao_saude"].strip(),
                   "atualizado_em": datetime.utcnow()}
                  for i in r.json()["macrorregiao_regiao_saude_municipios"] if str(i["codigo_uf"]) == str(COD_UF[uf])]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as e:
        logger.warning("Radar APS: regiões de saúde indisponíveis para %s: %s", uf, e)
        return
    for linha in linhas:
        await db.merge(RadarApsRegiaoSaude(**linha))


async def _guardar(db: AsyncSession, uf: str, quad: str, por_mun: dict[str, dict], resumo: dict) -> None:
    atuais = {r.ibge6: r for r in (await db.execute(select(RadarApsResultado).where(
        RadarApsResultado.uf == uf, RadarApsResultado.quadrimestre == quad,
        RadarApsResultado.ativa.is_(True)))).scalars()}
    agora = datetime.utcnow()
    for ibge6, d in por_mun.items():
        h, atual = sp._hash(d), atuais.get(ibge6)
        if atual and atual.hash == h:
            atual.verificado_em = agora
            resumo["sem_mudanca"] += 1
            continue
        if atual:
            atual.ativa = False
        db.add(RadarApsResultado(ibge6=ibge6, uf=uf, quadrimestre=quad, **d, hash=h,
                                 versao=atual.versao + 1 if atual else 1, coletado_em=agora, verificado_em=agora))
        resumo["revisados" if atual else "novos"] += 1


async def _buscar_quadrimestres(client: httpx.AsyncClient, codigos: list[str], quads: list[str]) -> list[dict]:
    """Um dicionário por quadrimestre, com poucas chamadas ao mesmo tempo para não pesar na fonte."""
    vagas = asyncio.Semaphore(SIMULTANEAS)

    async def um(q: str) -> dict[str, dict]:
        por_mun: dict[str, dict] = {}
        for n in range(0, len(codigos), LOTE):
            async with vagas:
                r = await client.post(f"{sp.BASE}/componente/indicador-quadrimestre/filtro", json={
                    "coMunicipioIbge": codigos[n:n + LOTE], "nuQuadrimestre": [q]})
            r.raise_for_status()
            por_mun.update(separar_por_municipio(r.json()))
        return por_mun
    return list(await asyncio.gather(*(um(q) for q in quads)))


async def ultima_coleta(db: AsyncSession, uf: str, so_sucesso: bool = False) -> RadarApsColeta | None:
    q = select(RadarApsColeta).where(RadarApsColeta.uf == uf)
    if so_sucesso:
        q = q.where(RadarApsColeta.sucesso.is_(True))
    return (await db.execute(q.order_by(desc(RadarApsColeta.id)).limit(1))).scalar_one_or_none()


async def sincronizar_uf(db: AsyncSession, uf: str, forcar: bool = False, intervalo: timedelta = INTERVALO_MINIMO) -> dict:
    """Coleta todos os quadrimestres publicados da UF. A falha desfaz a coleta inteira e fica registrada."""
    if uf not in COD_UF:
        raise ValueError(f"UF inválida: {uf}")
    inicio = datetime.utcnow()
    ultima = await ultima_coleta(db, uf)
    if not forcar and ultima and ultima.sucesso and inicio - ultima.iniciado_em < intervalo:
        raise ColetaRecente("Os dados foram atualizados há pouco.")
    resumo: dict = {"municipios": 0, "quadrimestres": [], "novos": 0, "revisados": 0, "sem_mudanca": 0}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            codigos = await _municipios(client, db, uf)
            resumo["municipios"] = len(codigos)
            quads = await sp.buscar_quadrimestres(client)
            for q, por_mun in zip(quads, await _buscar_quadrimestres(client, codigos, quads)):
                if por_mun:
                    await _guardar(db, uf, q, por_mun, resumo)
                    resumo["quadrimestres"].append(q)
            if not resumo["quadrimestres"]:
                raise ColetaIndisponivel("SIAPS respondeu sem nenhum resultado para a UF")
            await _malha(client, db, uf)
            await _regioes_saude(client, db, uf)
        fim = datetime.utcnow()
        db.add(RadarApsColeta(uf=uf, iniciado_em=inicio, concluido_em=fim, sucesso=True,
                              duracao_s=(fim - inicio).total_seconds(), resumo=resumo))
        await db.commit()
    except IntegrityError as e:          # botão e rotina diária ao mesmo tempo: vale a coleta que gravou primeiro
        await db.rollback()
        logger.warning("Radar APS: gravação simultânea em %s: %s", uf, e.orig)
        raise ColetaRecente("Outra atualização deste estado terminou agora.") from e
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, ColetaIndisponivel) as e:
        await db.rollback()
        fim = datetime.utcnow()
        db.add(RadarApsColeta(uf=uf, iniciado_em=inicio, concluido_em=fim, sucesso=False,
                              duracao_s=(fim - inicio).total_seconds(), erro=f"{type(e).__name__}: {e}"[:1000]))
        await db.commit()
        raise ColetaIndisponivel("Fonte pública (SIAPS ou IBGE) indisponível. Os dados anteriores foram mantidos.") from e
    return resumo
