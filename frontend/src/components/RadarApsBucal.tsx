// src/components/RadarApsBucal.tsx — Radar APS: investigação da saúde bucal (/api/radar-aps/bucal)
// Área restrita: sempre o município da sessão. Dentista aparece só como quantidade, carga horária e data de entrada.
import { useEffect, useState } from "react";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Causas, Classe, mes, n2 } from "./RadarApsMunicipio";
import { Aviso, C, Cartao, Filtro, Numero, botao, erroDe, inteiro, linkBtn, lista, n1, td, tdD, th, thD } from "./radarApsUi";

type Prod = Record<string, number | null>;
type Ind = { nm: number | null; dn: number | null; resultado: number | null; classificacao: string | null };
type Mes = { competencia: string; indicadores: Record<string, Ind>; producao: Prod; sem_producao: boolean;
  dentista: { situacao: "sim" | "nao" | "datas" | "sem_dado"; quantidade: number | null; ch: number | null };
  sisab: { recebidos: number; aprovados: number; reprovados: number; motivos: string[]; pct_reprovados: number | null; preliminar: boolean } | null };
type Causa = { id: string; nome: string; situacao: string; confianca: string | null; evidencia: string };
type Par = { nome: string; antes: number | null; depois: number | null };
type Comp = { antes: string[]; depois: string[]; producao: (Par & { id: string })[]; indicadores: (Par & { codigo: string })[] };
type Eq = { ine: string; nome: string; meses: Mes[]; naturezas: Causa[]; comparacao: Comp | null;
  cnes: { competencia: string; ativa: boolean; dentistas: number; ch: number; entrada: string | null; referencia: string[] } | null;
  continuidade: { iniciados: number; concluidos: number; meses: number; parados: string[]; ausentes: string[] } };
type Painel = { situacao_dado: string; competencias: string[]; periodo_recente: string[]; producao_rotulos: { id: string; nome: string }[];
  indicadores: { codigo: string; nome: string; ficha_tecnica: string; comprometem: { ine: string; equipe: string; meses_abaixo: number; meses: number; media: number | null }[] }[];
  equipes: Eq[]; municipio: { competencia: string; producao: Prod }[]; comparacao: Comp | null; retratos: string[]; sisab: string[]; limites: string[] };

