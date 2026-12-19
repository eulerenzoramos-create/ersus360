// src/components/RadarApsMunicipio.tsx — Radar APS: painel do município e ficha por equipe (/api/radar-aps/painel e /equipe)
// Área restrita: sempre o município da sessão. Notas e classificações são as do SIAPS; nada é recalculado aqui.
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Aviso, C, CLASSES, Cartao, Filtro, Numero, curto, erroDe, inteiro, linkBtn, n1, td, tdD, th, thD, type Op } from "./radarApsUi";

type Nota = { nota: number | null; classificacao: string | null; valida: boolean; homologada: boolean; revisada: boolean };
type Pend = { rotulo: string; situacao: string };
type Id = { ine: string; nome: string; tipo: string | null; ubs: string | null; cnes: string | null };
type Equipe = Id & { vinculo: Nota | null; vinculo_anterior: Nota | null; qualidade: Nota | null; qualidade_anterior: Nota | null;
  vinculadas: number | null; parametro: number | null; profissionais: number | null;
  pagamento: { situacao: string; ok: boolean; pendencias: Pend[]; parcela_rotulo: string } | null };
type Fonte = { fonte: string; ate: string | null; como_obter: string };
type Pos = { indice: number | null; posicao_uf: number | null; avaliados_uf: number; mediana_uf: number | null };
type Painel = { quadrimestre: string | null; quadrimestre_nome: string | null; quadrimestre_anterior: string | null; quadrimestres: Op[];
  preliminar: boolean; comparativo: { municipio: string; quadrimestre: string; recortes: (Op & Pos & { anterior: Pos | null })[] } | null; equipes: Equipe[];
  indicadores_avaliados: number; cvat_competencia: string | null; fontes: Fonte[];
  indicadores_atencao: { codigo: string | null; nome: string; tipo: string; peso: number | null; regular: number; suficiente: number; bom: number; otimo: number;
    abaixo_de_bom: { ine: string; equipe: string; classificacao: string; resultado: number | null }[] }[] };
type Ind = { codigo: string | null; nome: string; ficha_tecnica: string | null; nota_tecnica: string | null; resultado: number | null;
  numerador: number | null; denominador: number | null; classificacao: string | null; peso: number | null; conceito: number | null;
  nota: number | null; faixas: Record<string, string> | null; mensal: (number | null)[] | null };
type Cvat = { competencia: string; preliminar: boolean; parametro: number | null; cadastradas: number | null; acompanhadas: number | null;
  vinculadas: number | null; nota: number | null };
type Pag = { parcela: string; parcela_rotulo: string; situacao: string; ok: boolean; pendencias: Pend[] };
type Ficha = Id & { quadrimestre: string | null; quadrimestre_nome: string | null; preliminar: boolean;
  componentes: (Nota & { componente: string; indicadores: Ind[] })[]; historico: (Nota & { quadrimestre: string; componente: string })[];
  cvat: Cvat[]; composicao: { ativa: boolean; profissionais: number; competencia: string; estabelecimentos: { cnes: string; nome: string }[];
    ocupacoes: { ocupacao: string; quantidade: number; ch_total: number; entrada_mais_recente: string | null }[] } | null;
  pagamentos: Pag[]; equipe_de_referencia: { ine: string; nome: string } | null; bucal_vinculadas: { ine: string; nome: string }[];
  faixas_fonte: string; fontes: Fonte[] };

