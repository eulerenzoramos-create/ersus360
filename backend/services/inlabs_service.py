"""
ERSUS360 — DOU em XML pelo INLABS (Imprensa Nacional)
=====================================================
Portal oficial de dados abertos da Imprensa Nacional, próprio para leitura
automática. Acesso gratuito mediante cadastro; guarda os últimos 4 meses.
Fluxo conforme o script oficial github.com/Imprensa-Nacional/inlabs.

Variáveis de ambiente (conta própria do sistema, nunca versionadas):
  INLABS_EMAIL / INLABS_SENHA
"""
from __future__ import annotations
import asyncio
import io
import os
import re
import time
import zipfile
from datetime import date
from html import unescape
from xml.etree import ElementTree as ET

import httpx

URL_LOGIN = "https://inlabs.in.gov.br/logar.php"
URL_DOWNLOAD = "https://inlabs.in.gov.br/index.php"
COOKIE = "inlabs_session_cookie"
# Edições normais e extras: portarias GM/MS também saem em edição extra.
SECOES = ("DO1", "DO2", "DO1E", "DO2E")
PRAZO_S = 30          # total (login + downloads), para caber nos 60 s da tela
PRAZO_CONEXAO_S = 8
PRAZO_LOGIN_S = 12
_MAX_ZIP = 80 * 1024 * 1024
_MAX_XML = 10 * 1024 * 1024
_MAX_TOTAL = 400 * 1024 * 1024


class InlabsErro(Exception):
    """Falha do INLABS com mensagem segura para log e tela (sem credencial)."""


def configurado() -> bool:
    return bool(os.getenv("INLABS_EMAIL") and os.getenv("INLABS_SENHA"))