const SITUACAO: Record<string, string> = { contribui: "Contribui", nao_explica: "Não explica", verificar: "Verificar", sem_dado: "Sem dado" };
const tabela = { width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" } as const;
const borda = { borderTop: `1px solid ${C.borda}`, verticalAlign: "top" } as const;
const pequeno = { fontSize: 12.5, color: C.muted } as const;
const rolar = { overflowX: "auto" } as const;
const meses = (c: string[]) => c.map(mes).join(", ");
const GUARDADO_EM = "radar-aps-treinamento-";
const lerTreino = (ibge: string) => { try { return localStorage.getItem(GUARDADO_EM + ibge) ?? ""; } catch { return ""; } };

export function SaudeBucal({ ine, escolher }: { ine: string | null; escolher: (ine: string) => void }) {
  const { ibge } = useMunicipioAtivo();
  const [treino, setTreino] = useState(() => lerTreino(ibge));
  const q = useQuery<Painel>({ queryKey: ["radar-aps-bucal", ibge, treino], placeholderData: keepPreviousData,
    queryFn: () => api.get("/api/radar-aps/bucal", { params: treino ? { treinamento: treino } : {} }).then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando a saúde bucal…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data!;
  if (d.situacao_dado !== "oficial") return <Cartao><b>Faltam os resultados mensais do SIAPS.</b>
    <p style={{ margin: "6px 0 0", color: C.muted }}>Faça a captura da área logada do SIAPS em eGestor. Ela traz os seis indicadores de saúde bucal por equipe e mês.</p></Cartao>;
  const guardar = (v: string) => { setTreino(v); try { localStorage.setItem(GUARDADO_EM + ibge, v); } catch { /* sem armazenamento local */ } };
  const ult = d.competencias[d.competencias.length - 1];
  const doMes = d.equipes.flatMap(e => e.meses.filter(m => m.competencia === ult));
  const total = d.municipio[d.municipio.length - 1].producao;
  const comCnes = d.equipes.filter(e => e.cnes);
  const semDentista = comCnes.filter(e => e.cnes!.dentistas === 0);
  const e = d.equipes.find(x => x.ine === ine) ?? d.equipes[0];
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end", justifyContent: "space-between" }}>
        <Filtro rotulo="Mês do treinamento da equipe" valor={d.competencias.includes(treino) ? treino : ""} onChange={guardar}
          opcoes={[{ id: "", nome: "Não comparar" }, ...d.competencias.map(c => ({ id: c, nome: mes(c) }))]} />
        <Sisab faltam={d.periodo_recente.filter(c => !d.sisab.includes(c))} recentes={d.periodo_recente} />
      </div>
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))" }}>
        <Numero rotulo={`Primeiras consultas em ${mes(ult)}`} valor={inteiro(total.consultas)} nota={`${inteiro(total.concluidos)} tratamentos concluídos`} />
        <Numero rotulo={`Procedimentos individuais em ${mes(ult)}`} valor={inteiro(total.procedimentos)} nota={`${inteiro(total.preventivos)} preventivos`} />
        <Numero rotulo={`Equipes sem produção em ${mes(ult)}`} valor={`${doMes.filter(m => m.sem_producao).length} de ${doMes.length}`} nota="os seis indicadores zerados" />
        <Numero rotulo="Equipes sem dentista no CNES" valor={comCnes.length ? `${semDentista.length} de ${comCnes.length}` : "—"}
          nota={comCnes.length ? `competência ${comCnes[0].cnes!.competencia}` : "retrato do CNES não coletado"} />
      </div>

      <Cartao titulo="Produção do município por mês">
        <TabelaProducao rotulos={d.producao_rotulos} colunas={d.municipio} />
        <p style={{ ...pequeno, margin: "10px 0 0" }}>Soma das equipes de saúde bucal, com as quantidades dos indicadores B1 a B6 do SIAPS.</p>
      </Cartao>
      {d.comparacao && <Comparacao titulo="Antes e depois do treinamento: município" c={d.comparacao} treino={treino} />}

      <Cartao titulo={`Equipes que comprometem cada indicador, ${meses(d.periodo_recente)}`}>
        <div style={rolar}><table style={tabela}>
          <thead><tr><th style={th}>Indicador</th><th style={th}>Equipes em Regular ou Suficiente</th></tr></thead>
          <tbody>{d.indicadores.map(i => <tr key={i.codigo} style={borda}>
            <td style={{ ...td, minWidth: 210 }}><a href={i.ficha_tecnica} target="_blank" rel="noreferrer" style={{ color: "#1757ac" }}>{i.codigo}. {i.nome}</a></td>
            <td style={{ ...td, minWidth: 260 }}>{i.comprometem.length ? i.comprometem.map((x, n) => <span key={x.ine}>{n > 0 && ", "}
              <button style={linkBtn} onClick={() => escolher(x.ine)}>{x.equipe}</button> ({x.meses_abaixo} de {x.meses} {x.meses > 1 ? "meses" : "mês"})</span>)
              : <span style={{ color: C.muted }}>Nenhuma</span>}</td></tr>)}</tbody>
        </table></div>
      </Cartao>

      <Cartao titulo={`O que pode explicar o resultado de cada equipe, ${meses(d.periodo_recente)}`}>
        <div style={rolar}><table style={tabela}>
          <thead><tr><th style={th}>Equipe</th><th style={th}>Dentista no CNES</th><th style={thD}>Procedimentos em {mes(ult)}</th>
            <th style={th}>Recursos humanos</th><th style={th}>Registro e envio</th><th style={th}>Assistência</th></tr></thead>
          <tbody>{d.equipes.map(x => { const m = x.meses.find(y => y.competencia === ult);
            return <tr key={x.ine} style={{ ...borda, background: x.ine === e.ine ? C.linha : undefined }}>
              <td style={{ ...td, minWidth: 130 }}><button style={{ ...linkBtn, fontWeight: 600, textAlign: "left" }} onClick={() => escolher(x.ine)}>{x.nome}</button></td>
              <td style={td}>{!x.cnes ? "Sem retrato" : x.cnes.dentistas ? `${x.cnes.dentistas}, ${x.cnes.ch} h` : <b>Nenhum</b>}</td>
              <td style={tdD}>{m ? inteiro(m.producao.procedimentos) : "sem resultado"}</td>
              {["rh", "registro", "assistencia"].map(id => { const s = x.naturezas.find(n => n.id === id)?.situacao ?? "sem_dado";
                return <td key={id} style={{ ...td, fontWeight: s === "contribui" || s === "verificar" ? 700 : 400, color: s === "sem_dado" ? C.muted : undefined }}>{SITUACAO[s]}</td>; })}
            </tr>; })}</tbody>
        </table></div>
      </Cartao>

      <Equipe e={e} rotulos={d.producao_rotulos} inds={d.indicadores} treino={treino} />
      <Cartao titulo="O que estas fontes não mostram"><ul style={lista}>{d.limites.map(l => <li key={l}>{l}</li>)}</ul></Cartao>
    </div>
  );
}

