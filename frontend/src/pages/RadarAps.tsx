// src/pages/RadarAps.tsx — Radar APS: comparação entre municípios (dados reais: /api/radar-aps/*)
// Só dados públicos e agregados (SIAPS e IBGE). O índice é metodologia própria do ERSUS360, não nota do MS.
import { useMemo, useState, type CSSProperties, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Radar, RefreshCw } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import PageHeader from "../components/PageHeader";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";

type Cont = { otimo: number; bom: number; suficiente: number; regular: number };
type Mun = Cont & { ibge: string; nome: string; regiao_imediata: string | null; populacao: number | null;
  populacao_ano: number | null; avaliacoes: number; indice: number | null; posicao: number | null;
  posicao_uf: number | null; indice_anterior: number | null; posicao_uf_anterior: number | null; do_usuario: boolean };
type Op = { id: string; nome: string };
type Ranking = { uf: string; recortes: Op[]; portes: Op[]; quadrimestres: Op[]; quadrimestre: string | null;
  quadrimestre_anterior: string | null; regioes: string[]; municipios: Mun[]; total_uf: number; avaliados_uf: number;
  mediana: number | null; situacao_dado: string; ultima_atualizacao: string | null; ultima_tentativa_falhou: boolean };
type Hist = { quadrimestre: string; nome: string; recortes: Record<string, Cont & { indice: number | null;
  posicao_uf: number | null; avaliados_uf: number; mediana_uf: number | null; avaliacoes: number }> };
type Ind = Cont & { co: number; nome: string; equipe: string };
type Detalhe = { ibge: string; nome: string; populacao: number | null; populacao_ano: number | null;
  historico: Hist[]; quadrimestre: string | null; indicadores: Ind[]; dimensoes: Ind[] };
type Metodo = { versao: string; nome: string; aviso: string; passos: string[]; limites: string[];
  escalas: { componente: string; equipe: string; pontos: Cont; valores: Cont; norma: string }[];
  fontes: { nome: string; url: string }[] };
type Geo = { features: { properties: { codarea: string }; geometry: { type: string; coordinates: any } }[] };

const C = { navy: "#0f2a4a", azul: "#257de0", borda: "#e2e8f0", muted: "#5b6b80", grade: "#e7e7e7", linha: "#f1f6fd" };
const CLASSES = [["otimo", "Ótimo"], ["bom", "Bom"], ["suficiente", "Suficiente"], ["regular", "Regular"]] as const;
// escala sequencial (um só tom) com faixas fixas: a cor não muda de sentido ao trocar o filtro
const FAIXAS: [number, string, string][] = [[90, "#0f4a96", "90 ou mais"], [80, "#257de0", "80 a 89,9"],
  [70, "#519ced", "70 a 79,9"], [60, "#84b9f3", "60 a 69,9"], [0, "#cce3fd", "Menos de 60"]];
const SEM_DADO = "#d4d4d4";
const corDe = (v: number | null | undefined) => v == null ? SEM_DADO : FAIXAS.find(f => v >= f[0])![1];
const n1 = (v: number | null | undefined) => v == null ? "—" : v.toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const inteiro = (v: number | null | undefined) => v == null ? "—" : v.toLocaleString("pt-BR");
const curto = (q: string) => `${q.slice(5)}º/${q.slice(0, 4)}`;
const erroDe = (e: any) => e?.response?.data?.detail || "Não foi possível concluir. Tente novamente.";