const COMPONENTE: Record<string, string> = { CVAT: "Vínculo e acompanhamento", QUALIDADE: "Qualidade" };
const ROTULO: Record<string, string> = Object.fromEntries(CLASSES);
// cor só reforça o rótulo, que está sempre escrito
const COR: Record<string, string> = { otimo: "#1d4ed8", bom: "#15803d", suficiente: "#b45309", regular: "#b91c1c" };
export const n2 = (v: number | null | undefined) => v == null ? "—" : v.toLocaleString("pt-BR", { maximumFractionDigits: 2 });
const data = (v: string | null) => v ? v.slice(0, 10).split("-").reverse().join("/") : "—";
export const mes = (c: string) => { const l = c.replace("-", ""); return `${l.slice(4, 6)}/${l.slice(0, 4)}`; };
const tabela = { width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" } as const;
const borda = { borderTop: `1px solid ${C.borda}` };
const pequeno = { fontSize: 12.5, color: C.muted } as const;

export function Classe({ c }: { c: string | null | undefined }) {
  if (!c) return <span style={{ color: C.muted }}>Sem classificação</span>;
  return <span style={{ display: "inline-flex", alignItems: "center", gap: 6, whiteSpace: "nowrap" }}>
    <i style={{ width: 9, height: 9, borderRadius: 9, background: COR[c] ?? "#8a8a8a" }} />{ROTULO[c] ?? c}</span>;
}

const SITUACAO: Record<string, string> = { contribui: "Contribui", nao_explica: "Não explica", verificar: "Verificar", sem_dado: "Sem dado para testar" };
const CONFIANCA: Record<string, string> = { alta: "alta", media: "média", baixa: "baixa" };

export function Causas({ causas }: { causas: { id: string; nome: string; situacao: string; confianca: string | null; evidencia: string }[] }) {
  return <div style={{ overflowX: "auto" }}><table style={tabela}>
    <thead><tr><th style={th}>Hipótese</th><th style={th}>Resultado do teste</th><th style={th}>Evidência</th></tr></thead>
    <tbody>{causas.map(x => <tr key={x.id} style={{ ...borda, verticalAlign: "top" }}><td style={{ ...td, minWidth: 170 }}>{x.nome}</td>
      <td style={{ ...td, whiteSpace: "nowrap", fontWeight: x.situacao === "contribui" || x.situacao === "verificar" ? 700 : 400 }}>{SITUACAO[x.situacao]}
        {x.confianca && <div style={{ ...pequeno, fontWeight: 400 }}>confiança {CONFIANCA[x.confianca]}</div>}</td>
      <td style={{ ...td, minWidth: 280 }}>{x.evidencia}</td></tr>)}</tbody></table></div>;
}

function NotaCelula({ n, ant }: { n: Nota | null; ant?: Nota | null }) {
  if (!n) return <span style={{ color: C.muted }}>—</span>;
  return <div><b>{n2(n.nota)}</b> <Classe c={n.classificacao} />
    {ant && <div style={pequeno}>era {n2(ant.nota)}</div>}
    {!n.valida && <div style={pequeno}>Equipe não válida no SIAPS</div>}</div>;
}

function Pagamento({ p }: { p: { situacao: string; ok: boolean; pendencias: Pend[] } | null }) {
  if (!p) return <span style={{ color: C.muted }}>Sem registro</span>;
  return <div>{p.ok ? "Sem pendência" : <b style={{ color: COR.regular }}>Com pendência</b>}
    {p.pendencias.map(x => <div key={x.rotulo} style={pequeno}>{x.rotulo}: {x.situacao.toLowerCase()}</div>)}</div>;
}

function Fontes({ fontes }: { fontes: Fonte[] }) {
  return <Cartao titulo="Até quando vão os dados"><div style={{ overflowX: "auto" }}><table style={tabela}>
    <thead><tr><th style={th}>Fonte</th><th style={th}>Último período</th><th style={th}>Como atualizar</th></tr></thead>
    <tbody>{fontes.map(f => <tr key={f.fonte} style={borda}><td style={td}>{f.fonte}</td>
      <td style={{ ...td, whiteSpace: "nowrap" }}>{f.ate ?? <b>Sem dados</b>}</td><td style={{ ...td, color: C.muted }}>{f.como_obter}</td></tr>)}</tbody>
  </table></div></Cartao>;
}

const Preliminar = () => <Aviso>Resultado preliminar: o quadrimestre ainda não consta na área pública do SIAPS e pode mudar até a publicação.</Aviso>;

export function MeuMunicipio({ abrirEquipe }: { abrirEquipe: (ine: string) => void }) {
  const { ibge } = useMunicipioAtivo();
  const [quad, setQuad] = useState("");
  const q = useQuery<Painel>({ queryKey: ["radar-aps-painel", ibge, quad], placeholderData: p => p,
    queryFn: () => api.get("/api/radar-aps/painel", { params: quad ? { quadrimestre: quad } : {} }).then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando o município…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data!;
  const geral = d.comparativo?.recortes.find(r => r.id === "geral");
  const comPend = d.equipes.filter(e => e.pagamento && !e.pagamento.ok);
  const parcela = d.equipes.find(e => e.pagamento)?.pagamento?.parcela_rotulo;
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))" }}>
        {geral && <Numero rotulo={`Posição de ${d.comparativo!.municipio} no Amazonas`} valor={geral.posicao_uf ? `${geral.posicao_uf}º` : "—"}
          nota={`entre ${geral.avaliados_uf} avaliados, ${d.comparativo!.quadrimestre}`} />}
        <Numero rotulo="Equipes acompanhadas" valor={String(d.equipes.length)} nota="SIAPS e e-Gestor" />
        <Numero rotulo="Indicadores com equipe abaixo de Bom" valor={d.quadrimestre ? String(d.indicadores_atencao.length) : "—"}
          nota={d.quadrimestre ? `de ${d.indicadores_avaliados} avaliados, contando dimensões do vínculo` : "sem avaliação por equipe"} />
        <Numero rotulo="Equipes com pendência no pagamento" valor={parcela ? String(comPend.length) : "—"} nota={parcela ?? "sem dados do e-Gestor"} />
      </div>

      {d.comparativo && <Cartao titulo={`Índice no Radar, ${d.comparativo.quadrimestre}`}>
        <div style={{ overflowX: "auto" }}><table style={tabela}>
          <thead><tr><th style={th}>Componente</th><th style={thD}>Índice</th><th style={thD}>Anterior</th><th style={thD}>Mediana do AM</th><th style={thD}>Posição</th></tr></thead>
          <tbody>{d.comparativo.recortes.map(r => <tr key={r.id} style={borda}><td style={td}>{r.nome}</td>
            <td style={{ ...tdD, fontWeight: 600 }}>{n1(r.indice)}</td><td style={{ ...tdD, color: C.muted }}>{n1(r.anterior?.indice)}</td>
            <td style={tdD}>{n1(r.mediana_uf)}</td><td style={tdD}>{r.posicao_uf ? `${r.posicao_uf}º de ${r.avaliados_uf}` : "—"}</td></tr>)}</tbody>
        </table></div>
        <p style={{ ...pequeno, margin: "10px 0 0" }}>Índice próprio do ERSUS360, de 0 a 100. Não é nota do Ministério da Saúde.</p>
      </Cartao>}

      {!d.equipes.length ? <Cartao><b>Ainda não há dados por equipe deste município.</b>
        <p style={{ margin: "6px 0 0", color: C.muted }}>Veja abaixo como obter cada fonte.</p></Cartao> : <>
        {d.quadrimestre && <div style={{ display: "flex" }}><Filtro rotulo="Quadrimestre das notas por equipe" valor={d.quadrimestre} onChange={setQuad} opcoes={d.quadrimestres} /></div>}
        {d.preliminar && <div style={{ marginBottom: -14 }}><Preliminar /></div>}
        <Cartao titulo={`Equipes${d.quadrimestre_nome ? `, ${d.quadrimestre_nome}` : ""}`}>
          <div style={{ overflowX: "auto" }}><table style={tabela}>
            <thead><tr><th style={th}>Equipe</th><th style={th}>Tipo</th><th style={th}>Vínculo (0 a 10)</th><th style={th}>Qualidade (0 a 10)</th>
              <th style={thD}>Pessoas vinculadas{d.cvat_competencia && `, ${d.cvat_competencia}`}</th><th style={thD}>Profissionais</th><th style={th}>Pagamento</th></tr></thead>
            <tbody>{d.equipes.map(e => <tr key={e.ine} style={{ ...borda, verticalAlign: "top" }}>
              <td style={td}><button style={{ ...linkBtn, fontWeight: 600, textAlign: "left" }} onClick={() => abrirEquipe(e.ine)}>{e.nome}</button>
                <div style={pequeno}>{e.ubs ?? "UBS não informada"}</div></td>
              <td style={td}>{e.tipo ?? "—"}</td><td style={td}><NotaCelula n={e.vinculo} ant={e.vinculo_anterior} /></td>
              <td style={td}><NotaCelula n={e.qualidade} ant={e.qualidade_anterior} /></td>
              <td style={tdD}>{inteiro(e.vinculadas)}{e.parametro != null && <div style={pequeno}>parâmetro {inteiro(e.parametro)}</div>}</td>
              <td style={tdD}>{inteiro(e.profissionais)}</td><td style={td}><Pagamento p={e.pagamento} /></td></tr>)}</tbody>
          </table></div>
          <p style={{ ...pequeno, margin: "10px 0 0" }}>Notas e classificações do SIAPS. Traço indica que a fonte não traz o dado para a equipe, e não nota zero.</p>
        </Cartao>
        {d.quadrimestre && <Cartao titulo="Indicadores com equipe abaixo de Bom">
          {!d.indicadores_atencao.length ? <p style={{ margin: 0, color: C.muted }}>Nenhuma equipe válida em Suficiente ou Regular neste quadrimestre.</p> :
          <div style={{ overflowX: "auto" }}><table style={tabela}>
            <thead><tr><th style={th}>Indicador</th><th style={th}>Tipo</th><th style={thD}>Regular</th><th style={thD}>Suficiente</th><th style={thD}>Bom ou Ótimo</th><th style={th}>Equipes</th></tr></thead>
            <tbody>{d.indicadores_atencao.map(i => <tr key={i.tipo + i.nome} style={{ ...borda, verticalAlign: "top" }}>
              <td style={td}>{i.codigo && <b>{i.codigo} </b>}{i.nome}</td><td style={td}>{i.tipo}</td>
              <td style={{ ...tdD, fontWeight: i.regular ? 700 : 400 }}>{i.regular}</td><td style={tdD}>{i.suficiente}</td><td style={tdD}>{i.bom + i.otimo}</td>
              <td style={td}>{i.abaixo_de_bom.map((e, k) => <span key={e.ine}>{k > 0 && ", "}
                <button style={linkBtn} onClick={() => abrirEquipe(e.ine)}>{e.equipe}</button></span>)}</td></tr>)}</tbody>
          </table></div>}
        </Cartao>}
      </>}
      <Fontes fontes={d.fontes} />
    </div>
  );
}

