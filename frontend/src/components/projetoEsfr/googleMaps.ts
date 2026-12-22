// Lê posições coladas do Google Maps ou do WhatsApp: números, links e listas de lugares
import { api } from "../../lib/api";
import { lerCoordenada, noBrasil, type Par } from "./tipos";

/** centro: o link só traz o centro da tela, não um lugar marcado. */
export interface Lido { p: Par; origem: string; nome: string; centro: boolean }
export interface Lista { pontos: Lido[]; falhas: string[] }

const N = String.raw`(-?\d{1,3}\.\d+)`;
const LINK = /https?:\/\/\S+/i, CURTO = /^https:\/\/(maps\.app\.goo\.gl|goo\.gl\/maps)\//i;
const NUMEROS = /-?\d{1,2}[.,]\d{3,}\s*[,;\s]\s*-?\d{1,3}[.,]\d{3,}|\d{1,2}\s*[°º].*/;

function decodifica(s: string) { try { return decodeURIComponent(s.replace(/\+/g, " ")); } catch { return s; } }

export function lerLinkMaps(link: string): Omit<Lido, "origem"> | null {
  const s = decodifica(link);
  const lugar = /\/place\/([^/@]+)/.exec(s)?.[1]?.trim() ?? "";
  const nome = lugar && !lerCoordenada(lugar) ? lugar.slice(0, 200) : "";
  const achar = (re: RegExp, centro = false) => {
    const m = [...s.matchAll(re)].pop();
    const p: Par | null = m ? [Number(m[1]), Number(m[2])] : null;
    return p && noBrasil(p[0], p[1]) ? { p, nome, centro } : null;
  };
  const doTexto = lerCoordenada(lugar);
  return achar(new RegExp(`!3d${N}!4d${N}`, "g")) ?? achar(new RegExp(`[?&](?:q|query|ll|destination|daddr)=(?:loc:)?\\s*${N}\\s*,\\s*${N}`, "g"))
    ?? achar(new RegExp(`/(?:search|place|dir/[^@]*)/\\s*${N}\\s*,\\s*${N}`, "g")) ?? (doTexto && { p: doTexto, nome: "", centro: false })
    ?? achar(new RegExp(`@${N},${N}`, "g"), true);
}

/** Uma posição: números, graus ou link. O link curto do celular é aberto pelo servidor. */
export async function lerPosicao(texto: string): Promise<Lido | null> {
  const link = LINK.exec(texto)?.[0];
  if (!link) { const p = lerCoordenada(texto); return p && { p, origem: "Informado pela equipe", nome: "", centro: false }; }
  const inteiro = CURTO.test(link) ? (await api.post("/api/projeto-esfr/abrir-link", { link })).data.link as string : link;
  const r = lerLinkMaps(inteiro);
  return r && { ...r, origem: r.centro ? "Google Maps (centro da tela)" : "Google Maps" };
}

/** Uma posição por linha, com o nome antes, ou o nome em uma linha e a posição na seguinte. */
export async function lerLista(texto: string): Promise<Lista> {
  const r: Lista = { pontos: [], falhas: [] };
  let espera = "";
  const solta = () => { if (espera) r.falhas.push(espera); espera = ""; };
  for (const bruta of texto.split(/\r?\n/)) {
    // conversa copiada do WhatsApp: tira data, hora e o nome de quem mandou
    const l = bruta.replace(/[\u200e\u200f]/g, "").replace(/^\s*\[[^\]]*\d:\d\d[^\]]*\]\s*[^:]*:\s*/, "").trim();
    if (!l) continue;
    const achado = LINK.exec(l) ?? NUMEROS.exec(l);
    if (!achado) { solta(); espera = l; continue; }
    const antes = l.slice(0, achado.index).replace(/[\s:;,=()–-]+$/, "").trim();
    if (antes) solta();
    let lido: Lido | null = null;
    try { lido = await lerPosicao(achado[0]); } catch { /* fica na lista do que não foi lido */ }
    if (lido) r.pontos.push({ ...lido, nome: (antes || espera || lido.nome).slice(0, 200) });
    else r.falhas.push(antes || espera || l);
    espera = "";
  }
  solta();
  return r;
}