export default function RadarAps() {
  const { ibge } = useMunicipioAtivo();
  const qc = useQueryClient();
  const [quad, setQuad] = useState("");
  const [recorte, setRecorte] = useState("geral");
  const [porte, setPorte] = useState("");
  const [regiao, setRegiao] = useState("");
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const [metodo, setMetodo] = useState(false);

  const params = { recorte, ...(quad && { quadrimestre: quad }), ...(porte && { porte }), ...(regiao && { regiao }) };
  const rk = useQuery<Ranking>({ queryKey: ["radar-aps", params], placeholderData: p => p,
    queryFn: () => api.get("/api/radar-aps/ranking", { params }).then(r => r.data) });
  const temDado = rk.data?.situacao_dado === "oficial_publicado";
  const malha = useQuery<Geo>({ queryKey: ["radar-aps-malha"], enabled: temDado, retry: false, staleTime: Infinity,
    queryFn: () => api.get("/api/radar-aps/malha").then(r => r.data) });
  const noRanking = rk.data?.municipios.find(m => m.do_usuario);
  const sel = escolhido ?? (ibge || null);
  const det = useQuery<Detalhe>({ queryKey: ["radar-aps-mun", sel], enabled: temDado && !!sel, retry: false,
    queryFn: () => api.get(`/api/radar-aps/municipio/${sel}`).then(r => r.data) });
  const sinc = useMutation({ mutationFn: () => api.post("/api/radar-aps/sincronizar").then(r => r.data),
    onSuccess: () => { ["radar-aps", "radar-aps-mun", "radar-aps-malha"].forEach(k => qc.invalidateQueries({ queryKey: [k] })); } });

  const d = rk.data;
  const nomeRecorte = d?.recortes.find(r => r.id === recorte)?.nome ?? "Geral";
  const filtrado = !!(porte || regiao);

  return (
    <div>
      <PageHeader title="Radar APS" Icon={Radar}
        subtitle="Comparação dos municípios do Amazonas pelos resultados públicos da Atenção Primária"
        actions={<button style={botao} onClick={() => sinc.mutate()} disabled={sinc.isPending}>
          <RefreshCw size={14} /> {sinc.isPending ? "Atualizando…" : "Atualizar dados"}</button>} />
      <div style={{ padding: 24, maxWidth: 1320, margin: "0 auto" }}>
        <p style={{ margin: "0 0 14px", fontSize: 13.5, color: C.muted }}>
          Índice próprio do ERSUS360, de 0 a 100, calculado com as classificações publicadas no SIAPS.
          Não é nota nem ranking do Ministério da Saúde.{" "}
          <button style={linkBtn} onClick={() => setMetodo(v => !v)} aria-expanded={metodo}>
            {metodo ? "Fechar o cálculo" : "Como é calculado"}</button>
        </p>
        {metodo && <Metodologia />}
        {sinc.isError && <Aviso>{erroDe(sinc.error)}</Aviso>}
        {sinc.isSuccess && <Aviso ok>Dados atualizados.</Aviso>}
        {d?.ultima_tentativa_falhou && !sinc.isError &&
          <Aviso>A última atualização automática falhou. Os dados abaixo são da última coleta concluída.</Aviso>}

        {rk.isLoading && <p style={{ color: C.muted }}>Carregando o ranking…</p>}
        {rk.isError && <Aviso>{erroDe(rk.error)}</Aviso>}
        {d && !temDado && <Cartao><b>O Radar ainda não tem dados.</b>
          <p style={{ margin: "6px 0 0", color: C.muted }}>Use "Atualizar dados" para buscar os resultados públicos do SIAPS e do IBGE.</p></Cartao>}

        {d && temDado && <>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 16 }}>
            <Filtro rotulo="Quadrimestre" valor={d.quadrimestre ?? ""} onChange={setQuad} opcoes={d.quadrimestres} />
            <Filtro rotulo="Componente" valor={recorte} onChange={setRecorte} opcoes={d.recortes} />
            <Filtro rotulo="População" valor={porte} onChange={setPorte} opcoes={[{ id: "", nome: "Todas" }, ...d.portes]} />
            <Filtro rotulo="Região imediata (IBGE)" valor={regiao} onChange={setRegiao}
              opcoes={[{ id: "", nome: "Todas" }, ...d.regioes.map(r => ({ id: r, nome: r }))]} />
          </div>

          <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))", marginBottom: 16 }}>
            {noRanking && <>
              <Numero rotulo={`Posição de ${noRanking.nome} no Amazonas`}
                valor={noRanking.posicao_uf ? `${noRanking.posicao_uf}º` : "—"}
                nota={`entre ${d.avaliados_uf} municípios avaliados${noRanking.posicao_uf_anterior && d.quadrimestre_anterior
                  ? `; era ${noRanking.posicao_uf_anterior}º no ${curto(d.quadrimestre_anterior)}` : ""}`} />
              <Numero rotulo={`Índice de ${noRanking.nome}`} valor={n1(noRanking.indice)}
                nota={noRanking.indice_anterior != null && d.quadrimestre_anterior
                  ? `${n1(noRanking.indice_anterior)} no ${curto(d.quadrimestre_anterior)}` : "sem quadrimestre anterior"} />
            </>}
            <Numero rotulo={filtrado ? "Mediana do grupo filtrado" : "Mediana do Amazonas"} valor={n1(d.mediana)}
              nota="metade dos municípios está acima" />
          </div>

          <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,440px),1fr))", alignItems: "start" }}>
            <Cartao titulo={`Ranking: ${nomeRecorte}`}>
              <Tabela linhas={d.municipios} sel={sel} aoEscolher={setEscolhido} filtrado={filtrado} />
            </Cartao>
            <div style={{ display: "grid", gap: 16, minWidth: 0 }}>
              <Cartao titulo="Mapa do índice">
                {malha.data ? <Mapa geo={malha.data} linhas={d.municipios} sel={sel} aoEscolher={setEscolhido} />
                  : <p style={{ color: C.muted, margin: 0 }}>{malha.isLoading ? "Carregando o mapa…" : "Mapa do IBGE indisponível no momento."}</p>}
              </Cartao>
              {det.data && <Evolucao det={det.data} recorte={recorte} nomeRecorte={nomeRecorte} />}
            </div>
          </div>
          {det.data && <Indicadores det={det.data} />}
          <p style={{ fontSize: 12, color: C.muted, marginTop: 14 }}>
            Fontes: SIAPS, relatórios públicos, e IBGE.
            {d.ultima_atualizacao && ` Atualizado em ${new Date(d.ultima_atualizacao).toLocaleString("pt-BR")}.`}
          </p>
        </>}
      </div>
    </div>
  );
}