export function FichaEquipe({ ine, escolher, verVinculo }: { ine: string | null; escolher: (ine: string) => void; verVinculo: (ine: string) => void }) {
  const { ibge } = useMunicipioAtivo();
  const p = useQuery<Painel>({ queryKey: ["radar-aps-painel", ibge, ""], queryFn: () => api.get("/api/radar-aps/painel").then(r => r.data) });
  const atual = ine ?? p.data?.equipes[0]?.ine ?? null;
  const q = useQuery<Ficha>({ queryKey: ["radar-aps-equipe", ibge, atual], enabled: !!atual, retry: false,
    queryFn: () => api.get(`/api/radar-aps/equipe/${atual}`).then(r => r.data) });
  if (p.isLoading) return <p style={{ color: C.muted }}>Carregando as equipes…</p>;
  if (p.isError) return <Aviso>{erroDe(p.error)}</Aviso>;
  if (!p.data!.equipes.length) return <div style={{ display: "grid", gap: 16 }}><Cartao><b>Ainda não há dados por equipe deste município.</b></Cartao>
    <Fontes fontes={p.data!.fontes} /></div>;
  const lista = p.data!.equipes.map(e => ({ id: e.ine, nome: `${e.tipo ?? "Equipe"} ${e.nome}` }));
  const opcoes = lista.some(o => o.id === atual) ? lista : [{ id: atual!, nome: q.data?.nome ?? "Escolha uma equipe" }, ...lista];
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex" }}><Filtro rotulo="Equipe" valor={atual!} onChange={escolher} opcoes={opcoes} /></div>
      {q.isLoading && <p style={{ color: C.muted }}>Carregando a ficha…</p>}
      {q.isError && <Aviso>{erroDe(q.error)}</Aviso>}
      {q.data && <Detalhe key={q.data.ine} e={q.data} escolher={escolher} verVinculo={verVinculo} />}
    </div>
  );
}

