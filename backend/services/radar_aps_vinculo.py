"""
Radar APS — cálculo do componente Vínculo e Acompanhamento Territorial, simulação e causas prováveis.

Regra: Nota Técnica nº 30/2025-CGESCO/DESCO/SAPS/MS (SEI 0049700833, 23/09/2025), que detalha a Portaria SAPS/MS
nº 161/2024 e a Seção II da PRC 6/2017 (PRT GM/MS 3.493/2024):
  cadastro       = (só individual × 0,75 + individual e domiciliar × 1,5) ÷ parâmetro          → escore X (até 3)
  acompanhamento = (sem critério × 1,0 + idoso/criança × 1,2 + BPC/PBF × 1,3 + os dois × 2,5) ÷ parâmetro
                                                                                              → escore Y (até 7)
  satisfação     = +0,15 (menos de 5% dos atendimentos avaliados) ou +0,30 (5% ou mais), Y limitado a 7
  nota = X + Y: > 8,5 Ótimo; 7 a 8,5 Bom; 5 a 6,9 Suficiente; < 5 Regular.

A nota que vale é a publicada pelo SIAPS. Aqui o cálculo serve para explicar essa nota (e conferir se ela é
reproduzida) e para SIMULAR cenários, sempre identificados como simulação. Entram só totais por equipe.
"""
from __future__ import annotations

import json
import math

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.egestor_ausencia import EgestorAusencia, EgestorAusenciaColeta
from models.equipe_siaps import EquipeSiaps
from models.radar_aps import RadarApsMunicipio
from models.siaps_relatorio import SiapsRelatorio
from services import aps_parametros as ap
from services.siaps_quadrimestral import faixa_componente_ii

NORMA = "Nota Técnica nº 30/2025-CGESCO/DESCO/SAPS/MS"
CADASTRO = (("A", "Só cadastro individual", 0.75), ("B", "Cadastro individual e domiciliar", 1.5))
ACOMPANHAMENTO = (("D", "Sem critério de vulnerabilidade", 1.0), ("E", "Pessoa idosa ou criança", 1.2),
                  ("F", "Beneficiária do BPC ou PBF", 1.3), ("G", "Idosa ou criança e beneficiária", 2.5))
# (classe, resultado mínimo em %, inclui o mínimo, escore X, escore Y)
FAIXAS = (("otimo", 85, False, 3.0, 7.0), ("bom", 65, True, 2.25, 5.25), ("suficiente", 45, True, 1.5, 3.5),
          ("regular", 0, True, 0.75, 1.75))
ORDEM = ("regular", "suficiente", "bom", "otimo")
SATISFACAO = {"nenhuma": 0.0, "abaixo5": 0.15, "acima5": 0.30}
PORTES = (("ate20mil", 20_000), ("ate50mil", 50_000), ("ate100mil", 100_000), ("acima100mil", None))
LIMITE_MAXIMO = 1.5     # 50% acima do parâmetro (PRC 6/2017, art. 11, § 2º); acima dele a classe máxima é Bom (§ 5º)
MESES_AUSENCIA = 12


def _v(l: dict, k: str) -> float:
    return l.get(k) or 0


def _faixa(pct: float) -> tuple:
    # arredonda só para tirar o ruído do ponto flutuante: 45% exatos continuam 45%
    p = round(pct, 6)
    return next(f for f in FAIXAS if p > f[1] or (f[2] and p >= f[1]))


def _dimensao(l: dict, itens, parametro: float, i_escore: int) -> dict:
    parcelas = [{"codigo": k, "rotulo": r, "pessoas": _v(l, k), "fator": f, "pontos": round(_v(l, k) * f, 2)}
                for k, r, f in itens]
    soma = sum(_v(l, k) * f for k, _r, f in itens)
    pct = 100 * soma / parametro
    fx = _faixa(pct)
    return {"parcelas": parcelas, "soma": round(soma, 2), "resultado": round(pct, 2), "classificacao": fx[0],
            "escore": fx[i_escore]}


