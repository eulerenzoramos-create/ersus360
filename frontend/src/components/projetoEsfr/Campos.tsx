// Campos comuns às abas do projeto da equipe ribeirinha
import type { CSSProperties, ReactNode } from "react";
import { C } from "../radarApsUi";
import { somaDe, type Dados } from "./tipos";

export const campo: CSSProperties = { padding: "8px 10px", border: "1px solid #c5d0dc", borderRadius: 8, fontSize: 14, fontFamily: "inherit", color: "#191919", background: "#fff", width: "100%", boxSizing: "border-box", minWidth: 0 };
export const rot: CSSProperties = { fontSize: 12.5, color: C.muted, display: "grid", gap: 4, alignContent: "start", minWidth: 0 };
export const grade = (min = 220): CSSProperties => ({ display: "grid", gap: 12, gridTemplateColumns: `repeat(auto-fit,minmax(min(100%,${min}px),1fr))` });
export const secundario: CSSProperties = { display: "inline-flex", alignItems: "center", gap: 6, background: "#fff", color: "#1757ac", border: "1px solid #c5d0dc", borderRadius: 8, padding: "8px 12px", fontSize: 13, fontWeight: 600, cursor: "pointer" };
export const perigo: CSSProperties = { ...secundario, color: "#b91c1c" };

export function Texto({ rotulo, valor, onChange, max = 200, dica, linhas, tipo }: { rotulo: string; valor: string | number | null; onChange: (v: string) => void; max?: number; dica?: string; linhas?: number; tipo?: "number" }) {
  return <label style={rot}>{rotulo}{linhas
    ? <textarea rows={linhas} maxLength={max} placeholder={dica} style={{ ...campo, resize: "vertical", lineHeight: 1.5 }} value={valor ?? ""} onChange={e => onChange(e.target.value)} />
    : <input type={tipo ?? "text"} min={tipo ? 0 : undefined} maxLength={max} placeholder={dica} style={campo} value={valor ?? ""} onChange={e => onChange(e.target.value)} />}</label>;
}
export function Escolha({ rotulo, valor, onChange, opcoes }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: [string, string][] }) {
  return <label style={rot}>{rotulo}<select style={campo} value={valor} onChange={e => onChange(e.target.value)}>{opcoes.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>;
}
/** Quais comunidades são atendidas; mostra a soma, que é calculada e não digitada. */
export function Comunidades({ d, valor, onChange, rotulo = "Comunidades atendidas" }: { d: Dados; valor: string[]; onChange: (v: string[]) => void; rotulo?: string }) {
  const s = somaDe(d, valor);
  return <fieldset style={{ border: `1px solid ${C.borda}`, borderRadius: 8, padding: "8px 12px", margin: 0, minWidth: 0 }}>
    <legend style={{ fontSize: 12.5, color: C.muted, padding: "0 4px" }}>{rotulo}: {valor.length} · {s.pessoas.toLocaleString("pt-BR")} pessoas · {s.familias.toLocaleString("pt-BR")} famílias</legend>
    {d.comunidades.length ? <div style={{ display: "flex", flexWrap: "wrap", gap: "4px 14px" }}>{d.comunidades.map(c => <label key={c.id} style={{ fontSize: 13.5, display: "inline-flex", gap: 6, alignItems: "center", padding: "3px 0" }}>
      <input type="checkbox" checked={valor.includes(c.id)} onChange={e => onChange(e.target.checked ? [...valor, c.id] : valor.filter(x => x !== c.id))} />{c.nome || "Sem nome"}</label>)}</div>
      : <span style={{ fontSize: 13, color: C.muted }}>Cadastre as comunidades primeiro.</span>}
  </fieldset>;
}
export function Bloco({ titulo, remover, children }: { titulo: string; remover?: () => void; children: ReactNode }) {
  return <div style={{ border: `1px solid ${C.borda}`, borderRadius: 10, padding: 14, display: "grid", gap: 12, gridTemplateColumns: "minmax(0,1fr)" }}>
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}><strong style={{ color: C.navy, fontSize: 14.5 }}>{titulo}</strong>
      {remover && <button type="button" style={{ ...perigo, padding: "5px 10px" }} onClick={() => { if (window.confirm(`Remover ${titulo}?`)) remover(); }}>Remover</button>}</div>{children}</div>;
}
export const troca = <T,>(l: T[], i: number, v: Partial<T>): T[] => l.map((x, j) => j === i ? { ...x, ...v } : x);
export const tira = <T,>(l: T[], i: number): T[] => l.filter((_, j) => j !== i);
