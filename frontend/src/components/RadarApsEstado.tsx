// src/components/RadarApsEstado.tsx — Radar APS: análise de todos os municípios do estado (/api/radar-aps/analise)
// Só dado público agregado do SIAPS (contagens por classificação). Não identifica equipe nem pessoa.
// O índice é metodologia própria do ERSUS360, não nota do Ministério da Saúde.
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { api } from "../lib/api";
import { type Foco } from "./RadarApsEscolha";
import { RaioX } from "./RadarApsRaiox";
import { Aviso, C, Cartao, Filtro, Numero, botao, curto, erroDe, inteiro, linkBtn, n1, td, tdD, th, thD, thFixo, type Op } from "./radarApsUi";

type Rec = { indice: number | null; avaliacoes: number; posicao_uf: number | null; indice_anterior: number | null; posicao_uf_anterior: number | null };
type Mun = { ibge: string; nome: string; populacao: number | null; regiao_saude: string | null; do_usuario: boolean;
  recortes: Record<string, Rec>; regular: number; avaliacoes: number; abaixo_da_mediana: string[];
  ponto_de_atencao: { nome: string; equipe: string; regular: number; suficiente: number; total: number } | null;
  regiao_saude_id: string | null; posicao_regiao: number | null; total_regiao: number | null; macro_id: string | null; macrorregiao: string | null;
  posicao_macro: number | null; total_macro: number | null; posicao_brasil: number | null; total_brasil: number;
  posicao_porte_brasil: number | null; total_porte_brasil: number | null };
type Grupo = { id: string; nome: string; municipios: number; avaliados: number; indice: number | null; indice_anterior: number | null;
  variacao: number | null; avaliacoes: number; bom_otimo: number | null; mediana: number | null; posicao: number | null;
  lider: { nome: string; ibge: string; indice: number } | null; ultimo: { nome: string; ibge: string; indice: number } | null };
type Est = { indice: number | null; variacao: number | null; avaliacoes: number; bom_otimo: number | null; mediana: number | null;
  brasil: number | null; diferenca_brasil: number | null; posicao_entre_estados: number | null; estados: number };
type Achado = { ibge: string; nome: string; uf: string; indice: number | null; posicao: number | null };
type IndE = { co: number; nome: string; equipe: string; otimo: number; bom: number; suficiente: number; regular: number;
  avaliacoes: number; pct_regular: number; pct_abaixo_de_bom: number; municipios: number; municipios_com_regular: number };
type Analise = { uf: string; uf_nome: string; ufs: Op[]; recortes: Op[]; quadrimestres: Op[]; quadrimestre: string | null;
  quadrimestre_anterior: string | null; situacao_dado: string; medianas: Record<string, number | null>; municipios: Mun[];
  indicadores: IndE[]; estado: Record<string, Est> | null; regioes_saude: Grupo[]; macrorregioes: Grupo[];
  brasil: { indice: number | null; avaliacoes: number; bom_otimo: number | null; municipios: number; estados_com_dado: number; completo: boolean } | null;
  resumo: { total: number; avaliados: number; abaixo_da_mediana: number; melhoraram: number; pioraram: number; com_regular: number } };

const ORDENS: Op[] = [{ id: "posicao", nome: "Posição no estado" }, { id: "queda", nome: "Maior queda no índice" },
  { id: "regular", nome: "Mais avaliações em Regular" }, { id: "nome", nome: "Nome" }];
