"""Cabeçalhos de proteção, limite do corpo das requisições e limpeza de tokens nos logs."""
from __future__ import annotations

import logging
import os
import re

from fastapi import HTTPException
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

CABECALHOS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), payment=(), usb=(), geolocation=(self)",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    # Sem script-src por enquanto: as telas de impressão usam script embutido (pendência da Fase 6).
    "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'",
}


def limite_corpo() -> int:
    return int(os.getenv("LIMITE_CORPO_MB", "80")) * 1024 * 1024


class ProtecaoHTTP:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        api = scope["path"].startswith("/api/")

        async def enviar(msg):
            if msg["type"] == "http.response.start":
                h = MutableHeaders(scope=msg)
                for k, v in CABECALHOS.items():
                    h.setdefault(k, v)
                if api:
                    h.setdefault("Cache-Control", "no-store")
            await send(msg)

        maximo, lido = limite_corpo(), 0
        tamanho = Headers(scope=scope).get("content-length", "")
        if tamanho.isdigit() and int(tamanho) > maximo:
            return await JSONResponse({"detail": "Requisição maior que o permitido."}, 413)(scope, receive, enviar)

        async def receber():
            nonlocal lido
            msg = await receive()
            lido += len(msg.get("body", b"") or b"")
            if lido > maximo:   # envio em partes, sem tamanho declarado
                raise HTTPException(413, "Requisição maior que o permitido.")
            return msg

        await self.app(scope, receber, enviar)


_TOKEN_URL = re.compile(r"((?:token|senha|password|access_token|refresh_token)=)[^&\s\"']+", re.I)


class _SemToken(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            # o httpx passa o endereço como objeto URL, não como texto
            record.args = tuple(a if a is None or isinstance(a, (int, float)) or not _TOKEN_URL.search(str(a))
                                else _TOKEN_URL.sub(r"\1***", str(a)) for a in record.args)
        if isinstance(record.msg, str):
            record.msg = _TOKEN_URL.sub(r"\1***", record.msg)
        return True


def proteger_logs() -> None:
    """O endereço do WebSocket de alertas já levou o token de acesso para o log do servidor."""
    for nome in ("uvicorn.access", "uvicorn.error", "httpx"):
        log = logging.getLogger(nome)
        if not any(isinstance(f, _SemToken) for f in log.filters):
            log.addFilter(_SemToken())