def satisfacao_de(l: dict) -> str:
    """Faixa do bônus pelos atendimentos avaliados. Sem avaliação informada, o SIAPS não soma bônus."""
    sujeitos, avaliados = _v(l, "I"), _v(l, "J")
    if not sujeitos or not avaliados:
        return "nenhuma"
    return "acima5" if avaliados / sujeitos >= 0.05 else "abaixo5"


def calcular(l: dict, parametro: float, satisfacao: str | None = None) -> dict:
    """Memória de cálculo de uma equipe. `l` usa as letras do relatório CVAT do SIAPS (A, B, D, E, F, G, I, J)."""
    sat = satisfacao or satisfacao_de(l)
    cad = _dimensao(l, CADASTRO, parametro, 3)
    aco = _dimensao(l, ACOMPANHAMENTO, parametro, 4)
    y = min(7.0, aco["escore"] + SATISFACAO[sat])
    nota = round(cad["escore"] + y, 2)
    cadastradas, limite = _v(l, "A") + _v(l, "B"), parametro * LIMITE_MAXIMO
    classe = faixa_componente_ii(nota)
    excede = cadastradas > limite
    return {"parametro": parametro, "cadastro": cad, "acompanhamento": aco, "satisfacao": sat,
            "bonus": round(y - aco["escore"], 2), "nota": nota, "classificacao": classe,
            "cadastradas": cadastradas, "acompanhadas": sum(_v(l, k) for k, _r, _f in ACOMPANHAMENTO),
            "limite_maximo": limite, "acima_do_limite": excede,
            "classificacao_para_pagamento": "bom" if excede and classe == "otimo" else classe}


def _faltam(soma: float, parametro: float, minimo: float, inclui: bool, peso: float) -> int:
    """Pessoas (de peso `peso`) que faltam para o resultado entrar na faixa."""
    alvo = minimo * parametro / 100
    x = (alvo - soma) / peso
    if x < 0 or (x == 0 and inclui):
        return 0
    n = math.ceil(round(x, 6))
    return n if inclui or soma + n * peso > alvo + 1e-9 else n + 1


def proxima_classificacao(l: dict, parametro: float) -> dict | None:
    """Menor número de pessoas que leva a equipe à classificação seguinte. Supõe que as novas pessoas tenham
    cadastro individual e domiciliar e que as novas acompanhadas tenham o perfil médio das atuais."""
    m = calcular(l, parametro)
    if m["classificacao"] == "otimo":
        return None
    alvo = ORDEM[ORDEM.index(m["classificacao"]) + 1]
    sc, sa = m["cadastro"]["soma"], m["acompanhamento"]["soma"]
    peso = sa / m["acompanhadas"] if m["acompanhadas"] else 1.0
    sem_acomp = max(0, m["cadastradas"] - m["acompanhadas"])
    opcoes = []
    for fx in FAIXAS:
        for fy in FAIXAS:
            if fx[3] < m["cadastro"]["escore"] or fy[4] < m["acompanhamento"]["escore"]:
                continue
            nota = round(fx[3] + min(7.0, fy[4] + SATISFACAO[m["satisfacao"]]), 2)
            if ORDEM.index(faixa_componente_ii(nota)) < ORDEM.index(alvo):
                continue
            nc = _faltam(sc, parametro, fx[1], fx[2], 1.5)
            na = _faltam(sa, parametro, fy[1], fy[2], peso)
            opcoes.append({"cadastrar": max(nc, na - sem_acomp, 0), "acompanhar": na, "nota": nota})
    melhor = min(opcoes, key=lambda o: (o["cadastrar"] + o["acompanhar"], -o["nota"]))
    so_bonus = faixa_componente_ii(calcular(l, parametro, "acima5")["nota"])
    return {"alvo": alvo, **melhor, "peso_medio": round(peso, 3),
            "satisfacao_basta": ORDEM.index(so_bonus) >= ORDEM.index(alvo)}


