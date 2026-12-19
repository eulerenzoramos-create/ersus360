// src/components/RadarApsDocumentos.tsx — Radar APS: gerador de documentos em Word, PDF e Excel (/api/radar-aps/documentos)
// Área restrita. Todo documento sai como minuta; o que o sistema não sabe aparece como [INFORMAR: …].
import { useState, type CSSProperties } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Aviso, C, Cartao, Filtro, botao, erroDe } from "./radarApsUi";

type Tipo = { id: string; nome: string; descricao: string; oficio: boolean };
const FORMATOS = [["docx", "Word"], ["pdf", "PDF"], ["xlsx", "Excel"]] as const;
const campo: CSSProperties = { padding: "8px 10px", border: "1px solid #c5d0dc", borderRadius: 8, fontSize: 14, fontFamily: "inherit", color: "#191919", width: "100%", boxSizing: "border-box" };
const rot: CSSProperties = { fontSize: 12.5, color: C.muted, display: "grid", gap: 4 };

export function Documentos() {
  const { ibge } = useMunicipioAtivo();
  const tipos = useQuery<{ tipos: Tipo[] }>({ queryKey: ["radar-aps-documentos"], staleTime: Infinity, queryFn: () => api.get("/api/radar-aps/documentos").then(r => r.data) });
  const eqs = useQuery<{ equipes: { ine: string; nome: string; tipo: string | null }[] }>({ queryKey: ["radar-aps-painel", ibge, ""], queryFn: () => api.get("/api/radar-aps/painel").then(r => r.data) });
  const [id, setId] = useState("executivo");
  const [ine, setIne] = useState("");
  const [o, setO] = useState({ numero: "", assinante: "", cargo: "", assunto: "", texto: "" });
  const gerar = useMutation({ mutationFn: async (formato: string) => {
    try {
      const r = await api.post("/api/radar-aps/documentos", { tipo: id, formato, ine: id === "equipe" ? ine || eqs.data?.equipes[0]?.ine : null,
        ...Object.fromEntries(Object.entries(o).map(([k, v]) => [k, v.trim() || null])) }, { responseType: "blob", timeout: 120_000 });
      const url = URL.createObjectURL(r.data);
      const nome = /filename="([^"]+)"/.exec(r.headers["content-disposition"] ?? "")?.[1] ?? `radar-aps-${id.replace(/_/g, "-")}.${formato}`;
      const a = Object.assign(document.createElement("a"), { href: url, download: nome });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 10_000);
      return nome;
    } catch (e: any) {       // o erro chega como arquivo: lê o texto para mostrar o motivo
      const t = e?.response?.data instanceof Blob ? await e.response.data.text() : null;
      let detalhe: unknown;
      try { detalhe = t && JSON.parse(t).detail; } catch { /* resposta sem JSON */ }
      throw { response: { data: { detail: typeof detalhe === "string" ? detalhe : undefined } } };
    }
  } });
  if (tipos.isLoading) return <p style={{ color: C.muted }}>Carregando os documentos…</p>;
  if (tipos.isError) return <Aviso>{erroDe(tipos.error)}</Aviso>;
  const t = tipos.data!.tipos.find(x => x.id === id)!;
  const texto = (k: keyof typeof o, nome: string, max: number, dica?: string) => <label style={rot}>{nome}<input style={campo} maxLength={max} placeholder={dica} value={o[k]} onChange={e => setO({ ...o, [k]: e.target.value })} /></label>;
  return (
    <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,360px),1fr))", alignItems: "start" }}>
      <Cartao titulo="Escolha o documento">
        <div role="radiogroup" aria-label="Documento">{tipos.data!.tipos.map(x => <label key={x.id} style={{ display: "flex", gap: 12, padding: "10px 8px", borderRadius: 8, cursor: "pointer", background: x.id === id ? C.linha : undefined }}>
          <input type="radio" name="documento" checked={x.id === id} onChange={() => { setId(x.id); gerar.reset(); }} style={{ marginTop: 3 }} />
          <span style={{ fontSize: 14 }}><b>{x.nome}</b><span style={{ display: "block", fontSize: 13, color: C.muted }}>{x.descricao}</span></span></label>)}</div>
      </Cartao>
      <Cartao titulo={t.nome}>
        <div style={{ display: "grid", gap: 14, gridTemplateColumns: "minmax(0,1fr)" }}>
          {id === "equipe" && (eqs.data?.equipes.length ? <Filtro rotulo="Equipe" valor={ine || eqs.data.equipes[0].ine} onChange={setIne} opcoes={eqs.data.equipes.map(e => ({ id: e.ine, nome: `${e.nome}${e.tipo ? ` (${e.tipo})` : ""}` }))} />
            : <p style={{ margin: 0, color: C.muted }}>Nenhuma equipe encontrada neste município.</p>)}
          {t.oficio && <>
            {texto("numero", "Número do ofício", 60, "Ex.: 120/2026")}
            {texto("assinante", "Nome de quem assina", 150)}
            {texto("cargo", "Cargo", 150, "Secretário(a) Municipal de Saúde")}
          </>}
          {id === "oficio_ms" && <>{texto("assunto", "Assunto", 300)}
            <label style={rot}>Texto do ofício<textarea rows={8} maxLength={12000} style={campo} value={o.texto} onChange={e => setO({ ...o, texto: e.target.value })} /></label>
            <p style={{ margin: 0, fontSize: 12.5, color: C.muted }}>Não escreva nome, CPF, CNS nem outro dado de paciente.</p></>}
          <p style={{ margin: 0, fontSize: 13.5, color: C.muted }}>O documento sai como minuta, com os dados de hoje. Campo vazio aparece como [INFORMAR] para você completar.</p>
          {gerar.isError && <Aviso>{erroDe(gerar.error)}</Aviso>}
          {gerar.isSuccess && <Aviso ok>Arquivo {gerar.data} gerado.</Aviso>}
          <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>{FORMATOS.map(([f, n]) => <button key={f} style={botao} disabled={gerar.isPending || (id === "equipe" && !eqs.data?.equipes.length)}
            onClick={() => gerar.mutate(f)}>{gerar.isPending && gerar.variables === f ? "Gerando…" : `Gerar ${n}`}</button>)}</div>
        </div>
      </Cartao>
    </div>
  );
}
