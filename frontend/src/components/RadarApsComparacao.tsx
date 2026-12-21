// src/components/RadarApsComparacao.tsx — Radar APS: ranking, mapa e histórico dos municípios
// Só dados públicos e agregados (SIAPS e IBGE). O índice é metodologia própria do ERSUS360, não nota do MS.
// A mesma tela serve à área restrita (/api/radar-aps) e à página pública sem login (/api/publico/radar-aps).
import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, RefreshCw } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../lib/api";
import { type Foco } from "./RadarApsEscolha";
import { EntreEstados, TodosMunicipios } from "./RadarApsNacional";
import { Aviso, C, CLASSES, Cartao, Filtro, Numero, botao, curto, dicaBox, erroDe, inteiro, linkBtn, lista, n1, td, tdD, th,
  thD, thFixo, traco, type Op } from "./radarApsUi";

type Cont = { otimo: number; bom: number; suficiente: number; regular: number };
type Mun = Cont & { ibge: string; nome: string; regiao_imediata: string | null; populacao: number | null;
  populacao_ano: number | null; avaliacoes: number; indice: number | null; posicao: number | null;
  posicao_uf: number | null; indice_anterior: number | null; posicao_uf_anterior: number | null; do_usuario: boolean };
type Ranking = { uf: string; uf_nome: string; ufs: Op[]; recortes: Op[]; portes: Op[]; quadrimestres: Op[]; quadrimestre: string | null;
  quadrimestre_anterior: string | null; regioes: string[]; macros: Op[]; regioes_saude: (Op & { macro: string })[]; municipios: Mun[]; total_uf: number; avaliados_uf: number;
  mediana: number | null; situacao_dado: string; ultima_atualizacao: string | null; ultima_tentativa_falhou: boolean };
type Hist = { quadrimestre: string; nome: string; recortes: Record<string, Cont & { indice: number | null;
  posicao_uf: number | null; avaliados_uf: number; mediana_uf: number | null; avaliacoes: number }> };
type Ind = Cont & { co: number; nome: string; equipe: string };
export type Detalhe = { ibge: string; nome: string; regiao_saude: string | null; macrorregiao: string | null; populacao: number | null; populacao_ano: number | null;
  historico: Hist[]; quadrimestre: string | null; indicadores: Ind[]; dimensoes: Ind[] };
type Metodo = { versao: string; nome: string; aviso: string; passos: string[]; limites: string[];
  escalas: { componente: string; equipe: string; pontos: Cont; valores: Cont; norma: string }[];
  fontes: { nome: string; url: string }[] };
type Geo = { features: { properties: { codarea: string }; geometry: { type: string; coordinates: any } }[] };

// escala sequencial (um só tom) com faixas fixas: a cor não muda de sentido ao trocar o filtro
const FAIXAS: [number, string, string][] = [[90, "#0f4a96", "90 ou mais"], [80, "#257de0", "80 a 89,9"],
  [70, "#519ced", "70 a 79,9"], [60, "#84b9f3", "60 a 69,9"], [0, "#cce3fd", "Menos de 60"]];
const SEM_DADO = "#d4d4d4";
const corDe = (v: number | null | undefined) => v == null ? SEM_DADO : FAIXAS.find(f => v >= f[0])![1];

/** `ibge` = município da sessão (área restrita). Sem ele, é a página pública: só leitura.
 *  `foco` = município escolhido na tela para destacar; sem escolha, nenhum vem destacado.
 *  `analisar` = clicar no nome torna o município o "Município analisado" do Radar (área restrita);
 *  `abrirAnalise` = leva à análise completa (raio-x) do município analisado. */
