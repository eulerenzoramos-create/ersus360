// Aba Ações da proposta: marcar a ação e escolher como ela será executada.
// As escolhas montam o plano de aplicação, as metas e os cronogramas (backend: services/propostas_acoes.py).
import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, ListChecks, Plus, Trash2 } from "lucide-react";
import { Aviso, BotaoSalvar, brl, btn, campo, card, numeroBR, rotulo } from "./ElaborarPropostaIA";

type Despesa = { natureza: string; txt: string };
type Acao = {
  id: string; acao: string; descricao: string; finalidade: string | null; forma: string | null; forma_descricao: string; cnes: string[];
  quantidade: string; unidade: string | null; periodicidade: string; inicio: string | null; meses: string; meta_pms: string | null;
  desembolso: string | null; despesas: Despesa[];
};

let seq = 0;
const novoId = () => `a${Date.now().toString(36)}${(seq++).toString(36)}`;
const emTexto = (n: any) => n == null ? "" : String(n).replace(".", ",");
const daApi = (a: any): Acao => ({
  ...a, quantidade: emTexto(a.quantidade), meses: emTexto(a.meses),
  despesas: (a.despesas ?? []).map((d: any) => ({ natureza: d.natureza, txt: emTexto(d.valor) })),
});
const paraApi = (a: Acao) => ({
  id: a.id, acao: a.acao, descricao: a.descricao, finalidade: a.finalidade, forma: a.forma, forma_descricao: a.forma_descricao, cnes: a.cnes,
  quantidade: numeroBR(a.quantidade), unidade: a.unidade, periodicidade: a.periodicidade, inicio: a.inicio, meses: numeroBR(a.meses),
  meta_pms: a.meta_pms, desembolso: a.desembolso,
  despesas: a.despesas.filter(d => d.natureza).map(d => ({ natureza: d.natureza, valor: numeroBR(d.txt) ?? 0 })),
});
const valorDe = (a: Acao) => a.despesas.reduce((s, d) => s + (d.natureza ? numeroBR(d.txt) ?? 0 : 0), 0);
const cent = (v: number) => Math.round(v * 100) / 100;

const chip = (on: boolean): React.CSSProperties => ({
  border: `1px solid ${on ? "#1e3a5f" : "#d1d5db"}`, background: on ? "#1e3a5f" : "#fff", color: on ? "#fff" : "#374151",
  borderRadius: 16, padding: "5px 11px", fontSize: 12, fontWeight: 600, cursor: "pointer",
});

function Chips({ titulo, opcoes, valor, onChange, varios }: { titulo: string; opcoes: { codigo: string; rotulo: string }[]; valor: string[]; onChange: (v: string[]) => void; varios?: boolean }) {
  return (
    <div role="group" aria-label={titulo} style={{ marginBottom: 10 }}>
      <div style={rotulo}>{titulo}</div>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
        {opcoes.map(o => {
          const on = valor.includes(o.codigo);
          return <button key={o.codigo} type="button" aria-pressed={on} style={chip(on)}
            onClick={() => onChange(on ? valor.filter(x => x !== o.codigo) : varios ? [...valor, o.codigo] : [o.codigo])}>{o.rotulo}</button>;
        })}
      </div>
    </div>
  );
}