def _mudou(antes: dict, depois: dict) -> bool:
    return ORDEM.index(depois["classificacao"]) > ORDEM.index(antes["classificacao"])


def _todas_acompanhadas(l: dict) -> dict:
    """Mesma equipe com 100% das pessoas cadastradas acompanhadas, mantendo o perfil atual."""
    h = sum(_v(l, k) for k, _r, _f in ACOMPANHAMENTO)
    f = max(1.0, (_v(l, "A") + _v(l, "B")) / h) if h else 1.0
    return {**l, **{k: _v(l, k) * f for k, _r, _f in ACOMPANHAMENTO}}


def _soma_linhas(linhas: list[dict], divisor: int) -> dict:
    return {k: sum(_v(l, k) for l in linhas) / divisor for k in "ABDEFGIJ"}


def cenarios(l: dict, parametro: float, iguais: list[dict], menor: float | None) -> list[dict]:
    """Cenários alternativos prontos. `iguais` = equipes do mesmo tipo e parâmetro; `menor` = parâmetro do porte
    até 20 mil habitantes."""
    def c(id_, nome, nota, linha, par=parametro, sat=None):
        r = calcular(linha, par, sat)
        return {"id": id_, "nome": nome, "observacao": nota, "nota": r["nota"], "classificacao": r["classificacao"],
                "cadastro": r["cadastro"]["resultado"], "acompanhamento": r["acompanhamento"]["resultado"],
                "parametro": par}
    saida = [c("todas", "Todas as pessoas cadastradas acompanhadas",
               "Mantém o perfil de vulnerabilidade atual.", _todas_acompanhadas(l)),
             c("completo", "Todos os cadastros completos",
               "Quem só tem cadastro individual passa a ter também o domiciliar.", {**l, "A": 0, "B": _v(l, "A") + _v(l, "B")}),
             c("satisfacao", "5% ou mais dos atendimentos avaliados",
               "A avaliação é espontânea, feita pelo usuário no Meu SUS Digital.", l, sat="acima5")]
    if len(iguais) > 1:
        saida.append(c("divisao", "Pessoas divididas por igual entre as equipes",
                       f"Média das {len(iguais)} equipes com o mesmo parâmetro. Uma redistribuição real depende do território.",
                       _soma_linhas(iguais, len(iguais)), sat=satisfacao_de(l)))
    if menor and menor < parametro:
        saida.append(c("porte", f"Parâmetro de {menor:,.0f} pessoas".replace(",", "."),
                       "É o de municípios com até 20 mil habitantes. Não se aplica a este porte; só mostra o peso do parâmetro.",
                       l, menor))
    return saida


def _causa(id_: str, nome: str, situacao: str, confianca: str | None, evidencia: str) -> dict:
    return {"id": id_, "nome": nome, "situacao": situacao, "confianca": confianca, "evidencia": evidencia}


def _nt(v: float) -> str:
    s = f"{v:,.2f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


ROT = ap.ROTULO_CLASSE


