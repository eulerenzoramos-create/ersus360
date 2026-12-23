// Projeto da equipe ribeirinha (eSFR) — tipos iguais aos de backend/services/projeto_esfr.py e utilitários de coordenada
export interface Ponto { lat: number | null; lon: number | null; origem: string; conferido: boolean }
export interface Comunidade { id: string; nome: string; rio: string; localizacao: string; pessoas: number | null; familias: number | null; ponto: Ponto }
export interface Apoio { id: string; nome: string; codigo_tipo: "CNES" | "INEP"; codigo: string; sede: string | null; localizacao: string; rio: string; comunidades: string[] }
export interface Transporte { id: string; tipo: "embarcacao" | "pickup"; nome: string; localizacao: string; rio: string; comunidades: string[] }
export interface Profissional { grupo: "minima" | "ampliada"; categoria: string; descricao: string; quantidade: number; carga: string; atividades: string; selecao: string; contratacao: string; regime: string; comunidades: string[] | null }
export interface Viagem { dias: string; percurso: string; deslocamento: string; permanencia: string; atividade: string; comunidades: string[] }
export interface Item { a: string; b: string; c: string }
export type Par = [number, number];
export interface Dados {
  identificacao: Record<string, string>;
  equipe: { solicitacao: "nova" | "mudanca" | "ampliacao"; nome: string; unidade: string; cnes: string; ine_esf: string; ine_esb: string; saude_bucal: "nao" | "I" | "II"; territorio: string; ponto: Ponto };
  comunidades: Comunidade[]; apoios: Apoio[]; transportes: Transporte[]; profissionais: Profissional[]; viagens: Viagem[];
  infraestrutura: Item[]; acoes: Item[]; textos: Record<string, string>; percursos: Par[][]; area: Par[];
}
export interface Requisito { dispositivo: string; requisito: string; documento: string; redacao: string; redacao_em: string; url: string }
export interface Normas {
  conferido_em: string; matriz: Requisito[]; passos: string[];
  folha: { territorio: string; ine: string; comunidades: { nome: string; pessoas: number | null; hidrografia: string }[]; componentes: { nome: string; quantidade: number }[]; manual: string; fluxo: string };
}
export interface Aviso { nivel: "erro" | "atencao"; secao: string; texto: string }
export interface Projeto {
  id: number; titulo: string; versao: number; atualizado_em: string; atualizado_por: string | null; pode_editar: boolean; dados: Dados;
  fotos: { id: number; alvo: string; legenda: string }[]; soma: { comunidades: number; pessoas: number; familias: number };
  cobertura: { contorno: Par[]; informada: boolean; km2: number | null; distancias: Record<string, number> };
  contorno: Par[][] | null; limites: Record<string, number>; nome_documento: string; conferencia: Aviso[]; normas: Normas;
  estimativa: { linhas: { item: string; quantidade: number; unitario: number; total: number; norma: string }[]; total_mensal: number; nao_somado: string[]; implantacao: { valor: number; norma: string } | null };
}
export interface Importado { pontos: { nome: string; lat: number; lon: number }[]; linhas: { nome: string; pontos: Par[] }[]; areas: { nome: string; pontos: Par[] }[] }

export const CATEGORIAS: Record<string, string> = {
  medico: "Médico", enfermeiro: "Enfermeiro", aux_tec_enfermagem: "Auxiliar ou técnico de enfermagem", dentista: "Cirurgião-dentista",
  aux_tec_saude_bucal: "Auxiliar ou técnico em saúde bucal", laboratorio: "Bioquímico ou técnico de laboratório", acs: "Agente comunitário de saúde",
  microscopista: "Microscopista", nivel_superior: "Profissional de nível superior", outro: "Outro profissional",
};
export const novoId = () => "x" + crypto.getRandomValues(new Uint32Array(2)).reduce((s, n) => s + n.toString(36), "").slice(0, 12);
export const semPonto = (): Ponto => ({ lat: null, lon: null, origem: "", conferido: false });
export const novaComunidade = (nome = ""): Comunidade => ({ id: novoId(), nome, rio: "", localizacao: "", pessoas: null, familias: null, ponto: semPonto() });
export const temPonto = (p: Ponto): p is Ponto & { lat: number; lon: number } => p.lat != null && p.lon != null;
export const noBrasil = (lat: number, lon: number) => lat >= -34 && lat <= 6 && lon >= -74.5 && lon <= -28;
const r6 = (v: number) => Math.round(v * 1e6) / 1e6;

/** Aceita "-7.521374, -60.673413", "-7,521374 -60,673413" e 7°31'17"S 60°40'24"O. */
export function lerCoordenada(texto: string): Par | null {
  const gms = [...texto.matchAll(/(\d{1,3})\s*[°º]\s*(\d{1,2}(?:[.,]\d+)?)\s*['’′]\s*(?:(\d{1,2}(?:[.,]\d+)?)\s*(?:["”″]|'')?)?\s*([NSLEOW])/gi)];
  let par: number[];
  if (gms.length === 2) {
    const n = (s?: string) => Number((s ?? "0").replace(",", "."));
    const v = gms.map(m => ({ v: (n(m[1]) + n(m[2]) / 60 + n(m[3]) / 3600) * (/[SOW]/i.test(m[4]) ? -1 : 1), lat: /[NS]/i.test(m[4]) }));
    if (v[0].lat === v[1].lat) return null;
    par = v[0].lat ? [v[0].v, v[1].v] : [v[1].v, v[0].v];
  } else {
    par = (texto.replace(/−/g, "-").match(/-?\d{1,3}[.,]\d+/g) ?? []).map(s => Number(s.replace(",", ".")));
  }
  return par.length === 2 && noBrasil(par[0], par[1]) ? [r6(par[0]), r6(par[1])] : null;
}
export const pontoDe = (lat: number, lon: number, origem: string): Ponto => ({ lat: r6(lat), lon: r6(lon), origem, conferido: false });
export const chaveNome = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
  .replace(/\b(comunidade|vila|unidade|de|do|da|apoio|ubs)\b/g, " ").replace(/[^a-z0-9]+/g, " ").trim();
export const somaDe = (d: Dados, ids: string[] | null) => d.comunidades.filter(c => !ids || ids.includes(c.id))
  .reduce((s, c) => ({ pessoas: s.pessoas + (c.pessoas ?? 0), familias: s.familias + (c.familias ?? 0) }), { pessoas: 0, familias: 0 });
