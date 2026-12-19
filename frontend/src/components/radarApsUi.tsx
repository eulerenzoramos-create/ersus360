// src/components/radarApsUi.tsx — peças visuais e formatação comuns às abas do Radar APS
import type { CSSProperties, ReactNode } from "react";

export type Op = { id: string; nome: string };
export const C = { navy: "#0f2a4a", azul: "#257de0", borda: "#e2e8f0", muted: "#5b6b80", grade: "#e7e7e7", linha: "#f1f6fd" };
export const CLASSES = [["otimo", "Ótimo"], ["bom", "Bom"], ["suficiente", "Suficiente"], ["regular", "Regular"]] as const;
export const n1 = (v: number | null | undefined) => v == null ? "—" : v.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
export const inteiro = (v: number | null | undefined) => v == null ? "—" : v.toLocaleString("pt-BR");
export const curto = (q: string) => `${q.slice(5)}º/${q.slice(0, 4)}`;
export const erroDe = (e: any) => e?.response?.data?.detail || "Não foi possível concluir. Tente novamente.";

export function Filtro({ rotulo, valor, onChange, opcoes }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: Op[] }) {
  return <label style={{ fontSize: 12.5, color: C.muted, display: "grid", gap: 4, maxWidth: "100%", minWidth: 0, gridTemplateColumns: "minmax(0,auto)" }}>{rotulo}
    <select value={valor} onChange={e => onChange(e.target.value)} style={{ padding: "8px 10px", border: `1px solid #c5d0dc`,
      borderRadius: 8, fontSize: 14, background: "#fff", color: "#191919", maxWidth: "100%", minWidth: 0 }}>
      {opcoes.map(o => <option key={o.id} value={o.id}>{o.nome}</option>)}</select></label>;
}
export function Numero({ rotulo, valor, nota }: { rotulo: string; valor: string; nota: string }) {
  return <div style={cartao}><div style={{ fontSize: 12.5, color: C.muted }}>{rotulo}</div>
    <div style={{ fontSize: 28, fontWeight: 700, color: C.navy, lineHeight: 1.3 }}>{valor}</div>
    <div style={{ fontSize: 12.5, color: C.muted }}>{nota}</div></div>;
}
export function Cartao({ titulo, children }: { titulo?: string; children: ReactNode }) {
  return <section style={cartao}>{titulo && <h2 style={{ margin: "0 0 12px", fontSize: 15, color: C.navy }}>{titulo}</h2>}{children}</section>;
}
export function Aviso({ children, ok }: { children: ReactNode; ok?: boolean }) {
  return <div role="status" style={{ padding: "10px 14px", borderRadius: 8, marginBottom: 14, fontSize: 13.5,
    background: ok ? "#e7f6ea" : "#fef3c7", color: ok ? "#006c10" : "#7c4a03" }}>{children}</div>;
}

export const cartao: CSSProperties = { background: "#fff", border: `1px solid ${C.borda}`, borderRadius: 10, padding: 16, minWidth: 0 };
export const th: CSSProperties = { padding: "8px 10px", fontSize: 12, fontWeight: 600, color: C.muted, textAlign: "left" };
export const thD: CSSProperties = { ...th, textAlign: "right" };
export const thFixo: CSSProperties = { ...th, position: "sticky", top: 0, background: "#fff", boxShadow: `0 1px 0 ${C.borda}` };
export const td: CSSProperties = { padding: "8px 10px" };
export const tdD: CSSProperties = { ...td, textAlign: "right" };
export const lista: CSSProperties = { margin: "4px 0 0", paddingLeft: 20, fontSize: 13.5, lineHeight: 1.7 };
export const dicaBox: CSSProperties = { background: "#fff", border: `1px solid ${C.borda}`, borderRadius: 8, padding: "8px 10px",
  fontSize: 12.5, color: "#191919", boxShadow: "0 4px 14px rgba(15,42,74,.15)" };
export const linkBtn: CSSProperties = { background: "none", border: "none", padding: 0, color: "#1757ac", cursor: "pointer", font: "inherit", textDecoration: "underline", textUnderlineOffset: 2 };
export const botao: CSSProperties = { display: "inline-flex", alignItems: "center", gap: 6, background: "#1d4ed8", color: "#fff", border: "none",
  borderRadius: 8, padding: "9px 14px", fontSize: 13, fontWeight: 600, cursor: "pointer" };
export const traco = (cor: string): CSSProperties => ({ display: "inline-block", width: 16, height: 2, background: cor, marginRight: 6, verticalAlign: 4 });
