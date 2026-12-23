"""Programa de segurança, Fase 2: regressão dos controles de acesso, sessão, arquivos e conexões."""
from __future__ import annotations

import ast
import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, update

import main
from models.usuario import AuditLog, Perfil, Usuario
from routers import auth as auth_mod
from tenancy import http_seguro, tentativas
from tenancy.permissoes import REGRAS, SOMENTE_LEITURA, perfil_autorizado
from test_isolamento_tenant import SENHA, SENHA_ADMIN, _auditoria, _h, _login, _token, ambiente  # noqa: F401

NOVA = "nova-senha-teste-456"  # dado-ficticio
RAIZ = Path(__file__).resolve().parents[1]


async def _id(amb, email: str) -> int:
    async with amb["Session"]() as db:
        return (await db.execute(select(Usuario.id).where(Usuario.email == email))).scalar_one()


async def _perfil(amb, email: str, perfil: Perfil) -> None:
    async with amb["Session"]() as db:
        await db.execute(update(Usuario).where(Usuario.email == email).values(perfil=perfil))
        await db.commit()


# ── A1. Tomada de conta entre municípios ──────────────────────────────────────

async def test_admin_municipal_nao_toma_conta_com_acesso_a_outro_municipio(ambiente):  # noqa: F811
    c = ambiente["client"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    uid = await _id(ambiente, "multi@teste.gov.br")
    assert (await c.put(f"/api/usuarios/{uid}/senha", json={"senha_nova": NOVA}, headers=h)).status_code == 403
    assert (await c.put(f"/api/usuarios/{uid}", json={"email": "outro@teste.gov.br"}, headers=h)).status_code == 403
    assert (await _login(c, "multi@teste.gov.br", NOVA)).status_code == 401
    # o que não envolve credencial continua com o administrador do município de origem
    assert (await c.put(f"/api/usuarios/{uid}", json={"nome": "Nome novo"}, headers=h)).status_code == 200
    # o administrador-geral, em suporte ao município, continua podendo
    adm = _h(await _token(c, "euler", SENHA_ADMIN))
    r = await c.post("/api/tenant/selecionar", json={"municipio_uuid": ambiente["ids"]["apui_uuid"]}, headers=adm)
    r = await c.put(f"/api/usuarios/{uid}/senha", json={"senha_nova": NOVA}, headers=_h(r.json()["access_token"]))
    assert r.status_code == 200, r.text


async def test_admin_municipal_nao_altera_perfil_global(ambiente):  # noqa: F811
    c = ambiente["client"]
    await _perfil(ambiente, "ana.consulta@apui.gov.br", Perfil.ADMINISTRADOR_GERAL)
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    uid = await _id(ambiente, "ana.consulta@apui.gov.br")
    assert (await c.put(f"/api/usuarios/{uid}", json={"perfil": "consulta"}, headers=h)).status_code == 403
    assert (await c.delete(f"/api/usuarios/{uid}", headers=h)).status_code == 403


# ── A2. Perfil verificado no servidor ─────────────────────────────────────────

@pytest.mark.parametrize("metodo,rota", [
    ("GET", "/api/contas-fms"), ("POST", "/api/contas-fms"), ("DELETE", "/api/contas-fms/1"),
    ("GET", "/api/folha/folha"), ("DELETE", "/api/folha/funcionario/1"),
    ("GET", "/api/execucao-fns"), ("POST", "/api/execucao-fns/email"),
    ("GET", "/api/investsus/propostas"), ("GET", "/api/cidadaos"), ("GET", "/api/cidadaos/1/visitas"),
    ("POST", "/api/gateway/pausar"), ("POST", "/api/email-diario/enviar-agora"), ("POST", "/api/convenios"),
    ("POST", "/api/documentos/upload"), ("POST", "/api/alertas/1/resolver"),
])
async def test_perfil_consulta_bloqueado_e_auditado(ambiente, metodo, rota):  # noqa: F811
    c = ambiente["client"]
    h = _h(await _token(c, "ana.consulta@apui.gov.br"))
    r = await c.request(metodo, rota, headers=h, json={} if metodo != "GET" else None)
    assert r.status_code == 403, r.text
    assert "PERFIL_SEM_PERMISSAO" in (await _auditoria(ambiente["Session"], "ACESSO_NEGADO"))[-1].detalhe


async def test_perfis_autorizados_continuam_acessando(ambiente):  # noqa: F811
    c = ambiente["client"]
    email = "ana.consulta@apui.gov.br"
    h = _h(await _token(c, email))
    for perfil, rota, esperado in [
        (Perfil.FINANCEIRO, "/api/contas-fms", 200), (Perfil.FINANCEIRO, "/api/cidadaos", 403),
        (Perfil.ACS, "/api/cidadaos", 200), (Perfil.ACS, "/api/contas-fms", 403),
        (Perfil.GESTOR, "/api/contas-fms", 200), (Perfil.GESTOR, "/api/cidadaos", 200),
        (Perfil.PREFEITO, "/api/contas-fms", 200),
    ]:
        await _perfil(ambiente, email, perfil)   # o perfil é relido do banco a cada requisição
        assert (await c.get(rota, headers=h)).status_code == esperado, (perfil, rota)


def test_matriz_de_perfis():
    todos = {p.value for p in Perfil}
    for prefixo, le, escreve in REGRAS:
        assert (le or set()) <= todos and (escreve or set()) <= todos, prefixo
    for perfil in SOMENTE_LEITURA:
        assert not perfil_autorizado(perfil, "DELETE", "/api/rota-nova/1")
    # quem pode ser responsável por ação do PMS continua informando a execução
    assert perfil_autorizado("conselho", "POST", "/api/pms-vivo/acoes/1/atualizacoes")
    # variação do caminho não escapa da regra
    assert not perfil_autorizado("consulta", "GET", "/api/contas-fms")
    assert not perfil_autorizado("consulta", "GET", "/api/contas-fms/1/extrato")


async def test_so_quem_enviou_ou_gestor_exclui_documento(ambiente):  # noqa: F811
    c, doc = ambiente["client"], ambiente["ids"]["doc_apui"]
    await _perfil(ambiente, "ana.consulta@apui.gov.br", Perfil.ENFERMEIRO)
    h = _h(await _token(c, "ana.consulta@apui.gov.br"))
    assert (await c.delete(f"/api/documentos/{doc}", headers=h)).status_code == 403
    r = await c.post("/api/documentos/upload?titulo=Meu", files={"arquivo": ("a.txt", b"texto")}, headers=h)
    assert r.status_code == 201, r.text
    assert (await c.delete(f"/api/documentos/{r.json()['id']}", headers=h)).status_code == 200


# ── A3. Tentativas repetidas de login ─────────────────────────────────────────

async def test_login_bloqueia_apos_erros_e_libera_depois(ambiente):  # noqa: F811
    c, email = ambiente["client"], "gestor.apui@teste.gov.br"
    ip, outro = {"x-real-ip": "203.0.113.7"}, {"x-real-ip": "198.51.100.9"}

    async def tentar(senha, h=ip, usuario=email):
        return await c.post("/api/auth/login", data={"username": usuario, "password": senha}, headers=h)

    for _ in range(5):
        assert (await tentar("errada")).status_code == 401
    r = await tentar(SENHA)   # nem a senha certa entra durante a espera
    assert r.status_code == 429 and int(r.headers["retry-after"]) <= 61
    assert (await tentar("errada", usuario="GESTOR.APUI@teste.gov.br")).status_code == 429
    assert len(await _auditoria(ambiente["Session"], "LOGIN_BLOQUEADO")) == 1
    # a pessoa, em outra origem, não fica refém do ataque
    assert (await tentar(SENHA, outro)).status_code == 200
    async with ambiente["Session"]() as db:
        await db.execute(update(AuditLog).where(AuditLog.acao == "LOGIN_FALHA").values(
            criado_em=datetime.utcnow() - timedelta(minutes=2)))
        await db.commit()
    assert (await tentar(SENHA)).status_code == 200


async def test_ataque_distribuido_e_por_origem(ambiente):  # noqa: F811
    async with ambiente["Session"]() as db:
        db.add_all([AuditLog(acao="LOGIN_FALHA", usuario_login="alvo@teste.gov.br", ip_origem=f"203.0.113.{i}")
                    for i in range(tentativas.LIMITE_CONTA)])
        db.add_all([AuditLog(acao="LOGIN_FALHA", usuario_login=f"u{i}@teste.gov.br", ip_origem="198.51.100.1")
                    for i in range(tentativas.LIMITE_ORIGEM)])
        await db.commit()
        assert await tentativas.segundos_bloqueio(db, "alvo@teste.gov.br", "192.0.2.1") > 0
        assert await tentativas.segundos_bloqueio(db, "novo@teste.gov.br", "198.51.100.1") > 0
        assert await tentativas.segundos_bloqueio(db, "novo@teste.gov.br", "192.0.2.1") == 0


async def test_tentativas_simultaneas_nao_furam_o_limite(ambiente):  # noqa: F811
    rs = await asyncio.gather(*[_login(ambiente["client"], "gestor.b@teste.gov.br", f"errada-{i}") for i in range(12)])
    assert sum(r.status_code == 401 for r in rs) == 5
    assert sum(r.status_code == 429 for r in rs) == 7


async def test_login_nao_revela_conta_nem_grava_senha_ou_cpf(ambiente, monkeypatch):  # noqa: F811
    c, verificadas = ambiente["client"], []
    original = auth_mod.pwd_ctx.verify
    monkeypatch.setattr(auth_mod.pwd_ctx, "verify", lambda s, h: verificadas.append(h) or original(s, h))
    r1 = await _login(c, "nao.existe@teste.gov.br", "x")
    r2 = await _login(c, "gestor.b@teste.gov.br", "x")
    assert (r1.status_code, r1.json()) == (r2.status_code, r2.json())
    assert len(verificadas) == 2   # mesmo custo exista ou não a conta
    await _login(c, "minha senha digitada errado", "x")
    assert (await _auditoria(ambiente["Session"], "LOGIN_FALHA"))[-1].usuario_login.startswith("nao-email#")


async def test_origem_na_auditoria_nao_e_forjavel(ambiente):  # noqa: F811
    c = ambiente["client"]
    dados = {"username": "x@teste.gov.br", "password": "x"}
    await c.post("/api/auth/login", data=dados, headers={"x-forwarded-for": "9.9.9.9, 203.0.113.7"})
    assert (await _auditoria(ambiente["Session"], "LOGIN_FALHA"))[-1].ip_origem == "203.0.113.7"
    await c.post("/api/auth/login", data=dados, headers={"x-forwarded-for": "9.9.9.9", "x-real-ip": "203.0.113.8"})
    assert (await _auditoria(ambiente["Session"], "LOGIN_FALHA"))[-1].ip_origem == "203.0.113.8"


# ── A4. Revogação de sessão ───────────────────────────────────────────────────

async def test_sair_encerra_so_aquela_sessao(ambiente):  # noqa: F811
    c = ambiente["client"]
    t1, t2 = await _token(c, "gestor.b@teste.gov.br"), await _token(c, "gestor.b@teste.gov.br")
    for _ in range(2):   # repetir não dá erro
        assert (await c.post("/api/auth/logout", headers=_h(t1))).status_code == 200
    assert (await c.get("/api/auth/me", headers=_h(t1))).status_code == 401
    assert (await c.get("/api/documentos", headers=_h(t1))).status_code == 401
    assert (await c.get("/api/auth/me", headers=_h(t2))).status_code == 200
    assert (await c.post("/api/auth/logout")).status_code == 200


async def test_trocar_senha_derruba_os_outros_acessos(ambiente):  # noqa: F811
    c, email = ambiente["client"], "ana.consulta@apui.gov.br"
    antigo, atual = await _token(c, email), await _token(c, email)
    r = await c.post("/api/auth/minha-senha", json={"senha_atual": SENHA, "senha_nova": NOVA}, headers=_h(atual))
    assert r.status_code == 200, r.text
    assert (await c.get("/api/auth/me", headers=_h(antigo))).status_code == 401
    assert (await c.get("/api/auth/me", headers=_h(r.json()["access_token"]))).status_code == 200
    assert (await c.get("/api/auth/me", headers=_h(await _token(c, email, NOVA)))).status_code == 200


async def test_redefinicao_e_desativacao_derrubam_sessoes(ambiente):  # noqa: F811
    c, email = ambiente["client"], "ana.consulta@apui.gov.br"
    adm, uid = _h(await _token(c, "gestor.apui@teste.gov.br")), await _id(ambiente, email)
    tok = await _token(c, email)
    assert (await c.put(f"/api/usuarios/{uid}/senha", json={"senha_nova": NOVA}, headers=adm)).status_code == 200
    assert (await c.get("/api/auth/me", headers=_h(tok))).status_code == 401
    tok = await _token(c, email, NOVA)
    assert (await c.delete(f"/api/usuarios/{uid}", headers=adm)).status_code == 200
    # reativar o cadastro não ressuscita o token antigo
    assert (await c.put(f"/api/usuarios/{uid}", json={"ativo": True}, headers=adm)).status_code == 200
    assert (await c.get("/api/auth/me", headers=_h(tok))).status_code == 401


async def test_senha_atual_tem_limite_de_tentativas(ambiente):  # noqa: F811
    c = ambiente["client"]
    h = _h(await _token(c, "ana.consulta@apui.gov.br"))
    corpo = {"senha_atual": "errada-123", "senha_nova": NOVA}
    assert [(await c.post("/api/auth/minha-senha", json=corpo, headers=h)).status_code for _ in range(6)] == [400] * 5 + [429]


async def test_token_emitido_antes_da_atualizacao_continua_valendo(ambiente):  # noqa: F811
    """Publicar esta versão não derruba quem está usando o sistema (token sem "emi")."""
    from jose import jwt
    from config import settings
    antigo = jwt.encode({"sub": "gestor.b@teste.gov.br", "mid": ambiente["ids"]["b"],
                         "exp": datetime.utcnow() + timedelta(hours=1)}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert (await ambiente["client"].get("/api/auth/me", headers=_h(antigo))).status_code == 200


# ── A5. Certificado conferido em toda conexão externa ─────────────────────────

def test_nenhuma_conexao_sem_conferir_certificado():
    achados = []
    for f in RAIZ.rglob("*.py"):
        if "tests" in f.parts:
            continue
        for no in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(no, ast.keyword) and no.arg == "verify" and isinstance(no.value, ast.Constant) and no.value.value is False:
                achados.append(f"{f.relative_to(RAIZ)}:{no.value.lineno}")
    assert achados == []


# ── A6. Município divergente em qualquer forma de corpo ───────────────────────

@pytest.mark.parametrize("tipo,corpo", [
    ("application/json", b'{"banco":"x","municipio_id":999}'),
    ("application/vnd.api+json", b'{"banco":"x","municipio_id":999}'),
    ("Application/JSON; charset=utf-8", b'{"banco":"x","municipio_id":999}'),
    ("application/json", b'{"banco":"x","dados":[{"extra":{"municipio_id":999}}]}'),
    ("application/json", b'{"banco":"x","dados":{"tenant_uuid":"outro"}}'),
])
async def test_municipio_divergente_no_corpo(ambiente, tipo, corpo):  # noqa: F811
    c = ambiente["client"]
    h = {**_h(await _token(c, "gestor.apui@teste.gov.br")), "content-type": tipo}
    r = await c.post("/api/contas-fms", content=corpo, headers=h)
    assert r.status_code == 403 and "município" in r.text


# ── A7. Arquivos, HTML e cabeçalhos ───────────────────────────────────────────

@pytest.mark.parametrize("nome,conteudo,status", [
    ("programa.exe", b"MZ\x90\x00", 422), ("pagina.html", b"<script>1</script>", 422),
    ("falso.pdf", b"MZ\x90\x00", 422), ("falso.txt", b"MZ\x00\x00", 422), ("vazio.pdf", b"", 422),
    ("grande.txt", b"a" * (15 * 1024 * 1024 + 1), 413), ("sem_extensao", b"abc", 422),
    ("bom.pdf", b"%PDF-1.7 teste", 201), ("Bom.PNG", b"\x89PNG\r\n\x1a\nxx", 201),
    ("bom2.pdf", b"\xef\xbb\xbf\r\n%PDF-1.4 teste", 201), ("excel.csv", "a;b".encode("utf-16"), 201),
], ids=["exe", "html", "pdf-falso", "txt-binario", "vazio", "grande", "sem-extensao", "pdf", "png", "pdf-com-bom", "csv-utf16"])
async def test_upload_validado(ambiente, nome, conteudo, status):  # noqa: F811
    c = ambiente["client"]
    h = _h(await _token(c, "gestor.apui@teste.gov.br"))
    r = await c.post("/api/documentos/upload?titulo=t", files={"arquivo": (nome, conteudo, "text/html")}, headers=h)
    assert r.status_code == status, r.text
    if status == 201:
        baixado = await c.get(f"/api/documentos/{r.json()['id']}/download", headers=h)
        assert baixado.content == conteudo and "html" not in baixado.headers["content-type"]
        assert baixado.headers["content-disposition"].startswith("attachment")


async def test_cabecalhos_e_limite_do_corpo(ambiente, monkeypatch):  # noqa: F811
    c = ambiente["client"]
    for r in (await c.get("/health"), await c.get("/api/documentos")):
        assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
        assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    monkeypatch.setattr(http_seguro, "limite_corpo", lambda: 1000)
    assert (await c.post("/api/auth/login", content=b"x" * 2000)).status_code == 413

    async def em_partes():
        for _ in range(4):
            yield b"username=" + b"x" * 400
    r = await c.post("/api/auth/login", content=em_partes(),
                     headers={"content-type": "application/x-www-form-urlencoded"})
    assert r.status_code == 413


def test_informe_nao_executa_codigo_recebido():
    from services.portarias_dou_service import gerar_informe_tecnico
    mal = "<img src=x onerror=alert(1)>"
    html = gerar_informe_tecnico({"_titulo": mal, "_numero": mal, "_orgao": mal, "_resumo": mal, "_data": mal,
                                  "_link": "javascript:alert(1)", "_valores": [mal]}, 1, 2026)
    assert "<img" not in html and "javascript:" not in html and "&lt;img" in html


def test_token_nao_vai_para_o_log(caplog):
    http_seguro.proteger_logs()
    log = logging.getLogger("uvicorn.error")
    with caplog.at_level(logging.INFO, "uvicorn.error"):
        log.info('%s - "WebSocket %s" [accepted]', "203.0.113.7", "/ws/alertas?token=abc.def.ghi")
    assert "abc.def" not in caplog.text and "token=***" in caplog.text
    with caplog.at_level(logging.INFO, "httpx"):   # o httpx registra o endereço como objeto URL
        logging.getLogger("httpx").info('HTTP Request: %s %s "%d"', "GET", httpx.URL("https://x.test/a?senha=segredo1&b=2"), 200)
    assert "segredo1" not in caplog.text and "b=2" in caplog.text


def test_websocket_token_no_subprotocolo(monkeypatch):
    from starlette.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect
    recebidos = []

    async def falso(token, db):
        recebidos.append(token)
        raise auth_mod.HTTPException(401, "x")
    monkeypatch.setattr("tenancy.guard.validar_token", falso)
    with pytest.raises(WebSocketDisconnect):
        with TestClient(main.app).websocket_connect("/ws/alertas", subprotocols=["ersus.bearer", "a.b.c"]):
            pass
    assert recebidos == ["a.b.c"]
