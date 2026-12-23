"""Validação de arquivos recebidos: extensão permitida, tamanho e conteúdo compatível com a extensão.
Não substitui antivírus (pendência da Fase 6): impede executáveis, páginas web e arquivos disfarçados."""
from __future__ import annotations

import os

from fastapi import HTTPException, UploadFile

MB = 1024 * 1024
_OLE = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",)
_ZIP = (b"PK\x03\x04", b"PK\x05\x06")
_ASSINATURAS: dict[str, tuple[bytes, ...]] = {
    ".pdf": (b"%PDF",), ".png": (b"\x89PNG\r\n\x1a\n",), ".jpg": (b"\xff\xd8\xff",), ".jpeg": (b"\xff\xd8\xff",),
    ".doc": _OLE, ".xls": _OLE, ".docx": _ZIP, ".xlsx": _ZIP, ".odt": _ZIP, ".ods": _ZIP,
}
_MIME = {
    ".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".doc": "application/msword", ".xls": "application/vnd.ms-excel",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".odt": "application/vnd.oasis.opendocument.text", ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".csv": "text/csv", ".txt": "text/plain", ".tsv": "text/tab-separated-values",
}
DOCUMENTOS = frozenset(_MIME) - {".tsv"}


async def ler_arquivo(arquivo: UploadFile, *, extensoes=DOCUMENTOS, maximo_mb: int = 15) -> tuple[bytes, str, str]:
    """Devolve (conteúdo, extensão, tipo). O tipo vem da extensão conferida, nunca do que o cliente informou."""
    ext = os.path.splitext(arquivo.filename or "")[1].lower()
    if ext not in extensoes:
        raise HTTPException(422, f"Tipo de arquivo não aceito. Envie: {', '.join(sorted(e[1:] for e in extensoes))}.")
    conteudo = await arquivo.read(maximo_mb * MB + 1)
    if len(conteudo) > maximo_mb * MB:
        raise HTTPException(413, f"Arquivo maior que {maximo_mb} MB.")
    if not conteudo:
        raise HTTPException(422, "Arquivo vazio.")
    assinaturas = _ASSINATURAS.get(ext)
    # alguns geradores de PDF gravam BOM ou linha em branco antes do cabeçalho; texto do Excel pode ser UTF-16
    inicio = conteudo[:1024].lstrip(b"\xef\xbb\xbf \t\r\n") if ext == ".pdf" else conteudo
    utf16 = conteudo.startswith((b"\xff\xfe", b"\xfe\xff"))
    if (assinaturas and not inicio.startswith(assinaturas)) or (not assinaturas and not utf16 and b"\x00" in conteudo[:4096]):
        raise HTTPException(422, "O conteúdo do arquivo não corresponde à extensão.")
    return conteudo, ext, _MIME.get(ext, "application/octet-stream")