function TabelaProducao({ rotulos, colunas }: { rotulos: { id: string; nome: string }[]; colunas: { competencia: string; producao: Prod }[] }) {
  return <div style={rolar}><table style={tabela}>
    <thead><tr><th style={th}>Produção</th>{colunas.map(c => <th key={c.competencia} style={thD}>{mes(c.competencia)}</th>)}</tr></thead>
    <tbody>{rotulos.map(r => <tr key={r.id} style={borda}><td style={{ ...td, minWidth: 200 }}>{r.nome}</td>
      {colunas.map(c => <td key={c.competencia} style={tdD}>{inteiro(c.producao[r.id])}</td>)}</tr>)}</tbody></table></div>;
}

function Equipe({ e, rotulos, inds, treino }: { e: Eq; rotulos: { id: string; nome: string }[]; inds: Painel["indicadores"]; treino: string }) {
  const c = e.continuidade;
  return <>
    <Cartao titulo={`${e.nome}: o que os dados mostram`}>
      {e.cnes && <p style={{ margin: "0 0 12px", fontSize: 14 }}>No CNES de {e.cnes.competencia}: {e.cnes.dentistas ? `${e.cnes.dentistas} dentista${e.cnes.dentistas > 1 ? "s" : ""}, ${e.cnes.ch} h semanais` : "nenhum dentista"}
        {e.cnes.entrada && `, última entrada em ${e.cnes.entrada.slice(0, 10).split("-").reverse().join("/")}`}. {e.cnes.referencia.length > 0 && `Equipe de referência: ${e.cnes.referencia.join(", ")}.`}</p>}
      {e.naturezas.length ? <Causas causas={e.naturezas} /> : <p style={{ margin: 0, color: C.muted }}>O SIAPS não traz resultado desta equipe no quadrimestre atual.</p>}
    </Cartao>
    <Cartao titulo={`${e.nome}: mês a mês`}>
      <div style={rolar}><table style={tabela}>
        <thead><tr><th style={th}>Dado</th>{e.meses.map(m => <th key={m.competencia} style={thD}>{mes(m.competencia)}</th>)}</tr></thead>
        <tbody>
          <tr style={borda}><td style={td}>Dentista no CNES</td>{e.meses.map(m => <td key={m.competencia} style={tdD}>
            {{ sim: `${m.dentista.quantidade}, ${m.dentista.ch} h`, nao: "nenhum", datas: "sim, pelas datas", sem_dado: "sem dado" }[m.dentista.situacao]}</td>)}</tr>
          <tr style={borda}><td style={td}>Registros no SISAB</td>{e.meses.map(m => <td key={m.competencia} style={tdD}>{!m.sisab ? "não consultado" : <>{inteiro(m.sisab.recebidos)}
            {m.sisab.reprovados > 0 && <div style={pequeno}>{inteiro(m.sisab.reprovados)} reprovados</div>}</>}</td>)}</tr>
          {rotulos.map(r => <tr key={r.id} style={borda}><td style={{ ...td, minWidth: 200 }}>{r.nome}</td>{e.meses.map(m => <td key={m.competencia} style={tdD}>{inteiro(m.producao[r.id])}</td>)}</tr>)}
          {inds.map(i => <tr key={i.codigo} style={borda}><td style={{ ...td, minWidth: 200 }}>{i.codigo}. {i.nome}</td>{e.meses.map(m => { const v = m.indicadores[i.codigo];
            return <td key={m.competencia} style={tdD}>{v ? <><b>{n2(v.resultado)}%</b><div style={{ fontSize: 12.5 }}><Classe c={v.classificacao} /></div></> : "—"}</td>; })}</tr>)}
        </tbody></table></div>
      <p style={{ margin: "12px 0 0", fontSize: 14 }}>Em {c.meses} {c.meses > 1 ? "meses" : "mês"}, a equipe iniciou <b>{inteiro(c.iniciados)}</b> tratamentos e concluiu <b>{inteiro(c.concluidos)}</b>.
        {c.parados.length > 0 && ` Ficou sem produção em ${meses(c.parados)}.`}{c.ausentes.length > 0 && ` O SIAPS não trouxe resultado em ${meses(c.ausentes)}.`}</p>
      <p style={{ ...pequeno, margin: "4px 0 0" }}>A conclusão pode ser de tratamento iniciado antes desse período.</p>
    </Cartao>
    {e.comparacao && <Comparacao titulo={`Antes e depois do treinamento: ${e.nome}`} c={e.comparacao} treino={treino} />}
  </>;
}