def causas(l: dict, m: dict, esperados: dict[str, float], iguais: list[dict], ausencia: dict | None) -> list[dict]:
    """Testa cada hipótese. 'contribui' = corrigir só aquilo mudaria a classificação; 'nao_explica' = não mudaria;
    'verificar' = há indício, sem prova; 'sem_dado' = a fonte disponível não permite testar."""
    P, c0 = m["parametro"], ROT[m["classificacao"]]
    if m["classificacao"] == "otimo":
        return []
    saida = []
    # 1. acompanhamento
    r = calcular(_todas_acompanhadas(l), P)
    pct = 100 * m["acompanhadas"] / m["cadastradas"] if m["cadastradas"] else 0
    base = (f"{_nt(m['acompanhadas'])} das {_nt(m['cadastradas'])} pessoas cadastradas estão acompanhadas ({_nt(round(pct, 1))}%). "
            f"Com todas acompanhadas, a nota iria de {_nt(m['nota'])} para {_nt(r['nota'])} ({ROT[r['classificacao']]}).")
    saida.append(_causa("acompanhamento", "Insuficiência de acompanhamento", "contribui" if _mudou(m, r) else "nao_explica", "alta", base))
    # 2. poucas pessoas para o parâmetro
    menor = min(m["cadastro"]["resultado"], m["acompanhamento"]["resultado"])
    prox = proxima_classificacao(l, P)
    saida.append(_causa("populacao", "Poucas pessoas vinculadas para o parâmetro",
                        "contribui" if prox and prox["cadastrar"] > 0 else "nao_explica", "alta",
                        f"O parâmetro é {_nt(P)} e a equipe tem {_nt(m['cadastradas'])} pessoas com cadastro válido. O menor "
                        f"resultado entre as duas dimensões é {_nt(menor)}%. Para chegar a {ROT[prox['alvo']]} faltam ao menos "
                        f"{_nt(prox['cadastrar'])} pessoas novas com cadastro completo."))
    # 3. cadastro
    r = calcular({**l, "A": 0, "B": _v(l, "A") + _v(l, "B")}, P)
    saida.append(_causa("cadastro", "Inconsistência cadastral", "contribui" if _mudou(m, r) else "nao_explica", "media",
                        f"{_nt(_v(l, 'A'))} pessoas têm só o cadastro individual. Completar todos levaria a nota a {_nt(r['nota'])}. "
                        "O relatório do SIAPS não mostra cadastro vencido há mais de 24 meses, cadastro rápido nem registro fora de "
                        "área: isso só se confere no PEC."))
    # 4. transmissão
    if ausencia is None:
        saida.append(_causa("transmissao", "Problemas de transmissão", "sem_dado", None,
                            "A ausência de envio ainda não foi consultada no e-Gestor para este município."))
    elif ausencia["meses"]:
        saida.append(_causa("transmissao", "Problemas de transmissão", "verificar", "media",
                            f"O e-Gestor registrou ausência de produção válida em {', '.join(ausencia['meses'])}. "
                            "Contatos desses meses podem não ter contado no acompanhamento de 12 meses."))
    else:
        saida.append(_causa("transmissao", "Problemas de transmissão", "nao_explica", "media",
                            f"Nenhuma ausência de produção nas {ausencia['coletas']} competências consultadas no e-Gestor. "
                            "Registro rejeitado individualmente não aparece nessa fonte."))
    # 5. distribuição territorial
    if len(iguais) > 1:
        r = calcular(_soma_linhas(iguais, len(iguais)), P, m["satisfacao"])
        cads = sorted(_v(x, "A") + _v(x, "B") for x in iguais)
        saida.append(_causa("territorio", "Distribuição territorial", "contribui" if _mudou(m, r) else "nao_explica", "media",
                            f"As {len(iguais)} equipes com o mesmo parâmetro têm de {_nt(cads[0])} a {_nt(cads[-1])} pessoas. Com divisão "
                            f"igual, cada uma teria nota {_nt(r['nota'])} ({ROT[r['classificacao']]}); esta tem {_nt(m['nota'])} ({c0})."))
    else:
        saida.append(_causa("territorio", "Distribuição territorial", "sem_dado", None,
                            "Não há outra equipe com o mesmo parâmetro para comparar."))
    # 6. parâmetro
    if not esperados:
        saida.append(_causa("parametro", "Aplicação do parâmetro populacional", "sem_dado", None,
                            "A população do IBGE ou o parâmetro desta modalidade não está disponível para conferir."))
    elif P in esperados.values():
        saida.append(_causa("parametro", "Aplicação do parâmetro populacional", "nao_explica", "alta",
                            f"O SIAPS usou {_nt(P)}, o valor da norma para o porte do município."))
    else:
        saida.append(_causa("parametro", "Aplicação do parâmetro populacional", "verificar", "alta",
                            f"O SIAPS usou {_nt(P)}, mas a norma prevê {' ou '.join(_nt(v) for v in sorted(set(esperados.values())))} "
                            "para o porte do município."))
    # 7. regra de vinculação
    dif = m["acompanhadas"] - _v(l, "K")
    saida.append(_causa("vinculacao", "Regra de vinculação", "verificar" if dif > 0 else "sem_dado", "baixa" if dif > 0 else None,
                        (f"Há {_nt(dif)} pessoas acompanhadas que não aparecem como vinculadas. " if dif > 0 else "")
                        + "Quem tem cadastro em mais de uma equipe fica com a que fez mais atendimentos em um ano, depois com a do "
                          "atendimento mais recente. O relatório não informa quantas pessoas foram para outra equipe."))
    # 8. modalidade
    saida.append(_causa("modalidade", "Particularidade da modalidade", "nao_explica", "alta",
                        f"O SIAPS avalia esta equipe como {l.get('sigla')}, com a regra comum de vínculo.")
                 if l.get("sigla") in ("eSF", "eAP") else
                 _causa("modalidade", "Particularidade da modalidade", "verificar", "media",
                        f"A regra publicada trata de eSF e eAP, e esta equipe aparece como {l.get('sigla')}."))
    return saida