def _texto(html: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", html or ""))).strip()


def _ato_do_xml(conteudo: bytes) -> dict | None:
    if b"<!DOCTYPE" in conteudo or b"<!ENTITY" in conteudo:
        return None  # o DOU não usa DTD; evita expansão de entidades
    raiz = ET.fromstring(conteudo)
    art = raiz if raiz.tag == "article" else raiz.find(".//article")
    if art is None:
        return None

    def campo(nome: str) -> str:
        el = art.find(f".//{nome}")
        return _texto("".join(el.itertext())) if el is not None else ""

    ementa, corpo = campo("Ementa"), campo("Texto")
    pdf = (art.get("pdfPage") or "").strip()
    oficial = re.match(r"^https?://([a-z0-9-]+\.)*in\.gov\.br/", pdf, re.I)
    return {
        "title": campo("Identifica") or (art.get("name") or "").strip(),
        "urlAddress": re.sub(r"^http:", "https:", pdf, flags=re.I) if oficial else "",
        "content": " ".join(t for t in (ementa, corpo) if t),
        "pubDate": art.get("pubDate") or "",
        "orgaoName": (art.get("artCategory") or "").strip(),
        "identifica": "",
        "artType": art.get("artType") or "",
        "pubName": art.get("pubName") or "",
    }


def ler_zip(conteudo: bytes) -> list[dict]:
    """Atos de um ZIP do INLABS, com limites de tamanho."""
    if len(conteudo) > _MAX_ZIP:
        raise InlabsErro("arquivo maior que o limite")
    try:
        z = zipfile.ZipFile(io.BytesIO(conteudo))
    except zipfile.BadZipFile:
        raise InlabsErro("a resposta não é um arquivo ZIP") from None
    atos: list[dict] = []
    total = xmls = ilegiveis = 0
    with z:
        for info in z.infolist():
            if not info.filename.lower().endswith(".xml"):
                continue
            total += info.file_size
            if info.file_size > _MAX_XML or total > _MAX_TOTAL:
                raise InlabsErro("conteúdo do ZIP maior que o limite")
            xmls += 1
            try:
                ato = _ato_do_xml(z.read(info))
            except (ET.ParseError, zipfile.BadZipFile):
                ato = None
            if ato is None:
                ilegiveis += 1
            elif ato["title"]:
                atos.append(ato)
    # Perder atos em silêncio seria o mesmo erro de "0 portarias": vira falha.
    if ilegiveis:
        raise InlabsErro(f"{ilegiveis} de {xmls} XML ilegíveis")
    if not atos:
        raise InlabsErro(f"nenhum ato reconhecido em {xmls} XML (formato pode ter mudado)")
    return atos


_MAX_PAGINA_SEM_EDICAO = 512 * 1024


def _eh_zip(conteudo: bytes) -> bool:
    return conteudo[:2] == b"PK" and conteudo[2:4] in (bytes([3, 4]), bytes([5, 6]))


def _tela_de_login(r: httpx.Response) -> bool:
    """Sessão perdida: o INLABS devolve a tela de acesso no lugar do arquivo."""
    try:
        url = str(r.url)
    except RuntimeError:  # resposta sem requisição associada (testes)
        url = ""
    if "acessar.php" in url or "logar.php" in url:
        return True
    inicio = r.content[:20000].lower()
    return b'name="password"' in inicio or b"name='password'" in inicio


def _descrever(r: httpx.Response) -> str:
    tipo = (r.headers.get("content-type") or "").split(";")[0].strip() or "sem tipo"
    return f"{tipo}, {len(r.content)} bytes"


async def _baixar(c: httpx.AsyncClient, dia: str, secao: str) -> list[dict] | None:
    r = await c.get(URL_DOWNLOAD, params={"p": dia, "dl": f"{dia}-{secao}.zip"},
                    headers={"origem": "736372697074"})
    if r.status_code == 404:
        return None  # sem edição desta seção na data
    if r.status_code != 200:
        raise InlabsErro(f"HTTP {r.status_code}")
    if not _eh_zip(r.content):
        if _tela_de_login(r):
            raise InlabsErro("a resposta não é um arquivo ZIP (o INLABS voltou para a tela de login)")
        # Edição extra só existe em alguns dias. Quando não há, o INLABS responde
        # 200 com página/arquivo vazio em vez de 404 — isso não é falha de leitura.
        if secao.endswith("E") and len(r.content) <= _MAX_PAGINA_SEM_EDICAO:
            return None
        raise InlabsErro(f"a resposta não é um arquivo ZIP ({_descrever(r)})")
    return await asyncio.to_thread(ler_zip, r.content)


def _erro_rede(etapa: str, exc: BaseException, prazo: float) -> InlabsErro:
    if isinstance(exc, httpx.ConnectTimeout):
        return InlabsErro(f"{etapa}: servidor não aceitou a conexão em {PRAZO_CONEXAO_S} s")
    if isinstance(exc, (asyncio.TimeoutError, httpx.TimeoutException)):
        return InlabsErro(f"{etapa}: não terminou em {prazo:.0f} s")
    return InlabsErro(f"{etapa}: falha de conexão ({type(exc).__name__})")


async def buscar_edicoes(data_ref: date) -> dict:
    """Por seção: lista de atos, None (edição inexistente) ou a exceção ocorrida.

    Prazo por etapa: uma seção lenta não descarta as que já foram lidas, e a
    mensagem diz se o problema foi no login ou no download.
    """
    inicio = time.monotonic()
    dia = data_ref.isoformat()
    async with httpx.AsyncClient(timeout=httpx.Timeout(PRAZO_S, connect=PRAZO_CONEXAO_S),
                                 follow_redirects=True) as c:
        async def _entrar() -> httpx.Response:
            r = await c.post(URL_LOGIN, follow_redirects=False, data={
                "email": os.getenv("INLABS_EMAIL", "").strip(),
                "password": os.getenv("INLABS_SENHA", ""),
            })
            # Com o cookie em mãos não é preciso carregar a página seguinte.
            if r.next_request is not None and not c.cookies.get(COOKIE):
                r = await c.send(r.next_request, follow_redirects=True)
            return r

        try:
            r = await asyncio.wait_for(_entrar(), timeout=PRAZO_LOGIN_S)
        except (asyncio.TimeoutError, httpx.HTTPError) as exc:
            raise _erro_rede("login", exc, PRAZO_LOGIN_S) from None
        if r.status_code >= 400:
            raise InlabsErro(f"login: HTTP {r.status_code}")
        if not c.cookies.get(COOKIE):
            raise InlabsErro("login não aceito; confira INLABS_EMAIL e INLABS_SENHA")

        prazo = max(1.0, PRAZO_S - (time.monotonic() - inicio))

        async def _secao(secao: str):
            try:
                return await asyncio.wait_for(_baixar(c, dia, secao), timeout=prazo)
            except (asyncio.TimeoutError, httpx.HTTPError) as exc:
                raise _erro_rede("download", exc, prazo) from None

        res = await asyncio.gather(*(_secao(s) for s in SECOES), return_exceptions=True)
        return dict(zip(SECOES, res))