function Comparacao({ titulo, c, treino }: { titulo: string; c: Comp; treino: string }) {
  if (!c.antes.length || !c.depois.length) return <Cartao titulo={titulo}><p style={{ margin: 0, color: C.muted }}>
    Ainda não há mês {c.antes.length ? "depois" : "antes"} de {mes(treino)} com resultado no SIAPS para comparar.</p></Cartao>;
  const linha = (x: Par, unidade: string) => <tr key={x.nome} style={borda}><td style={{ ...td, minWidth: 220 }}>{x.nome}</td>
    <td style={tdD}>{n1(x.antes)}{x.antes != null && unidade}</td><td style={tdD}>{n1(x.depois)}{x.depois != null && unidade}</td>
    <td style={tdD}>{x.antes == null || x.depois == null ? "—" : `${x.depois > x.antes ? "+" : ""}${n1(x.depois - x.antes)}`}</td></tr>;
  return <Cartao titulo={titulo}>
    <p style={{ margin: "0 0 10px", fontSize: 13.5 }}>Média mensal de {meses(c.antes)} contra {meses(c.depois)}. O mês do treinamento fica fora da conta.</p>
    <div style={rolar}><table style={tabela}>
      <thead><tr><th style={th}>Medida</th><th style={thD}>Antes</th><th style={thD}>Depois</th><th style={thD}>Diferença</th></tr></thead>
      <tbody>{c.producao.map(x => linha(x, ""))}{c.indicadores.map(x => linha({ ...x, nome: `${x.codigo}. ${x.nome}` }, "%"))}</tbody></table></div>
    <p style={{ ...pequeno, margin: "10px 0 0" }}>A diferença não prova que o treinamento causou a mudança. Entrada ou saída de dentista, férias e ações nas escolas também mudam os números.
      {(c.antes.length < 3 || c.depois.length < 3) && " Há poucos meses de um dos lados, e a comparação ainda é fraca."}</p>
  </Cartao>;
}

function Sisab({ faltam, recentes }: { faltam: string[]; recentes: string[] }) {
  const qc = useQueryClient();
  const base = "/api/egestor-ausencia/diagnostico";
  const est = useQuery<{ em_andamento: boolean; resultado?: { erro?: string; erros?: unknown[] } | null }>({ queryKey: ["radar-aps-sisab"],
    queryFn: () => api.get(`${base}/verificacao`).then(r => r.data), refetchInterval: q => q.state.data?.em_andamento ? 5000 : false });
  const pedir = useMutation({ mutationFn: () => api.post(`${base}/verificar`, { competencias: faltam.length ? faltam : recentes }),
    onSuccess: () => est.refetch() });
  const andando = !!est.data?.em_andamento;
  useEffect(() => { if (!andando) { qc.invalidateQueries({ queryKey: ["radar-aps-bucal"] }); qc.invalidateQueries({ queryKey: ["radar-aps-auditoria"] }); } }, [andando, qc]);
  const falhou = pedir.isSuccess && !andando && (est.data?.resultado?.erro || est.data?.resultado?.erros?.length);
  return <div style={{ display: "grid", gap: 6, justifyItems: "start" }}>
    <button style={botao} onClick={() => pedir.mutate()} disabled={andando || pedir.isPending}>
      {andando ? "Consultando o SISAB…" : faltam.length ? "Consultar registros no SISAB" : "Atualizar registros do SISAB"}</button>
    <span style={pequeno} role="status">{pedir.isError ? erroDe(pedir.error) : falhou ? "Parte da consulta falhou. Tente de novo mais tarde."
      : andando ? "Leva cerca de 30 segundos por mês." : faltam.length ? `Falta consultar ${meses(faltam)}.` : `Consultado: ${meses(recentes)}.`}</span>
  </div>;
}
