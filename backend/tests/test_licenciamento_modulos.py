"""
ERSUS360 2.0 — Dia 2: licenciamento por módulo (tabela municipio_modulo).

Regras verificadas:
- município sem licenciamento configurado = tudo liberado (Apuí e o município
  de treinamento continuam com acesso a todos os módulos);
- módulo não contratado → 403 MODULO_NAO_CONTRATADO, com auditoria;
- licença de um município nunca afeta outro;
- administrador-geral nunca é bloqueado por licenciamento;
- vigência (início/fim) respeitada;
- "liberar todos" volta ao padrão;
- rotas compartilhadas entre módulos nunca são bloqueadas;
- todo prefixo licenciado corresponde a um router real.

Reaproveita o ambiente (SQLite em memória + app real) dos testes de isolamento.
"""
from __future__ import annotations

from datetime import date, timedelta

import main
from models.licenca import MunicipioModulo
from tenancy.modulos import MODULOS, PREFIXOS_POR_MODULO, SEMPRE_LIBERADOS, modulo_da_rota
from tests.test_isolamento_tenant import (  # noqa: F401 — fixture reaproveitada
    SENHA_ADMIN,
    _auditoria,
    _h,
    _login,
    _token,
    ambiente,
)

ROTA_DIAGNOSTICO = "/api/diagnostico-situacional/catalogo"


async def _admin_no(c, municipio_uuid: str) -> str:
    admin = (await _login(c, "euler", SENHA_ADMIN)).json()["access_token"]
    r = await c.post("/api/tenant/selecionar", json={"municipio_uuid": municipio_uuid}, headers=_h(admin))
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


async def _admin(c) -> str:
    return (await _login(c, "euler", SENHA_ADMIN)).json()["access_token"]


async def _licenciar(c, municipio_uuid: str, payload: dict):
    return await c.put(f"/api/admin-geral/municipios/{municipio_uuid}/modulos",
                       json=payload, headers=_h(await _admin(c)))


# ── Mapeamento de rotas ───────────────────────────────────────────────────────

def test_mapeamento_rotas():
    assert modulo_da_rota("/api/diagnostico-situacional/catalogo") == "diagnostico"
    assert modulo_da_rota("/api/pms-vivo/planos") == "planos_acao"
    assert modulo_da_rota("/api/investsus/propostas") == "gestao"
    assert modulo_da_rota("/api/ia/chat") == "inteligencia"
    # prefixo parecido não conta (fronteira de segmento)
    assert modulo_da_rota("/api/iamarelo") is None
    # rotas compartilhadas entre módulos nunca são licenciadas
    for compartilhada in ("/api/siaps-publico", "/api/siaps/x", "/api/scnes-conformidade/y",
                          "/api/aps-simulador/z", "/api/auth/me", "/api/tenant/contexto",
                          "/api/admin-geral/painel", "/api/documentos"):
        assert modulo_da_rota(compartilhada) is None, compartilhada


def test_prefixos_existem_no_app():
    """Todo prefixo licenciado precisa corresponder a uma rota publicada ou a um router declarado."""
    import re
    from pathlib import Path

    rotas = list(main.app.openapi()["paths"])
    pasta = Path(__file__).resolve().parent.parent / "routers"
    for arq in pasta.glob("*.py"):
        rotas += re.findall(r'APIRouter\(\s*prefix\s*=\s*"([^"]+)"', arq.read_text(encoding="utf-8"))
    for modulo, prefixos in PREFIXOS_POR_MODULO.items():
        assert modulo in MODULOS
        for p in prefixos:
            base = p.rstrip("/")
            assert any(r == base or r.startswith(base + "/") for r in rotas), f"{modulo}: {p} sem router"


def test_administracao_sempre_liberada():
    assert "administracao" in SEMPRE_LIBERADOS
    assert PREFIXOS_POR_MODULO.get("administracao", ()) == ()


# ── Padrão: tudo liberado ─────────────────────────────────────────────────────

async def test_sem_configuracao_tudo_liberado(ambiente):
    c, ids = ambiente["client"], ambiente["ids"]
    for email in ("gestor.apui@teste.gov.br", "gestor.b@teste.gov.br"):
        r = await _login(c, email)
        assert r.status_code == 200
        assert r.json()["user"]["modulos_licenciados"] is None  # null = tudo liberado
        tok = r.json()["access_token"]
        assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok))).status_code == 200

    licenca = (await c.get(f"/api/admin-geral/municipios/{ids['apui_uuid']}/modulos",
                           headers=_h(await _admin(c)))).json()
    assert licenca["configurado"] is False
    assert all(m["ativo"] for m in licenca["modulos"])  # efetivamente liberados
    assert all(m["contratado"] is None for m in licenca["modulos"])  # nada gravado
    assert {m["modulo"] for m in licenca["modulos"]} == set(MODULOS)


# ── Bloqueio e isolamento entre municípios ────────────────────────────────────