function Detalhe({ e, escolher, verVinculo }: { e: Ficha; escolher: (ine: string) => void; verVinculo: (ine: string) => void }) {
  const liga = (x: { ine: string; nome: string }) => <button key={x.ine} style={{ ...linkBtn, marginRight: 8 }} onClick={() => escolher(x.ine)}>{x.nome}</button>;
  const quads = [...new Set(e.historico.map(h => h.quadrimestre))];
  const em = (q: string, c: string) => e.historico.find(h => h.quadrimestre === q && h.componente === c) ?? null;
  return <>
    <Cartao titulo={`${e.tipo ?? "Equipe"} ${e.nome}`}>
      <dl style={{ display: "grid", gap: "10px 24px", gridTemplateColumns: "repeat(auto-fit,minmax(180px,1fr))", margin: 0, fontSize: 13.5 }}>
        <Dado t="INE">{e.ine}</Dado><Dado t="Unidade">{e.ubs ?? "Não informada"}{e.cnes && ` (CNES ${e.cnes})`}</Dado>
        {e.equipe_de_referencia && <Dado t="Equipe de referência">{liga(e.equipe_de_referencia)}</Dado>}
        {e.bucal_vinculadas.length > 0 && <Dado t="Saúde bucal vinculada">{e.bucal_vinculadas.map(liga)}</Dado>}
      </dl>
    </Cartao>
    {e.preliminar && <div style={{ marginBottom: -14 }}><Preliminar /></div>}
    {!e.componentes.length && <Cartao><b>Sem avaliação quadrimestral capturada para esta equipe.</b>
      <p style={{ margin: "6px 0 0", color: C.muted }}>Não significa nota zero: o SIAPS ainda não devolveu resultado para ela no ERSUS360.</p></Cartao>}
    {e.tipo === "eSFR" && !e.componentes.some(c => c.componente === "CVAT") &&
      <Aviso>O SIAPS não traz avaliação de vínculo para esta equipe ribeirinha. O parâmetro de pessoas da eSFR ainda precisa de confirmação oficial, por isso não é estimado aqui.</Aviso>}
    {e.componentes.map(c => <Componente key={c.componente} c={c} quad={e.quadrimestre_nome!} fonte={e.faixas_fonte} />)}

    <div style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,420px),1fr))", alignItems: "start" }}>
      {quads.length > 0 && <Cartao titulo="Evolução entre quadrimestres"><div style={{ overflowX: "auto" }}><table style={tabela}>
        <thead><tr><th style={th}>Quadrimestre</th><th style={th}>Vínculo</th><th style={th}>Qualidade</th></tr></thead>
        <tbody>{quads.map(q => <tr key={q} style={borda}><td style={td}>{curto(q)}</td><td style={td}><NotaCelula n={em(q, "CVAT")} /></td>
          <td style={td}><NotaCelula n={em(q, "QUALIDADE")} /></td></tr>)}</tbody></table></div></Cartao>}
      {e.cvat.length > 0 && <Cartao titulo="Vínculo mês a mês"><p style={{ margin: "0 0 8px", fontSize: 13.5 }}><button style={linkBtn} onClick={() => verVinculo(e.ine)}>Ver o cálculo, as causas e a simulação</button></p><div style={{ overflowX: "auto" }}><table style={tabela}>
        <thead><tr><th style={th}>Mês</th><th style={thD}>Cadastradas</th><th style={thD}>Acompanhadas</th><th style={thD}>Vinculadas</th><th style={thD}>Parâmetro</th><th style={thD}>Nota</th></tr></thead>
        <tbody>{e.cvat.map(c => <tr key={c.competencia} style={borda}><td style={td}>{mes(c.competencia)}{c.preliminar && <div style={pequeno}>preliminar</div>}</td>
          <td style={tdD}>{inteiro(c.cadastradas)}</td><td style={tdD}>{inteiro(c.acompanhadas)}</td><td style={tdD}>{inteiro(c.vinculadas)}</td>
          <td style={tdD}>{inteiro(c.parametro)}</td><td style={tdD}>{n2(c.nota)}</td></tr>)}</tbody></table></div></Cartao>}
      <Cartao titulo={`Composição no CNES${e.composicao ? `, ${e.composicao.competencia}` : ""}`}>
        {!e.composicao ? <p style={{ margin: 0, color: C.muted }}>Esta equipe não está no último retrato do CNES guardado.</p> : <>
          {!e.composicao.ativa && <Aviso>Equipe desativada no CNES.</Aviso>}
          {!e.composicao.ocupacoes.length ? <p style={{ margin: 0, color: C.muted }}>Nenhum profissional ativo na equipe.</p> :
          <div style={{ overflowX: "auto" }}><table style={tabela}>
            <thead><tr><th style={th}>Ocupação</th><th style={thD}>Pessoas</th><th style={thD}>Horas por semana</th><th style={thD}>Entrada mais recente</th></tr></thead>
            <tbody>{e.composicao.ocupacoes.map(o => <tr key={o.ocupacao} style={borda}><td style={td}>{o.ocupacao}</td><td style={tdD}>{o.quantidade}</td>
              <td style={tdD}>{o.ch_total}</td><td style={tdD}>{data(o.entrada_mais_recente)}</td></tr>)}</tbody></table></div>}</>}
      </Cartao>
      <Cartao titulo="Pagamento no e-Gestor">
        {!e.pagamentos.length ? <p style={{ margin: 0, color: C.muted }}>Sem registro desta equipe nas parcelas guardadas.</p> : <table style={tabela}>
          <thead><tr><th style={th}>Parcela</th><th style={th}>Situação</th></tr></thead>
          <tbody>{e.pagamentos.map(x => <tr key={x.parcela} style={{ ...borda, verticalAlign: "top" }}><td style={td}>{x.parcela_rotulo}</td><td style={td}><Pagamento p={x} /></td></tr>)}</tbody></table>}
      </Cartao>
    </div>
    <Fontes fontes={e.fontes} />
  </>;
}

