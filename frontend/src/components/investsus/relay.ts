// O gov.br não permite login automático pelo servidor. O navegador do usuário, já logado
// no InvestSUS em outra aba, consulta a API oficial e envia os dados ao ERSUS360.
export const INVESTSUS_API = "https://investsus-backend-prd.saude.gov.br/api";

// Tempo máximo de cada pedido ao InvestSUS. Sem ele, um pedido que o portal nunca responde
// deixava a sincronização parada para sempre ("Lendo o detalhe das propostas… 63/64") e
// a automática não tentava de novo (continuava "rodando").
export const TEMPO_INVESTSUS_MS = 30_000;
export const MSG_TEMPO_ESGOTADO = "O InvestSUS não respondeu a tempo. Tente de novo em alguns minutos.";

/** fetch ao InvestSUS com tempo limite. Tempo esgotado → Error(MSG_TEMPO_ESGOTADO);
 *  falha de rede (sem sessão/CORS) → Error("SEM_SESSAO"), como antes. */
export async function fetchInvestSUS(url: string, init: RequestInit = {}, ms = TEMPO_INVESTSUS_MS): Promise<Response> {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), ms);
  try {
    return await fetch(url, { ...init, credentials: "include", signal: ctrl.signal });
  } catch {
    throw new Error(ctrl.signal.aborted ? MSG_TEMPO_ESGOTADO : "SEM_SESSAO");
  } finally {
    clearTimeout(t);
  }
}

export function cabecalhosInvestSUS(contexto: string): Record<string, string> {
  return {
    "content-type": "application/json",
    "accept": "application/json, text/plain, */*",
    "cz-aphrodite-de-peixes": "DIREME",
    "cz-milo-de-escopiao": "ENTPUBLICAFNS",
    "cz-mu-de-aries": contexto,
  };
}

async function _get(caminho: string, contexto: string): Promise<any> {
  const r = await fetchInvestSUS(`${INVESTSUS_API}${caminho}`, { headers: cabecalhosInvestSUS(contexto) });
  if (r.status === 401 || r.status === 403) throw new Error("SEM_SESSAO");
  if (!r.ok) throw new Error(`O InvestSUS respondeu com erro ${r.status}. Tente de novo em alguns minutos.`);
  try { return await r.json(); } catch { throw new Error("SEM_SESSAO"); }
}

export type TipoLimiteCapturado = { id: any; descricao: string; linhas: any[] };

/** Tela "Limites" do InvestSUS: todos os tipos de limite do exercício (8 em 2026),
 *  com as linhas de cada um (Limite · Valor Indicado · Limite a Indicar). */
export async function capturarLimites(cnpj: string, contexto: string, ano: number,
                                      onProgresso?: (m: string) => void): Promise<TipoLimiteCapturado[]> {
  onProgresso?.("Lendo os tipos de limite do InvestSUS…");
  const tipos: any[] = (await _get("/corporativo/entidades/tipo-limites", contexto)) ?? [];
  const out: TipoLimiteCapturado[] = [];
  let i = 0;
  for (const t of tipos) {
    i++;
    if (t?.id == null) continue;
    onProgresso?.(`Lendo os limites de ${ano} no InvestSUS… ${i}/${tipos.length}`);
    const linhas = await _get(`/corporativo/entidades/${cnpj}/limites?ano=${ano}&tipoTeto=${encodeURIComponent(t.id)}`, contexto);
    out.push({ id: t.id, descricao: String(t.descricao ?? ""), linhas: Array.isArray(linhas) ? linhas : [] });
  }
  return out;
}
