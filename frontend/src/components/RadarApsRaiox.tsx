// src/components/RadarApsRaiox.tsx — Radar APS: raio-x de qualquer município coletado (/api/radar-aps/raiox/{ibge})
// Só dado público agregado do SIAPS: não mostra equipe nem pessoa. Índice próprio do ERSUS360, não nota do MS.
// "Como subir no ranking": simulação com o próprio índice (o município muda, os outros ficam onde estão).
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { api } from "../lib/api";
import { Evolucao, type Detalhe } from "./RadarApsComparacao";
import { Aviso, C, CLASSES, Cartao, Filtro, Numero, botao, curto, erroDe, inteiro, linkBtn, n1, td, tdD, th, thD, type Op } from "./radarApsUi";

type Cl = { otimo: number; bom: number; suficiente: number; regular: number };
type Comp = Cl & { id: string; nome: string; indice: number | null; avaliacoes: number; posicao_uf: number | null; total_uf: number;
  indice_anterior: number | null; variacao: number | null; mediana_uf: number | null; estado: number | null; brasil: number | null;
  posicao_brasil: number | null; total_brasil: number };
type Ind = Cl & { co: number; nome: string; equipe: string; avaliacoes: number; indice: number | null; posicao_uf: number | null;
  total_uf: number; abaixo_de_bom: number };
type Cen = { id: string; nome: string; indice: number | null; ganho: number | null; posicao_uf: number | null; total_uf: number;
  posicao_regiao: number | null; posicao_brasil: number | null };
type Raiox = { ibge: string; nome: string; uf: string; uf_nome: string; populacao: number | null; populacao_ano: number | null;
  porte_nome: string | null; quadrimestres: Op[]; situacao_dado: string; quadrimestre: string | null; quadrimestre_anterior: string | null;
  historico: Detalhe["historico"]; geral: Comp & { bom_otimo: number | null }; posicoes: Record<string, [number | null, number | null]>;
  brasil_completo: boolean; estados_no_radar: number; regiao_saude: string | null; macrorregiao: string | null;
  componentes: Comp[]; indicadores: Ind[]; dimensoes: Ind[]; pontos_que_faltam: Ind[]; destaques: { tipo: string; texto: string }[];
  vizinhos: { nome: string; ibge: string; posicao: number; indice: number | null; do_municipio: boolean }[]; texto: string[]; cenarios: Cen[] };

const pos = (p?: [number | null, number | null]) => p && p[0] ? `${inteiro(p[0])}º` : "—";
const de = (p?: [number | null, number | null]) => p && p[0] ? `de ${inteiro(p[1])}` : "sem posição";
const sinal = (v: number | null) => v == null ? "—" : `${v > 0 ? "▲ +" : v < 0 ? "▼ " : ""}${n1(v)}`;
const tabela = { width: "100%", borderCollapse: "collapse" as const, fontSize: 13.5, fontVariantNumeric: "tabular-nums" as const };