function Tabela({ linhas, sel, aoEscolher, filtrado }: { linhas: Mun[]; sel: string | null; aoEscolher: (i: string) => void; filtrado: boolean }) {
  if (!linhas.length) return <p style={{ color: C.muted, margin: 0 }}>Nenhum município com esses filtros.</p>;
  return (
    <div style={{ maxHeight: 760, overflow: "auto" }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" }}>
        <thead><tr>
          <th style={thFixo}>Posição</th><th style={thFixo}>Município</th>
          <th style={{ ...thFixo, textAlign: "right" }}>Índice</th>
          <th style={{ ...thFixo, textAlign: "right" }}>Anterior</th>
          <th style={{ ...thFixo, textAlign: "right" }}>Avaliações</th>
        </tr></thead>
        <tbody>{linhas.map(m => (
          <tr key={m.ibge} style={{ borderTop: `1px solid ${C.borda}`, background: m.ibge === sel ? C.linha : undefined }}>
            <td style={td}>{m.posicao ? `${m.posicao}º` : "—"}
              {filtrado && m.posicao_uf && <span style={{ color: C.muted, fontSize: 12 }}> ({m.posicao_uf}º no AM)</span>}</td>
            <td style={td}><button style={{ ...linkBtn, fontWeight: m.do_usuario ? 700 : 500, textAlign: "left" }}
              onClick={() => aoEscolher(m.ibge)}>{m.nome}</button></td>
            <td style={{ ...td, textAlign: "right", fontWeight: 600 }}>{n1(m.indice)}</td>
            <td style={{ ...td, textAlign: "right", color: C.muted }}>{n1(m.indice_anterior)}</td>
            <td style={{ ...td, textAlign: "right", color: C.muted }}>{m.avaliacoes}</td>
          </tr>))}</tbody>
      </table>
    </div>
  );
}

function Mapa({ geo, linhas, sel, aoEscolher }: { geo: Geo; linhas: Mun[]; sel: string | null; aoEscolher: (i: string) => void }) {
  const [dica, setDica] = useState<{ x: number; y: number; m?: Mun } | null>(null);
  const por = useMemo(() => new Map(linhas.map(m => [m.ibge, m])), [linhas]);
  const { formas, w, h } = useMemo(() => {
    const polis = (g: any): number[][][] => g.type === "Polygon" ? g.coordinates : g.coordinates.flat();
    let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
    geo.features.forEach(f => polis(f.geometry).forEach(a => a.forEach(([x, y]) => {
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); })));
    const k = 600 / (x1 - x0);
    return { w: 600, h: (y1 - y0) * k, formas: geo.features.map(f => ({ id: String(f.properties.codarea),
      d: polis(f.geometry).map(a => "M" + a.map(([x, y]) => `${((x - x0) * k).toFixed(1)},${((y1 - y) * k).toFixed(1)}`).join("L") + "Z").join("") })) };
  }, [geo]);
  const ordem = [...formas].sort((a, b) => Number(a.id === sel) - Number(b.id === sel));
  return (
    <div style={{ position: "relative" }} onMouseLeave={() => setDica(null)}>
      <svg viewBox={`-2 -2 ${w + 4} ${h + 4}`} style={{ width: "100%", height: "auto", display: "block" }} role="img"
        aria-label="Mapa do Amazonas com o índice de cada município. Os valores estão na tabela do ranking.">
        {ordem.map(f => {
          const m = por.get(f.id);
          return <path key={f.id} d={f.d} fill={m ? corDe(m.indice) : "#f3f4f6"} stroke={f.id === sel ? "#191919" : "#fff"}
            strokeWidth={f.id === sel ? 2 : 1} style={{ cursor: m ? "pointer" : "default" }}
            onClick={() => m && aoEscolher(f.id)}
            onMouseMove={e => { const r = e.currentTarget.ownerSVGElement!.getBoundingClientRect();
              setDica({ x: e.clientX - r.left, y: e.clientY - r.top, m }); }} />;
        })}
      </svg>
      {dica?.m && <div style={{ position: "absolute", left: Math.min(dica.x + 12, 320), top: dica.y + 12, pointerEvents: "none",
        ...dicaBox }}><b>{dica.m.nome}</b><br />Índice {n1(dica.m.indice)}{dica.m.posicao_uf ? `, ${dica.m.posicao_uf}º no AM` : ""}</div>}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", fontSize: 12, color: C.muted, marginTop: 10 }}>
        {[...FAIXAS.map(f => [f[1], f[2]]), [SEM_DADO, "Sem avaliação"]].map(([cor, r]) =>
          <span key={r} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
            <i style={{ width: 12, height: 12, borderRadius: 3, background: cor }} />{r}</span>)}
      </div>
    </div>
  );
}

