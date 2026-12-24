"""Portaria que cita Apuí: detecção no texto e nos anexos (nome, IBGE 7/6 dígitos, CNPJ do Fundo,
CNES) e aviso imediato (sino + e-mail curto) só para portaria nova."""
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

import database
import services.portarias_dou_service as svc
from models.alerta import Alerta
from models.portaria_dou import PortariaDOU

DIA = date(2026, 12, 2)


@pytest.mark.parametrize("texto, forma", [
    ("Habilita o Município de APUÍ - AM a receber incremento.", "nome do município"),
    ("AM | 130014 | APUÍ | 6820662 | R$ 100.000,00", "código IBGE (6 dígitos)"),
    ("Município IBGE 1300144 contemplado.", "código IBGE (7 dígitos)"),
    ("Fundo Municipal de Saúde CNPJ 12.834.320/0001-26.", "CNPJ do Fundo Municipal de Saúde"),
    ("Estabelecimento CNES 6820662 habilitado.", "CNES da Secretaria Municipal de Saúde"),
])
def test_identifica_mencao_ao_municipio(texto, forma):
    m = svc.mencoes_municipio(texto)
    assert m and m[0]["forma"] == forma and texto.split()[0] in m[0]["trecho"]


@pytest.mark.parametrize("texto", [
    "Municípios do Amazonas: Manaus, Parintins, Japurá.",
    "Valor de 1.300.144,00 reais e código 1301449.",
    "CNES 16820662 de outro estabelecimento.",
    "Processo nº 25000.130014/2026-11.",
])
def test_nao_confunde_com_outros(texto):
    assert svc.mencoes_municipio(texto) == []


def test_trecho_da_tabela_do_anexo_no_classificar():
    corpo = "Art. 1º Fica habilitado... ANEXO UF IBGE MUNICÍPIO VALOR " + "x " * 300 + "AM 130014 APUÍ 250.000,00"
    p = svc._classificar({"title": "PORTARIA GM/MS Nº 12.615, DE 2 DE DEZEMBRO DE 2026", "content": corpo,
                          "orgaoName": "Ministério da Saúde"}, DIA)
    assert p["_relevancia"] == "apui"
    assert "APUÍ 250.000,00" in p["_mencoes"][0]["trecho"]


@pytest.fixture
def banco(db_session, monkeypatch):
    Session = async_sessionmaker(db_session.bind, expire_on_commit=False)
    monkeypatch.setattr(database, "AsyncSessionLocal", Session)
    emails: list = []

    async def _email(assunto, html):
        emails.append((assunto, html))
        return {"ok": True}
    monkeypatch.setattr(svc, "_enviar_email_com_tentativas", _email)
    return emails


async def test_portaria_nova_que_cita_apui_avisa_uma_vez(db_session, municipio, banco):
    municipio.codigo_ibge = svc.MUNICIPIO_IBGE
    await db_session.commit()
    brutos = [
        {"title": "PORTARIA GM/MS Nº 12.616, DE 2 DE DEZEMBRO DE 2026", "orgaoName": "Ministério da Saúde",
         "content": "Anexo: AM 130014 APUÍ R$ 300.000,00", "urlAddress": "https://www.in.gov.br/web/dou/-/p-12616"},
        {"title": "PORTARIA GM/MS Nº 12.617, DE 2 DE DEZEMBRO DE 2026", "orgaoName": "Ministério da Saúde",
         "content": "Dispõe sobre a Rede de Cuidados.", "urlAddress": "https://www.in.gov.br/web/dou/-/p-12617"},
    ]
    portarias = [svc._classificar(p, DIA) for p in brutos]
    await svc._salvar_portarias_db(portarias, DIA, {}, {"ok": False}, modo="varredura")

    alertas = (await db_session.execute(select(Alerta))).scalars().all()
    assert len(alertas) == 1 and "12.616" in alertas[0].titulo and alertas[0].modulo == "Portarias FNS"
    assert len(banco) == 1 and "cita Apuí" in banco[0][0] and "p-12616" in banco[0][1]
    row = (await db_session.execute(select(PortariaDOU).where(PortariaDOU.relevancia == "apui"))).scalar_one()
    assert "130014" in row.mencoes_municipio and row.corpo_completo.startswith("Anexo")

    # Nova leitura do mesmo DOU (varredura seguinte): nada repetido
    await svc._salvar_portarias_db(portarias, DIA, {}, {"ok": False}, modo="varredura")
    assert len((await db_session.execute(select(Alerta))).scalars().all()) == 1
    assert len(banco) == 1


