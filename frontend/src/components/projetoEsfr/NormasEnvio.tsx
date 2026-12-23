// Aba "Normas e envio": folha para o Gerência APS, etapas da solicitação e matriz de requisitos (backend/services/projeto_esfr_normas.py)
import { useState } from "react";
import { Aviso, C, Cartao, inteiro, td, tdD, th, thD } from "../radarApsUi";
import { secundario } from "./Campos";
import type { Normas } from "./tipos";

const link = { color: "#1757ac" } as const;
const tabela = { width: "100%", borderCollapse: "collapse", fontSize: 13.5 } as const;
const linha = { borderTop: `1px solid ${C.borda}` } as const;
const dia = (iso: string) => iso.split("-").reverse().join("/");
const Falta = ({ o }: { o: string }) => <strong style={{ color: "#b91c1c" }}>Falta {o}</strong>;

export function NormasEnvio({ normas, sujo, abrir }: { normas: Normas; sujo: boolean; abrir: (aba: string) => void }) {
  const f = normas.folha, [copia, setCopia] = useState("");
  async function copiar() {
    const texto = ["Comunidade\tPessoas\tHidrografia", ...f.comunidades.map(c => `${c.nome}\t${c.pessoas ?? ""}\t${c.hidrografia}`)].join("\n");
    try { await navigator.clipboard.writeText(texto); setCopia("Lista copiada."); } catch { setCopia("Não foi possível copiar. Selecione a tabela e copie."); }
  }
  const incompletas = f.comunidades.filter(c => !c.nome || !c.pessoas || !c.hidrografia).length;
  return <>
    {sujo && <Aviso>Salve o projeto para atualizar esta página.</Aviso>}
    <Cartao titulo="Dados para o Gerência APS"><p style={{ margin: "0 0 12px", fontSize: 13.5, color: C.muted }}>O pedido é feito pelo gestor no Gerência APS, dentro do e-Gestor. O ERSUS360 não envia nada: use os dados na ordem das telas. <a style={link} href={f.manual} target="_blank" rel="noreferrer">Manual do Gerência APS</a></p>
      <h3 style={{ fontSize: 14.5, margin: "0 0 6px", color: C.navy }}>1. Equipe</h3>
      <p style={{ margin: "0 0 4px", fontSize: 14 }}>Território: {f.territorio || <Falta o="informar o tipo de território" />}</p>
      <p style={{ margin: "0 0 14px", fontSize: 14 }}>INE: {f.ine || <Falta o="o INE" />}</p>
      <h3 style={{ fontSize: 14.5, margin: "0 0 6px", color: C.navy }}>2. Comunidades</h3>
      {incompletas > 0 && <p style={{ margin: "0 0 8px", fontSize: 13.5 }}>{incompletas} {incompletas === 1 ? "comunidade incompleta" : "comunidades incompletas"}. <button type="button" style={{ ...secundario, padding: "4px 10px" }} onClick={() => abrir("comunidades")}>Completar</button></p>}
      <div style={{ overflowX: "auto" }}><table style={tabela}><thead><tr><th style={th}>Nome da comunidade</th><th style={thD}>Pessoas atendidas</th><th style={th}>Hidrografia</th></tr></thead>
        <tbody>{f.comunidades.map((c, i) => <tr key={i} style={linha}><td style={td}>{c.nome || <Falta o="o nome" />}</td><td style={tdD}>{c.pessoas ? inteiro(c.pessoas) : <Falta o="o número" />}</td><td style={td}>{c.hidrografia || <Falta o="o rio" />}</td></tr>)}</tbody></table></div>
      <div style={{ display: "flex", gap: 10, alignItems: "center", margin: "10px 0 14px" }}><button type="button" style={secundario} disabled={!f.comunidades.length} onClick={copiar}>Copiar lista</button><span role="status" style={{ fontSize: 13, color: C.muted }}>{copia}</span></div>
      <h3 style={{ fontSize: 14.5, margin: "0 0 6px", color: C.navy }}>3. Componentes extras</h3>
      <div style={{ overflowX: "auto" }}><table style={{ ...tabela, maxWidth: 520 }}><thead><tr><th style={th}>Componente</th><th style={thD}>Quantidade</th></tr></thead>
        <tbody>{f.componentes.map(c => <tr key={c.nome} style={linha}><td style={td}>{c.nome}</td><td style={tdD}>{c.quantidade}</td></tr>)}</tbody></table></div></Cartao>
    <Cartao titulo="Etapas e documentos deste tipo de pedido"><ol style={{ margin: 0, paddingLeft: 20, fontSize: 14, lineHeight: 1.7 }}>{normas.passos.map(x => <li key={x}>{x}.</li>)}</ol>
      <p style={{ margin: "10px 0 0", fontSize: 13.5 }}><a style={link} href={f.fluxo} target="_blank" rel="noreferrer">Fluxo oficial de credenciamento</a></p></Cartao>
    <Cartao titulo="Matriz de requisitos"><p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Textos conferidos nas fontes oficiais em {dia(normas.conferido_em)}.</p>
      <div style={{ overflowX: "auto" }}><table style={{ ...tabela, minWidth: 600 }}><thead><tr><th style={{ ...th, width: "20%" }}>Dispositivo</th><th style={th}>Requisito</th><th style={{ ...th, width: "22%" }}>Documento</th><th style={{ ...th, width: "17%" }}>Redação atual</th></tr></thead>
        <tbody>{normas.matriz.map(m => <tr key={m.dispositivo} style={{ ...linha, verticalAlign: "top" }}><td style={td}><a style={link} href={m.url} target="_blank" rel="noreferrer">{m.dispositivo}</a></td><td style={td}>{m.requisito}</td><td style={td}>{m.documento}</td><td style={td}>{m.redacao}<br />{dia(m.redacao_em)}</td></tr>)}</tbody></table></div></Cartao>
  </>;
}
