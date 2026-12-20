// src/components/RadarApsAuditoria.tsx — Radar APS: alertas automáticos do município (/api/radar-aps/auditoria)
// Área restrita: sempre o município da sessão. Alerta é ponto de investigação, não irregularidade.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Aviso, C, Cartao, Filtro, Numero, cartao, erroDe, linkBtn, lista, td, th } from "./radarApsUi";

type Alerta = { id: number; regra: string; titulo: string; prioridade: string; ine: string | null; equipe: string; tipo: string | null; evidencia: string;
  fonte: string; hipotese: string; confianca: string; acao: string; responsavel: string };
type Painel = { alertas: Alerta[]; por_prioridade: Record<string, number>; regras: { id: string; nome: string; encontrados: number; sem_dado: string | null }[]; criterios: string[] };

const PRIORIDADE: Record<string, string> = { alta: "Alta", media: "Média", baixa: "Baixa" };
// a cor só reforça a palavra, que está sempre escrita
const COR: Record<string, string> = { alta: "#b91c1c", media: "#b45309", baixa: "#5b6b80" };
const unicos = (v: string[]) => [...new Set(v)].sort((a, b) => a.localeCompare(b, "pt-BR"));

export function Auditoria({ abrirEquipe }: { abrirEquipe: (ine: string) => void }) {
  const { ibge } = useMunicipioAtivo();
  const [prio, setPrio] = useState("");
  const [regra, setRegra] = useState("");
  const [equipe, setEquipe] = useState("");
  const [resp, setResp] = useState("");
  const q = useQuery<Painel>({ queryKey: ["radar-aps-auditoria", ibge], queryFn: () => api.get("/api/radar-aps/auditoria").then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Verificando os dados do município…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data!;
  const nome = (a: Alerta) => `${a.equipe}${a.tipo ? ` (${a.tipo})` : ""}`;
  const vistos = d.alertas.filter(a => (!prio || a.prioridade === prio) && (!regra || a.regra === regra) && (!equipe || nome(a) === equipe) && (!resp || a.responsavel === resp));
  const semDado = d.regras.filter(r => r.sem_dado);
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <p style={{ margin: 0, fontSize: 13.5, color: C.muted }}>Cada alerta é um ponto para investigar. Não é irregularidade nem decisão do Ministério da Saúde.</p>
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))" }}>
        <Numero rotulo="Prioridade alta" valor={String(d.por_prioridade.alta)} nota="pagamento, equipe incompleta ou sem produção" />
        <Numero rotulo="Prioridade média" valor={String(d.por_prioridade.media)} nota="resultado ou dado para conferir" />
        <Numero rotulo="Prioridade baixa" valor={String(d.por_prioridade.baixa)} nota="para acompanhar" />
        <Numero rotulo="Verificações sem dado" valor={`${semDado.length} de ${d.regras.length}`} nota="o motivo está no fim da página" />
      </div>
      {d.alertas.length > 0 && <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
        <Filtro rotulo="Prioridade" valor={prio} onChange={setPrio} opcoes={[{ id: "", nome: "Todas" }, ...Object.entries(PRIORIDADE).map(([id, n]) => ({ id, nome: n }))]} />
        <Filtro rotulo="Assunto" valor={regra} onChange={setRegra} opcoes={[{ id: "", nome: "Todos" }, ...d.regras.filter(r => r.encontrados).map(r => ({ id: r.id, nome: `${r.nome} (${r.encontrados})` }))]} />
        <Filtro rotulo="Equipe" valor={equipe} onChange={setEquipe} opcoes={[{ id: "", nome: "Todas" }, ...unicos(d.alertas.map(nome)).map(n => ({ id: n, nome: n }))]} />
        <Filtro rotulo="Responsável sugerido" valor={resp} onChange={setResp} opcoes={[{ id: "", nome: "Todos" }, ...unicos(d.alertas.map(a => a.responsavel)).map(n => ({ id: n, nome: n }))]} />
      </div>}
      <div role="status" style={{ fontSize: 13.5, color: C.muted }}>{!d.alertas.length ? "Nenhum alerta com os dados disponíveis." : vistos.length === d.alertas.length ? `${vistos.length} alertas` : `${vistos.length} de ${d.alertas.length} alertas`}</div>
      {vistos.map(a => <section key={a.id} style={cartao}>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "baseline", justifyContent: "space-between" }}>
          <h2 style={{ margin: 0, fontSize: 15, color: C.navy }}>{a.titulo}</h2>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 13 }}><i style={{ width: 9, height: 9, borderRadius: 9, background: COR[a.prioridade] }} />Prioridade {PRIORIDADE[a.prioridade].toLowerCase()}</span>
        </div>
        <p style={{ margin: "4px 0 10px", fontSize: 14 }}>{a.ine ? <button style={{ ...linkBtn, fontWeight: 600 }} onClick={() => abrirEquipe(a.ine!)}>{nome(a)}</button> : <b>{nome(a)}</b>}</p>
        <p style={{ margin: "0 0 10px", fontSize: 14 }}>{a.evidencia}</p>
        <dl style={{ display: "grid", gap: "8px 20px", gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))", margin: 0, fontSize: 13.5 }}>
          {[["O que fazer", a.acao], ["Responsável sugerido", a.responsavel], [`Hipótese, confiança ${PRIORIDADE[a.confianca].toLowerCase()}`, a.hipotese], ["Fonte", a.fonte]].map(([t, v]) =>
            <div key={t}><dt style={{ fontSize: 12.5, color: C.muted }}>{t}</dt><dd style={{ margin: 0 }}>{v}</dd></div>)}
        </dl>
      </section>)}
      <Conferencia />
      <Cartao titulo="O que foi verificado">
        <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5 }}>
          <thead><tr><th style={th}>Verificação</th><th style={th}>Resultado</th></tr></thead>
          <tbody>{d.regras.map(r => <tr key={r.id} style={{ borderTop: `1px solid ${C.borda}`, verticalAlign: "top" }}><td style={{ ...td, minWidth: 220 }}>{r.nome}</td>
            <td style={td}>{r.encontrados ? `${r.encontrados} ${r.encontrados > 1 ? "alertas" : "alerta"}` : r.sem_dado ? "Não testado" : "Nada encontrado"}
              {r.sem_dado && <div style={{ fontSize: 12.5, color: C.muted }}>{r.sem_dado}</div>}</td></tr>)}</tbody></table></div>
        <p style={{ margin: "12px 0 0", fontSize: 13.5 }}>Critérios do ERSUS360, que não são norma do Ministério:</p>
        <ul style={lista}>{d.criterios.map(c => <li key={c}>{c}</li>)}</ul>
      </Cartao>
    </div>
  );
}

