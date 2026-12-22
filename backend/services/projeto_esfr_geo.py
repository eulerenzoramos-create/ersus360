"""
Projeto da eSFR: leitura de arquivo do Google Earth ou GPS (KML, KMZ, GPX), área coberta e mapa para impressão.

Nenhuma coordenada é estimada: só entram no mapa os pontos que o município informou.
"""
from __future__ import annotations

import asyncio
import io
import math
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_ARQUIVO = 10 * 1024 * 1024
MAX_XML = 30 * 1024 * 1024
MAX_ITENS = 1000
MAX_VERTICES = 5000


class ArquivoInvalido(ValueError):
    pass


# ── Leitura de KML, KMZ e GPX ─────────────────────────────────────────────

def _xml(conteudo: bytes) -> bytes:
    if conteudo[:4] != b"PK\x03\x04":
        return conteudo
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            kml = next((i for i in z.infolist() if i.filename.lower().endswith(".kml")), None)
            if not kml:
                raise ArquivoInvalido("O KMZ não tem um arquivo KML dentro.")
            with z.open(kml) as f:
                dados = f.read(MAX_XML + 1)         # lê até o limite: não confia no tamanho declarado
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
        raise ArquivoInvalido("O KMZ está corrompido ou protegido.") from e
    if len(dados) > MAX_XML:
        raise ArquivoInvalido("O arquivo é grande demais.")
    return dados


def _no_brasil(lat: float, lon: float) -> bool:
    return -34 <= lat <= 6 and -74.5 <= lon <= -28


def _coords(texto: str | None) -> list[tuple[float, float]]:
    saida = []
    for par in (texto or "").split():
        p = par.split(",")
        try:
            lon, lat = float(p[0]), float(p[1])
        except (ValueError, IndexError):
            continue
        if _no_brasil(lat, lon):
            saida.append((round(lat, 6), round(lon, 6)))
    return saida


def _reduz(pts: list) -> list:
    passo = math.ceil(len(pts) / (MAX_VERTICES - 1))
    return pts if len(pts) <= MAX_VERTICES else [*pts[::passo], pts[-1]][:MAX_VERTICES]


def ler_arquivo(conteudo: bytes) -> dict:
    """{'pontos': [{nome, lat, lon}], 'linhas': [{nome, pontos}], 'areas': [{nome, pontos}]}"""
    if len(conteudo) > MAX_ARQUIVO:
        raise ArquivoInvalido("O arquivo passa de 10 MB.")
    dados = _xml(conteudo)
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", dados.replace(b"\x00", b""), re.I):
        raise ArquivoInvalido("O arquivo tem uma declaração que não é aceita por segurança.")
    try:
        raiz = ET.fromstring(dados)
    except (ET.ParseError, ValueError, LookupError) as e:
        raise ArquivoInvalido("Não consegui ler o arquivo. Envie KML, KMZ ou GPX.") from e
    tag = lambda e: e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""      # noqa: E731
    filho = lambda e, n: next((x.text for x in e if tag(x) == n and x.text), None)  # noqa: E731
    r: dict = {"pontos": [], "linhas": [], "areas": []}

    def nome(e) -> str:
        return " ".join((filho(e, "name") or "").split())[:200]

    def gpx(e) -> list:
        try:
            lat, lon = float(e.get("lat")), float(e.get("lon"))
        except (TypeError, ValueError):
            return []
        return [(round(lat, 6), round(lon, 6))] if _no_brasil(lat, lon) else []

    if tag(raiz) == "gpx":
        for e in raiz:
            if tag(e) == "wpt":
                r["pontos"] += [{"nome": nome(e), "lat": a, "lon": b} for a, b in gpx(e)]
            elif tag(e) in ("trk", "rte"):
                pts = [p for x in e.iter() if tag(x) in ("trkpt", "rtept") for p in gpx(x)]
                if len(pts) > 1:
                    r["linhas"].append({"nome": nome(e), "pontos": _reduz(pts)})
    else:
        for m in (x for x in raiz.iter() if tag(x) == "Placemark"):
            for g in m.iter():
                if tag(g) not in ("Point", "LineString", "Polygon"):
                    continue
                c = next((x for x in g.iter() if tag(x) == "coordinates"), None)   # no polígono, a primeira é o contorno externo
                pts = _coords(c.text if c is not None else None)
                if tag(g) == "Point" and pts:
                    r["pontos"].append({"nome": nome(m), "lat": pts[0][0], "lon": pts[0][1]})
                elif tag(g) == "LineString" and len(pts) > 1:
                    r["linhas"].append({"nome": nome(m), "pontos": _reduz(pts)})
                elif tag(g) == "Polygon" and len(pts) > 2:
                    r["areas"].append({"nome": nome(m), "pontos": _reduz(pts)})
    if not any(r.values()):
        if any(tag(x) == "NetworkLink" for x in raiz.iter()):
            raise ArquivoInvalido("O arquivo só tem um link para o Google Maps. Exporte de novo sem marcar a opção de manter os dados atualizados com link de rede.")
        raise ArquivoInvalido("O arquivo não tem pontos, percursos nem áreas no Brasil.")
    if sum(map(len, r.values())) > MAX_ITENS:
        raise ArquivoInvalido(f"O arquivo tem mais de {MAX_ITENS} itens. Exporte só a pasta do projeto.")
    return r


