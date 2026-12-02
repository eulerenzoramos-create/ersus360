// InvestSUS › detalhe da proposta › Plano de trabalho e simulação.
// Azul = dado oficial lido do portal. Âmbar = simulação interna. Nada aqui é enviado ao InvestSUS.
import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, ArrowLeft, Copy, ExternalLink, Plus, RefreshCw, Save, Trash2 } from "lucide-react";
import { api } from "../../lib/api";
import { brl, btn, campo, card, numeroBR, rotulo } from "./ElaborarPropostaIA";
import { capturarPlano } from "./capturaPlano";

const URL_BASE = "/api/investsus/plano-trabalho";
const QUADRO_PADRAO = "Ações e serviços";
const OFICIAL: React.CSSProperties = { borderLeft: "5px solid #1d4ed8" };
const SIMULA: React.CSSProperties = { borderLeft: "5px solid #d97706", background: "#fffdf7" };
const th: React.CSSProperties = { fontSize: 11.5, fontWeight: 700, color: "#374151", padding: "7px 8px", borderBottom: "1px solid #d1d5db", textAlign: "left", verticalAlign: "bottom" };
const td: React.CSSProperties = { fontSize: 12.5, color: "#111827", padding: "6px 8px", borderBottom: "1px solid #eef0f3", verticalAlign: "top" };
const num: React.CSSProperties = { textAlign: "right", whiteSpace: "nowrap" };
const titulo: React.CSSProperties = { fontSize: 14, fontWeight: 800, color: "#1e3a5f", marginBottom: 8 };

type Linha = { chave: string; id_oficial: string | null; acao: string; grupo: string | null; quadro: string; origem: string; txt: Record<string, string> };
type Cenario = { id: number | null; nome: string; observacao: string; versao: number | null; linhas: Linha[] };

let seq = 0;
const chaveNova = () => `l${++seq}`;
const dataHora = (s?: string | null) => s ? new Date(s.endsWith("Z") ? s : s + "Z").toLocaleString("pt-BR") : "—";
const cent = (v: number) => Math.round(v * 100);
const emTexto = (v: number) => v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
// "300.000" é trezentos mil (ponto de milhar), não 300
const valorDe = (t?: string) => numeroBR(/^\s*\d{1,3}(\.\d{3})+\s*$/.test(t ?? "") ? t!.replace(/\./g, "") : t ?? "");
const centDe = (t?: string) => cent(valorDe(t) ?? 0);
const invalido = (t?: string) => !!t?.trim() && (valorDe(t) == null || valorDe(t)! < 0);
const erroDe = (e: any) => {
  const d = e?.response?.data?.detail;
  return typeof d === "string" ? d : e?.message && !e?.response ? e.message : "Não foi possível concluir. Tente de novo.";
};
const daApi = (l: any): Linha => ({
  chave: chaveNova(), id_oficial: l.id_oficial, acao: l.acao, grupo: l.grupo, quadro: l.quadro, origem: l.origem,
  txt: Object.fromEntries(Object.entries(l.valores ?? {}).map(([n, v]) => [n, emTexto(Number(v))])),
});
const VAZIO: Cenario = { id: null, nome: "", observacao: "", versao: null, linhas: [] };
const abrirCenario = (s: any): Cenario => ({ id: s.id, nome: s.nome, observacao: s.observacao ?? "", versao: s.versao, linhas: s.linhas.map(daApi) });

function Selo({ oficial }: { oficial: boolean }) {
  return <span style={{ fontSize: 11, fontWeight: 800, borderRadius: 4, padding: "2px 8px", whiteSpace: "nowrap",
    color: oficial ? "#1e40af" : "#92400e", background: oficial ? "#dbeafe" : "#fef3c7" }}>{oficial ? "DADO OFICIAL" : "SIMULAÇÃO INTERNA"}</span>;
}
function Caixa({ tipo, children }: { tipo: "erro" | "aviso" | "info"; children: React.ReactNode }) {
  const [cor, bg] = { erro: ["#991b1b", "#fef2f2"], aviso: ["#92400e", "#fffbeb"], info: ["#1e40af", "#eff6ff"] }[tipo];
  return <div role={tipo === "erro" ? "alert" : undefined} style={{ color: cor, background: bg, border: `1px solid ${cor}33`, borderRadius: 8, padding: "9px 12px", fontSize: 12.5, marginBottom: 10, lineHeight: 1.5 }}>{children}</div>;
}
function Dado({ nome, valor }: { nome: string; valor: any }) {
  return <div><div style={{ fontSize: 11, color: "#6b7280", fontWeight: 700 }}>{nome}</div>
    <div style={{ fontSize: 13, color: "#111827", whiteSpace: "pre-wrap" }}>{valor || "—"}</div></div>;
}
const grade: React.CSSProperties = { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(230px, 1fr))", gap: 12 };