type Item = { id: string; nome: string; situacao: "confere" | "diverge" | "sem_dado"; resultado: string; divergencias: string[] };
const SITUACAO = { confere: ["Confere", "#15803d"], diverge: ["Diverge", "#b91c1c"], sem_dado: ["Sem dado", "#5b6b80"] } as const;

/** Confronto entre as fontes oficiais: mostra se dá para confiar nos números do município. */
function Conferencia() {
  const { ibge } = useMunicipioAtivo();
  const q = useQuery<{ itens: Item[] }>({ queryKey: ["radar-aps-conferencia", ibge], queryFn: () => api.get("/api/radar-aps/conferencia").then(r => r.data) });
  return <Cartao titulo="Conferência dos dados">
    <p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Compara as fontes oficiais entre si e com os cálculos do ERSUS360.</p>
    {q.isLoading && <p style={{ margin: 0, color: C.muted }}>Comparando as fontes…</p>}
    {q.isError && <Aviso>{erroDe(q.error)}</Aviso>}
    {q.data?.itens.map(i => <div key={i.id} style={{ borderTop: `1px solid ${C.borda}`, padding: "10px 0", fontSize: 13.5 }}>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", justifyContent: "space-between" }}><b>{i.nome}</b>
        <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}><i style={{ width: 9, height: 9, borderRadius: 9, background: SITUACAO[i.situacao][1] }} />{SITUACAO[i.situacao][0]}</span></div>
      <div style={{ color: C.muted }}>{i.resultado}</div>
      {i.divergencias.length > 0 && <ul style={lista}>{i.divergencias.map(x => <li key={x}>{x}</li>)}</ul>}</div>)}
  </Cartao>;
}