# ── Link curto do Google Maps ─────────────────────────────────────────────

LINK_CURTO = re.compile(r"https://(maps\.app\.goo\.gl/|goo\.gl/maps/)([\w-]{4,60})")
LINK_LONGO = re.compile(r"https://(www\.|maps\.)?google\.com(\.br)?/")


async def abrir_link_curto(link: str, cliente=None) -> str:
    """Endereço completo por trás do link compartilhado. Só consulta o encurtador do Google e nunca segue para outro site."""
    import httpx

    m = LINK_CURTO.match(link.strip())
    if not m:
        raise ArquivoInvalido("Este não é um link compartilhado pelo Google Maps.")
    try:
        async with cliente or httpx.AsyncClient(timeout=10, follow_redirects=False) as cli:
            destino = (await cli.get(f"https://{m[1]}{m[2]}")).headers.get("location", "")
    except httpx.HTTPError as e:
        raise ArquivoInvalido("Não consegui abrir o link agora. Cole os números da posição.") from e
    if not LINK_LONGO.match(destino):
        raise ArquivoInvalido("O link não levou a um lugar do Google Maps. Cole os números da posição.")
    return destino[:4000]


# ── Geometria ─────────────────────────────────────────────────────────────

def contorno_municipal(geojson: dict | None, ibge: str) -> list | None:
    """Polígonos [[(lat, lon)…]…] do município na malha do IBGE."""
    for f in (geojson or {}).get("features", []):
        if str((f.get("properties") or {}).get("codarea", ""))[:6] == str(ibge)[:6]:
            g = f["geometry"]
            pols = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            return [[(y, x) for x, y, *_ in p[0]] for p in pols]
    return None


def dentro(p: tuple[float, float], poligonos: list) -> bool:
    lat, lon = p
    for pol in poligonos:
        ok, j = False, len(pol) - 1
        for i, (y, x) in enumerate(pol):
            yj, xj = pol[j]
            if (y > lat) != (yj > lat) and lon < (xj - x) * (lat - y) / (yj - y) + x:
                ok = not ok
            j = i
        if ok:
            return True
    return False


def envoltoria(pts: list) -> list:
    """Menor contorno que contém todos os pontos (envoltória convexa)."""
    p = sorted(set(map(tuple, pts)))
    if len(p) < 3:
        return []

    def meia(seq):
        h: list = []
        for q in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]
    r = meia(p) + meia(reversed(p))
    return r if len(r) > 2 else []