function Evolucao({ det, recorte, nomeRecorte }: { det: Detalhe; recorte: string; nomeRecorte: string }) {
  const dados = det.historico.map(h => ({ q: curto(h.quadrimestre), nome: h.nome, v: h.recortes[recorte].indice,
    med: h.recortes[recorte].mediana_uf, pos: h.recortes[recorte].posicao_uf, tot: h.recortes[recorte].avaliados_uf }));
  return (
    <Cartao titulo={`${det.nome}: evolução em ${nomeRecorte}`}>
      <div style={{ display: "flex", gap: 16, fontSize: 12, color: C.muted, marginBottom: 6 }}>
        <span><i style={traco(C.azul)} />{det.nome}</span><span><i style={traco("#8a8a8a")} />Mediana do Amazonas</span>
      </div>
      <ResponsiveContainer width="100%" height={210}>
        <LineChart data={dados} margin={{ top: 8, right: 16, left: -18, bottom: 0 }}>
          <CartesianGrid stroke={C.grade} vertical={false} />
          <XAxis dataKey="q" tick={{ fontSize: 12, fill: "#666" }} tickLine={false} axisLine={{ stroke: "#c2c2c2" }} />
          <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tick={{ fontSize: 12, fill: "#666" }} tickLine={false} axisLine={false} />
          <Tooltip content={({ active, payload }) => active && payload?.length ? (
            <div style={dicaBox}><b>{payload[0].payload.nome}</b><br />{det.nome}: {n1(payload[0].payload.v)}<br />
              Mediana: {n1(payload[0].payload.med)}</div>) : null} />
          <Line dataKey="med" stroke="#8a8a8a" strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line dataKey="v" stroke={C.azul} strokeWidth={2} dot={{ r: 4, fill: C.azul, stroke: "#fff", strokeWidth: 2 }} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
      <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13, fontVariantNumeric: "tabular-nums" }}>
        <thead><tr><th style={th}>Quadrimestre</th><th style={thD}>Índice</th><th style={thD}>Mediana</th><th style={thD}>Posição</th></tr></thead>
        <tbody>{dados.map(x => <tr key={x.q} style={{ borderTop: `1px solid ${C.borda}` }}>
          <td style={td}>{x.nome}</td><td style={tdD}>{n1(x.v)}</td><td style={tdD}>{n1(x.med)}</td>
          <td style={tdD}>{x.pos ? `${x.pos}º de ${x.tot}` : "—"}</td></tr>)}</tbody>
      </table></div>
    </Cartao>
  );
}

