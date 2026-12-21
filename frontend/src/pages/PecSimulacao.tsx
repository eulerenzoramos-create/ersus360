// Simulação com o e-SUS PEC de TREINAMENTO — produção (atendimentos, visitas, procedimentos, vacinação,
// cadastros) por equipe e por CBO, e qualidade do cadastro. Só contagens enviadas pelo agente local;
// nenhum dado de cidadão. Dados FICTÍCIOS: o servidor só aceita o município de treinamento.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, FlaskConical, Info } from "lucide-react";
import { api } from "../lib/api";

type PorTipo = Record<string, number>;
interface CadInd { ine: string | null; equipe: string; total: number; sem_cns: number; sem_cns_e_sem_cpf: number;
  sem_microarea: number; sem_data_nascimento: number; sem_equipe: number; desatualizado_24m: number }
interface CadDom { ine: string | null; equipe: string; total: number; sem_microarea: number; sem_equipe: number;
  desatualizado_24m: number }
interface Painel {
  status: "ok" | "aguardando_agente"; competencias: string[]; agente: string; treinamento: boolean;
  rotulos: Record<string, string>; fonte?: string;
  lote: null | {
    competencia: string; recebido_em: string | null; gerado_em: string | null; pec_versao: string | null;
    total: number; por_tipo: PorTipo; avisos: string[];
    por_equipe: { ine: string | null; equipe: string; quantidade: number; por_tipo: PorTipo }[];
    por_cbo: { cbo: string | null; ocupacao: string; quantidade: number; por_tipo: PorTipo }[];
    cadastro: null | { individual: CadInd[]; domiciliar: CadDom[]; recusas: Record<string, number>;
      cidadaos_pec: null | { total: number; sem_cns: number; sem_equipe_vinculada: number } };
  };
}

const card: React.CSSProperties = { background: "#fff", color: "#1f2937", borderRadius: 8, border: "1px solid #e5e5e3", padding: 16, marginBottom: 12 };
const th: React.CSSProperties = { textAlign: "left", padding: "6px 8px", borderBottom: "1px solid #e5e7eb", color: "#6b7280", fontWeight: 600 };
const thN: React.CSSProperties = { ...th, textAlign: "right" };
const td: React.CSSProperties = { padding: "6px 8px", borderBottom: "1px solid #f3f4f6", verticalAlign: "top" };
const tdN: React.CSSProperties = { ...td, textAlign: "right", fontVariantNumeric: "tabular-nums" };
const ESTADO_AGENTE: Record<string, string> = {
  sem_agente: "Agente local ainda não instalado", conectado: "Agente conectado", atualizado: "Agente atualizado",
  desatualizado: "Agente desatualizado", offline: "Agente sem contato", erro: "Agente com erro no banco do PEC",
};
const TIPOS_ATEND = ["atendimento_individual", "atendimento_odontologico", "atendimento_domiciliar", "visita_domiciliar",
  "atividade_coletiva", "procedimentos", "vacinacao"];
const TIPOS_CAD = ["cadastro_individual", "cadastro_domiciliar"];
const competenciaBr = (c: string) => c.split("-").reverse().join("/");
const dataHora = (d?: string | null) => (d ? new Date(d).toLocaleString("pt-BR") : "—");
const n = (v?: number) => (v ?? 0).toLocaleString("pt-BR");
const pct = (parte: number, total: number) => (total ? `${Math.round((parte / total) * 100)}%` : "—");

function Celula({ v, total }: { v: number; total: number }) {
  return <td style={{ ...tdN, color: v ? "#b45309" : "#6b7280", fontWeight: v ? 600 : 400 }}>
    {n(v)} <span style={{ color: "#9ca3af", fontWeight: 400 }}>({pct(v, total)})</span></td>;
}