def chave_porte(populacao: int | None) -> str | None:
    return None if populacao is None else next(k for k, lim in PORTES if lim is None or populacao <= lim)


async def _relatorios(db: AsyncSession, municipio_id: int) -> dict[str, list]:
    saida: dict[str, list] = {}
    for r in (await db.execute(select(SiapsRelatorio).where(
            SiapsRelatorio.municipio_id == municipio_id, SiapsRelatorio.componente == "cvat"))).scalars():
        saida.setdefault(r.competencia, []).append(r)
    return saida


async def _ausencias(db: AsyncSession, municipio_id: int, competencia: str) -> tuple[int, dict[str, list[str]]]:
    """Janela de 12 meses até a competência: (nº de competências consultadas, {ine: [meses com ausência]})."""
    a, m = int(competencia[:4]), int(competencia[5:7])
    ini = a * 12 + m - MESES_AUSENCIA
    desde = f"{ini // 12}-{ini % 12 + 1:02d}"
    n = (await db.execute(select(func.count()).select_from(EgestorAusenciaColeta).where(
        EgestorAusenciaColeta.municipio_id == municipio_id, EgestorAusenciaColeta.competencia >= desde,
        EgestorAusenciaColeta.competencia <= competencia))).scalar_one()
    saida: dict[str, list[str]] = {}
    for ine, comp in (await db.execute(select(EgestorAusencia.ine, EgestorAusencia.competencia).where(
            EgestorAusencia.municipio_id == municipio_id, EgestorAusencia.tipo_registro == "equipe",
            EgestorAusencia.competencia >= desde, EgestorAusencia.competencia <= competencia)
            .order_by(EgestorAusencia.competencia))).all():
        saida.setdefault(ine, []).append(f"{comp[5:7]}/{comp[:4]}")
    return n, saida