async def test_envio_diario_com_email_ok_so_alerta_no_sino(db_session, municipio, banco):
    municipio.codigo_ibge = svc.MUNICIPIO_IBGE
    await db_session.commit()
    p = svc._classificar({"title": "PORTARIA GM/MS Nº 12.618, DE 2 DE DEZEMBRO DE 2026", "orgaoName": "Ministério da Saúde",
                          "content": "Município de Apuí/AM"}, DIA)
    await svc._salvar_portarias_db([p], DIA, {}, {"ok": True}, avisar_por_email=False)
    assert len((await db_session.execute(select(Alerta))).scalars().all()) == 1
    assert banco == []


async def test_portaria_salva_sem_texto_e_completada_e_avisa_uma_vez(db_session, municipio, banco):
    """Portarias de 02–03/12/2026 foram salvas sem o texto integral: nova leitura do DOU completa o texto
    e, se citar Apuí, marca e avisa uma única vez; as que não citam só ganham o texto."""
    municipio.codigo_ibge = svc.MUNICIPIO_IBGE
    await db_session.commit()
    brutos = [
        {"title": "PORTARIA GM/MS Nº 12.630, DE 2 DE DEZEMBRO DE 2026", "orgaoName": "Ministério da Saúde",
         "content": "Anexo: AM 130014 APUÍ R$ 120.000,00", "urlAddress": "https://www.in.gov.br/web/dou/-/p-12630"},
        {"title": "PORTARIA GM/MS Nº 12.631, DE 2 DE DEZEMBRO DE 2026", "orgaoName": "Ministério da Saúde",
         "content": "Anexo: AM 130260 MANAUS R$ 90.000,00", "urlAddress": "https://www.in.gov.br/web/dou/-/p-12631"},
    ]
    portarias = [svc._classificar(p, DIA) for p in brutos]
    # Como estavam no banco antes: sem corpo, sem menções, relevância federal
    for p in portarias:
        db_session.add(PortariaDOU(
            titulo=p["_titulo"], numero=p["_numero"], data_publicacao=DIA.isoformat(), orgao=p["_orgao"],
            relevancia="federal", prioridade="normativo", status="processado",
            chave_dedup=p.get("_chave_dedup") or svc._gerar_chave_dedup(p)))
    await db_session.commit()

    await svc._salvar_portarias_db(portarias, DIA, {}, {"ok": False}, modo="manual")

    rows = (await db_session.execute(select(PortariaDOU))).scalars().all()
    assert len(rows) == 2  # nada inserido em duplicidade
    apui = next(r for r in rows if "12.630" in r.titulo)
    outra = next(r for r in rows if "12.631" in r.titulo)
    await db_session.refresh(apui)
    await db_session.refresh(outra)
    assert apui.relevancia == "apui" and "130014" in apui.mencoes_municipio and "APUÍ" in apui.corpo_completo
    assert outra.relevancia == "federal" and outra.mencoes_municipio is None and "MANAUS" in outra.corpo_completo
    alertas = (await db_session.execute(select(Alerta))).scalars().all()
    assert len(alertas) == 1 and "12.630" in alertas[0].titulo
    assert len(banco) == 1 and "p-12630" in banco[0][1]

    # Leitura seguinte: já tem texto, nada repetido
    await svc._salvar_portarias_db(portarias, DIA, {}, {"ok": False}, modo="varredura")
    assert len((await db_session.execute(select(Alerta))).scalars().all()) == 1
    assert len(banco) == 1