export function PlanoSimulacao({ id, onVoltar }: { id: number; onVoltar: () => void }) {
  const qc = useQueryClient();
  const chave = ["investsus-plano", id];
  const [aba, setAba] = useState<"oficial" | "simulacao">("oficial");
  const [sujo, setSujo] = useState(false);
  const { data, isLoading, error } = useQuery({
    queryKey: chave, queryFn: () => api.get(`${URL_BASE}/${id}`).then(r => r.data), refetchOnWindowFocus: false,
  });
  useEffect(() => {
    if (!sujo) return;
    const f = (e: BeforeUnloadEvent) => { e.preventDefault(); };
    window.addEventListener("beforeunload", f);
    return () => window.removeEventListener("beforeunload", f);
  }, [sujo]);
  const sair = () => { if (!sujo || window.confirm("Há alterações não salvas na simulação. Sair sem salvar?")) onVoltar(); };
  const voltar = <button style={btn()} onClick={sair}><ArrowLeft size={14} /> Voltar</button>;

  if (isLoading) return <div>{voltar}<div style={{ padding: 40, textAlign: "center", color: "#6b7280" }}>Carregando…</div></div>;
  if (error || !data) return <div>{voltar}<div style={{ marginTop: 12 }}><Caixa tipo="erro">{erroDe(error)}</Caixa></div></div>;
  const aoMudar = (d: any) => qc.setQueryData(chave, d);
  return (
    <div>
      <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginBottom: 12 }}>
        {voltar}
        <div>
          <div style={{ fontSize: 16, fontWeight: 800, color: "#1e3a5f" }}>Plano de trabalho e simulação</div>
          <div style={{ fontSize: 12.5, color: "#4b5563" }}>Proposta {data.proposta.numero} · {brl(data.proposta.valor)} · {data.proposta.situacao_oficial ?? "situação não informada"}</div>
        </div>
      </div>
      <div role="tablist" style={{ display: "flex", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
        {([["oficial", "Plano no InvestSUS", "#1d4ed8"], ["simulacao", `Simulação (${data.simulacoes.length})`, "#b45309"]] as const).map(([k, t, cor]) => (
          <button key={k} role="tab" aria-selected={aba === k} onClick={() => setAba(k)} style={btn(aba === k ? cor : undefined)}>{t}</button>))}
      </div>
      {/* As duas abas ficam montadas: trocar de aba não perde o que foi digitado */}
      <div hidden={aba !== "oficial"}><PlanoOficial id={id} data={data} aoMudar={d => { aoMudar(d); qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); }} /></div>
      <div hidden={aba !== "simulacao"}><Simulacao id={id} data={data} aoMudar={aoMudar} sujo={sujo} setSujo={setSujo} /></div>
    </div>
  );
}

// ── Dado oficial ──────────────────────────────────────────────────────────────