export function AbaAcoes({ data, salvar, salvando }: { data: any; salvar: (c: any) => Promise<boolean>; salvando: boolean }) {
  const r = data.regra, op = r.opcoes_acoes, diag = data.diagnostico;
  const [l, setL] = useState<Acao[]>((data.elaboracao?.declaracoes?.acoes ?? []).map(daApi));
  const [mudou, setMudou] = useState(false);
  const [aberta, setAberta] = useState<string | null>(l[0]?.id ?? null);
  const [verPas, setVerPas] = useState(false);

  const metas: any[] = diag?.metas_pms ?? [];
  const pas: any[] = diag?.acoes_pas ?? [];
  const cnes = useMemo(() => {
    const oficiais = (data.proposta.estabelecimentos ?? []).map((x: any) => ({ codigo: String(x.cnes), rotulo: `${x.nome ?? "CNES"} · ${x.cnes}` }));
    const sus = (diag?.blocos?.cnes?.dados?.estabelecimentos_sus ?? []).map((x: any) => ({ codigo: String(x.cnes), rotulo: `${x.nome} · ${x.cnes}` }));
    return [...oficiais, ...sus].filter((x, i, t) => t.findIndex(y => y.codigo === x.codigo) === i);
  }, [data]);

  const nomeDe = (a: Acao) => {
    const base = a.acao.startsWith("pas:") ? pas.find(x => `pas:${x.codigo}` === a.acao)?.descricao
      : op.acoes.find((x: any) => x.codigo === a.acao)?.rotulo;
    return base ?? (a.descricao || "Outra ação");
  };
  const mudar = (id: string, p: Partial<Acao>) => { setL(s => s.map(a => a.id === id ? { ...a, ...p } : a)); setMudou(true); };
  const incluir = (acao: string, finalidade: string | null) => {
    const nova: Acao = { id: novoId(), acao, descricao: "", finalidade, forma: null, forma_descricao: "", cnes: [], quantidade: "", unidade: null, periodicidade: "total", inicio: null, meses: "", meta_pms: null, desembolso: null, despesas: [] };
    setL(s => [...s, nova]); setAberta(nova.id); setMudou(true);
  };
  const excluir = (a: Acao) => {
    if ((valorDe(a) > 0 || a.forma) && !window.confirm(`Excluir a ação “${nomeDe(a)}”?`)) return;
    setL(s => s.filter(x => x.id !== a.id)); setMudou(true);
  };
  const alternar = (cod: string, fin: string | null) => {
    const ja = l.find(a => a.acao === cod);
    if (ja) excluir(ja); else incluir(cod, fin);
  };

  const total = cent(l.reduce((s, a) => s + valorDe(a), 0));
  const outras = cent(l.filter(a => a.finalidade === "outras").reduce((s, a) => s + valorDe(a), 0));
  const dif = cent(data.proposta.valor - total);
  const temOutras = r.finalidades.some((f: any) => f.codigo === "outras");
  const limOutras = cent(data.proposta.valor * 0.5);
  const faltas = (a: Acao) => {
    const f: string[] = [];
    if (a.acao === "outra" && !a.descricao.trim()) f.push("descrição");
    if (r.finalidades.length > 0 && !a.finalidade) f.push("finalidade");
    if (!a.forma || (a.forma === "outra" && !a.forma_descricao.trim())) f.push("forma");
    if (!a.cnes.length) f.push("local");
    if (numeroBR(a.quantidade) == null || !a.unidade) f.push("quantidade");
    if (!a.inicio || !a.meses) f.push("prazo");
    if (valorDe(a) <= 0) f.push("despesa"); else if (!a.desembolso) f.push("desembolso");
    return f;
  };
  const enviar = async (montar: boolean) => {
    const plano = (data.elaboracao?.plano ?? []) as any[];
    if (montar && plano.some(x => x.fonte !== "Ações") && !window.confirm("O plano de aplicação atual será substituído pelas despesas das ações. A versão anterior fica no Histórico. Continuar?")) return;
    await salvar({ acoes: l.map(paraApi), montar_pelas_acoes: montar });
  };

  if (r.chave === "sem_regra") return <Aviso cor="#92400e" bg="#fffbeb">{r.motivo}</Aviso>;
  const grupos = r.finalidades.map((f: any) => ({ ...f, itens: op.acoes.filter((a: any) => a.finalidade === f.codigo) })).filter((g: any) => g.itens.length);
  return (
    <div>
      <div style={{ ...card, display: "flex", gap: 16, alignItems: "center", flexWrap: "wrap", position: "sticky", top: 0, zIndex: 5 }}>
        <div style={{ fontSize: 13, color: "#111827" }}><b>{brl(total)}</b> em {l.length} ação(ões) · proposta {brl(data.proposta.valor)}</div>
        <div style={{ fontSize: 12.5, fontWeight: 700, color: dif === 0 ? "#065f46" : dif < 0 ? "#991b1b" : "#92400e" }}>
          {dif === 0 ? "Valor fechado" : dif > 0 ? `Falta distribuir ${brl(dif)}` : `Passou ${brl(-dif)}`}</div>
        {temOutras && <div style={{ fontSize: 12.5, color: outras > limOutras ? "#991b1b" : "#374151" }}>Outras ações: {brl(outras)} de {brl(limOutras)}{outras > limOutras ? " — acima do limite" : ""}</div>}
        <div style={{ marginLeft: "auto", display: "flex", gap: 8, flexWrap: "wrap" }}>
          <BotaoSalvar onClick={() => enviar(false)} salvando={salvando} mudou={mudou} />
          <button style={{ ...btn("#1e3a5f"), opacity: l.length && !salvando ? 1 : .55 }} disabled={!l.length || salvando} onClick={() => enviar(true)}
            title="Salva e cria o plano de aplicação e as metas com estas escolhas"><ListChecks size={13} /> Montar plano e metas</button>
        </div>
      </div>

      <div style={card}>
        <div style={{ fontSize: 13, fontWeight: 800, color: "#1e3a5f", marginBottom: 8 }}>1. Marque as ações</div>
        {grupos.map((g: any) => (
          <div key={g.codigo} style={{ marginBottom: 8 }}>
            <div style={{ fontSize: 11.5, color: "#6b7280", marginBottom: 4 }}>{g.rotulo} ({g.dispositivo})</div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {g.itens.map((a: any) => <button key={a.codigo} type="button" aria-pressed={l.some(x => x.acao === a.codigo)} style={chip(l.some(x => x.acao === a.codigo))} onClick={() => alternar(a.codigo, a.finalidade)}>{a.rotulo}</button>)}
            </div>
          </div>
        ))}
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
          <button type="button" style={btn()} onClick={() => incluir("outra", null)}><Plus size={13} /> Outra ação</button>
          {pas.length > 0 && <button type="button" style={btn()} aria-expanded={verPas} onClick={() => setVerPas(v => !v)}>{verPas ? <ChevronDown size={13} /> : <ChevronRight size={13} />} Ações da PAS ({pas.length})</button>}
        </div>
        {verPas && <div style={{ maxHeight: 240, overflowY: "auto", marginTop: 8 }}>
          {[...pas].sort((a, b) => Number(b.relacionada) - Number(a.relacionada)).map(a => (
            <label key={a.codigo} style={{ display: "flex", gap: 8, fontSize: 12.5, padding: "3px 0", color: "#111827" }}>
              <input type="checkbox" checked={l.some(x => x.acao === `pas:${a.codigo}`)} onChange={() => alternar(`pas:${a.codigo}`, null)} /> <span><b>{a.codigo}</b> {a.descricao}</span></label>))}
        </div>}
      </div>

      {l.length > 0 && <div style={{ fontSize: 13, fontWeight: 800, color: "#1e3a5f", margin: "4px 0 8px" }}>2. Escolha como cada ação será executada</div>}
      {l.map((a, i) => {
        const f = faltas(a), on = aberta === a.id;
        const normaForma = op.formas.find((x: any) => x.codigo === a.forma)?.norma;
        return (
          <div key={a.id} style={card}>
            <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <button type="button" aria-expanded={on} onClick={() => setAberta(on ? null : a.id)} style={{ all: "unset", cursor: "pointer", flex: 1, display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
                {on ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
                <b style={{ fontSize: 13, color: "#111827" }}>{i + 1}. {nomeDe(a)}</b>
                <span style={{ fontSize: 12.5, color: "#374151" }}>{brl(valorDe(a))}</span>
                <span style={{ fontSize: 11.5, color: f.length ? "#92400e" : "#065f46" }}>{f.length ? `Falta: ${f.join(", ")}` : "Completa"}</span>
              </button>
              <button type="button" aria-label={`Excluir ação ${i + 1}`} style={{ ...btn(), padding: 6 }} onClick={() => excluir(a)}><Trash2 size={13} /></button>
            </div>
            {on && <div style={{ marginTop: 12 }}>
              <label style={rotulo}>{a.acao === "outra" ? "Descrição da ação" : "Detalhe (opcional)"}
                <input style={{ ...campo, fontWeight: 400, marginTop: 4 }} maxLength={400} value={a.descricao} onChange={e => mudar(a.id, { descricao: e.target.value })} /></label>
              {r.finalidades.length > 0 && (a.acao === "outra" || a.acao.startsWith("pas:")) &&
                <Chips titulo="Finalidade na norma" opcoes={r.finalidades} valor={a.finalidade ? [a.finalidade] : []} onChange={v => mudar(a.id, { finalidade: v[0] ?? null })} />}
              <Chips titulo="Forma de execução" opcoes={op.formas} valor={a.forma ? [a.forma] : []} onChange={v => mudar(a.id, { forma: v[0] ?? null })} />
              {normaForma && <div style={{ fontSize: 11.5, color: "#6b7280", margin: "-6px 0 10px" }}><a href={normaForma.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{normaForma.norma}, {normaForma.dispositivo}</a>: {normaForma.resumo}</div>}
              {a.forma && <label style={rotulo}>{a.forma === "outra" ? "Descreva a forma de execução" : "Complemento da forma (opcional)"}
                <input style={{ ...campo, fontWeight: 400, marginTop: 4 }} maxLength={300} value={a.forma_descricao} onChange={e => mudar(a.id, { forma_descricao: e.target.value })} /></label>}
              {cnes.length ? <Chips titulo="Onde será executada" varios opcoes={cnes} valor={a.cnes} onChange={v => mudar(a.id, { cnes: v })} />
                : <Aviso cor="#92400e" bg="#fffbeb">{diag?.blocos?.cnes?.motivo ?? "Sem estabelecimentos no CNES."}</Aviso>}
              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(140px, 1fr))", gap: 8, marginBottom: 10 }}>
                <label style={rotulo}>Quantidade<input style={{ ...campo, fontWeight: 400 }} inputMode="decimal" value={a.quantidade} onChange={e => mudar(a.id, { quantidade: e.target.value })} /></label>
                <label style={rotulo}>Unidade<select style={{ ...campo, fontWeight: 400 }} value={a.unidade ?? ""} onChange={e => mudar(a.id, { unidade: e.target.value || null })}><option value="">Escolher</option>{op.unidades.map((u: string) => <option key={u}>{u}</option>)}</select></label>
                <label style={rotulo}>Contagem<select style={{ ...campo, fontWeight: 400 }} value={a.periodicidade} onChange={e => mudar(a.id, { periodicidade: e.target.value })}>{op.periodicidades.map((x: any) => <option key={x.codigo} value={x.codigo}>{x.rotulo}</option>)}</select></label>
                <label style={rotulo}>Início<input type="month" style={{ ...campo, fontWeight: 400 }} value={a.inicio ?? ""} onChange={e => mudar(a.id, { inicio: e.target.value || null })} /></label>
                <label style={rotulo}>Duração (meses)<input style={{ ...campo, fontWeight: 400 }} inputMode="numeric" value={a.meses} onChange={e => mudar(a.id, { meses: e.target.value.replace(/\D/g, "") })} /></label>
                {metas.length > 0 && <label style={rotulo}>Meta do PMS<select style={{ ...campo, fontWeight: 400 }} value={a.meta_pms ?? ""} onChange={e => mudar(a.id, { meta_pms: e.target.value || null })}><option value="">Nenhuma</option>
                  {[...metas].sort((x, y) => Number(y.relacionada) - Number(x.relacionada)).map(m => <option key={m.codigo} value={m.codigo}>{m.codigo} — {m.descricao.slice(0, 90)}</option>)}</select></label>}
              </div>
              <div style={rotulo}>Despesas desta ação</div>
              {a.despesas.map((d, j) => (
                <div key={j} style={{ display: "flex", gap: 8, marginBottom: 6, flexWrap: "wrap" }}>
                  <select aria-label="Natureza da despesa" style={{ ...campo, flex: "1 1 260px", width: "auto" }} value={d.natureza} onChange={e => mudar(a.id, { despesas: a.despesas.map((x, k) => k === j ? { ...x, natureza: e.target.value } : x) })}>
                    <option value="">Escolher natureza</option>{op.naturezas.map((n: any) => <option key={n.codigo} value={n.codigo}>{n.codigo} — {n.rotulo}</option>)}</select>
                  <input aria-label="Valor da despesa" placeholder="R$" inputMode="decimal" style={{ ...campo, width: 150, textAlign: "right" }} value={d.txt} onChange={e => mudar(a.id, { despesas: a.despesas.map((x, k) => k === j ? { ...x, txt: e.target.value } : x) })} />
                  <button type="button" aria-label="Excluir despesa" style={{ ...btn(), padding: 6 }} onClick={() => mudar(a.id, { despesas: a.despesas.filter((_, k) => k !== j) })}><Trash2 size={13} /></button>
                </div>
              ))}
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 10 }}>
                <button type="button" style={btn()} onClick={() => mudar(a.id, { despesas: [...a.despesas, { natureza: "", txt: "" }] })}><Plus size={13} /> Adicionar despesa</button>
                {dif > 0 && <button type="button" style={btn()} onClick={() => mudar(a.id, { despesas: [...a.despesas, { natureza: "", txt: emTexto(dif.toFixed(2)) }] })}>Usar o que falta ({brl(dif)})</button>}
              </div>
              {a.despesas.some(d => d.txt && !d.natureza) && <Aviso cor="#92400e" bg="#fffbeb">Escolha a natureza da despesa: sem ela, o valor não é salvo.</Aviso>}
              <Chips titulo="Desembolso" opcoes={op.desembolsos} valor={a.desembolso ? [a.desembolso] : []} onChange={v => mudar(a.id, { desembolso: v[0] ?? null })} />
            </div>}
          </div>
        );
      })}
      <div style={{ fontSize: 12, color: "#6b7280" }}>Salvar atualiza os cronogramas. “Montar plano e metas” também cria o plano de aplicação e uma meta por ação. Depois, clique em Elaborar com IA para o texto seguir estas escolhas.</div>
    </div>
  );
}