export function RaioX({ ibge, voltar, aoAbrir, doUsuario, abrirPlano }: { ibge: string; voltar: () => void; aoAbrir: (i: string) => void;
  doUsuario: boolean; abrirPlano: () => void }) {
  const [quad, setQuad] = useState("");
  const q = useQuery<Raiox>({ queryKey: ["radar-aps-raiox", ibge, quad], placeholderData: p => p?.ibge === ibge ? p : undefined,
    queryFn: () => api.get(`/api/radar-aps/raiox/${ibge}`, { params: quad ? { quadrimestre: quad } : {} }).then(r => r.data) });
  const r = q.data;
  const volta = <button style={{ ...linkBtn, display: "inline-flex", alignItems: "center", gap: 6, marginBottom: 12 }} onClick={voltar}>
    <ArrowLeft size={15} /> Voltar</button>;
  if (q.isLoading) return <>{volta}<p style={{ color: C.muted }}>Carregando o raio-x…</p></>;
  if (q.isError) return <>{volta}<Aviso>{erroDe(q.error)}</Aviso></>;
  if (!r) return volta;
  if (r.situacao_dado !== "oficial_publicado")
    return <>{volta}<Cartao><b>{r.nome}/{r.uf}</b><p style={{ margin: "6px 0 0", color: C.muted }}>Sem equipe avaliada publicada pelo SIAPS neste quadrimestre.</p></Cartao></>;
  const g = r.geral;
  const det: Detalhe = { ibge: r.ibge, nome: r.nome, regiao_saude: r.regiao_saude, macrorregiao: r.macrorregiao, populacao: r.populacao,
    populacao_ano: r.populacao_ano, historico: r.historico, quadrimestre: r.quadrimestre, indicadores: [], dimensoes: [] };
  const linhasInd = [...r.dimensoes, ...r.indicadores];

  return (
    <>
      {volta}
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12, flexWrap: "wrap", alignItems: "flex-end", marginBottom: 14 }}>
        <div>
          <h2 style={{ margin: 0, color: C.navy, fontSize: 24 }}>{r.nome}/{r.uf}: raio-x da APS</h2>
          <p style={{ margin: "4px 0 0", color: C.muted, fontSize: 13.5 }}>
            {r.uf_nome}{r.porte_nome ? ` · ${r.porte_nome} habitantes` : ""}{r.populacao ? ` · ${inteiro(r.populacao)} hab. (IBGE ${r.populacao_ano})` : ""}
            {r.regiao_saude ? ` · Região de saúde ${r.regiao_saude}` : ""}</p>
        </div>
        <Filtro rotulo="Quadrimestre" valor={r.quadrimestre ?? ""} onChange={setQuad} opcoes={r.quadrimestres} />
      </div>

      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(170px,1fr))", marginBottom: 16 }}>
        <Numero rotulo="Índice geral (ERSUS360)" valor={n1(g.indice)} nota={g.variacao != null && r.quadrimestre_anterior
          ? `${sinal(g.variacao)} desde o ${curto(r.quadrimestre_anterior)}` : "sem quadrimestre anterior"} />
        <Numero rotulo={r.brasil_completo ? "No Brasil" : `Nos ${r.estados_no_radar} estado(s) do Radar`} valor={pos(r.posicoes.brasil)} nota={de(r.posicoes.brasil)} />
        <Numero rotulo={`No estado (${r.uf})`} valor={pos(r.posicoes.estado)} nota={de(r.posicoes.estado)} />
        <Numero rotulo="Mesmo porte" valor={pos(r.posicoes.porte_brasil)} nota={de(r.posicoes.porte_brasil)} />
        <Numero rotulo="Região de saúde" valor={pos(r.posicoes.regiao_saude)} nota={r.regiao_saude ? `${de(r.posicoes.regiao_saude)} · ${r.regiao_saude}` : "sem região cadastrada"} />
        <Numero rotulo="Macrorregião" valor={pos(r.posicoes.macrorregiao)} nota={r.macrorregiao ? `${de(r.posicoes.macrorregiao)} · ${r.macrorregiao}` : "—"} />
      </div>
      <p style={{ margin: "-6px 0 16px", fontSize: 13, color: C.muted }}>
        {g.avaliacoes} avaliações de equipe: {CLASSES.map(([k, nome]) => `${g[k as keyof Cl]} ${nome}`).join(" · ")}
        {g.bom_otimo != null && ` · ${n1(g.bom_otimo)}% em Bom ou Ótimo`}.</p>

      <Cartao titulo="Leitura do resultado">
        {r.texto.map((t, i) => <p key={i} style={{ margin: i ? "8px 0 0" : 0, fontSize: 14, lineHeight: 1.55 }}>{t}</p>)}
        <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>Índice próprio do ERSUS360, de 0 a 100, calculado com as classificações publicadas no SIAPS. Não é nota do Ministério da Saúde.</p>
      </Cartao>

      <div style={{ marginTop: 16 }}><Cartao titulo="Componentes: onde lidera e onde perde pontos">
        <div style={{ overflowX: "auto" }}><table style={tabela}>
          <thead><tr><th style={th}>Componente</th><th style={thD}>Índice</th><th style={thD}>Variação</th><th style={thD}>Mediana {r.uf}</th>
            <th style={thD}>Estado</th><th style={thD}>{r.brasil_completo ? "Brasil" : "Radar"}</th><th style={thD}>Posição {r.uf}</th>
            <th style={thD}>Posição {r.brasil_completo ? "Brasil" : "Radar"}</th><th style={thD}>Avaliações</th></tr></thead>
          <tbody>{r.componentes.map(c => <tr key={c.id} style={{ borderTop: `1px solid ${C.borda}`, fontWeight: c.id === "geral" ? 700 : 400 }}>
            <td style={td}>{c.nome}</td><td style={tdD}>{n1(c.indice)}</td><td style={tdD}>{sinal(c.variacao)}</td><td style={tdD}>{n1(c.mediana_uf)}</td>
            <td style={tdD}>{n1(c.estado)}</td><td style={tdD}>{n1(c.brasil)}</td>
            <td style={tdD}>{c.posicao_uf ? `${c.posicao_uf}º de ${c.total_uf}` : "—"}</td>
            <td style={tdD}>{c.posicao_brasil ? `${inteiro(c.posicao_brasil)}º de ${inteiro(c.total_brasil)}` : "—"}</td>
            <td style={tdD}>{inteiro(c.avaliacoes)}</td></tr>)}</tbody>
        </table></div>
      </Cartao></div>

      <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,440px),1fr))", marginTop: 16, alignItems: "start" }}>
        <Cartao titulo="Como subir no ranking">
          <p style={{ margin: "0 0 10px", fontSize: 13, color: C.muted }}>Simulação com o índice do ERSUS360: {r.nome} muda e os outros municípios
            ficam onde estão. É estimativa, não previsão.</p>
          {g.indice === 100 ? <p style={{ margin: 0, fontSize: 13.5 }}>Todas as avaliações de componente já estão em Ótimo: o índice está no máximo.
            O que ainda dá para melhorar está nos indicadores abaixo.</p> : <div style={{ overflowX: "auto" }}><table style={tabela}>
            <thead><tr><th style={th}>Se…</th><th style={thD}>Índice</th><th style={thD}>Ganho</th><th style={thD}>Posição {r.uf}</th>
              <th style={thD}>Região</th><th style={thD}>{r.brasil_completo ? "Brasil" : "Radar"}</th></tr></thead>
            <tbody>
              <tr style={{ borderTop: `1px solid ${C.borda}`, color: C.muted }}><td style={td}>Hoje</td><td style={tdD}>{n1(g.indice)}</td><td style={tdD}>—</td>
                <td style={tdD}>{pos(r.posicoes.estado)}</td><td style={tdD}>{pos(r.posicoes.regiao_saude)}</td><td style={tdD}>{pos(r.posicoes.brasil)}</td></tr>
              {r.cenarios.map(c => <tr key={c.id} style={{ borderTop: `1px solid ${C.borda}` }}>
                <td style={td}>{c.nome}</td><td style={tdD}>{n1(c.indice)}</td><td style={tdD}>{sinal(c.ganho)}</td>
                <td style={tdD}>{c.posicao_uf ? `${c.posicao_uf}º` : "—"}</td><td style={tdD}>{c.posicao_regiao ? `${c.posicao_regiao}º` : "—"}</td>
                <td style={tdD}>{c.posicao_brasil ? `${inteiro(c.posicao_brasil)}º` : "—"}</td></tr>)}
            </tbody>
          </table></div>}
          {r.pontos_que_faltam.length > 0 && <>
            <h4 style={{ margin: "14px 0 6px", color: C.navy, fontSize: 14 }}>Por onde começar</h4>
            <ol style={{ margin: 0, paddingLeft: 20, fontSize: 13.5, lineHeight: 1.6 }}>
              {r.pontos_que_faltam.map(i => <li key={`${i.co}-${i.equipe}`}><b>{i.nome}</b> ({i.equipe}): {i.abaixo_de_bom} de {i.avaliacoes} equipe(s) abaixo
                de Bom ({i.regular} em Regular, {i.suficiente} em Suficiente){i.posicao_uf ? `; ${i.posicao_uf}º de ${i.total_uf} no estado` : ""}.</li>)}
            </ol>
            <p style={{ margin: "8px 0 0", fontSize: 12, color: C.muted }}>O dado público não diz quais equipes estão em cada faixa. A lista por equipe
              está nas abas Meu município e Equipes, para o município da sessão.</p>
          </>}
          {doUsuario && <button style={{ ...botao, marginTop: 12 }} onClick={abrirPlano}>Montar o plano de ação</button>}
        </Cartao>
        <div style={{ display: "grid", gap: 16, minWidth: 0 }}>
          <Evolucao det={det} recorte="geral" nomeRecorte="Geral" />
          {r.destaques.length > 0 && <Cartao titulo="Destaques para divulgar">
            <ul style={{ margin: 0, paddingLeft: 20, fontSize: 13.5, lineHeight: 1.6 }}>{r.destaques.map((d, i) => <li key={i}>{d.texto}</li>)}</ul>
          </Cartao>}
          <Cartao titulo={`Quem está perto no ranking de ${r.uf}`}>
            <table style={tabela}><tbody>{r.vizinhos.map(v => <tr key={v.ibge} style={{ borderTop: `1px solid ${C.borda}`, fontWeight: v.do_municipio ? 700 : 400 }}>
              <td style={td}>{v.posicao}º</td><td style={td}>{v.do_municipio ? v.nome : <button style={linkBtn} onClick={() => aoAbrir(v.ibge)}>{v.nome}</button>}</td>
              <td style={tdD}>{n1(v.indice)}</td></tr>)}</tbody></table>
          </Cartao>
        </div>
      </div>

      {linhasInd.length > 0 && <div style={{ marginTop: 16 }}><Cartao titulo={`Cada indicador de ${r.nome}, ${curto(r.quadrimestre!)}`}>
        <div style={{ overflowX: "auto" }}><table style={tabela}>
          <thead><tr><th style={th}>Indicador</th><th style={th}>Equipe</th><th style={thD}>Índice</th><th style={thD}>Posição {r.uf}</th>
            {CLASSES.map(c => <th key={c[0]} style={thD}>{c[1]}</th>)}</tr></thead>
          <tbody>{linhasInd.map(i => <tr key={`${i.co}-${i.equipe}`} style={{ borderTop: `1px solid ${C.borda}` }}>
            <td style={td}>{i.nome}</td><td style={td}>{i.equipe}</td><td style={tdD}>{n1(i.indice)}</td>
            <td style={tdD}>{i.posicao_uf ? `${i.posicao_uf}º de ${i.total_uf}` : "—"}</td>
            {CLASSES.map(c => <td key={c[0]} style={{ ...tdD, fontWeight: c[0] === "regular" && i.regular ? 700 : 400,
              color: i[c[0] as keyof Cl] ? "#191919" : "#9aa5b1" }}>{i[c[0] as keyof Cl]}</td>)}</tr>)}</tbody>
        </table></div>
        <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>Contagens oficiais do SIAPS. Índice do indicador na escala do componente a que ele
          pertence; indicador de equipe sem tabela de valores (eAPP) mostra só as contagens.</p>
      </Cartao></div>}
    </>
  );
}