function PlanoOficial({ id, data, aoMudar }: { id: number; data: any; aoMudar: (d: any) => void }) {
  const [progresso, setProgresso] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [semSessao, setSemSessao] = useState(false);
  const { data: escopo } = useQuery({ queryKey: ["investsus-escopo", "plano", id], queryFn: () => api.get("/api/investsus/escopo").then(r => r.data) });
  const fundo = escopo?.fundo;
  const lt = data.leitura;
  const ler = async () => {
    setErro(null); setSemSessao(false); setProgresso("Começando…");
    try {
      const payload = await capturarPlano(data.proposta, fundo, setProgresso);
      setProgresso("Gravando no ERSUS360…");
      aoMudar((await api.post(`${URL_BASE}/${id}/leitura`, payload)).data);
    } catch (e: any) {
      if (e?.message === "SEM_SESSAO") setSemSessao(true); else setErro(erroDe(e));
    } finally { setProgresso(""); }
  };
  const pronto = !!(fundo?.cnpj && fundo?.contexto_investsus);
  const porGrupo = useMemo(() => {
    const m = new Map<string, any[]>();
    for (const a of lt?.catalogo.acoes ?? []) {
      const k = [a.programa, a.quadro, a.grupo].filter(Boolean).join(" › ");
      m.set(k, [...(m.get(k) ?? []), a]);
    }
    return [...m.entries()];
  }, [lt]);

  return (
    <div>
      <div style={{ ...card, ...OFICIAL }}>
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <Selo oficial />
          <div style={{ fontSize: 12.5, color: "#374151", flex: "1 1 260px" }}>
            {lt ? <>Lido em <b>{dataHora(lt.lida_em)}</b> por {lt.lida_por ?? "—"}. Fonte: {lt.fonte}.</> : "Ainda não foi lido do InvestSUS."}
          </div>
          {data.proposta.co_proposta && <a style={{ ...btn(), textDecoration: "none" }} target="_blank" rel="noreferrer"
            href={`https://investsus.saude.gov.br/proposta/${data.proposta.co_proposta}/cadastro`}><ExternalLink size={13} /> Abrir no InvestSUS</a>}
          <button style={{ ...btn("#1d4ed8"), opacity: pronto && !progresso ? 1 : .55 }} disabled={!pronto || !!progresso} onClick={ler}>
            <RefreshCw size={13} /> {lt ? "Ler de novo" : "Ler do InvestSUS"}</button>
        </div>
        <div style={{ fontSize: 12, color: "#6b7280", marginTop: 8 }}>
          Antes de clicar, entre no InvestSUS com o seu gov.br em outra aba deste navegador. A leitura só consulta: não salva, não exclui e não envia nada no portal.
        </div>
        <div aria-live="polite" style={{ marginTop: progresso || erro || semSessao ? 10 : 0 }}>
          {progresso && <Caixa tipo="info">{progresso}</Caixa>}
          {semSessao && <Caixa tipo="aviso">O InvestSUS não reconheceu uma sessão aberta neste navegador. <a href="https://investsus.saude.gov.br" target="_blank" rel="noreferrer">Entre no InvestSUS</a> e clique de novo.</Caixa>}
          {erro && <Caixa tipo="erro">{erro}</Caixa>}
          {escopo && !pronto && <Caixa tipo="aviso">O CNPJ do Fundo Municipal de Saúde não está cadastrado.</Caixa>}
        </div>
      </div>
      {lt && <>
        {lt.falhas.length > 0 && <Caixa tipo="aviso"><b>Partes que não vieram nesta leitura:</b> {lt.falhas.join("; ")}</Caixa>}
        {lt.valor !== data.proposta.valor && <Caixa tipo="aviso">Valor lido ({brl(lt.valor)}) diferente do gravado na proposta ({brl(data.proposta.valor)}).</Caixa>}
        <div style={{ ...card, ...OFICIAL }}>
          <div style={titulo}>Plano lançado no InvestSUS</div>
          {!lt.plano_lancado.length && <Caixa tipo="info">Não há plano de trabalho lançado para esta proposta no InvestSUS. Veja abaixo o que o portal permite usar.</Caixa>}
          {lt.plano_lancado.map((p: any, i: number) => <div key={i} style={{ marginBottom: 12 }}>
            <div style={{ fontSize: 13, color: "#111827", marginBottom: 6 }}>CNES {p.cnes ?? "—"} · <b>{brl(p.valor)}</b></div>
            <Tabela cab={["Ação", "Valor"]} linhas={p.acoes.map((a: any) => [a.caminho ?? a.acao, brl(a.valor)])} />
            <Tabela cab={["Natureza de despesa", "Valor"]} linhas={p.naturezas.map((n: any) => [`${n.codigo} — ${n.descricao ?? ""}`, brl(n.valor)])} />
            {p.justificativa && <Dado nome="Justificativa" valor={p.justificativa} />}
          </div>)}
        </div>
        <div style={{ ...card, ...OFICIAL }}>
          <div style={titulo}>Ações disponíveis ({lt.catalogo.acoes.length})</div>
          {lt.catalogo.programas.map((p: any, i: number) => <div key={i} style={{ fontSize: 12.5, color: "#374151", marginBottom: 4 }}>
            Programa <b>{p.programa}</b>{p.limite != null && <> · teto {brl(p.teto)} · já usado {brl(p.utilizado)} · disponível {brl(p.limite)}</>}</div>)}
          {!porGrupo.length && <div style={{ fontSize: 12.5, color: "#6b7280" }}>O InvestSUS não devolveu ações nesta leitura.</div>}
          {porGrupo.map(([g, itens]) => <details key={g} style={{ borderTop: "1px solid #eef0f3", padding: "6px 0" }}>
            <summary style={{ cursor: "pointer", fontSize: 12.5, color: "#111827", fontWeight: 600 }}>{g} ({itens.length})</summary>
            <ul style={{ margin: "6px 0 6px 20px", padding: 0, listStyle: "disc", fontSize: 12.5, color: "#111827" }}>
              {itens.map((a: any) => <li key={a.id}>{a.acao}
                {(a.minimo || a.maximo) && <span style={{ color: "#6b7280" }}> · {a.minimo ? `mínimo ${brl(a.minimo)}` : ""}{a.minimo && a.maximo ? ", " : ""}{a.maximo ? `máximo ${brl(a.maximo)}` : ""}</span>}
                {a.fora_portaria && <span style={{ color: "#92400e" }}> · fora da portaria{a.percentual_portaria != null ? ` (até ${a.percentual_portaria}% do plano)` : ""}</span>}</li>)}
            </ul></details>)}
        </div>
        <div style={{ ...card, ...OFICIAL }}>
          <div style={titulo}>Naturezas de despesa permitidas ({lt.catalogo.naturezas.length})</div>
          {lt.catalogo.naturezas.length ? <Tabela cab={["Código", "Natureza"]} linhas={lt.catalogo.naturezas.map((n: any) => [n.codigo, n.descricao])} />
            : <div style={{ fontSize: 12.5, color: "#6b7280" }}>O InvestSUS não devolveu naturezas nesta leitura.</div>}
          <div style={{ ...rotulo, marginTop: 12 }}>Regras do portal</div>
          <ul style={{ margin: "0 0 0 20px", padding: 0, listStyle: "disc", fontSize: 12.5, color: "#374151" }}>{lt.regras.map((r: string) => <li key={r}>{r}</li>)}</ul>
        </div>
        <div style={{ ...card, ...OFICIAL }}>
          <div style={titulo}>Cadastro da proposta</div>
          <div style={grade}>
            <Dado nome="Entidade" valor={[lt.secoes.entidade.nome, lt.secoes.entidade.cnpj].filter(Boolean).join(" · ")} />
            <Dado nome="Situação" valor={[lt.situacao, lt.situacao_interna].filter(Boolean).join(" · ")} />
            <Dado nome="Tipo" valor={lt.tipo} />
            <Dado nome="Objeto" valor={lt.secoes.objeto.objeto} />
            <Dado nome="Componente" valor={lt.secoes.objeto.componente} />
            <Dado nome="Ação orçamentária" valor={lt.secoes.objeto.acao_orcamentaria} />
            <Dado nome={`Diretriz da PAS ${lt.secoes.pas.exercicio ?? ""}`} valor={lt.secoes.pas.diretriz} />
            <Dado nome="Objetivo da PAS" valor={lt.secoes.pas.objetivo} />
            <Dado nome="Meta da PAS" valor={lt.secoes.pas.meta} />
            <Dado nome="Unidade beneficiada" valor={lt.secoes.unidades.map((u: any) => `${u.cnes ?? "—"} — ${u.nome ?? ""}: ${brl(u.valor)}`).join("\n")} />
            <Dado nome="Anexos" valor={lt.secoes.anexos.map((a: any) => a.tipo ? `${a.tipo}: ${a.documento}` : a.documento).join("\n") || "Nenhum"} />
          </div>
        </div>
      </>}
    </div>
  );
}