function Indicadores({ det }: { det: Detalhe }) {
  const linhas = [...det.dimensoes, ...det.indicadores];
  if (!linhas.length) return null;
  return (
    <div style={{ marginTop: 16 }}><Cartao titulo={`${det.nome}: equipes por classificação em cada indicador, ${curto(det.quadrimestre!)}`}>
      <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" }}>
        <thead><tr><th style={th}>Indicador</th><th style={th}>Equipe</th>{CLASSES.map(c => <th key={c[0]} style={thD}>{c[1]}</th>)}</tr></thead>
        <tbody>{linhas.map(i => <tr key={`${i.co}-${i.equipe}`} style={{ borderTop: `1px solid ${C.borda}` }}>
          <td style={td}>{i.nome}</td><td style={td}>{i.equipe}</td>
          {CLASSES.map(c => <td key={c[0]} style={{ ...tdD, fontWeight: c[0] === "regular" && i.regular ? 700 : 400,
            color: i[c[0]] ? "#191919" : "#9aa5b1" }}>{i[c[0]]}</td>)}</tr>)}</tbody>
      </table></div>
      <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>Contagens oficiais do SIAPS. A área pública não informa qual equipe está em cada faixa.</p>
    </Cartao></div>
  );
}

function Metodologia() {
  const q = useQuery<Metodo>({ queryKey: ["radar-aps-metodo"], queryFn: () => api.get("/api/radar-aps/metodologia").then(r => r.data) });
  if (!q.data) return null;
  const m = q.data;
  return (
    <div style={{ marginBottom: 16 }}><Cartao titulo={`${m.nome}, versão ${m.versao}`}>
      <p style={{ margin: "0 0 10px", fontSize: 13.5 }}>{m.aviso}</p>
      <ol style={lista}>{m.passos.map(p => <li key={p}>{p}</li>)}</ol>
      <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13, fontVariantNumeric: "tabular-nums", margin: "12px 0" }}>
        <thead><tr><th style={th}>Componente</th><th style={th}>Equipe</th>{CLASSES.map(c => <th key={c[0]} style={thD}>{c[1]}</th>)}<th style={th}>Tabela de origem</th></tr></thead>
        <tbody>{m.escalas.map(e => <tr key={e.componente + e.equipe} style={{ borderTop: `1px solid ${C.borda}` }}>
          <td style={td}>{e.componente}</td><td style={td}>{e.equipe}</td>
          {CLASSES.map(c => <td key={c[0]} style={tdD}>{inteiro(e.pontos[c[0]])}</td>)}<td style={{ ...td, color: C.muted }}>{e.norma}</td></tr>)}</tbody>
      </table></div>
      <b style={{ fontSize: 13.5 }}>Cuidados na leitura</b>
      <ul style={lista}>{m.limites.map(p => <li key={p}>{p}</li>)}</ul>
      <p style={{ margin: "10px 0 0", fontSize: 13 }}>Fontes: {m.fontes.map((f, i) => <span key={f.url}>{i > 0 && "; "}
        <a href={f.url} target="_blank" rel="noreferrer">{f.nome}</a></span>)}</p>
    </Cartao></div>
  );
}