const RECS = ["geral", "vinculo", "qualidade", "bucal", "emulti"];
const CURTO: Record<string, string> = { geral: "Geral", vinculo: "Vínculo", qualidade: "Qualidade", bucal: "Saúde bucal", emulti: "eMulti" };
const variacao = (r: Rec) => r.indice != null && r.indice_anterior != null ? Math.round((r.indice - r.indice_anterior) * 10) / 10 : null;
const sinal = (v: number | null) => v == null ? "—" : `${v > 0 ? "▲ +" : v < 0 ? "▼ " : ""}${n1(v)}`;
const rotulo = (i: { nome: string; equipe: string }) => i.nome.includes(`(${i.equipe})`) ? i.nome : `${i.nome} (${i.equipe})`;
const norm = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** `ibge` = município da sessão (só para o botão do plano de ação); `foco` = município escolhido na tela para destacar. */
/** `raioxDireto` = abre já no raio-x do município analisado (vindo do clique no ranking). */
export function AnaliseEstado({ ibge, foco, abrirPlano, raioxDireto }: { ibge: string; foco: Foco; abrirPlano: () => void; raioxDireto?: boolean }) {
  const [uf, setUf] = useState(foco?.uf ?? "");
  const [quad, setQuad] = useState("");
  const [ordem, setOrdem] = useState("posicao");
  const [so, setSo] = useState("");
  const [busca, setBusca] = useState("");
  const [regiao, setRegiao] = useState("");
  const [grupo, setGrupo] = useState<"regiao" | "macro">("regiao");
  const [raiox, setRaiox] = useState<string | null>(raioxDireto && foco ? foco.ibge : null);
  const [termo, setTermo] = useState("");
  const params = { ...(uf && { uf }), ...(quad && { quadrimestre: quad }), ...(foco && { municipio: foco.ibge }) };
  const q = useQuery<Analise>({ queryKey: ["radar-aps-analise", params], placeholderData: p => p,
    queryFn: () => api.get("/api/radar-aps/analise", { params }).then(r => r.data) });
  const d = q.data;
  const achados = useQuery<{ municipios: Achado[] }>({ queryKey: ["radar-aps-busca", termo], enabled: termo.trim().length >= 3,
    queryFn: () => api.get("/api/radar-aps/nacional", { params: { busca: termo.trim() } }).then(r => r.data) });
  const abrir = (i: string) => { setRaiox(i); window.scrollTo(0, 0); };
  const sel = raiox;

  const linhas = useMemo(() => {
    if (!d) return [];
    const med = d.medianas.geral;
    let l = d.municipios.filter(m => (!busca || norm(m.nome).includes(norm(busca)))
      && (!regiao || (grupo === "regiao" ? m.regiao_saude_id : m.macro_id) === regiao));
    if (so === "abaixo") l = l.filter(m => m.recortes.geral.indice != null && med != null && m.recortes.geral.indice < med);
    if (so === "pioraram") l = l.filter(m => (variacao(m.recortes.geral) ?? 0) < 0);
    if (so === "regular") l = l.filter(m => m.regular > 0);
    const s = [...l];
    if (ordem === "queda") s.sort((a, b) => (variacao(a.recortes.geral) ?? 999) - (variacao(b.recortes.geral) ?? 999));
    if (ordem === "regular") s.sort((a, b) => b.regular / (b.avaliacoes || 1) - a.regular / (a.avaliacoes || 1));
    if (ordem === "nome") s.sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    return s;
  }, [d, busca, so, ordem, regiao, grupo]);

  const baixar = () => {
    if (!d) return;
    const cab = ["IBGE", "Município", "Região de saúde", "População", ...RECS.flatMap(r => [`Índice ${CURTO[r]}`, `Posição ${CURTO[r]}`]),
      "Posição na região de saúde", "Macrorregião", "Posição na macrorregião", "Posição no Brasil/Radar", "Posição entre os de mesmo porte",
      "Índice anterior (geral)", "Variação (geral)", "Avaliações", "Em Regular", "Abaixo da mediana em", "Ponto de atenção"];
    const cel = (v: unknown) => { const t = v == null ? "" : String(v); return /[";\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t; };
    const num = (v: number | null) => v == null ? "" : String(v).replace(".", ",");
    const corpo = linhas.map(m => [m.ibge, m.nome, m.regiao_saude, m.populacao,
      ...RECS.flatMap(r => [num(m.recortes[r].indice), m.recortes[r].posicao_uf]),
      m.posicao_regiao ? `${m.posicao_regiao} de ${m.total_regiao}` : "", m.macrorregiao, m.posicao_macro ? `${m.posicao_macro} de ${m.total_macro}` : "",
      m.posicao_brasil ? `${m.posicao_brasil} de ${m.total_brasil}` : "", m.posicao_porte_brasil ? `${m.posicao_porte_brasil} de ${m.total_porte_brasil}` : "",
      num(m.recortes.geral.indice_anterior), num(variacao(m.recortes.geral)), m.avaliacoes, m.regular,
      m.abaixo_da_mediana.map(r => CURTO[r]).join(", "),
      m.ponto_de_atencao ? rotulo(m.ponto_de_atencao) : ""].map(cel).join(";"));
    const blob = new Blob(["\ufeff" + [cab.join(";"), ...corpo].join("\r\n")], { type: "text/csv;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `radar-aps-${d.uf}-${d.quadrimestre}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
  };

  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando a análise dos municípios…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  if (!d || d.situacao_dado !== "oficial_publicado")
    return <Cartao><b>O Radar ainda não tem dados.</b><p style={{ margin: "6px 0 0", color: C.muted }}>Use "Atualizar dados" na aba Ranking.</p></Cartao>;
  if (raiox) return <RaioX ibge={raiox} voltar={() => setRaiox(null)} aoAbrir={abrir} doUsuario={raiox === ibge} abrirPlano={abrirPlano} />;
  const r = d.resumo;
  const ant = d.quadrimestre_anterior;
  const e = d.estado?.geral, b = d.brasil;
  const nomeBr = b?.completo ? "Brasil" : `Radar (${b?.estados_com_dado ?? 0} estado(s))`;
  const grupos = grupo === "regiao" ? d.regioes_saude : d.macrorregioes;

  return (
    <>
      <p style={{ margin: "0 0 14px", fontSize: 13.5, color: C.muted }}>
        Todos os municípios de {d.uf_nome}, com os resultados públicos do SIAPS. Índice próprio do ERSUS360, de 0 a 100; não é nota do
        Ministério da Saúde. Os dados são agregados: não mostram qual equipe está em cada classificação.
      </p>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 16, alignItems: "flex-end" }}>
        {d.ufs.length > 1 && <Filtro rotulo="Estado" valor={d.uf} opcoes={d.ufs} onChange={v => { setUf(v); setQuad(""); setRegiao(""); }} />}
        <Filtro rotulo="Quadrimestre" valor={d.quadrimestre ?? ""} onChange={setQuad} opcoes={d.quadrimestres} />
        {foco && <button style={botao} onClick={() => abrir(foco.ibge)}>Ver o raio-x de {foco.nome}</button>}
      </div>

      <Cartao titulo="Consultar qualquer município">
        <label style={{ display: "grid", gap: 4, fontSize: 13, color: C.muted, maxWidth: 420 }}>Nome do município (de qualquer estado coletado)
          <input value={termo} onChange={ev => setTermo(ev.target.value)} placeholder="Digite ao menos 3 letras"
            style={{ padding: "9px 10px", border: `1px solid ${C.borda}`, borderRadius: 8, fontSize: 14 }} /></label>
        {termo.trim().length >= 3 && <div style={{ marginTop: 8, fontSize: 13.5 }}>
          {achados.isLoading ? <span style={{ color: C.muted }}>Buscando…</span>
            : achados.data?.municipios.length ? <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
              {achados.data.municipios.slice(0, 12).map(m => <li key={m.ibge}><button style={linkBtn} onClick={() => abrir(m.ibge)}>{m.nome}/{m.uf}</button>
                <span style={{ color: C.muted }}> · índice {n1(m.indice)}{m.posicao ? ` · ${inteiro(m.posicao)}º` : ""}</span></li>)}</ul>
            : <span style={{ color: C.muted }}>Nenhum município encontrado entre os estados já coletados pelo Radar.</span>}
        </div>}
        {b && !b.completo && <p style={{ margin: "8px 0 0", fontSize: 12, color: C.muted }}>Hoje o Radar tem {b.estados_com_dado} estado(s) coletado(s).
          Com todos os estados ligados, a busca e as posições passam a valer para o Brasil inteiro.</p>}
      </Cartao>

      {e && <div style={{ marginTop: 16 }}><Cartao titulo={`${d.uf_nome} comparado com o ${nomeBr}`}>
        <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(170px,1fr))", marginBottom: 12 }}>
          <Numero rotulo={`Índice do estado (${d.uf})`} valor={n1(e.indice)} nota={e.variacao != null && ant ? `${sinal(e.variacao)} desde o ${curto(ant)}` : "soma de todas as equipes"} />
          <Numero rotulo={`Índice do ${nomeBr}`} valor={n1(b?.indice)} nota={e.diferenca_brasil != null ? `${d.uf} está ${sinal(e.diferenca_brasil)} ponto(s)` : "—"} />
          <Numero rotulo="Posição entre os estados" valor={e.posicao_entre_estados ? `${e.posicao_entre_estados}º` : "—"} nota={`de ${e.estados}`} />
          <Numero rotulo="Equipes em Bom ou Ótimo" valor={e.bom_otimo != null ? `${n1(e.bom_otimo)}%` : "—"}
            nota={b?.bom_otimo != null ? `${nomeBr}: ${n1(b.bom_otimo)}%` : `${inteiro(e.avaliacoes)} avaliações`} />
          <Numero rotulo="Municípios avaliados" valor={`${r.avaliados} de ${r.total}`} nota={`mediana ${n1(d.medianas.geral)}; ${r.abaixo_da_mediana} abaixo dela`} />
          <Numero rotulo="Melhoraram / pioraram" valor={ant ? `${r.melhoraram} / ${r.pioraram}` : "—"} nota={ant ? `em relação ao ${curto(ant)}` : "sem quadrimestre anterior"} />
        </div>
        <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" }}>
          <thead><tr><th style={th}>Componente</th><th style={thD}>{d.uf}</th><th style={thD}>{nomeBr}</th><th style={thD}>Diferença</th>
            <th style={thD}>Posição entre estados</th><th style={thD}>Bom ou Ótimo</th><th style={thD}>Mediana dos municípios</th></tr></thead>
          <tbody>{RECS.map(x => { const c = d.estado![x]; return <tr key={x} style={{ borderTop: `1px solid ${C.borda}`, fontWeight: x === "geral" ? 700 : 400 }}>
            <td style={td}>{d.recortes.find(o => o.id === x)?.nome}</td><td style={tdD}>{n1(c.indice)}</td><td style={tdD}>{n1(c.brasil)}</td>
            <td style={tdD}>{sinal(c.diferenca_brasil)}</td><td style={tdD}>{c.posicao_entre_estados ? `${c.posicao_entre_estados}º de ${c.estados}` : "—"}</td>
            <td style={tdD}>{c.bom_otimo != null ? `${n1(c.bom_otimo)}%` : "—"}</td><td style={tdD}>{n1(c.mediana)}</td></tr>; })}</tbody>
        </table></div>
      </Cartao></div>}

      <div style={{ marginTop: 16 }}><Cartao titulo={grupo === "regiao" ? `Ranking das regiões de saúde de ${d.uf_nome}` : `Ranking das macrorregiões de saúde de ${d.uf_nome}`}>
        <div role="group" aria-label="Agrupar por" style={{ display: "flex", gap: 8, marginBottom: 10 }}>
          {([["regiao", "Regiões de saúde"], ["macro", "Macrorregiões"]] as const).map(([id, nome]) =>
            <button key={id} aria-pressed={grupo === id} onClick={() => { setGrupo(id); setRegiao(""); }} style={{ padding: "6px 12px", borderRadius: 8, fontSize: 13.5,
              fontWeight: 600, cursor: "pointer", border: `1px solid ${grupo === id ? C.azul : C.borda}`, background: grupo === id ? C.linha : "#fff",
              color: grupo === id ? C.azul : "#191919" }}>{nome}</button>)}</div>
        {grupos.length ? <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" }}>
          <thead><tr><th style={th}>Posição</th><th style={th}>{grupo === "regiao" ? "Região de saúde" : "Macrorregião"}</th><th style={thD}>Índice</th>
            <th style={thD}>Variação</th><th style={thD}>Municípios</th><th style={thD}>Bom ou Ótimo</th><th style={th}>Melhor</th><th style={th}>Último</th></tr></thead>
          <tbody>{grupos.map(gr => <tr key={gr.id} style={{ borderTop: `1px solid ${C.borda}`, background: regiao === gr.id ? C.linha : undefined }}>
            <td style={td}>{gr.posicao ? `${gr.posicao}º` : "—"}</td>
            <td style={td}><button style={linkBtn} aria-pressed={regiao === gr.id} onClick={() => setRegiao(regiao === gr.id ? "" : gr.id)}>{gr.nome}</button></td>
            <td style={tdD}>{n1(gr.indice)}</td><td style={tdD}>{sinal(gr.variacao)}</td><td style={tdD}>{gr.avaliados} de {gr.municipios}</td>
            <td style={tdD}>{gr.bom_otimo != null ? `${n1(gr.bom_otimo)}%` : "—"}</td>
            <td style={td}>{gr.lider ? <button style={linkBtn} onClick={() => abrir(gr.lider!.ibge)}>{gr.lider.nome}</button> : "—"}{gr.lider && ` (${n1(gr.lider.indice)})`}</td>
            <td style={td}>{gr.ultimo ? <button style={linkBtn} onClick={() => abrir(gr.ultimo!.ibge)}>{gr.ultimo.nome}</button> : "—"}{gr.ultimo && ` (${n1(gr.ultimo.indice)})`}</td>
          </tr>)}</tbody>
        </table></div> : <p style={{ margin: 0, color: C.muted }}>As regiões de saúde ainda não foram carregadas. Use "Atualizar dados" na aba Ranking.</p>}
        <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>Índice da região: soma das avaliações de todas as equipes dos seus municípios.
          Clique no nome para ver só os municípios dela na tabela abaixo.</p>
      </Cartao></div>

      <div style={{ marginTop: 16 }} />
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 12, alignItems: "flex-end" }}>
        <Filtro rotulo="Mostrar" valor={so} onChange={setSo} opcoes={[{ id: "", nome: "Todos os municípios" },
          { id: "abaixo", nome: "Abaixo da mediana" }, { id: "pioraram", nome: "Que pioraram" }, { id: "regular", nome: "Com avaliação em Regular" }]} />
        <Filtro rotulo="Ordenar por" valor={ordem} onChange={setOrdem} opcoes={ORDENS} />
        <label style={{ display: "grid", gap: 4, fontSize: 13, color: C.muted }}>Buscar município
          <input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Nome"
            style={{ padding: "9px 10px", border: `1px solid ${C.borda}`, borderRadius: 8, fontSize: 14, minWidth: 180 }} /></label>
        <button style={botao} onClick={baixar}><Download size={14} /> Baixar planilha (CSV)</button>
      </div>
      <Cartao titulo={`Municípios de ${d.uf_nome}${regiao ? ` · ${grupos.find(x => x.id === regiao)?.nome ?? ""}` : ""} (${linhas.length})`}>
        <div style={{ overflow: "auto", maxHeight: 560 }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" }}>
            <thead><tr>
              <th style={thFixo}>Posição</th><th style={thFixo}>Município</th>
              {RECS.map(x => <th key={x} style={{ ...thFixo, textAlign: "right" }}>{CURTO[x]}</th>)}
              <th style={{ ...thFixo, textAlign: "right" }}>Variação{ant ? ` desde ${curto(ant)}` : ""}</th>
              <th style={{ ...thFixo, textAlign: "right" }}>Na região</th><th style={{ ...thFixo, textAlign: "right" }}>{b?.completo ? "No Brasil" : "No Radar"}</th>
              <th style={{ ...thFixo, textAlign: "right" }}>Em Regular</th><th style={thFixo}>Ponto de atenção</th>
            </tr></thead>
            <tbody>{linhas.map(m => {
              const g = m.recortes.geral, v = variacao(g);
              return <tr key={m.ibge} style={{ borderTop: `1px solid ${C.borda}`, background: m.ibge === sel ? C.linha : undefined }}>
                <td style={td}>{g.posicao_uf ? `${g.posicao_uf}º` : "—"}</td>
                <td style={td}><button style={{ ...linkBtn, fontWeight: m.do_usuario ? 700 : 400 }} onClick={() => abrir(m.ibge)}
                  aria-pressed={m.ibge === sel}>{m.nome}</button>{m.do_usuario && <span style={{ color: C.muted, fontSize: 12 }}> (escolhido)</span>}</td>
                {RECS.map(x => {
                  const i = m.recortes[x].indice, med = d.medianas[x];
                  const abaixo = i != null && med != null && i < med;
                  return <td key={x} style={{ ...tdD, color: abaixo ? "#b91c1c" : undefined, fontWeight: abaixo ? 600 : 400 }}
                    title={i == null ? "sem equipe avaliada" : `mediana do estado: ${n1(med)}`}>{n1(i)}{abaixo ? " ↓" : ""}</td>;
                })}
                <td style={{ ...tdD, color: v != null && v < 0 ? "#b91c1c" : v != null && v > 0 ? "#15803d" : undefined }}>{sinal(v)}</td>
                <td style={tdD}>{m.posicao_regiao ? `${m.posicao_regiao}º de ${m.total_regiao}` : "—"}</td>
                <td style={tdD}>{m.posicao_brasil ? `${inteiro(m.posicao_brasil)}º` : "—"}</td>
                <td style={tdD}>{m.avaliacoes ? `${m.regular} de ${m.avaliacoes}` : "—"}</td>
                <td style={{ ...td, fontSize: 12.5 }}>{m.ponto_de_atencao
                  ? `${rotulo(m.ponto_de_atencao)}: ${m.ponto_de_atencao.regular} Regular, ${m.ponto_de_atencao.suficiente} Suficiente de ${m.ponto_de_atencao.total}`
                  : "—"}</td>
              </tr>;
            })}</tbody>
          </table>
        </div>
        <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>
          "↓" = abaixo da mediana do estado naquele componente. Ponto de atenção: indicador do município com a maior parte das
          equipes em Regular ou Suficiente. Clique no nome para abrir o raio-x completo do município.
        </p>
      </Cartao>


      <div style={{ marginTop: 16 }}><Cartao titulo={`Indicadores do estado: onde há mais equipes abaixo de Bom, ${curto(d.quadrimestre!)}`}>
        <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" }}>
          <thead><tr><th style={th}>Indicador</th><th style={th}>Equipe</th><th style={thD}>Avaliações</th><th style={thD}>Regular</th>
            <th style={thD}>Suficiente</th><th style={thD}>Abaixo de Bom</th><th style={thD}>Municípios com Regular</th></tr></thead>
          <tbody>{d.indicadores.map(i => <tr key={`${i.co}-${i.equipe}`} style={{ borderTop: `1px solid ${C.borda}` }}>
            <td style={td}>{i.nome}</td><td style={td}>{i.equipe}</td><td style={tdD}>{inteiro(i.avaliacoes)}</td>
            <td style={tdD}>{inteiro(i.regular)}</td><td style={tdD}>{inteiro(i.suficiente)}</td>
            <td style={{ ...tdD, fontWeight: 600 }}>{n1(i.pct_abaixo_de_bom)}%</td>
            <td style={tdD}>{i.municipios_com_regular} de {i.municipios}</td></tr>)}</tbody>
        </table></div>
        <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>Soma das contagens oficiais do SIAPS de todos os municípios do estado.</p>
      </Cartao></div>
    </>
  );
}