async def painel(db: AsyncSession, municipio_id: int, ibge: str, competencia: str | None = None) -> dict:
    rels = await _relatorios(db, municipio_id)
    comps = sorted(rels, reverse=True)
    if not comps:
        return {"situacao_dado": "sem_relatorio", "competencias": [], "equipes": []}
    comp = competencia if competencia in rels else comps[0]
    linhas = {l["ine"]: l for r in rels[comp] for l in json.loads(r.linhas)}
    pop = (await db.execute(select(RadarApsMunicipio).where(RadarApsMunicipio.ibge7 == ibge))).scalar_one_or_none()
    params = await ap.vigentes(db, municipio_id, comp.replace("-", ""))
    porte = chave_porte(pop.populacao if pop else None)

    def norma(sigla: str | None) -> dict[str, float]:
        tipos = {"eSF": ("eSF",), "eAP": ("eAP30", "eAP20")}.get(sigla or "", ())
        return {t: v for t in tipos if porte and (v := ap.valor(params, f"cadastro.{t}.{porte}"))}

    n_coletas, aus = await _ausencias(db, municipio_id, comp)
    equipes = []
    for l in linhas.values():
        ident = {"ine": l["ine"], "nome": l["equipe"], "tipo": l["sigla"], "ubs": l["ubs"], "cnes": l["cnes"]}
        P = l.get("parametro")
        if not P:
            equipes.append({**ident, "calculo": None, "nota_siaps": l.get("pontuacao")})
            continue
        iguais = [x for x in linhas.values() if x.get("parametro") == P and x["sigla"] == l["sigla"]]
        m = calcular(l, P)
        menor = ap.valor(params, "cadastro.eSF.ate20mil") if l["sigla"] == "eSF" else None
        pub = l.get("pontuacao")
        equipes.append({**ident, "calculo": m, "nota_siaps": pub,
                        "classificacao_siaps": None if pub is None else faixa_componente_ii(pub), "vinculadas": l.get("K"),
                        "atendimentos": l.get("I"), "avaliacoes": l.get("J"),
                        "confere": None if pub is None else abs(pub - m["nota"]) < 0.011,
                        "abaixo_de_mil": _v(l, "K") < 1000,
                        "proxima": proxima_classificacao(l, P), "cenarios": cenarios(l, P, iguais, menor),
                        "causas": causas(l, m, norma(l["sigla"]), iguais,
                                         {"coletas": n_coletas, "meses": aus.get(l["ine"], [])} if n_coletas else None)})
    equipes.sort(key=lambda e: (e["nota_siaps"] if e["nota_siaps"] is not None else 99, e["nome"]))
    calc = [e for e in equipes if e["calculo"]]
    fora = [{"ine": e.ine, "nome": e.nome, "tipo": e.tipo} for e in (await db.execute(select(EquipeSiaps).where(
        EquipeSiaps.municipio_id == municipio_id, EquipeSiaps.ativa.is_(True),
        EquipeSiaps.tipo.in_(("eSF", "eAP", "eSFR"))).order_by(EquipeSiaps.nome))).scalars() if e.ine not in linhas]
    return {"situacao_dado": "oficial", "competencia": comp, "competencias": comps, "norma": NORMA,
            "preliminar": any(r.dado_preliminar for r in rels[comp]), "equipes": equipes, "fora_do_relatorio": fora,
            "conferem": sum(e["confere"] is True for e in calc), "com_nota": sum(e["confere"] is not None for e in calc),
            "municipio": {"populacao": pop.populacao if pop else None, "populacao_ano": pop.populacao_ano if pop else None,
                          "soma_parametros": sum(e["calculo"]["parametro"] for e in calc),
                          "cadastradas": sum(e["calculo"]["cadastradas"] for e in calc),
                          "acompanhadas": sum(e["calculo"]["acompanhadas"] for e in calc),
                          "vinculadas": sum(e["vinculadas"] or 0 for e in calc)}}


async def simular(db: AsyncSession, municipio_id: int, ine: str, competencia: str, mais: dict[str, int],
                  satisfacao: str | None, parametro: int | None) -> dict | None:
    """Simulação livre. `mais` = pessoas a somar por letra do relatório. ValueError = cenário impossível."""
    linha = next((l for r in (await _relatorios(db, municipio_id)).get(competencia, []) for l in json.loads(r.linhas)
                  if l["ine"] == ine and l.get("parametro")), None)
    if linha is None:
        return None
    nova = {**linha, **{k: _v(linha, k) + n for k, n in mais.items()}}
    r = calcular(nova, parametro or linha["parametro"], satisfacao)
    if r["acompanhadas"] > r["cadastradas"]:
        raise ValueError("Há mais pessoas acompanhadas do que cadastradas. Aumente o cadastro ou reduza o acompanhamento.")
    return {"simulacao": True, "atual": calcular(linha, linha["parametro"]), "simulado": r}