export default function PecSimulacao() {
  const [competencia, setCompetencia] = useState("");
  const q = useQuery({
    queryKey: ["pec-simulacao", competencia],
    queryFn: () => api.get<Painel>("/api/pec-agente/producao/painel", { params: { competencia } }).then(r => r.data),
    staleTime: 60_000,
    placeholderData: prev => prev,
  });
  const p = q.data;
  const l = p?.lote;
  const rot = (t: string) => p?.rotulos?.[t] ?? t;
  const cad = l?.cadastro;
  const tiposEquipe = TIPOS_ATEND.filter(t => (l?.por_tipo?.[t] ?? 0) > 0);

  return (
    <div style={{ padding: 24, maxWidth: 1200 }}>
      <h1 style={{ display: "flex", alignItems: "center", gap: 8, fontSize: 22, margin: "0 0 4px", color: "#1f2937" }}>
        <FlaskConical size={22} /> Simulação com o e-SUS PEC de treinamento
      </h1>
      <p style={{ color: "#6b7280", margin: "0 0 12px" }}>
        Produção (atendimentos, visitas, procedimentos, vacinação e cadastros) por equipe e por profissional (CBO), e
        qualidade do cadastro, lidas do PEC de treinamento pelo agente local.
      </p>

      <div style={{ ...card, background: "#fff7ed", borderLeft: "4px solid #ea580c", display: "flex", gap: 8 }}>
        <AlertTriangle size={18} color="#ea580c" style={{ flexShrink: 0, marginTop: 2 }} />
        <div style={{ fontSize: 14 }}>
          <strong>TREINAMENTO — dados fictícios.</strong> Estes números vêm de atendimentos simulados no PEC de treinamento.
          Não são produção real, não entram em indicadores, repasses nem relatórios oficiais.
          {p && !p.treinamento && <> Este painel só recebe dados no <strong>MUNICÍPIO TREINAMENTO (PEC MS)</strong>.</>}
        </div>
      </div>

      {q.isLoading && <div style={card}>Carregando…</div>}
      {q.isError && <div style={{ ...card, color: "#dc2626" }}>Não foi possível consultar a simulação.</div>}

      {p && !l && (
        <div style={{ ...card, borderLeft: "4px solid #d97706" }}>
          <div style={{ fontWeight: 600, color: "#d97706" }}>Aguardando o agente do PEC de treinamento</div>
          <p style={{ margin: "8px 0 0", fontSize: 14 }}>
            {ESTADO_AGENTE[p.agente] ?? p.agente}. Os números aparecem depois que o agente ler o PEC de treinamento.
          </p>
        </div>
      )}

      {l && (
        <>
          <div style={{ ...card, display: "flex", flexWrap: "wrap", gap: 24, alignItems: "center", fontSize: 14 }}>
            <label>
              Competência{" "}
              <select value={competencia || l.competencia} onChange={e => setCompetencia(e.target.value)}
                style={{ marginLeft: 6, padding: "4px 8px", borderRadius: 6, border: "1px solid #d1d5db" }}>
                {p!.competencias.map(c => <option key={c} value={c}>{competenciaBr(c)}</option>)}
              </select>
            </label>
            <span>Lido no PEC: <strong>{dataHora(l.gerado_em)}</strong></span>
            <span>Recebido: <strong>{dataHora(l.recebido_em)}</strong></span>
            <span>{ESTADO_AGENTE[p!.agente] ?? p!.agente}</span>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(170px, 1fr))", gap: 12, marginBottom: 12 }}>
            {[...TIPOS_ATEND, ...TIPOS_CAD].map(t => (
              <div key={t} style={{ ...card, marginBottom: 0 }}>
                <div style={{ fontSize: 12, color: "#6b7280" }}>{rot(t)}</div>
                <div style={{ fontSize: 24, fontWeight: 700 }}>{n(l.por_tipo?.[t])}</div>
              </div>
            ))}
          </div>

          {l.total === 0 && (
            <div style={{ ...card, display: "flex", gap: 8, fontSize: 14 }}>
              <Info size={18} color="#2563eb" style={{ flexShrink: 0, marginTop: 2 }} />
              <div>
                Nenhum registro nesta competência. No PEC, o que é registrado só aparece aqui depois do
                <strong> processamento dos relatórios</strong> do próprio PEC (feito automaticamente, em geral de madrugada)
                e da próxima leitura do agente.
              </div>
            </div>
          )}

          {l.por_equipe.length > 0 && (
            <div style={card}>
              <h2 style={{ fontSize: 16, color: "#1f2937", margin: "0 0 8px" }}>Produção por equipe</h2>
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                  <thead><tr>
                    <th style={th}>Equipe</th><th style={th}>INE</th>
                    {tiposEquipe.map(t => <th key={t} style={thN}>{rot(t)}</th>)}
                    <th style={thN}>Total</th>
                  </tr></thead>
                  <tbody>
                    {l.por_equipe.map(e => (
                      <tr key={`${e.ine}-${e.equipe}`}>
                        <td style={td}>{e.equipe || "Sem equipe"}</td><td style={td}>{e.ine || "—"}</td>
                        {tiposEquipe.map(t => <td key={t} style={tdN}>{n(e.por_tipo[t])}</td>)}
                        <td style={{ ...tdN, fontWeight: 600 }}>{n(e.quantidade)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {l.por_cbo.length > 0 && (
            <div style={card}>
              <h2 style={{ fontSize: 16, color: "#1f2937", margin: "0 0 8px" }}>Produção por profissional (CBO)</h2>
              <div style={{ overflowX: "auto" }}>
                <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                  <thead><tr>
                    <th style={th}>CBO</th><th style={th}>Ocupação</th>
                    {tiposEquipe.map(t => <th key={t} style={thN}>{rot(t)}</th>)}
                    <th style={thN}>Total</th>
                  </tr></thead>
                  <tbody>
                    {l.por_cbo.map(c => (
                      <tr key={`${c.cbo}-${c.ocupacao}`}>
                        <td style={td}>{c.cbo || "—"}</td><td style={td}>{c.ocupacao || "Não informado"}</td>
                        {tiposEquipe.map(t => <td key={t} style={tdN}>{n(c.por_tipo[t])}</td>)}
                        <td style={{ ...tdN, fontWeight: 600 }}>{n(c.quantidade)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div style={card}>
            <h2 style={{ fontSize: 16, color: "#1f2937", margin: "0 0 4px" }}>Inconsistências de cadastro</h2>
            <p style={{ fontSize: 13, color: "#6b7280", margin: "0 0 8px" }}>
              Foto atual do PEC de treinamento (não depende da competência). Contagem de fichas de cadastro ativas, não de pessoas.
            </p>
            {!cad && <div style={{ fontSize: 14 }}>A qualidade do cadastro ainda não foi lida.</div>}
            {cad && (
              <>
                {cad.cidadaos_pec && (
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 24, fontSize: 14, marginBottom: 12 }}>
                    <span>Cidadãos no PEC: <strong>{n(cad.cidadaos_pec.total)}</strong></span>
                    <span>Sem CNS: <strong>{n(cad.cidadaos_pec.sem_cns)}</strong></span>
                    <span>Sem equipe vinculada: <strong>{n(cad.cidadaos_pec.sem_equipe_vinculada)}</strong></span>
                    <span>Recusas de cadastro: <strong>{n(cad.recusas?.individual)}</strong> individuais ·{" "}
                      <strong>{n(cad.recusas?.domiciliar)}</strong> domiciliares</span>
                  </div>
                )}
                {cad.individual.length > 0 ? (
                  <div style={{ overflowX: "auto", marginBottom: 12 }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                      <thead><tr>
                        <th style={th}>Cadastro individual — equipe</th><th style={thN}>Fichas ativas</th>
                        <th style={thN}>Sem CNS</th><th style={thN}>Sem CNS e sem CPF</th><th style={thN}>Sem microárea</th>
                        <th style={thN}>Sem data de nascimento</th><th style={thN}>Sem equipe</th><th style={thN}>Atualizado há +24 meses</th>
                      </tr></thead>
                      <tbody>
                        {cad.individual.map(c => (
                          <tr key={`${c.ine}-${c.equipe}`}>
                            <td style={td}>{c.equipe || "Sem equipe"}</td><td style={tdN}>{n(c.total)}</td>
                            <Celula v={c.sem_cns} total={c.total} /><Celula v={c.sem_cns_e_sem_cpf} total={c.total} />
                            <Celula v={c.sem_microarea} total={c.total} /><Celula v={c.sem_data_nascimento} total={c.total} />
                            <Celula v={c.sem_equipe} total={c.total} /><Celula v={c.desatualizado_24m} total={c.total} />
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : <div style={{ fontSize: 14, marginBottom: 8 }}>Nenhuma ficha de cadastro individual processada.</div>}
                {cad.domiciliar.length > 0 ? (
                  <div style={{ overflowX: "auto" }}>
                    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
                      <thead><tr>
                        <th style={th}>Cadastro domiciliar — equipe</th><th style={thN}>Fichas ativas</th>
                        <th style={thN}>Sem microárea</th><th style={thN}>Sem equipe</th><th style={thN}>Atualizado há +24 meses</th>
                      </tr></thead>
                      <tbody>
                        {cad.domiciliar.map(c => (
                          <tr key={`${c.ine}-${c.equipe}`}>
                            <td style={td}>{c.equipe || "Sem equipe"}</td><td style={tdN}>{n(c.total)}</td>
                            <Celula v={c.sem_microarea} total={c.total} /><Celula v={c.sem_equipe} total={c.total} />
                            <Celula v={c.desatualizado_24m} total={c.total} />
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : <div style={{ fontSize: 14 }}>Nenhuma ficha de cadastro domiciliar processada.</div>}
              </>
            )}
          </div>

          {l.avisos.length > 0 && (
            <div style={{ ...card, fontSize: 13, color: "#92400e" }}>
              <strong>Avisos do agente:</strong>
              <ul style={{ margin: "4px 0 0 18px" }}>{l.avisos.map((a, i) => <li key={i}>{a}</li>)}</ul>
            </div>
          )}
          <div style={{ fontSize: 12, color: "#6b7280" }}>Fonte: {p!.fonte}</div>
        </>
      )}
    </div>
  );
}