export function Comparacao({ ibge, foco, analisar, abrirAnalise }: { ibge?: string; foco?: Foco;
  analisar?: (ibge: string) => void; abrirAnalise?: () => void }) {
  const base = ibge ? "/api/radar-aps" : "/api/publico/radar-aps";
  const qc = useQueryClient();
  const [uf, setUf] = useState(foco?.uf ?? "");
  const [quad, setQuad] = useState("");
  const [recorte, setRecorte] = useState("geral");
  const [porte, setPorte] = useState("");
  const [regiao, setRegiao] = useState("");
  const [macro, setMacro] = useState("");
  const [saude, setSaude] = useState("");
  const [visao, setVisao] = useState<"estado" | "estados" | "todos">("estado");
  const [escolhido, setEscolhido] = useState<string | null>(null);
  const [metodo, setMetodo] = useState(false);

  const params = { recorte, ...(uf && { uf }), ...(quad && { quadrimestre: quad }), ...(porte && { porte }), ...(regiao && { regiao }),
    ...(macro && { macro }), ...(saude && { regiao_saude: saude }), ...(foco && { municipio: foco.ibge }) };
  const rk = useQuery<Ranking>({ queryKey: ["radar-aps", base, params], placeholderData: p => p,
    queryFn: () => api.get(`${base}/ranking`, { params }).then(r => r.data) });
  const temDado = rk.data?.situacao_dado === "oficial_publicado";
  const malha = useQuery<Geo>({ queryKey: ["radar-aps-malha", base, rk.data?.uf], enabled: temDado, retry: false, staleTime: Infinity,
    queryFn: () => api.get(`${base}/malha`, { params: { uf: rk.data!.uf } }).then(r => r.data) });
  const noRanking = rk.data?.municipios.find(m => m.do_usuario);
  const sel = escolhido ?? (noRanking ? noRanking.ibge : rk.data?.municipios[0]?.ibge ?? null);
  const det = useQuery<Detalhe>({ queryKey: ["radar-aps-mun", base, sel], enabled: temDado && !!sel, retry: false,
    queryFn: () => api.get(`${base}/municipio/${sel}`).then(r => r.data) });
  const sinc = useMutation({ mutationFn: () => api.post("/api/radar-aps/sincronizar", null, { params: { uf: rk.data?.uf } }).then(r => r.data),
    onSuccess: () => { ["radar-aps", "radar-aps-mun", "radar-aps-malha"].forEach(k => qc.invalidateQueries({ queryKey: [k] })); } });

  const d = rk.data;
  const nomeRecorte = d?.recortes.find(r => r.id === recorte)?.nome ?? "Geral";
  const filtrado = !!(porte || regiao || macro || saude);
  const irPara = (novaUf: string, municipio: string | null = null) => {
    setUf(novaUf); setQuad(""); setRegiao(""); setMacro(""); setSaude(""); setEscolhido(municipio); setVisao("estado"); };
  const comuns = d && { base, recortes: d.recortes, portes: d.portes, recorte, aoRecorte: setRecorte, foco };
  // trocou o município escolhido: abre o estado dele, sem filtros
  const [ultimoFoco, setUltimoFoco] = useState(foco?.ibge);
  // (no mesmo estado, só destaca o município e mantém os filtros da tela)
  if (foco?.ibge !== ultimoFoco) {
    setUltimoFoco(foco?.ibge);
    if (foco && rk.data?.uf === foco.uf) setEscolhido(foco.ibge); else if (foco) irPara(foco.uf); else setEscolhido(null);
  }
  // leva a tela até a ficha só depois que ela carregou (antes disso a página ainda muda de altura)
  const [rolarPara, setRolarPara] = useState<string | null>(null);
  const verFicha = (i: string) => { setEscolhido(i); analisar?.(i); setRolarPara(i); };
  const fichaPronta = det.data?.ibge === rolarPara && (!analisar || foco?.ibge === rolarPara);
  useEffect(() => {
    if (!fichaPronta) return;
    setTimeout(() => document.getElementById("radar-ficha")?.scrollIntoView({ behavior: "smooth", block: "start" }), 150);
    setRolarPara(null);
  }, [fichaPronta]);

  return (
    <>
        <div style={{ display: "flex", gap: 16, alignItems: "flex-start", justifyContent: "space-between", flexWrap: "wrap", marginBottom: 14 }}>
        <p style={{ margin: 0, fontSize: 13.5, color: C.muted, flex: "1 1 360px" }}>
          Índice próprio do ERSUS360, de 0 a 100, calculado com as classificações publicadas no SIAPS.
          Não é nota nem ranking do Ministério da Saúde.{" "}
          <button style={linkBtn} onClick={() => setMetodo(v => !v)} aria-expanded={metodo}>
            {metodo ? "Fechar o cálculo" : "Como é calculado"}</button>
        </p>
        {ibge && visao === "estado" && <button style={botao} onClick={() => sinc.mutate()} disabled={sinc.isPending}>
          <RefreshCw size={14} /> {sinc.isPending ? "Atualizando…" : "Atualizar dados"}</button>}
        </div>
        {metodo && <Metodologia base={base} />}
        {sinc.isError && <Aviso>{erroDe(sinc.error)}</Aviso>}
        {sinc.isSuccess && <Aviso ok>Dados atualizados.</Aviso>}
        {d?.ultima_tentativa_falhou && !sinc.isError &&
          <Aviso>A última atualização automática falhou. Os dados abaixo são da última coleta concluída.</Aviso>}

        {rk.isLoading && <p style={{ color: C.muted }}>Carregando o ranking…</p>}
        {rk.isError && (!ibge && (rk.error as any)?.response?.status === 404
          ? <Cartao>Esta página ainda não está aberta ao público.</Cartao> : <Aviso>{erroDe(rk.error)}</Aviso>)}
        {d && !temDado && <Cartao><b>O Radar ainda não tem dados.</b>
          <p style={{ margin: "6px 0 0", color: C.muted }}>{ibge ? 'Use "Atualizar dados" para buscar os resultados públicos do SIAPS e do IBGE.' : "Volte mais tarde."}</p></Cartao>}

        {d && temDado && d.ufs.length > 1 && <div role="group" aria-label="O que comparar" style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
          {([["estado", "Municípios do estado"], ["estados", "Entre estados"], ["todos", "Todos os municípios"]] as const).map(([id, nome]) =>
            <button key={id} aria-pressed={visao === id} onClick={() => setVisao(id)} style={{ padding: "8px 14px", borderRadius: 8, fontSize: 14, fontWeight: 600, cursor: "pointer",
              border: `1px solid ${visao === id ? C.azul : C.borda}`, background: visao === id ? C.linha : "#fff", color: visao === id ? C.azul : "#191919" }}>{nome}</button>)}</div>}
        {comuns && temDado && visao === "estados" && <EntreEstados {...comuns} aoAbrir={u => irPara(u)} />}
        {comuns && temDado && visao === "todos" && <TodosMunicipios {...comuns} aoAbrir={irPara} />}

        {d && temDado && visao === "estado" && <>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 16 }}>
            {d.ufs.length > 1 && <Filtro rotulo="Estado" valor={d.uf} opcoes={d.ufs}
              onChange={v => irPara(v)} />}
            <Filtro rotulo="Quadrimestre" valor={d.quadrimestre ?? ""} onChange={setQuad} opcoes={d.quadrimestres} />
            <Filtro rotulo="Componente" valor={recorte} onChange={setRecorte} opcoes={d.recortes} />
            <Filtro rotulo="População" valor={porte} onChange={setPorte} opcoes={[{ id: "", nome: "Todas" }, ...d.portes]} />
            {d.macros.length > 1 && <Filtro rotulo="Macrorregião de saúde" valor={macro} onChange={v => { setMacro(v); setSaude(""); }}
              opcoes={[{ id: "", nome: "Todas" }, ...d.macros]} />}
            {d.regioes_saude.length > 0 && <Filtro rotulo="Região de saúde" valor={saude} onChange={setSaude}
              opcoes={[{ id: "", nome: "Todas" }, ...d.regioes_saude.filter(r => !macro || r.macro === macro)]} />}
            <Filtro rotulo="Região imediata (IBGE)" valor={regiao} onChange={setRegiao}
              opcoes={[{ id: "", nome: "Todas" }, ...d.regioes.map(r => ({ id: r, nome: r }))]} />
          </div>

          <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))", marginBottom: 16 }}>
            {noRanking && <>
              <Numero rotulo={`Posição de ${noRanking.nome} no estado (${d.uf})`}
                valor={noRanking.posicao_uf ? `${noRanking.posicao_uf}º` : "—"}
                nota={`entre ${d.avaliados_uf} municípios avaliados${noRanking.posicao_uf_anterior && d.quadrimestre_anterior
                  ? `; era ${noRanking.posicao_uf_anterior}º no ${curto(d.quadrimestre_anterior)}` : ""}`} />
              <Numero rotulo={`Índice de ${noRanking.nome}`} valor={n1(noRanking.indice)}
                nota={noRanking.indice_anterior != null && d.quadrimestre_anterior
                  ? `${n1(noRanking.indice_anterior)} no ${curto(d.quadrimestre_anterior)}` : "sem quadrimestre anterior"} />
            </>}
            <Numero rotulo={filtrado ? "Mediana do grupo filtrado" : `Mediana do estado (${d.uf})`} valor={n1(d.mediana)}
              nota="metade dos municípios está acima" />
          </div>

          <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,440px),1fr))", alignItems: "start" }}>
            <Cartao titulo={`Ranking: ${nomeRecorte}`}>
              <div style={{ display: "flex", gap: 12, alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", margin: "-4px 0 8px" }}>
                <span style={{ fontSize: 12.5, color: C.muted }}>
                  {d.municipios.length} município{d.municipios.length === 1 ? "" : "s"}{filtrado ? " no filtro" : ` de ${d.total_uf} do ${d.uf}`}.
                  {" "}Clique no nome para ver a ficha do município.</span>
                <button style={{ ...linkBtn, display: "inline-flex", alignItems: "center", gap: 4 }}
                  onClick={() => baixarLista(d, nomeRecorte)}><Download size={14} /> Baixar lista (CSV)</button>
              </div>
              <Tabela uf={d.uf} linhas={d.municipios} sel={sel} filtrado={filtrado}
                aoEscolher={verFicha} />
            </Cartao>
            <div style={{ display: "grid", gap: 16, minWidth: 0 }}>
              <Cartao titulo="Mapa do índice">
                {malha.data ? <Mapa uf={d.uf} nome={d.uf_nome} geo={malha.data} linhas={d.municipios} sel={sel} aoEscolher={verFicha} />
                  : <p style={{ color: C.muted, margin: 0 }}>{malha.isLoading ? "Carregando o mapa…" : "Mapa do IBGE indisponível no momento."}</p>}
              </Cartao>
              <div id="radar-ficha" style={{ scrollMarginTop: 90 }} />
              {det.data && abrirAnalise && foco?.ibge === det.data.ibge && <Cartao>
                <div style={{ display: "flex", gap: 12, alignItems: "center", justifyContent: "space-between", flexWrap: "wrap" }}>
                  <span style={{ fontSize: 14 }}>Ficha de <b>{det.data.nome}</b>: evolução e indicadores abaixo.</span>
                  <button style={botao} onClick={abrirAnalise}>Ver análise completa</button>
                </div></Cartao>}
              {det.data && <Evolucao det={det.data} recorte={recorte} nomeRecorte={nomeRecorte} />}
            </div>
          </div>
          {det.data && <Indicadores det={det.data} />}
          <p style={{ fontSize: 12, color: C.muted, marginTop: 14 }}>
            Fontes: SIAPS, relatórios públicos, Portal de Dados Abertos do SUS e IBGE.
            {d.ultima_atualizacao && ` Atualizado em ${new Date(d.ultima_atualizacao).toLocaleString("pt-BR")}.`}
          </p>
        </>}
    </>
  );
}

