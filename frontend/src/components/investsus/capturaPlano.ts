// Leitura do plano de trabalho no InvestSUS pelo navegador logado no gov.br.
// Só consulta: as mesmas rotas GET que a tela "Cadastro de Proposta" usa. Nada é gravado no portal.
import { INVESTSUS_API, cabecalhosInvestSUS } from "./relay";

const CUSTEIO_PAP = 4, CUSTEIO_MAC = 5; // idTipoTeto com limite próprio por programa
const MAX_PROGRAMAS = 12;

async function consultar(caminho: string, contexto: string, opcoes: RequestInit = {}): Promise<any> {
  let r: Response;
  try {
    r = await fetch(`${INVESTSUS_API}${caminho}`, { ...opcoes, credentials: "include", headers: cabecalhosInvestSUS(contexto) });
  } catch {
    throw new Error("SEM_SESSAO");
  }
  if (r.status === 401) throw new Error("SEM_SESSAO");
  if (!r.ok) throw new Error(`erro ${r.status}`);
  try { return await r.json(); } catch { throw new Error("SEM_SESSAO"); }
}

// Igual ao portal: campo indefinido não vai na consulta
const qs = (o: Record<string, any>) => Object.keys(o).filter(k => o[k] !== undefined)
  .map(k => `${encodeURIComponent(k)}=${encodeURIComponent(o[k])}`).join("&");
const lista = (v: any): any[] => Array.isArray(v) ? v : [];
const reais = (v: any): any[] => lista(v).filter(x => x?.id);

async function acharCoProposta(numero: string, exercicio: number | null, cnpj: string, contexto: string): Promise<string | null> {
  for (let pagina = 1; pagina <= 10; pagina++) {
    const d = await consultar("/propostas/paginado", contexto, {
      method: "POST", // consulta paginada do portal; não grava nada
      body: JSON.stringify({ filter: { ano: String(exercicio ?? new Date().getFullYear()), cnpj }, pageNumber: pagina, pageSize: 100 }),
    });
    const itens = Array.isArray(d) ? d : lista(d?.items);
    const it = itens.find(i => String(i?.numero) === numero);
    if (it?.coProposta) return String(it.coProposta);
    if (itens.length < 100) return null;
  }
  return null;
}

export async function capturarPlano(
  proposta: { numero: string; exercicio: number | null; co_proposta: string | null },
  fundo: { cnpj: string; contexto_investsus: string },
  onProgresso: (m: string) => void,
): Promise<any> {
  const ctx = fundo.contexto_investsus;
  const falhas: string[] = [];
  // Falha numa parte não perde o resto: fica registrada e aparece na tela
  const tentar = async (caminho: string, nome: string) => {
    try { return await consultar(caminho, ctx); } catch (e: any) {
      if (e?.message === "SEM_SESSAO") throw e;
      falhas.push(`${nome}: ${e?.message ?? "falha"}`);
      return null;
    }
  };

  onProgresso("Abrindo a proposta no InvestSUS…");
  const co = proposta.co_proposta ?? await acharCoProposta(proposta.numero, proposta.exercicio, fundo.cnpj, ctx);
  if (!co) throw new Error("A proposta não foi encontrada na lista do InvestSUS.");
  let cadastro: any;
  try { cadastro = await consultar(`/indicacao-objeto/proposta/${co}/cadastro`, ctx); } catch (e: any) {
    if (e?.message === "SEM_SESSAO" || e?.message === "erro 403") throw new Error("SEM_SESSAO");
    throw new Error(`O InvestSUS não abriu o cadastro da proposta (${e?.message}).`);
  }
  const anexos = await tentar(`/propostas/${proposta.numero}/anexos`, "Anexos");

  const projeto = cadastro?.projeto ?? {};
  const cnpj = projeto.cnpjEntidade || fundo.cnpj;
  const unidades = lista(cadastro?.indicacoes).filter(u => u?.cnes);
  if (!unidades.length) falhas.push("A proposta ainda não tem unidade beneficiada; sem ela o InvestSUS não mostra o catálogo.");
  const planos: any[] = [], catalogos: any[] = [];
  for (const u of unidades) {
    if (u.idPlanoTrabalho) {
      onProgresso("Lendo o plano de trabalho já lançado…");
      const pt = await tentar(`/indicacao-objeto/plano-trabalho/${u.idPlanoTrabalho}`, "Plano de trabalho");
      if (pt) planos.push(pt);
    }
    onProgresso("Lendo as naturezas de despesa permitidas…");
    const naturezas = lista(await tentar(`/indicacao-objeto/natureza-despesa?${qs({ idObjeto: cadastro?.objeto?.codigoObjeto, idTipoEmenda: u.idTipoEmenda })}`, "Naturezas de despesa"));
    const base = { cnpj, cnesPrivado: u.privado, cnes: String(u.cnes).length > 2 ? u.cnes : undefined };
    onProgresso("Lendo os programas do plano de trabalho…");
    const achados = reais(await tentar(`/indicacao-objeto/meta/pai?${qs({ idTipoTeto: u.idTipoTeto, ...base, nuAnoExercicio: projeto.nuAnoExercicio, idTipoEmenda: u.idTipoEmenda })}`, "Programas"));
    const daUnidade = u.idMetaPai ? achados.filter(p => p.id === u.idMetaPai) : [];
    const todos = daUnidade.length ? daUnidade : achados;
    if (todos.length > MAX_PROGRAMAS) falhas.push(`Há ${todos.length} programas; foram lidos os ${MAX_PROGRAMAS} primeiros.`);
    const programas: any[] = [];
    for (const prog of todos.slice(0, MAX_PROGRAMAS)) {
      onProgresso(`Lendo as ações de ${prog.descricao}…`);
      const rota = u.idTipoTeto === CUSTEIO_MAC ? "limite-cnes-parcela-unica" : u.idTipoTeto === CUSTEIO_PAP ? "limite-ibge-parcela-unica" : null;
      const lim = rota ? await tentar(`/indicacao-objeto/limite/${rota}?${qs({ cnpj, idMeta: prog.id })}`, `Limite de ${prog.descricao}`) : null;
      const quadros: any[] = [];
      for (const quadro of reais(await tentar(`/indicacao-objeto/meta/filha?${qs({ idMetaPai: prog.id, ...base })}`, `Quadros de ${prog.descricao}`))) {
        const grupos: any[] = [];
        const opcoes = reais(quadro.metas);
        for (let i = 0; i < opcoes.length; i += 4) {
          grupos.push(...await Promise.all(opcoes.slice(i, i + 4).map(async g => ({
            grupo: { id: g.id, descricao: g.descricao },
            acoes: reais(await tentar(`/indicacao-objeto/meta/filha?${qs({ idMetaPai: g.id, ...base })}`, `Ações de ${g.descricao}`)),
          }))));
        }
        quadros.push({ quadro: { id: quadro.id, descricao: quadro.descricao }, grupos });
      }
      programas.push({ programa: { id: prog.id, descricao: prog.descricao }, limite: lim, quadros });
    }
    catalogos.push({ cnes: u.cnes, naturezas, programas });
  }
  return { numero: proposta.numero, cadastro, anexos: lista(anexos), planos, catalogos, falhas };
}