def area_km2(pol: list) -> float:
    if len(pol) < 3:
        return 0.0
    k, lat0 = 6371.0088 * math.pi / 180, math.radians(sum(p[0] for p in pol) / len(pol))
    xy = [(lon * k * math.cos(lat0), lat * k) for lat, lon in pol]
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(xy, xy[1:] + xy[:1]))) / 2


def distancia_km(a, b) -> float:
    la, lb = math.radians(a[0]), math.radians(b[0])
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin(math.radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(h))


def _par(p) -> tuple | None:
    return (p.lat, p.lon) if p.lat is not None and p.lon is not None else None


def cobertura(d) -> dict:
    """Contorno da área coberta: o informado pelo município ou, sem ele, o calculado pelos pontos."""
    pts = [q for q in (_par(d.equipe.ponto), *(_par(c.ponto) for c in d.comunidades)) if q]
    pol = [tuple(p) for p in d.area] if len(d.area) > 2 else envoltoria(pts)
    base = _par(d.equipe.ponto)
    return {"contorno": pol, "informada": len(d.area) > 2, "km2": round(area_km2(pol), 1) if pol else None,
            "distancias": {c.id: round(distancia_km(base, _par(c.ponto)), 1) for c in d.comunidades if base and _par(c.ponto)}}


# ── Mapa para impressão ───────────────────────────────────────────────────

TILE = 256
LARG, ALT = 1000, 860          # quadro do mapa antes da ampliação
ZOOM_IMG = 1.6                 # amplia o fundo para os nomes saírem legíveis no papel
COR = {"ubs": "#b91c1c", "apoio": "#c2410c", "com": "#1d4ed8", "rota": "#7c3aed", "area": "#0f766e", "mun": "#475569"}
URL_FUNDO = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"