function Filtro({ rotulo, valor, onChange, opcoes }: { rotulo: string; valor: string; onChange: (v: string) => void; opcoes: Op[] }) {
  return <label style={{ fontSize: 12.5, color: C.muted, display: "grid", gap: 4, maxWidth: "100%" }}>{rotulo}
    <select value={valor} onChange={e => onChange(e.target.value)} style={{ padding: "8px 10px", border: `1px solid #c5d0dc`,
      borderRadius: 8, fontSize: 14, background: "#fff", color: "#191919", maxWidth: "100%" }}>
      {opcoes.map(o => <option key={o.id} value={o.id}>{o.nome}</option>)}</select></label>;
}
function Numero({ rotulo, valor, nota }: { rotulo: string; valor: string; nota: string }) {
  return <div style={cartao}><div style={{ fontSize: 12.5, color: C.muted }}>{rotulo}</div>
    <div style={{ fontSize: 28, fontWeight: 700, color: C.navy, lineHeight: 1.3 }}>{valor}</div>
    <div style={{ fontSize: 12.5, color: C.muted }}>{nota}</div></div>;
}
function Cartao({ titulo, children }: { titulo?: string; children: ReactNode }) {
  return <section style={cartao}>{titulo && <h2 style={{ margin: "0 0 12px", fontSize: 15, color: C.navy }}>{titulo}</h2>}{children}</section>;
}
function Aviso({ children, ok }: { children: ReactNode; ok?: boolean }) {
  return <div role="status" style={{ padding: "10px 14px", borderRadius: 8, marginBottom: 14, fontSize: 13.5,
    background: ok ? "#e7f6ea" : "#fef3c7", color: ok ? "#006c10" : "#7c4a03" }}>{children}</div>;
}

const cartao: CSSProperties = { background: "#fff", border: `1px solid ${C.borda}`, borderRadius: 10, padding: 16, minWidth: 0 };
const th: CSSProperties = { padding: "8px 10px", fontSize: 12, fontWeight: 600, color: C.muted, textAlign: "left" };
const thD: CSSProperties = { ...th, textAlign: "right" };
const thFixo: CSSProperties = { ...th, position: "sticky", top: 0, background: "#fff", boxShadow: `0 1px 0 ${C.borda}` };
const td: CSSProperties = { padding: "8px 10px" };
const tdD: CSSProperties = { ...td, textAlign: "right" };
const lista: CSSProperties = { margin: "4px 0 0", paddingLeft: 20, fontSize: 13.5, lineHeight: 1.7 };
const dicaBox: CSSProperties = { background: "#fff", border: `1px solid ${C.borda}`, borderRadius: 8, padding: "8px 10px",
  fontSize: 12.5, color: "#191919", boxShadow: "0 4px 14px rgba(15,42,74,.15)" };
const linkBtn: CSSProperties = { background: "none", border: "none", padding: 0, color: "#1757ac", cursor: "pointer", font: "inherit", textDecoration: "underline", textUnderlineOffset: 2 };
const botao: CSSProperties = { display: "inline-flex", alignItems: "center", gap: 6, background: "#1d4ed8", color: "#fff", border: "none",
  borderRadius: 8, padding: "9px 14px", fontSize: 13, fontWeight: 600, cursor: "pointer" };
const traco = (cor: string): CSSProperties => ({ display: "inline-block", width: 16, height: 2, background: cor, marginRight: 6, verticalAlign: 4 });
