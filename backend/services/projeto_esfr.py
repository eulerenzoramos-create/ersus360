"""
Projeto da eSFR: estrutura dos dados, somas, conferência antes do envio e estimativa do incentivo.

Pessoas e famílias são informadas UMA vez, por comunidade. Toda outra tabela (equipe, viagens, unidades de apoio,
transporte) só diz quais comunidades atende, e a soma sai daqui — por isso as tabelas não divergem entre si.
Limites e valores vêm de aps_parametros (norma vigente), nunca digitados neste arquivo.
"""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.cnes_xml import CnesXmlImportacao
from services import aps_parametros as P
from services import projeto_esfr_normas as N

Id = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]{1,16}$")]
Curto = Annotated[str, StringConstraints(max_length=200)]
Medio = Annotated[str, StringConstraints(max_length=1500)]
Longo = Annotated[str, StringConstraints(max_length=12000)]
Lat = Annotated[float, Field(ge=-34, le=6)]       # território brasileiro: pega latitude e longitude trocadas
Lon = Annotated[float, Field(ge=-74.5, le=-28)]
Par = tuple[Lat, Lon]
Ids = Annotated[list[Id], Field(max_length=300)]


class _M(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


class Ponto(_M):
    lat: Optional[Lat] = None
    lon: Optional[Lon] = None
    origem: Curto = ""                 # de onde veio a coordenada (GPS da equipe, Google Earth, mapa público…)
    conferido: bool = False


class Identificacao(_M):
    prefeitura_endereco: Curto = ""
    prefeitura_cep: Curto = ""
    prefeitura_contato: Curto = ""
    prefeito: Curto = ""
    secretaria_endereco: Curto = ""
    secretaria_cep: Curto = ""
    secretaria_contato: Curto = ""
    cnpj_fms: Curto = ""
    secretario: Curto = ""
    responsavel: Curto = ""
    responsavel_cargo: Curto = ""
    responsavel_contato: Curto = ""
    mes_ano: Curto = ""


class Equipe(_M):
    solicitacao: Literal["nova", "mudanca", "ampliacao"] = "nova"
    nome: Curto = ""
    unidade: Curto = ""
    cnes: Annotated[str, StringConstraints(pattern=r"^(\d{7})?$")] = ""
    ine_esf: Annotated[str, StringConstraints(pattern=r"^(\d{10})?$")] = ""
    ine_esb: Annotated[str, StringConstraints(pattern=r"^(\d{10})?$")] = ""
    saude_bucal: Literal["nao", "I", "II"] = "nao"
    territorio: Literal["", "rio_al", "costa_al", "rio_fora", "costa_fora"] = ""     # vazio = deduzido pela UF
    ponto: Ponto = Ponto()


class Comunidade(_M):
    id: Id
    nome: Curto = ""
    rio: Curto = ""
    localizacao: Medio = ""
    pessoas: Optional[Annotated[int, Field(ge=0, le=100000)]] = None
    familias: Optional[Annotated[int, Field(ge=0, le=50000)]] = None
    ponto: Ponto = Ponto()


class Apoio(_M):
    id: Id
    nome: Curto = ""
    codigo_tipo: Literal["CNES", "INEP"] = "CNES"
    codigo: Curto = ""
    sede: Optional[Id] = None          # comunidade onde fica a unidade
    localizacao: Medio = ""
    rio: Curto = ""
    comunidades: Ids = []


class Transporte(_M):
    id: Id
    tipo: Literal["embarcacao", "pickup"] = "embarcacao"
    nome: Curto = ""
    localizacao: Medio = ""
    rio: Curto = ""
    comunidades: Ids = []


class Profissional(_M):
    grupo: Literal["minima", "ampliada"]
    categoria: Literal["medico", "enfermeiro", "aux_tec_enfermagem", "dentista", "aux_tec_saude_bucal", "laboratorio",
                       "acs", "microscopista", "nivel_superior", "outro"]
    descricao: Curto = ""
    quantidade: Annotated[int, Field(ge=0, le=99)] = 1
    carga: Curto = "40 horas"
    atividades: Medio = ""
    selecao: Curto = ""
    contratacao: Curto = ""
    regime: Curto = ""
    comunidades: Optional[Ids] = None  # vazio = todas


class Viagem(_M):
    dias: Curto = ""
    percurso: Curto = ""
    deslocamento: Curto = ""
    permanencia: Curto = ""
    atividade: Curto = ""              # planejamento, educação permanente, rotina na UBS…
    comunidades: Ids = []


class Item(_M):
    a: Medio = ""
    b: Medio = ""
    c: Medio = ""


class Textos(_M):
    justificativa_ampliacao: Longo = ""
    justificativa_apoio: Longo = ""
    justificativa_embarcacao: Longo = ""
    justificativa_pickup: Longo = ""
    infraestrutura: Longo = ""
    rede: Longo = ""
    acoes: Longo = ""
    gestao: Longo = ""
    monitoramento: Longo = ""


class Dados(_M):
    identificacao: Identificacao = Identificacao()
    equipe: Equipe = Equipe()
    comunidades: Annotated[list[Comunidade], Field(max_length=300)] = []
    apoios: Annotated[list[Apoio], Field(max_length=20)] = []
    transportes: Annotated[list[Transporte], Field(max_length=20)] = []
    profissionais: Annotated[list[Profissional], Field(max_length=60)] = []
    viagens: Annotated[list[Viagem], Field(max_length=60)] = []
    infraestrutura: Annotated[list[Item], Field(max_length=200)] = []      # ambiente, equipamento, quantidade
    acoes: Annotated[list[Item], Field(max_length=60)] = []                # atividades, ações, programa
    textos: Textos = Textos()
    percursos: Annotated[list[Annotated[list[Par], Field(min_length=2, max_length=5000)]], Field(max_length=30)] = []
    area: Annotated[list[Par], Field(max_length=5000)] = []                # contorno informado; vazio = calculado pelos pontos


CATEGORIAS = {
    "medico": "Médico", "enfermeiro": "Enfermeiro", "aux_tec_enfermagem": "Auxiliar ou técnico de enfermagem",
    "dentista": "Cirurgião-dentista", "aux_tec_saude_bucal": "Auxiliar ou técnico em saúde bucal",
    "laboratorio": "Bioquímico ou técnico de laboratório", "acs": "Agente comunitário de saúde",
    "microscopista": "Microscopista", "nivel_superior": "Profissional de nível superior", "outro": "Outro profissional",
}
SOLICITACOES = {"nova": "Credenciamento de uma nova equipe", "mudanca": "Mudança de tipo de eSF para eSFR",
                "ampliacao": "Ampliação de equipe e componentes extras"}
TP_EQUIPE = {"70": "Saúde da Família", "71": "Saúde Bucal", "72": "eMulti", "76": "Atenção Primária"}
CHAVE_VALOR = {"aux_tec_enfermagem": "esfr.prof.aux_tec_enfermagem", "aux_tec_saude_bucal": "esfr.prof.saude_bucal",
               "nivel_superior": "esfr.prof.nivel_superior"}
LIMITE_LOGISTICA = {"embarcacao": 4, "pickup": 2, "apoio": 4}     # PRC GM/MS 2/2017, Anexo XXII, Art. 25 (PRT 5.850/2024)


def soma(d: Dados, ids: list[str] | None = None) -> dict:
    """Pessoas e famílias das comunidades pedidas (todas quando ids é None). Cada comunidade conta uma vez."""
    cs = [c for c in d.comunidades if ids is None or c.id in set(ids)]
    return {"comunidades": len(cs), "pessoas": sum(c.pessoas or 0 for c in cs), "familias": sum(c.familias or 0 for c in cs),
            "incompleta": any(c.pessoas is None or c.familias is None for c in cs)}


def _quantos(d: Dados, categoria: str) -> int:
    return sum(p.quantidade for p in d.profissionais if p.grupo == "ampliada" and p.categoria == categoria)


async def parametros(db: AsyncSession, municipio_id: int) -> dict:
    return await P.vigentes(db, municipio_id, f"{date.today():%Y%m}")


def limites(params: dict, terr: str | None = None) -> tuple[dict[str, int], dict[str, int]]:
    """Máximos de profissionais acrescidos e de logística para o território (norma vigente)."""
    prof = {c: int(P.valor(params, f"regra.eSFR.adicional.{c}"))
            for c in ("acs", "microscopista", "aux_tec_enfermagem", "aux_tec_saude_bucal", "nivel_superior")}
    return N.ajusta_limites(prof, LIMITE_LOGISTICA, terr)


def estimativa(d: Dados, params: dict, uf: str | None = None) -> dict:
    """Incentivo mensal previsto na norma para o que o projeto pede, até o limite. O pagamento depende de credenciamento,
    cadastro no CNES e regras de suspensão; por isso é estimativa e não promessa."""
    (lim, log), linhas = limites(params, N.territorio(d.equipe.territorio, uf)), []

    def linha(nome, chave, quantidade, maximo):
        p, q = params[chave], min(quantidade, maximo)
        if q:
            linhas.append({"item": nome, "quantidade": q, "unitario": p["valor"], "total": p["valor"] * q, "norma": p["norma"]})

    linha("Custeio mensal da eSFR", "esfr.custeio", 1, 1)
    for c, chave in CHAVE_VALOR.items():
        linha(f"{CATEGORIAS[c]} (acrescido)", chave, _quantos(d, c), lim[c])
    linha("Unidade de apoio", "esfr.logistica.unidade_apoio", len(d.apoios), log["apoio"])
    for t, nome in (("embarcacao", "Embarcação de pequeno porte"), ("pickup", "Pick-up cabine dupla 4x4")):
        linha(nome, f"esfr.logistica.{t}", sum(x.tipo == t for x in d.transportes), log[t])
    fora = []
    if _quantos(d, "acs") or _quantos(d, "microscopista"):
        fora.append("Agentes comunitários de saúde e microscopistas acrescidos: o valor é o do incentivo do ACS, fixado em portaria específica (PRC 6/2017, Art. 70).")
    fora.append("Componentes de vínculo e de qualidade: dependem da classificação da equipe.")
    if d.equipe.saude_bucal != "nao":
        fora.append("Custeio da equipe de Saúde Bucal: tem regra própria.")
    if d.equipe.solicitacao != "nova":
        fora.append("O valor não é um acréscimo: a equipe atual já recebe custeio, que deixa de ser pago no tipo anterior quando a mudança é homologada.")
    unica = params["esfr.implantacao"] if d.equipe.solicitacao == "nova" else None
    return {"linhas": linhas, "total_mensal": sum(x["total"] for x in linhas), "nao_somado": fora,
            "implantacao": unica and {"valor": unica["valor"], "norma": unica["norma"]}}


async def equipes_cnes(db: AsyncSession, municipio_id: int) -> dict | None:
    """Equipes do último XML-CNES importado: {ine: {nome, tp_equipe, cnes}} e a data do arquivo."""
    import json
    x = (await db.execute(select(CnesXmlImportacao).where(CnesXmlImportacao.municipio_id == municipio_id)
                          .order_by(CnesXmlImportacao.importado_em.desc(), CnesXmlImportacao.id.desc()).limit(1))).scalar_one_or_none()
    if not x:
        return None
    return {"data": x.data_arquivo, "equipes": {e["ine"]: e for e in json.loads(x.dados).get("equipes", [])}}


def conferir(d: Dados, params: dict, cnes: dict | None = None, contorno: list | None = None, fotos: list[str] = (),
             uf: str | None = None) -> list[dict]:
    """O que precisa de correção (erro) ou de atenção antes de enviar à SES e ao Ministério."""
    from services.projeto_esfr_geo import dentro
    r: list[dict] = []

    def add(nivel, secao, texto):
        r.append({"nivel": nivel, "secao": secao, "texto": texto})

    e, nome = d.equipe, {c.id: c.nome or "Comunidade sem nome" for c in d.comunidades}
    terr = N.territorio(e.territorio, uf)
    lim, log = limites(params, terr)
    lst = lambda ids: ", ".join(nome.get(i, "comunidade excluída") for i in ids)   # noqa: E731
    # Identificação e equipe
    faltam = [n for n, v in (("prefeito", d.identificacao.prefeito), ("secretário(a) de saúde", d.identificacao.secretario),
                             ("CNPJ do Fundo Municipal de Saúde", d.identificacao.cnpj_fms), ("responsável pelo projeto", d.identificacao.responsavel),
                             ("mês e ano", d.identificacao.mes_ano)) if not v]
    if faltam:
        add("erro", "identificacao", "Falta informar: " + ", ".join(faltam) + ".")
    if not e.nome or not e.cnes:
        add("erro", "equipe", "Informe o nome da equipe e o CNES da UBS.")
    if e.solicitacao != "nova" and not e.ine_esf:
        add("erro", "equipe", "Informe o INE da equipe de Saúde da Família que vai mudar ou ser ampliada.")
    if e.saude_bucal != "nao" and e.solicitacao != "nova" and not e.ine_esb:
        add("erro", "equipe", "Informe o INE da equipe de Saúde Bucal, em linha separada.")
    if e.ine_esf and e.ine_esf == e.ine_esb:
        add("erro", "equipe", "O INE da Saúde da Família e o da Saúde Bucal estão iguais.")
    if cnes:
        for ine, tp, rot in ((e.ine_esf, ("70",), "Saúde da Família"), (e.ine_esb, ("71",), "Saúde Bucal")):
            reg = cnes["equipes"].get(ine) if ine else None
            if ine and not reg:
                add("atencao", "equipe", f"O INE {ine} não aparece no CNES importado de {_br(cnes['data'])}.")
            elif reg and reg.get("tp_equipe") not in tp:
                tipo = TP_EQUIPE.get(reg.get("tp_equipe"), f"tipo {reg.get('tp_equipe')}")
                add("erro", "equipe", f"O INE {ine} está no campo {rot}, mas no CNES é uma equipe de {tipo} ({reg.get('nome') or 'sem nome'}).")
    if terr is None:
        add("erro", "equipe", "Informe o tipo de território: ele muda os limites de profissionais e de logística.")
    # Comunidades
    if not d.comunidades:
        add("erro", "comunidades", "Cadastre as comunidades atendidas.")
    for campo, texto in (("nome", "sem nome"), ("rio", "sem rio de acesso, que o Gerência APS exige"), ("localizacao", "sem localização detalhada (margem, subindo ou descendo o rio, km da rodovia)")):
        ids = [c.id for c in d.comunidades if not getattr(c, campo)]
        if ids:
            add("erro", "comunidades", f"{len(ids)} {texto}: {lst(ids)}.")
    ids = [c.id for c in d.comunidades if not c.pessoas or not c.familias]
    if ids:
        add("erro", "comunidades", f"Sem número de pessoas ou de famílias: {lst(ids)}.")
    ids = [c.id for c in d.comunidades if c.pessoas and c.familias and c.familias > c.pessoas]
    if ids:
        add("erro", "comunidades", f"Mais famílias do que pessoas: {lst(ids)}.")
    nomes = [c.nome.casefold() for c in d.comunidades if c.nome]
    rep = sorted({c.nome for c in d.comunidades if c.nome and nomes.count(c.nome.casefold()) > 1})
    if rep:
        add("erro", "comunidades", f"Comunidade repetida: {', '.join(rep)}.")
    # Mapa
    if e.ponto.lat is None or e.ponto.lon is None:
        add("erro", "mapa", "Marque a UBS no mapa.")
    ids = [c.id for c in d.comunidades if c.ponto.lat is None or c.ponto.lon is None]
    if ids:
        add("erro", "mapa", f"{len(ids)} sem coordenada: {lst(ids)}.")
    ids = [c.id for c in d.comunidades if c.ponto.lat is not None and c.ponto.lon is not None and not c.ponto.conferido]
    if ids:
        add("atencao", "mapa", f"Coordenada ainda não conferida pela equipe: {lst(ids)}.")
    if contorno:
        ids = [c.id for c in d.comunidades if c.ponto.lat is not None and c.ponto.lon is not None and not dentro((c.ponto.lat, c.ponto.lon), contorno)]
        if ids:
            add("atencao", "mapa", f"Fora do contorno do município no mapa simplificado do IBGE; confira se pertence ao município: {lst(ids)}.")
    if not d.percursos:
        add("atencao", "mapa", "Falta o percurso da equipe no mapa.")
    # Equipe mínima e ampliada
    minimas = {p.categoria for p in d.profissionais if p.grupo == "minima" and p.quantidade}
    pede = ["medico", "enfermeiro", "aux_tec_enfermagem"] + (["dentista", "aux_tec_saude_bucal"] if e.saude_bucal != "nao" else [])
    faltam = [CATEGORIAS[c].lower() for c in pede if c not in minimas]
    if faltam:
        add("erro", "profissionais", "Falta na equipe mínima: " + ", ".join(faltam) + ".")
    for c, m in lim.items():
        if _quantos(d, c) > m:
            add("erro", "profissionais", f"{CATEGORIAS[c]}: {_quantos(d, c)} pedidos; a norma permite até {m}.")
    if any(p.grupo == "ampliada" and p.quantidade for p in d.profissionais) and not d.textos.justificativa_ampliacao:
        add("erro", "profissionais", "Escreva a justificativa da ampliação da equipe.")
    if any(not (p.selecao and p.contratacao and p.regime) for p in d.profissionais):
        add("atencao", "profissionais", "Há profissional sem forma de seleção, de contratação ou regime de trabalho.")
    # Viagens
    vistos = {i for v in d.viagens for i in v.comunidades}
    ids = [i for i in nome if i not in vistos]
    if d.comunidades and ids:
        add("erro", "viagens", f"Fora do cronograma de viagens: {lst(ids)}. Toda comunidade deve ser atendida ao menos a cada 60 dias (Art. 24).")
    dias = N.dias_do_cronograma(d.viagens)
    if dias["nao_lidos"]:
        add("atencao", "viagens", f"{dias['nao_lidos']} viagem(ns) sem os dias do mês na permanência. Escreva, por exemplo, “3º ao 6º dia”.")
    if d.viagens and not dias["nao_lidos"]:
        if dias["atendimento"] < 14:
            add("erro", "viagens", f"O cronograma tem {dias['atendimento']} dia(s) de atendimento; a norma pede no mínimo 14 por mês (Art. 22).")
        if dias["planejamento"] < 2:
            add("erro", "viagens", f"O cronograma tem {dias['planejamento']} dia(s) de educação permanente, registro e planejamento; a norma pede 2 por mês (Art. 22).")
    # Unidades de apoio e transporte
    for lista, secao, rot, maximo in ((d.apoios, "apoios", "unidades de apoio", log["apoio"]),
                                      ([t for t in d.transportes if t.tipo == "embarcacao"], "transportes", "embarcações", log["embarcacao"]),
                                      ([t for t in d.transportes if t.tipo == "pickup"], "transportes", "pick-ups 4x4", log["pickup"])):
        if len(lista) > maximo:
            add("erro", secao, f"{len(lista)} {rot}; a norma permite até {maximo}.")
        todas = [i for x in lista for i in x.comunidades]
        ids = [i for i in nome if todas.count(i) > 1]
        if ids:
            add("atencao", secao, f"Em mais de uma das {rot}: {lst(ids)}. Confirme ou deixe em uma só.")
        ids = [x for x in lista if x.id not in fotos]
        if ids:
            add("atencao", secao, f"Sem foto com a identificação visual do SUS ({rot}): {', '.join(x.nome or 'sem nome' for x in ids)}. "
                "O fluxo atual da eSFR não cita fotos; confirme com o Ministério se ainda são pedidas.")
        if any(not x.localizacao for x in lista):
            add("erro", secao, f"Detalhe a localização das {rot}.")
        if any(not x.comunidades for x in lista):
            add("erro", secao, f"Diga quais comunidades são atendidas pelas {rot}.")
    ids = [i for i in nome if d.apoios and i not in {j for x in d.apoios for j in x.comunidades}]
    if ids:
        add("atencao", "apoios", f"Sem unidade de apoio: {lst(ids)}.")
    if any(not x.codigo for x in d.apoios):
        add("erro", "apoios", "Informe o código de cada unidade de apoio. A norma pede que ela conste no CNES da UBS (Art. 27, § 1º).")
    ids = [x for x in d.apoios if x.codigo and x.codigo_tipo == "INEP"]
    if ids:
        add("atencao", "apoios", f"Com INEP no lugar do CNES: {', '.join(x.nome or 'sem nome' for x in ids)}. A norma vigente só cita o CNES; confirme com o Ministério.")
    if any(x.sede is None for x in d.apoios):
        add("erro", "apoios", "Informe em que comunidade fica cada unidade de apoio.")
    cod = [x.codigo for x in d.apoios if x.codigo]
    if len(set(cod)) < len(cod):
        add("atencao", "apoios", "Unidades de apoio com o mesmo código.")
    # Textos
    t = d.textos
    for v, texto in ((t.justificativa_apoio or not d.apoios, "justificativa das unidades de apoio"),
                     (t.justificativa_embarcacao or not any(x.tipo == "embarcacao" for x in d.transportes), "justificativa das embarcações"),
                     (t.justificativa_pickup or not any(x.tipo == "pickup" for x in d.transportes), "justificativa das pick-ups"),
                     (t.infraestrutura or d.infraestrutura, "infraestrutura da UBS"), (t.rede, "rede de atenção à saúde"),
                     (t.acoes or d.acoes, "ações desenvolvidas"), (t.gestao, "gestão do processo de trabalho"), (t.monitoramento, "monitoramento e avaliação")):
        if not v:
            add("erro", "textos", f"Falta o texto: {texto}.")
    return sorted(r, key=lambda x: x["nivel"] != "erro")


def _br(iso: str | None) -> str:
    return "/".join(reversed(iso.split("-"))) if iso else "data não informada"
