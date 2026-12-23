/** Texto digitado ou vindo de arquivo, antes de entrar em HTML montado à mão (janelas de impressão).
 *  Sem isto, um nome ou descrição com código rodaria na sessão de quem imprime. */
export const escHtml = (v: unknown): string =>
  String(v ?? "").replace(/[&<>"']/g, c =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c] as string));