function Dado({ t, children }: { t: string; children: ReactNode }) {
  return <div><dt style={pequeno}>{t}</dt><dd style={{ margin: 0 }}>{children}</dd></div>;
}

function Componente({ c, quad, fonte }: { c: Ficha["componentes"][number]; quad: string; fonte: string }) {
  const qualidade = c.componente === "QUALIDADE";
  return <Cartao titulo={`${COMPONENTE[c.componente] ?? c.componente}, ${quad}`}>
    <p style={{ margin: "0 0 10px", fontSize: 14 }}>Nota final <b>{n2(c.nota)}</b> de 10 <span style={{ marginLeft: 8 }}><Classe c={c.classificacao} /></span>
      {!c.valida && <span style={{ ...pequeno, marginLeft: 8 }}>Equipe não válida para este componente no SIAPS</span>}
      {c.revisada && <span style={{ ...pequeno, marginLeft: 8 }}>Nota revisada pelo SIAPS depois da primeira captura</span>}</p>
    <div style={{ overflowX: "auto" }}><table style={tabela}>
      <thead><tr><th style={th}>{qualidade ? "Indicador" : "Dimensão"}</th><th style={thD}>Resultado</th>{qualidade && <th style={thD}>Numerador / denominador</th>}<th style={th}>Classificação</th>
        {qualidade && <><th style={thD}>Conceito × peso</th><th style={thD}>Nota</th></>}</tr></thead>
      <tbody>{c.indicadores.map(i => <tr key={i.codigo ?? i.nome} style={{ ...borda, verticalAlign: "top" }}>
        <td style={{ ...td, minWidth: 190 }}>{i.codigo && <b>{i.codigo} </b>}{i.nome}
          {qualidade && <details style={pequeno}><summary style={{ cursor: "pointer" }}>Faixas e ficha técnica</summary>
            {i.faixas ? CLASSES.map(([k, r]) => <div key={k} style={k === i.classificacao ? { color: "#191919", fontWeight: 600 } : undefined}>{r}: {i.faixas![k]}</div>)
              : <div>Faixas não cadastradas para este período.</div>}
            {i.ficha_tecnica && <a href={i.ficha_tecnica} target="_blank" rel="noreferrer">Abrir a ficha do Ministério da Saúde</a>}</details>}
          {i.mensal && <div style={pequeno}>Por mês: {i.mensal.map(n2).join(" | ")}</div>}</td>
        <td style={{ ...tdD, fontWeight: 600 }}>{n2(i.resultado)}</td>
        {qualidade && <td style={{ ...tdD, whiteSpace: "nowrap" }}>{i.numerador == null && i.denominador == null ? "—" : `${n2(i.numerador)} / ${n2(i.denominador)}`}</td>}
        <td style={td}><Classe c={i.classificacao} /></td>
        {qualidade && <><td style={{ ...tdD, whiteSpace: "nowrap" }}>{i.conceito == null || i.peso == null ? "—" : `${n2(i.conceito)} × ${n2(i.peso)}`}</td>
          <td style={{ ...tdD, fontWeight: 600 }}>{n2(i.nota)}</td></>}
      </tr>)}</tbody></table></div>
    <p style={{ ...pequeno, margin: "10px 0 0" }}>{qualidade
      ? `A nota final é a soma das notas dos indicadores. Resultado não é nota: ele define a classificação, que vira conceito. ${fonte}.`
      : "Nota e classificação publicadas pelo SIAPS."}</p>
  </Cartao>;
}
