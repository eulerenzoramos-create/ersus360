// src/components/RadarApsNacional.tsx — Radar APS: comparação entre estados e ranking de todos os municípios coletados
// Só se chama "Brasil" quando os 27 estados têm resultado; antes disso a tela diz quantos entraram.
import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { type Foco } from "./RadarApsEscolha";
import { Aviso, C, Cartao, Filtro, Numero, botao, curto, erroDe, inteiro, linkBtn, n1, td, tdD, th, thD, type Op } from "./radarApsUi";

type Base = { quadrimestre: string | null; quadrimestre_anterior: string | null; quadrimestres: Op[]; completo: boolean; estados_com_dado: number };
type Linha = { nome: string; uf: string; indice: number | null; indice_anterior: number | null; posicao: number | null;
  posicao_anterior: number | null; avaliacoes: number; do_usuario?: boolean };
type Estado = Linha & { regiao: string | null; municipios_avaliados: number; mediana: number | null };
type Municipio = Linha & { ibge: string };
type Estados = Base & { estados: Estado[]; sem_dado: string[] };
type Nacional = Base & { municipios: Municipio[]; pagina: number; paginas: number; encontrados: number; avaliados: number;
  mediana: number | null; regioes_pais: string[]; meu_municipio?: Municipio | null };
type Props = { base: string; recortes: Op[]; portes: Op[]; recorte: string; aoRecorte: (r: string) => void; foco?: Foco };