def _px(lat: float, lon: float, z: int) -> tuple[float, float]:
    n, s = TILE * 2 ** z, math.sin(math.radians(lat))
    return (lon + 180) / 360 * n, (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n


def enquadrar(pts: list) -> tuple[int, float, float]:
    """Maior aproximação em que todos os pontos cabem, com folga; devolve (zoom, x0, y0) em pixels do mundo."""
    for z in range(15, 2, -1):
        xs, ys = zip(*(_px(a, b, z) for a, b in pts))
        if max(xs) - min(xs) <= LARG - 150 and max(ys) - min(ys) <= ALT - 130:
            break
    return z, (max(xs) + min(xs) - LARG) / 2, (max(ys) + min(ys) - ALT) / 2


async def fundo_osm(z: int, x0: float, y0: float):
    """Quadro do OpenStreetMap já montado, ou None se o serviço não responder (o mapa sai sem fundo, com aviso)."""
    import httpx
    from PIL import Image
    quais = [(x, y) for x in range(int(x0 // TILE), int((x0 + LARG) // TILE) + 1) for y in range(int(y0 // TILE), int((y0 + ALT) // TILE) + 1)]
    im, vez = Image.new("RGB", (LARG, ALT), "#f8fafc"), asyncio.Semaphore(2)

    async def um(cli, x, y):
        async with vez:
            r = await cli.get(URL_FUNDO.format(z=z, x=x, y=y))
        r.raise_for_status()
        im.paste(Image.open(io.BytesIO(r.content)).convert("RGB"), (round(x * TILE - x0), round(y * TILE - y0)))
    try:
        async with httpx.AsyncClient(timeout=12, headers={"User-Agent": "ERSUS360-mapa-projeto/1.0"}) as cli:
            await asyncio.wait_for(asyncio.gather(*(um(cli, x, y) for x, y in quais)), 40)
    except (httpx.HTTPError, OSError, asyncio.TimeoutError):
        return None
    return im


async def mapa_png(d, contorno: list | None, municipio: str, fundo=fundo_osm) -> bytes | None:
    """Mapa em uma só folha: UBS, unidades de apoio, comunidades, área coberta, percurso, legenda, escala e norte."""
    com = [(i, c, _par(c.ponto)) for i, c in enumerate(d.comunidades, 1)]
    ubs = _par(d.equipe.ponto)
    pts = [p for _, _, p in com if p] + ([ubs] if ubs else []) + [tuple(p) for p in d.area] + [tuple(p) for l in d.percursos for p in l]
    if not pts:
        return None
    z, x0, y0 = enquadrar(pts)
    base = await fundo(z, x0, y0)
    return await asyncio.to_thread(_desenhar, d, com, ubs, contorno, municipio, z, x0, y0, base)


def _desenhar(d, com, ubs, contorno, municipio, z, x0, y0, base) -> bytes:
    import reportlab
    from PIL import Image, ImageDraw, ImageFont
    pasta = Path(reportlab.__file__).parent / "fonts"
    ft = lambda t, b=False: ImageFont.truetype(str(pasta / ("VeraBd.ttf" if b else "Vera.ttf")), t)   # noqa: E731
    k, w, h, leg = ZOOM_IMG, int(LARG * ZOOM_IMG), int(ALT * ZOOM_IMG), 900
    mapa = (base or Image.new("RGB", (LARG, ALT), "#f8fafc")).resize((w, h), Image.LANCZOS)

    def xy(p):
        a, b = _px(p[0], p[1], z)
        return (a - x0) * k, (b - y0) * k
    camada = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    g = ImageDraw.Draw(camada)
    cob = cobertura(d)
    if cob["contorno"]:
        pol = [xy(p) for p in cob["contorno"]]
        g.polygon(pol, fill=(15, 118, 110, 38))
        g.line(pol + pol[:1], fill=COR["area"], width=5)
    for pol in contorno or []:
        g.line([xy(p) for p in pol], fill=COR["mun"], width=4)
    for l in d.percursos:
        g.line([xy(p) for p in l], fill=COR["rota"], width=7, joint="curve")
    mapa = Image.alpha_composite(mapa.convert("RGBA"), camada).convert("RGB")
    g = ImageDraw.Draw(mapa)
    sedes = {a.sede: i for i, a in enumerate(d.apoios, 1) if a.sede}

    def marca(p, texto, cor, r=21, quadrado=False):
        x, y = xy(p)
        (g.rounded_rectangle if quadrado else g.ellipse)((x - r, y - r, x + r, y + r), fill=cor, outline="white", width=4)
        g.text((x, y), texto, font=ft(20, True), fill="white", anchor="mm")
    for i, c, p in com:
        if p:
            marca(p, str(i), COR["apoio"] if c.id in sedes else COR["com"])
    if ubs:                                              # desloca um pouco: a UBS costuma ficar dentro da comunidade-sede
        x, y = xy(ubs)
        g.line((x, y, x + 34, y - 44), fill=COR["ubs"], width=4)
        g.rounded_rectangle((x + 4, y - 74, x + 74, y - 40), 6, fill=COR["ubs"], outline="white", width=3)
        g.text((x + 39, y - 57), "UBS", font=ft(20, True), fill="white", anchor="mm")
    # escala e norte
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y0 + ALT / 2) / (TILE * 2 ** z)))))
    km_px = 40075.0167 * math.cos(math.radians(lat)) / (TILE * 2 ** z) / k
    km = max((v for v in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500) if v / km_px <= 320), default=0.1)
    g.rectangle((14, h - 84, 34 + km / km_px + 20, h - 14), fill="white", outline="#475569")
    g.line((34, h - 34, 34 + km / km_px, h - 34), fill="black", width=7)
    g.text((34, h - 74), f"{km:g} km".replace(".", ","), font=ft(22), fill="black")
    g.rectangle((w - 74, 14, w - 14, 108), fill="white", outline="#475569")
    g.polygon([(w - 44, 22), (w - 60, 62), (w - 44, 52), (w - 28, 62)], fill="black")
    g.text((w - 44, 84), "N", font=ft(26, True), fill="black", anchor="mm")
    cred = "Fundo: © colaboradores do OpenStreetMap" if base else "Fundo cartográfico indisponível nesta geração"
    cw = g.textlength(cred, font=ft(16))
    g.rectangle((w - cw - 16, h - 28, w, h), fill="white")
    g.text((w - cw - 8, h - 24), cred, font=ft(16), fill="#333333")

    # legenda
    folha = Image.new("RGB", (w + leg, h), "white")
    folha.paste(mapa, (0, 0))
    g = ImageDraw.Draw(folha)
    g.rectangle((0, 0, w + leg - 1, h - 1), outline="#475569", width=3)
    X, Y = w + 26, 24

    def cabe(t, f, larg):
        while t and g.textlength(t, font=f) > larg:
            t = t[:-2].rstrip("… ") + "…" if len(t) > 2 else ""
        return t
    g.text((X, Y), cabe(f"{d.equipe.nome or 'Equipe'} — {municipio}", ft(30, True), leg - 50), font=ft(30, True), fill="#0f2a4a")
    Y += 54
    simb = [("ubs", f"UBS {d.equipe.unidade}".strip() + (f" · CNES {d.equipe.cnes}" if d.equipe.cnes else ""))] if ubs else []
    simb += [("apoio", "Comunidade com unidade de apoio")] if d.apoios else []
    simb += [("com", "Comunidade atendida")]
    if cob["contorno"]:
        simb.append(("area", "Área coberta" + ("" if cob["informada"] else " (contorno dos pontos)") + f": {cob['km2']:,.0f} km²".replace(",", ".")))
    simb += [("rota", "Percurso da equipe")] if d.percursos else []
    simb += [("mun", "Limite municipal (IBGE, simplificado)")] if contorno else []
    for t, texto in simb:
        if t in ("ubs", "apoio", "com"):
            (g.rounded_rectangle if t == "ubs" else g.ellipse)((X, Y, X + 24, Y + 24), fill=COR[t])
        else:
            g.line((X, Y + 12, X + 26, Y + 12), fill=COR[t], width=6)
        g.text((X + 38, Y), cabe(texto, ft(21), leg - 90), font=ft(21), fill="#111111")
        Y += 34
    Y += 14
    n = len(com)
    cols = 1 if n * 52 <= h - Y - 20 else 2 if n * 26 <= h - Y - 20 else 3
    por = math.ceil(n / cols) or 1
    passo = min(58, (h - Y - 20) / por)
    tam = max(11, min(20, int(passo * (0.36 if cols == 1 else 0.7))))
    larg = (leg - 50) / cols
    for j, (i, c, p) in enumerate(com):
        x, y = X + (j // por) * larg, Y + (j % por) * passo
        g.text((x, y), cabe(f"{i}. {c.nome or 'Sem nome'}" + (f" (apoio {sedes[c.id]})" if c.id in sedes else "") + ("" if p else " — sem coordenada"),
                            ft(tam, True), larg - 10), font=ft(tam, True), fill="#111111" if p else "#b91c1c")
        if cols == 1:
            onde = f"{p[0]:.5f}, {p[1]:.5f}" if p else "fora do mapa"
            g.text((x + 26, y + tam + 5), cabe(f"{onde}   {c.rio}", ft(tam - 2), larg - 36), font=ft(tam - 2), fill="#444444")
    buf = io.BytesIO()
    folha.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def foto_jpeg(conteudo: bytes) -> bytes:
    """Confere, gira conforme o aparelho, reduz e regrava em JPEG. Os metadados (inclusive GPS e aparelho) ficam de fora."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        im = Image.open(io.BytesIO(conteudo), formats=("JPEG", "PNG", "WEBP"))
        if im.width * im.height > 60_000_000:
            raise ArquivoInvalido("A foto é grande demais.")
        im = ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError) as e:
        if isinstance(e, ArquivoInvalido):
            raise
        raise ArquivoInvalido("Envie a foto em JPG, PNG ou WEBP.") from e
    im.thumbnail((1400, 1400))
    limpa = Image.new("RGB", im.size)
    limpa.paste(im)
    buf = io.BytesIO()
    limpa.save(buf, "JPEG", quality=82)
    return buf.getvalue()