function Tabela({ cab, linhas }: { cab: string[]; linhas: any[][] }) {
  return <div style={{ overflowX: "auto", marginBottom: 8 }}><table style={{ width: "100%", borderCollapse: "collapse" }}>
    <thead><tr>{cab.map(c => <th key={c} style={{ ...th, ...(c === "Valor" ? num : {}) }}>{c}</th>)}</tr></thead>
    <tbody>{linhas.map((l, i) => <tr key={i}>{l.map((v, j) => <td key={j} style={{ ...td, ...(cab[j] === "Valor" ? num : {}) }}>{v ?? "—"}</td>)}</tr>)}</tbody>
  </table></div>;
}

// ── Simulação ─────────────────────────────────────────────────────────────────

function Simulacao({ id, data, aoMudar, sujo, setSujo }: { id: number; data: any; aoMudar: (d: any) => void; sujo: boolean; setSujo: (v: boolean) => void }) {
  const total = cent(data.proposta.valor);
  const [c, setC] = useState<Cenario>(() => data.simulacoes[0] ? abrirCenario(data.simulacoes[0]) : VAZIO);
  const oficiais: any[] = data.leitura?.catalogo.acoes ?? [];
  const programas = [...new Set(oficiais.map(a => a.programa as string))];
  const programaDe = (x: Cenario) => oficiais.find(a => x.linhas.some(l => l.id_oficial === a.id))?.programa ?? "";
  const [escolhido, setEscolhido] = useState<string>(() => programaDe(c)); // o plano do InvestSUS aceita um programa só
  const programa = escolhido || (programas.length === 1 ? programas[0] : "");
  const doPrograma = oficiais.filter(a => a.programa === programa);
  const semPrograma = programas.length > 1 && !programa; // a estimativa usa só as ações do programa escolhido
  const [extras, setExtras] = useState<string[]>(["339030", "339039"]); // colunas abertas sem valor
  const [nova, setNova] = useState("");
  const [celula, setCelula] = useState<{ chave: string; nat: string } | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [metodo, setMetodo] = useState<any>(null);
  const mudar = (f: (x: Cenario) => Cenario) => { setC(f); setSujo(true); };
  const nats: any[] = data.naturezas.itens;
  const usadas = new Set(c.linhas.flatMap(l => Object.keys(l.txt).filter(n => centDe(l.txt[n]))));
  // natureza já salva que saiu da lista continua visível (o servidor avisa)
  const colunas = [...nats, ...[...usadas].filter(n => !nats.some(x => x.codigo === n)).map(n => ({ codigo: n, descricao: "fora da lista" }))]
    .filter(n => usadas.has(n.codigo) || extras.includes(n.codigo));

  const quadros = [...new Set(c.linhas.map(l => l.quadro))];
  const somaLinha = (l: Linha) => colunas.reduce((s, n) => s + centDe(l.txt[n.codigo]), 0);
  const doQuadro = (q: string) => c.linhas.filter(l => l.quadro === q);
  const somaQuadro = (q: string) => doQuadro(q).reduce((s, l) => s + somaLinha(l), 0);
  const passou = quadros.some(q => somaQuadro(q) > total);
  const temInvalido = c.linhas.some(l => Object.values(l.txt).some(invalido));
  const quadroSaldo = celula ? c.linhas.find(l => l.chave === celula.chave)?.quadro ?? null : null;
  const saldoCel = quadroSaldo ? total - somaQuadro(quadroSaldo) : 0;
  const salvo = data.simulacoes.find((s: any) => s.id === c.id);

  const descartar = () => !sujo || window.confirm("Há alterações não salvas neste cenário. Continuar sem salvar?");
  const abrir = (x: Cenario) => { setC(x); setEscolhido(programaDe(x)); setSujo(x.id === null && x.linhas.length > 0); setErro(null); setMetodo(null); setCelula(null); };
  const executar = async (f: () => Promise<void>) => {
    setOcupado(true); setErro(null);
    try { await f(); } catch (e: any) { setErro(erroDe(e)); } finally { setOcupado(false); }
  };
  const salvar = () => executar(async () => {
    const corpo = {
      nome: c.nome, observacao: c.observacao || null, versao: c.versao,
      linhas: c.linhas.map(l => ({ id_oficial: l.id_oficial, acao: l.acao, grupo: l.grupo, quadro: l.quadro, origem: l.origem,
        valores: Object.fromEntries(Object.entries(l.txt).map(([n, t]) => [n, centDe(t) / 100]).filter(([, v]) => v)) })),
    };
    const r = (c.id ? await api.put(`${URL_BASE}/${id}/simulacoes/${c.id}`, corpo) : await api.post(`${URL_BASE}/${id}/simulacoes`, corpo)).data;
    aoMudar(r);
    setC(abrirCenario(r.simulacoes.find((s: any) => s.id === r.id)));
    setSujo(false); setMetodo(null); setCelula(null);
  });
  const arquivar = () => executar(async () => {
    if (!c.id || !window.confirm(`Arquivar o cenário “${c.nome}”? Ele sai da lista, mas fica guardado.`)) return;
    const r = (await api.post(`${URL_BASE}/${id}/simulacoes/${c.id}/arquivar`)).data;
    aoMudar(r); abrir(r.simulacoes[0] ? abrirCenario(r.simulacoes[0]) : VAZIO);
  });
  const sugerir = (base: string) => executar(async () => {
    if (c.linhas.length && !window.confirm("As ações e valores deste cenário serão substituídos na tela. Continuar?")) return;
    const r = (await api.get(`${URL_BASE}/${id}/sugestao`, { params: { base, programa: programa || undefined } })).data;
    setMetodo(r);
    if (r.linhas.length) mudar(x => ({ ...x, nome: x.nome || "Estimativa", linhas: r.linhas.map(daApi) }));
  });
  const rotuloGrupo = (a: any) => [a.quadro, a.grupo].filter(Boolean).join(" › ");
  const doCatalogo = /^(of|todas|grupo):/.test(nova); // escolha feita na lista oficial
  // "Todas as ações" do programa ou de um grupo: entram as que ainda não estão no cenário
  const emLote = nova === "todas:" ? doPrograma : nova.startsWith("grupo:") ? doPrograma.filter(a => rotuloGrupo(a) === nova.slice(6)) : null;
  const incluir = () => {
    if (emLote) {
      const novas = emLote.filter(a => !c.linhas.some(l => l.id_oficial === a.id));
      if (!novas.length) { setErro("Essas ações já estão no cenário."); return; }
      setErro(null);
      mudar(x => ({ ...x, linhas: [...x.linhas, ...novas.map(a => ({ chave: chaveNova(), id_oficial: a.id, acao: a.acao, grupo: a.grupo, quadro: a.quadro, origem: "oficial", txt: {} }))] }));
      setNova("");
      return;
    }
    const quadroLivre = oficiais[0]?.quadro ?? quadros[0] ?? QUADRO_PADRAO; // ação digitada entra num quadro que já existe
    const of = nova.startsWith("of:") ? oficiais.find(a => a.id === nova.slice(3)) : null;
    const nome = of ? of.acao : nova.trim();
    if (!nome) return;
    if (of ? c.linhas.some(l => l.id_oficial === of.id) : c.linhas.some(l => l.acao.toLowerCase() === nome.toLowerCase() && l.quadro === (of?.quadro ?? quadroLivre) && (l.grupo ?? "") === (of?.grupo ?? ""))) { setErro("Essa ação já está no cenário."); return; }
    setErro(null);
    mudar(x => ({ ...x, linhas: [...x.linhas, { chave: chaveNova(), id_oficial: of?.id ?? null, acao: nome, grupo: of?.grupo ?? null, quadro: of?.quadro ?? quadroLivre, origem: of ? "oficial" : "municipio", txt: {} }] }));
    setNova("");
  };
  const digitar = (ch: string, nat: string, t: string) => mudar(x => ({ ...x, linhas: x.linhas.map(l => l.chave === ch ? { ...l, txt: { ...l.txt, [nat]: t } } : l) }));
  const alternarNat = (n: string) => {
    if (usadas.has(n)) { setErro("Zere os valores desta natureza antes de escondê-la."); return; }
    setErro(null); setExtras(e => e.includes(n) ? e.filter(x => x !== n) : [...e, n]);
  };
  const usarSaldo = () => {
    if (!celula) return;
    const l = c.linhas.find(x => x.chave === celula.chave);
    if (l) digitar(celula.chave, celula.nat, emTexto((centDe(l.txt[celula.nat]) + saldoCel) / 100));
  };
  const pct = (v: number) => total ? `${(v / total * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%` : "";
  const motivo = !c.nome.trim() ? "Dê um nome ao cenário" : passou ? "A soma passa do valor da proposta" : temInvalido ? "Há valor inválido" : "";

  return (
    <div>
      <div style={{ ...card, ...SIMULA }}>
        <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", marginBottom: 10 }}>
          <Selo oficial={false} />
          <span style={{ fontSize: 12.5, color: "#374151" }}>Estimativa da Secretaria. Não é dado do InvestSUS e não altera o plano oficial.</span>
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 12 }}>
          {data.simulacoes.map((s: any) => <button key={s.id} aria-pressed={s.id === c.id} style={btn(s.id === c.id ? "#b45309" : undefined)}
            onClick={() => s.id !== c.id && descartar() && abrir(abrirCenario(s))}>{s.nome}{s.resumo.fechada ? " ✓" : ""}</button>)}
          <button style={btn()} onClick={() => descartar() && abrir(VAZIO)}><Plus size={13} /> Novo cenário</button>
          {c.id && <button style={btn()} onClick={() => descartar() && abrir({ ...c, id: null, versao: null, nome: `${c.nome} (cópia)`.slice(0, 120) })}><Copy size={13} /> Duplicar</button>}
        </div>
        <div style={{ ...grade, marginBottom: 10 }}>
          <label style={rotulo}>Nome do cenário<input style={{ ...campo, fontWeight: 400, marginTop: 4 }} maxLength={120} value={c.nome} onChange={e => mudar(x => ({ ...x, nome: e.target.value }))} /></label>
          <label style={rotulo}>Observação (opcional)<input style={{ ...campo, fontWeight: 400, marginTop: 4 }} maxLength={2000} value={c.observacao} onChange={e => mudar(x => ({ ...x, observacao: e.target.value }))} /></label>
        </div>
        <div style={rotulo}>Preencher com base em{semPrograma && <span style={{ fontWeight: 400, color: "#92400e" }}> (escolha antes o programa, mais abaixo)</span>}</div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <button style={btn()} disabled={ocupado || semPrograma} title={semPrograma ? "Escolha antes o programa" : undefined} onClick={() => sugerir("planos")}>Planos oficiais anteriores</button>
          <button style={btn()} disabled={ocupado || semPrograma} title={semPrograma ? "Escolha antes o programa" : undefined} onClick={() => sugerir("gastos")}>Notas e pagamentos lançados</button>
          <button style={btn()} disabled={ocupado} onClick={() => sugerir("elaboracao")}>Aba Ações da proposta com IA</button>
        </div>
        {metodo && <div style={{ marginTop: 10 }}>{metodo.linhas.length
          ? <Caixa tipo="aviso"><b>{metodo.base === "elaboracao" ? "Trazido do ERSUS360." : "Estimativa."}</b> {metodo.metodo}{metodo.fontes.length > 0 && <> Propostas usadas: {metodo.fontes.join(", ")}.</>}
              {metodo.naturezas_descartadas.length > 0 && <> Naturezas fora da lista desta proposta, não usadas: {metodo.naturezas_descartadas.join(", ")}.</>}
              {metodo.programa && <> Ficaram só as ações permitidas em {metodo.programa}, com o valor redistribuído entre elas.</>}
              {metodo.ajuste && <> {metodo.ajuste}</>}
              {metodo.sem_destino > 0 && <> Faltou ação permitida para {brl(metodo.sem_destino)}: escolha no catálogo.</>} Confira e ajuste antes de salvar.
              {metodo.fora_do_programa.length > 0 && <details style={{ marginTop: 6 }}><summary style={{ cursor: "pointer" }}>Ações anteriores que não existem neste programa ({metodo.fora_do_programa.length}), não usadas</summary>
                <ul style={{ margin: "4px 0 0 18px", padding: 0, listStyle: "disc" }}>{metodo.fora_do_programa.map((x: any, i: number) => <li key={i}>{x.acao}</li>)}</ul></details>}</Caixa>
          : <Caixa tipo="info">{metodo.fora_do_programa?.length ? `Nenhuma ação anterior existe em ${metodo.programa}. Nada foi preenchido.` : "Não há dados no ERSUS360 para essa base. Nada foi preenchido."}</Caixa>}</div>}
      </div>

      {!data.naturezas.oficial && <Caixa tipo="aviso">As naturezas oficiais desta proposta ainda não foram lidas. A lista abaixo é a de referência do ERSUS360.</Caixa>}
      {!oficiais.length && <Caixa tipo="aviso">As ações oficiais desta proposta ainda não foram lidas. Use a aba “Plano no InvestSUS” para trazer o catálogo.</Caixa>}
      {erro && <Caixa tipo="erro">{erro}</Caixa>}

      <div style={{ ...card, ...SIMULA }}>
        <div style={rotulo}>Naturezas de despesa na tabela</div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
          {nats.map(n => { const on = colunas.some(x => x.codigo === n.codigo); return (
            <button key={n.codigo} aria-pressed={on} title={n.descricao} onClick={() => alternarNat(n.codigo)}
              style={{ ...btn(), fontSize: 11.5, fontWeight: 600, padding: "4px 9px", background: on ? "#fef3c7" : "#fff", borderColor: on ? "#d97706" : "#d1d5db", color: "#374151" }}>
              {n.codigo} {n.descricao ? `— ${n.descricao}` : ""}</button>); })}
        </div>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "flex-end", marginBottom: 12 }}>
          {oficiais.length > 0 && <label style={{ ...rotulo, flex: "1 1 280px", marginBottom: 0 }}>Programa
            <select style={{ ...campo, fontWeight: 400, marginTop: 4 }} value={programa} onChange={e => { setEscolhido(e.target.value); setNova(""); }}>
              <option value="">Escolher</option>{programas.map(p => <option key={p}>{p}</option>)}</select></label>}
          {oficiais.length > 0 && <label style={{ ...rotulo, flex: "1 1 280px", marginBottom: 0 }}>Ação do catálogo oficial
            <select disabled={!programa} style={{ ...campo, fontWeight: 400, marginTop: 4 }} value={doCatalogo ? nova : ""} onChange={e => setNova(e.target.value)}>
              <option value="">{programa ? "Escolher" : "Escolha antes o programa"}</option>
              {doPrograma.length > 0 && <option value="todas:">Todas as ações do programa ({doPrograma.length})</option>}
              {[...new Set(doPrograma.map(rotuloGrupo))].map(g => { const itens = doPrograma.filter(a => rotuloGrupo(a) === g); return <optgroup key={g} label={g}>
                <option value={`grupo:${g}`}>Todas as ações deste grupo ({itens.length})</option>
                {itens.map(a => <option key={`${g}${a.id}`} value={`of:${a.id}`}>{a.acao}</option>)}</optgroup>; })}
            </select></label>}
          <label style={{ ...rotulo, flex: "1 1 280px", marginBottom: 0 }}>{oficiais.length ? "Ou digite outra ação" : "Ação"}
            <input list="acoes-referencia" style={{ ...campo, fontWeight: 400, marginTop: 4 }} maxLength={300} value={doCatalogo ? "" : nova}
              onChange={e => setNova(e.target.value)} onKeyDown={e => e.key === "Enter" && incluir()} /></label>
          <datalist id="acoes-referencia">{data.acoes_referencia.map((a: string) => <option key={a} value={a} />)}</datalist>
          <button style={btn("#1e3a5f")} onClick={incluir} disabled={!nova.trim()}><Plus size={13} /> {emLote ? `Incluir ${emLote.length} ações` : "Incluir ação"}</button>
        </div>

        {!c.linhas.length && <div style={{ fontSize: 13, color: "#6b7280", padding: "14px 0" }}>Inclua uma ação para distribuir {brl(data.proposta.valor)}.</div>}
        {quadros.map(q => { const soma = somaQuadro(q), saldo = total - soma; return (
          <div key={q} style={{ marginBottom: 16 }}>
            {quadros.length > 1 && <div style={titulo}>{q}</div>}
            <div style={{ display: "flex", gap: 18, flexWrap: "wrap", alignItems: "baseline", marginBottom: 6, fontSize: 13, color: "#111827" }}>
              <span>Proposta <b>{brl(total / 100)}</b></span><span>Distribuído <b>{brl(soma / 100)}</b></span>
              <b aria-live="polite" style={{ color: saldo === 0 ? "#065f46" : saldo < 0 ? "#991b1b" : "#92400e" }}>
                {saldo === 0 ? "Valor fechado" : saldo > 0 ? `Saldo a distribuir ${brl(saldo / 100)}` : `Passou ${brl(-saldo / 100)}`}</b>
            </div>
            <div style={{ height: 6, borderRadius: 3, background: "#e5e7eb", overflow: "hidden", marginBottom: 8 }}>
              <div style={{ height: "100%", width: `${total ? Math.min(100, soma / total * 100) : 0}%`, background: saldo < 0 ? "#dc2626" : saldo === 0 ? "#059669" : "#d97706" }} /></div>
            <div style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", minWidth: 340 + colunas.length * 130, borderCollapse: "collapse", background: "#fff" }}>
                <thead><tr><th style={{ ...th, minWidth: 220 }}>Ação</th>
                  {colunas.map(n => <th key={n.codigo} style={{ ...th, width: 130 }}>{n.codigo}<div style={{ fontWeight: 400, fontSize: 10.5 }}>{n.descricao}</div></th>)}
                  <th style={{ ...th, ...num }}>Total</th><th style={th} aria-label="Excluir" /></tr></thead>
                <tbody>{doQuadro(q).map(l => <tr key={l.chave}>
                  <td style={td}>{l.acao}<div style={{ fontSize: 11, color: l.origem === "oficial" ? "#1e40af" : "#92400e" }}>{l.grupo ? `${l.grupo} · ` : ""}{data.origens[l.origem]}</div></td>
                  {colunas.map(n => <td key={n.codigo} style={td}>
                    <input aria-label={`${l.acao}, natureza ${n.codigo}`} inputMode="decimal" placeholder="0,00" value={l.txt[n.codigo] ?? ""}
                      onFocus={() => setCelula({ chave: l.chave, nat: n.codigo })} onChange={e => digitar(l.chave, n.codigo, e.target.value)}
                      onBlur={e => { const v = valorDe(e.target.value); if (v != null && v >= 0) { const t = v ? emTexto(v) : ""; if (t !== e.target.value) digitar(l.chave, n.codigo, t); } }}
                      style={{ ...campo, padding: "5px 7px", textAlign: "right", minWidth: 110, borderColor: invalido(l.txt[n.codigo]) ? "#dc2626" : celula?.chave === l.chave && celula.nat === n.codigo ? "#d97706" : "#d1d5db" }} /></td>)}
                  <td style={{ ...td, ...num, fontWeight: 700 }}>{brl(somaLinha(l) / 100)}<div style={{ fontSize: 11, color: "#6b7280", fontWeight: 400 }}>{pct(somaLinha(l))}</div></td>
                  <td style={td}><button aria-label={`Excluir ${l.acao}`} style={{ ...btn(), padding: 6 }}
                    onClick={() => (!somaLinha(l) || window.confirm(`Excluir “${l.acao}” do cenário?`)) && mudar(x => ({ ...x, linhas: x.linhas.filter(y => y.chave !== l.chave) }))}><Trash2 size={13} /></button></td>
                </tr>)}
                <tr style={{ background: "#fffbeb" }}><td style={{ ...td, fontWeight: 800 }}>Total por natureza</td>
                  {colunas.map(n => { const v = doQuadro(q).reduce((s, l) => s + centDe(l.txt[n.codigo]), 0); return (
                    <td key={n.codigo} style={{ ...td, ...num, fontWeight: 700 }}>{brl(v / 100)}<div style={{ fontSize: 11, color: "#6b7280", fontWeight: 400 }}>{pct(v)}</div></td>); })}
                  <td style={{ ...td, ...num, fontWeight: 800, color: saldo < 0 ? "#991b1b" : "#111827" }}>{brl(soma / 100)}</td><td style={td} /></tr></tbody>
              </table>
            </div>
          </div>); })}

        {!sujo && salvo?.resumo.avisos.length > 0 && <Caixa tipo="aviso"><b>Pontos a conferir pelas regras do InvestSUS:</b>
          <ul style={{ margin: "4px 0 0 18px", padding: 0, listStyle: "disc" }}>{salvo.resumo.avisos.map((a: string) => <li key={a}>{a}</li>)}</ul></Caixa>}
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <button style={{ ...btn("#b45309"), opacity: motivo || ocupado || !sujo ? .55 : 1 }} disabled={!!motivo || ocupado || !sujo} title={motivo || undefined} onClick={salvar}><Save size={13} /> {ocupado ? "Aguarde…" : "Salvar cenário"}</button>
          {celula && saldoCel > 0 && quadroSaldo && <button style={btn()} onClick={usarSaldo}>Pôr o saldo ({brl(saldoCel / 100)}) na célula marcada</button>}
          {c.id && <button style={btn()} disabled={ocupado} onClick={arquivar}><Archive size={13} /> Arquivar</button>}
          <span style={{ fontSize: 12, color: motivo ? "#991b1b" : "#6b7280" }}>{sujo ? motivo || "Alterações não salvas" : salvo ? `Salvo em ${dataHora(salvo.atualizado_em)} por ${salvo.atualizado_por ?? "—"}` : ""}</span>
        </div>
      </div>
    </div>
  );
}