/** Lista do ranking como está na tela (estado, quadrimestre, componente e filtros), em CSV para planilha. */
function baixarLista(d: Ranking, nomeRecorte: string) {
  const cel = (v: unknown) => { const t = v == null ? "" : String(v); return /[";\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
  const num = (v: number | null) => v == null ? "" : String(v).replace(".", ",");
  const cab = ["Posição", "Posição no estado", "Município", "Código IBGE", "Região imediata (IBGE)", "População", "Ano da população",
    `Índice (${nomeRecorte})`, "Índice anterior", "Posição anterior no estado", "Avaliações", "Ótimo", "Bom", "Suficiente", "Regular"];
  const corpo = d.municipios.map(m => [m.posicao, m.posicao_uf, m.nome, m.ibge, m.regiao_imediata, m.populacao, m.populacao_ano,
    num(m.indice), num(m.indice_anterior), m.posicao_uf_anterior, m.avaliacoes, m.otimo, m.bom, m.suficiente, m.regular].map(cel).join(";"));
  const nota = ["", cel("Índice próprio do ERSUS360 calculado com as classificações publicadas no SIAPS; não é nota nem ranking do Ministério da Saúde."),
    cel(`Fontes: SIAPS e IBGE.${d.ultima_atualizacao ? ` Atualizado em ${new Date(d.ultima_atualizacao).toLocaleString("pt-BR")}.` : ""}`)];
  const blob = new Blob(["\ufeff" + [cab.join(";"), ...corpo, ...nota].join("\r\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `radar-aps-ranking-${d.uf}-${d.quadrimestre ?? ""}.csv`;
  a.click();
  URL.revokeObjectURL(a.href);
}

function Tabela({ uf, linhas, sel, aoEscolher, filtrado }: { uf: string; linhas: Mun[]; sel: string | null; aoEscolher: (i: string) => void; filtrado: boolean }) {
  if (!linhas.length) return <p style={{ color: C.muted, margin: 0 }}>Nenhum município com esses filtros.</p>;
  return (
    <div style={{ overflowX: "auto" }}>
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
              {filtrado && m.posicao_uf && <span style={{ color: C.muted, fontSize: 12 }}> ({m.posicao_uf}º no {uf})</span>}</td>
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

function Mapa({ uf, nome, geo, linhas, sel, aoEscolher }: { uf: string; nome: string; geo: Geo; linhas: Mun[]; sel: string | null; aoEscolher: (i: string) => void }) {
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
        aria-label={`Mapa com o índice de cada município, ${nome}. Os valores estão na tabela do ranking.`}>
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
        ...dicaBox }}><b>{dica.m.nome}</b><br />Índice {n1(dica.m.indice)}{dica.m.posicao_uf ? `, ${dica.m.posicao_uf}º no ${uf}` : ""}</div>}
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", fontSize: 12, color: C.muted, marginTop: 10 }}>
        {[...FAIXAS.map(f => [f[1], f[2]]), [SEM_DADO, "Sem avaliação"]].map(([cor, r]) =>
          <span key={r} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
            <i style={{ width: 12, height: 12, borderRadius: 3, background: cor }} />{r}</span>)}
      </div>
    </div>
  );
}

export function Evolucao({ det, recorte, nomeRecorte }: { det: Detalhe; recorte: string; nomeRecorte: string }) {
  const dados = det.historico.map(h => ({ q: curto(h.quadrimestre), nome: h.nome, v: h.recortes[recorte].indice,
    med: h.recortes[recorte].mediana_uf, pos: h.recortes[recorte].posicao_uf, tot: h.recortes[recorte].avaliados_uf }));
  return (
    <Cartao titulo={`${det.nome}: evolução em ${nomeRecorte}`}>
      {det.regiao_saude && <p style={{ margin: "0 0 8px", fontSize: 13, color: C.muted }}>Região de saúde: {det.regiao_saude}. Macrorregião: {det.macrorregiao}.</p>}
      <div style={{ display: "flex", gap: 16, fontSize: 12, color: C.muted, marginBottom: 6 }}>
        <span><i style={traco(C.azul)} />{det.nome}</span><span><i style={traco("#8a8a8a")} />Mediana do estado</span>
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

export function Indicadores({ det }: { det: Detalhe }) {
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

function Metodologia({ base }: { base: string }) {
  const q = useQuery<Metodo>({ queryKey: ["radar-aps-metodo", base], queryFn: () => api.get(`${base}/metodologia`).then(r => r.data) });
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