const onde = (b: Base) => b.completo ? "Brasil" : `${b.estados_com_dado} estados coletados`;
const tabela = { width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" } as const;

function Incompleto({ b }: { b: Base }) {
  return b.completo ? null : <p style={{ margin: "0 0 12px", fontSize: 13, color: C.muted }}>
    A comparação inclui só os {b.estados_com_dado} estados já coletados. Não é um ranking nacional.</p>;
}

export function EntreEstados({ base, recortes, recorte, aoRecorte, aoAbrir, foco }: Props & { aoAbrir: (uf: string) => void }) {
  const [quad, setQuad] = useState("");
  const params = { recorte, ...(quad && { quadrimestre: quad }), ...(foco && { uf_destaque: foco.uf }) };
  const q = useQuery<Estados>({ queryKey: ["radar-aps", base, "estados", params], placeholderData: keepPreviousData,
    queryFn: () => api.get(`${base}/estados`, { params }).then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando os estados…</p>;
  if (!q.data) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data;
  return <>
    <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 16 }}>
      <Filtro rotulo="Quadrimestre" valor={d.quadrimestre ?? ""} onChange={setQuad} opcoes={d.quadrimestres} />
      <Filtro rotulo="Componente" valor={recorte} onChange={aoRecorte} opcoes={recortes} />
    </div>
    <Incompleto b={d} />
    <Cartao titulo={`Estados: ${recortes.find(r => r.id === recorte)?.nome}`}>
      <div style={{ overflowX: "auto" }}><table style={tabela}>
        <thead><tr><th style={th}>Posição</th><th style={th}>Estado</th><th style={thD}>Índice</th><th style={thD}>Anterior</th>
          <th style={thD}>Mediana dos municípios</th><th style={thD}>Municípios avaliados</th><th style={thD}>Avaliações</th></tr></thead>
        <tbody>{d.estados.map(e => <tr key={e.uf} style={{ borderTop: `1px solid ${C.borda}`, background: e.do_usuario ? C.linha : undefined }}>
          <td style={td}>{e.posicao ? `${e.posicao}º` : "—"}</td>
          <td style={td}><button style={{ ...linkBtn, fontWeight: e.do_usuario ? 700 : 500, textAlign: "left" }} onClick={() => aoAbrir(e.uf)}>{e.nome}</button></td>
          <td style={{ ...tdD, fontWeight: 600 }}>{n1(e.indice)}</td><td style={{ ...tdD, color: C.muted }}>{n1(e.indice_anterior)}</td>
          <td style={tdD}>{n1(e.mediana)}</td><td style={tdD}>{inteiro(e.municipios_avaliados)}</td><td style={{ ...tdD, color: C.muted }}>{inteiro(e.avaliacoes)}</td>
        </tr>)}</tbody></table></div>
      <p style={{ margin: "10px 0 0", fontSize: 12, color: C.muted }}>O índice do estado junta as avaliações de todas as equipes. A mediana dá o mesmo peso a cada município.</p>
    </Cartao></>;
}

export function TodosMunicipios({ base, recortes, portes, recorte, aoRecorte, aoAbrir, foco }: Props & { aoAbrir: (uf: string, ibge: string) => void }) {
  const [quad, setQuad] = useState("");
  const [porte, setPorte] = useState("");
  const [regiao, setRegiao] = useState("");
  const [texto, setTexto] = useState("");
  const [busca, setBusca] = useState("");
  const [pagina, setPagina] = useState(1);
  const mudar = (f: (v: string) => void) => (v: string) => { f(v); setPagina(1); };
  const params = { recorte, pagina, ...(quad && { quadrimestre: quad }), ...(porte && { porte }), ...(regiao && { regiao_pais: regiao }), ...(busca && { busca }), ...(foco && { municipio: foco.ibge }) };
  const q = useQuery<Nacional>({ queryKey: ["radar-aps", base, "nacional", params], placeholderData: keepPreviousData,
    queryFn: () => api.get(`${base}/nacional`, { params }).then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando os municípios…</p>;
  if (!q.data) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data, meu = d.meu_municipio, grupo = porte || regiao ? "no grupo filtrado" : d.completo ? "no Brasil" : "entre os estados coletados";
  return <>
    <form onSubmit={e => { e.preventDefault(); setBusca(texto.trim()); setPagina(1); }} style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end", marginBottom: 16 }}>
      <Filtro rotulo="Quadrimestre" valor={d.quadrimestre ?? ""} onChange={mudar(setQuad)} opcoes={d.quadrimestres} />
      <Filtro rotulo="Componente" valor={recorte} onChange={mudar(aoRecorte)} opcoes={recortes} />
      <Filtro rotulo="População" valor={porte} onChange={mudar(setPorte)} opcoes={[{ id: "", nome: "Todas" }, ...portes]} />
      <Filtro rotulo="Região do país" valor={regiao} onChange={mudar(setRegiao)} opcoes={[{ id: "", nome: "Todas" }, ...d.regioes_pais.map(r => ({ id: r, nome: r }))]} />
      <label style={{ display: "grid", gap: 4, fontSize: 12.5, color: C.muted }}>Município
        <input value={texto} onChange={e => setTexto(e.target.value)} maxLength={60} placeholder="Nome"
          style={{ padding: "8px 12px", borderRadius: 8, border: `1px solid ${C.borda}`, fontSize: 14, width: 180, background: "#fff", color: "#191919" }} /></label>
      <button style={botao}>Buscar</button>
    </form>
    <Incompleto b={d} />
    <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))", marginBottom: 16 }}>
      {meu && <Numero rotulo={`Posição de ${meu.nome} ${grupo}`} valor={meu.posicao ? `${inteiro(meu.posicao)}º` : "—"}
        nota={`entre ${inteiro(d.avaliados)} municípios avaliados${meu.posicao_anterior && d.quadrimestre_anterior ? `; era ${inteiro(meu.posicao_anterior)}º no ${curto(d.quadrimestre_anterior)}` : ""}`} />}
      {meu && <Numero rotulo={`Índice de ${meu.nome}`} valor={n1(meu.indice)} nota={`mediana do grupo: ${n1(d.mediana)}`} />}
      {!meu && <Numero rotulo={`Mediana ${grupo}`} valor={n1(d.mediana)} nota={`${inteiro(d.avaliados)} municípios avaliados`} />}
    </div>
    <Cartao titulo={`Municípios, ${onde(d)}: ${recortes.find(r => r.id === recorte)?.nome}`}>
      {!d.municipios.length ? <p style={{ margin: 0, color: C.muted }}>Nenhum município encontrado.</p> :
        <div style={{ overflowX: "auto" }}><table style={tabela}>
          <thead><tr><th style={th}>Posição</th><th style={th}>Município</th><th style={th}>Estado</th><th style={thD}>Índice</th><th style={thD}>Anterior</th><th style={thD}>Avaliações</th></tr></thead>
          <tbody>{d.municipios.map(m => <tr key={m.ibge} style={{ borderTop: `1px solid ${C.borda}`, background: m.do_usuario ? C.linha : undefined }}>
            <td style={td}>{m.posicao ? `${inteiro(m.posicao)}º` : "—"}</td>
            <td style={td}><button style={{ ...linkBtn, fontWeight: m.do_usuario ? 700 : 500, textAlign: "left" }} onClick={() => aoAbrir(m.uf, m.ibge)}>{m.nome}</button></td>
            <td style={td}>{m.uf}</td><td style={{ ...tdD, fontWeight: 600 }}>{n1(m.indice)}</td><td style={{ ...tdD, color: C.muted }}>{n1(m.indice_anterior)}</td>
            <td style={{ ...tdD, color: C.muted }}>{inteiro(m.avaliacoes)}</td></tr>)}</tbody></table></div>}
      {d.paginas > 1 && <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginTop: 12, fontSize: 13.5 }}>
        <button style={{ ...linkBtn, opacity: d.pagina === 1 ? .45 : 1 }} disabled={d.pagina === 1} onClick={() => setPagina(d.pagina - 1)}>Anterior</button>
        <span>Página {d.pagina} de {d.paginas}</span>
        <button style={{ ...linkBtn, opacity: d.pagina === d.paginas ? .45 : 1 }} disabled={d.pagina === d.paginas} onClick={() => setPagina(d.pagina + 1)}>Próxima</button></div>}
    </Cartao></>;
}