async def test_modulo_nao_contratado_bloqueia_so_o_municipio(ambiente):
    c, ids, Session = ambiente["client"], ambiente["ids"], ambiente["Session"]
    r = await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "gestao"}, {"modulo": "academia"}]})
    assert r.status_code == 200, r.text
    assert r.json()["configurado"] is True

    # município B: diagnóstico não contratado
    r = await _login(c, "gestor.b@teste.gov.br")
    assert sorted(r.json()["user"]["modulos_licenciados"]) == ["academia", "administracao", "gestao"]
    tok_b = r.json()["access_token"]
    r = await c.get(ROTA_DIAGNOSTICO, headers=_h(tok_b))
    assert r.status_code == 403 and "não contratado" in r.json()["detail"]
    negados = await _auditoria(Session, "ACESSO_NEGADO")
    assert any("MODULO_NAO_CONTRATADO" in (a.detalhe or "") and a.municipio_id == ids["b"] for a in negados)

    # rotas fora de módulo continuam funcionando no município B
    assert (await c.get("/api/documentos", headers=_h(tok_b))).status_code == 200

    # Apuí não é afetado pela licença do município B
    tok_apui = await _token(c, "gestor.apui@teste.gov.br")
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok_apui))).status_code == 200

    # usuário com acesso a Apuí e B: licença acompanha o município ativo
    tok_multi = await _token(c, "multi@teste.gov.br")
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok_multi))).status_code == 200
    r = await c.post("/api/tenant/selecionar", json={"municipio_uuid": ids["b_uuid"]}, headers=_h(tok_multi))
    assert r.status_code == 200
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(r.json()["access_token"]))).status_code == 403


async def test_bloqueio_vale_na_mesma_sessao(ambiente):
    """O guard revalida a sessão a cada requisição: a mudança vale sem novo login."""
    c, ids = ambiente["client"], ambiente["ids"]
    tok_b = await _token(c, "gestor.b@teste.gov.br")
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok_b))).status_code == 200
    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "gestao"}]})
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok_b))).status_code == 403
    await _licenciar(c, ids["b_uuid"], {"liberar_todos": True, "modulos": []})
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok_b))).status_code == 200


async def test_administrador_geral_nunca_bloqueado(ambiente):
    c, ids = ambiente["client"], ambiente["ids"]
    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "academia"}]})
    admin_em_b = await _admin_no(c, ids["b_uuid"])
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(admin_em_b))).status_code == 200


async def test_vigencia(ambiente):
    c, ids = ambiente["client"], ambiente["ids"]
    hoje = date.today()
    ontem, amanha = (hoje - timedelta(days=1)).isoformat(), (hoje + timedelta(days=1)).isoformat()

    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "diagnostico", "fim": ontem}]})
    tok = await _token(c, "gestor.b@teste.gov.br")
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok))).status_code == 403  # expirou

    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "diagnostico", "inicio": amanha}]})
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok))).status_code == 403  # ainda não começou

    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "diagnostico", "inicio": ontem, "fim": amanha}]})
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok))).status_code == 200

    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "diagnostico", "ativo": False}]})
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok))).status_code == 403  # desativado


async def test_liberar_todos_volta_ao_padrao(ambiente):
    c, ids, Session = ambiente["client"], ambiente["ids"], ambiente["Session"]
    await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "gestao"}]})
    r = await _licenciar(c, ids["b_uuid"], {"liberar_todos": True, "modulos": [{"modulo": "gestao"}]})
    assert r.status_code == 200 and r.json()["configurado"] is False
    from sqlalchemy import select
    async with Session() as db:
        linhas = (await db.execute(select(MunicipioModulo).where(MunicipioModulo.municipio_id == ids["b"]))).all()
    assert linhas == []
    r = await _login(c, "gestor.b@teste.gov.br")
    assert r.json()["user"]["modulos_licenciados"] is None
    assert any(a.acao == "MUNICIPIO_MODULOS" for a in await _auditoria(Session))


# ── Validações e permissões da tela de licenças ───────────────────────────────

async def test_validacoes(ambiente):
    c, ids = ambiente["client"], ambiente["ids"]
    r = await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "inexistente"}]})
    assert r.status_code == 422
    r = await _licenciar(c, ids["b_uuid"], {"modulos": [{"modulo": "gestao", "inicio": "2026-12-10",
                                                          "fim": "2026-12-01"}]})
    assert r.status_code == 422
    r = await c.put("/api/admin-geral/municipios/nao-existe/modulos", json={"modulos": []},
                    headers=_h(await _admin(c)))
    assert r.status_code == 404


async def test_so_administrador_geral_altera_licencas(ambiente):
    c, ids = ambiente["client"], ambiente["ids"]
    gestor = await _token(c, "gestor.apui@teste.gov.br")
    url = f"/api/admin-geral/municipios/{ids['apui_uuid']}/modulos"
    assert (await c.get(url, headers=_h(gestor))).status_code == 403
    assert (await c.put(url, json={"modulos": [{"modulo": "gestao"}]}, headers=_h(gestor))).status_code == 403


# ── Banco sem a tabela (migração não aplicada) ────────────────────────────────

async def test_sem_tabela_tudo_liberado(ambiente):
    """Banco antigo, sem municipio_modulo: o guard libera tudo e não derruba a requisição."""
    from sqlalchemy import text

    from tenancy import modulos as mod

    c, Session = ambiente["client"], ambiente["Session"]
    async with Session() as db:
        await db.execute(text("DROP TABLE municipio_modulo"))
        await db.commit()
        mod._TABELA_CONFIRMADA.clear()
        assert await mod.modulos_liberados(db, ambiente["ids"]["apui"]) is None
    r = await _login(c, "gestor.b@teste.gov.br")
    assert r.status_code == 200 and r.json()["user"]["modulos_licenciados"] is None
    tok = r.json()["access_token"]
    assert (await c.get(ROTA_DIAGNOSTICO, headers=_h(tok))).status_code == 200
    assert (await c.get("/api/documentos", headers=_h(tok))).status_code == 200
