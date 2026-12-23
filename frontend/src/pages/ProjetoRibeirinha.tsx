// Projeto da equipe de Saúde da Família Ribeirinha (eSFR) — normas vigentes, folha do Gerência APS e mapa da área coberta (/api/projeto-esfr)
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Aviso, C, Cartao, Numero, botao, erroDe, inteiro, td, tdD, th, thD } from "../components/radarApsUi";
import { Texto, grade, perigo, secundario } from "../components/projetoEsfr/Campos";
import { Mapa } from "../components/projetoEsfr/Mapa";
import { NormasEnvio } from "../components/projetoEsfr/NormasEnvio";
import { ApoioTransporte, EquipeGestao, ListaComunidades, Profissionais, Textos, Viagens } from "../components/projetoEsfr/Secoes";
import type { Dados, Projeto } from "../components/projetoEsfr/tipos";

const URL_API = "/api/projeto-esfr", FORMATO = "ersus360-projeto-esfr";
const ABAS = [["resumo", "Conferência"], ["equipe", "Equipe e gestão"], ["comunidades", "Comunidades"], ["mapa", "Mapa"], ["profissionais", "Profissionais"], ["viagens", "Viagens"], ["apoio", "Apoio e transporte"], ["textos", "Textos"], ["normas", "Normas e envio"]] as const;
const ABA_DA_SECAO: Record<string, string> = { identificacao: "equipe", equipe: "equipe", comunidades: "comunidades", mapa: "mapa", profissionais: "profissionais", viagens: "viagens", apoios: "apoio", transportes: "apoio", textos: "textos" };
const reais = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const quando = (s: string) => new Date(s + (/Z|[+-]\d\d:/.test(s) ? "" : "Z")).toLocaleString("pt-BR");
const Voltar = ({ onClick }: { onClick: () => void }) => <button type="button" style={secundario} onClick={onClick}><ArrowLeft size={16} aria-hidden />Todos os projetos</button>;

function baixar(blob: Blob, nome: string) {
  const url = URL.createObjectURL(blob);
  Object.assign(document.createElement("a"), { href: url, download: nome }).click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export default function ProjetoRibeirinha() {
  const { ibge } = useMunicipioAtivo();
  const [q, setQ] = useSearchParams();
  const pid = Number(q.get("projeto")) || null;
  return <div style={{ padding: "20px clamp(12px,3vw,28px)", maxWidth: 1280, margin: "0 auto", color: "#191919" }}>
    {pid ? <Editor key={`${ibge}-${pid}`} pid={pid} voltar={() => setQ({})} /> : <Lista key={ibge} abrir={id => setQ({ projeto: String(id) })} />}</div>;
}

function Lista({ abrir }: { abrir: (id: number) => void }) {
  const [titulo, setTitulo] = useState("");
  const [erro, setErro] = useState("");
  const l = useQuery<{ pode_editar: boolean; projetos: { id: number; titulo: string; atualizado_em: string; comunidades: number; pessoas: number; familias: number }[] }>({ queryKey: ["projeto-esfr"], queryFn: () => api.get(URL_API).then(r => r.data) });
  const criar = useMutation({ mutationFn: (b: object) => api.post(URL_API, b).then(r => r.data.id as number), onSuccess: abrir, onError: e => setErro(erroDe(e)) });
  async function doArquivo(f: File) {
    setErro("");
    try {
      const j = f.size < 5e6 ? JSON.parse(await f.text()) : null;
      if (j?.formato !== FORMATO) throw new Error();
      criar.mutate({ titulo: j.titulo, dados: j.dados });
    } catch { setErro("Este não é um arquivo de projeto do ERSUS360."); }
  }
  return <div style={{ display: "grid", gap: 16, gridTemplateColumns: "minmax(0,1fr)" }}>
    <header><h1 style={{ margin: 0, fontSize: 24, color: C.navy }}>Projeto da equipe ribeirinha</h1>
      <p style={{ margin: "6px 0 0", color: C.muted, fontSize: 14 }}>Monte o projeto da eSFR pelas normas vigentes, com o mapa de toda a área coberta e os dados para o Gerência APS.</p></header>
    {erro && <Aviso>{erro}</Aviso>}
    {l.isError && <Aviso>{erroDe(l.error)}</Aviso>}
    <Cartao titulo="Projetos">{l.isLoading ? <p style={{ color: C.muted }}>Carregando…</p> : !l.data?.projetos.length ? <p style={{ margin: 0, color: C.muted }}>Nenhum projeto ainda.</p>
      : <div style={{ display: "grid", gap: 10 }}>{l.data.projetos.map(p => <button key={p.id} type="button" onClick={() => abrir(p.id)} style={{ textAlign: "left", background: "#fff", border: `1px solid ${C.borda}`, borderRadius: 10, padding: 14, cursor: "pointer", font: "inherit", color: "inherit" }}>
        <strong style={{ color: "#1757ac", fontSize: 15 }}>{p.titulo}</strong><span style={{ display: "block", fontSize: 13, color: C.muted, marginTop: 4 }}>{p.comunidades} comunidades · {inteiro(p.pessoas)} pessoas · {inteiro(p.familias)} famílias · salvo em {quando(p.atualizado_em)}</span></button>)}</div>}</Cartao>
    {l.data?.pode_editar && <Cartao titulo="Novo projeto"><form onSubmit={e => { e.preventDefault(); setErro(""); criar.mutate({ titulo }); }} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>
      <div style={{ flex: "1 1 260px" }}><Texto rotulo="Nome do projeto" valor={titulo} onChange={setTitulo} /></div>
      <button style={botao} disabled={titulo.trim().length < 3 || criar.isPending}>Criar em branco</button>
      <label style={secundario}>Abrir arquivo de projeto<input type="file" accept=".json" style={{ position: "absolute", width: 1, height: 1, opacity: 0 }} onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) doArquivo(f); }} /></label></form></Cartao>}
  </div>;
}

function Editor({ pid, voltar }: { pid: number; voltar: () => void }) {
  const qc = useQueryClient();
  const chave = ["projeto-esfr", pid];
  const p = useQuery<Projeto>({ queryKey: chave, queryFn: () => api.get(`${URL_API}/${pid}`).then(r => r.data), refetchOnWindowFocus: false });
  const [d, setDados] = useState<Dados | null>(null);
  const [titulo, setTitulo] = useState("");
  const [versao, setVersao] = useState(0);
  const [sujo, setSujo] = useState(false);
  const [aba, setAba] = useState("resumo");
  useEffect(() => { if (p.data && !d) { setDados(p.data.dados); setTitulo(p.data.titulo); setVersao(p.data.versao); } }, [p.data, d]);
  useEffect(() => { if (!sujo) return; const f = (e: BeforeUnloadEvent) => e.preventDefault(); window.addEventListener("beforeunload", f); return () => window.removeEventListener("beforeunload", f); }, [sujo]);
  const salvar = useMutation({ mutationFn: () => api.put(`${URL_API}/${pid}`, { titulo, dados: d, versao }).then(r => r.data as Projeto),
    onSuccess: r => { qc.setQueryData(chave, r); qc.invalidateQueries({ queryKey: ["projeto-esfr"], exact: true }); setDados(r.dados); setVersao(r.versao); setSujo(false); } });
  const gerar = useMutation({ mutationFn: async (formato: string) => {
    try {
      const r = await api.post(`${URL_API}/${pid}/documento`, { formato }, { responseType: "blob", timeout: 150_000 });
      baixar(r.data, /filename="([^"]+)"/.exec(r.headers["content-disposition"] ?? "")?.[1] ?? `projeto-esfr.${formato}`);
    } catch (e: any) {
      let detail; try { detail = JSON.parse(await e.response.data.text()).detail; } catch { /* sem detalhe */ }
      throw { response: { data: { detail: typeof detail === "string" ? detail : undefined } } };
    } } });
  const excluir = useMutation({ mutationFn: () => api.delete(`${URL_API}/${pid}`), onSuccess: () => { qc.invalidateQueries({ queryKey: ["projeto-esfr"], exact: true }); voltar(); } });
  if (p.isError) return <div style={{ display: "grid", gap: 14 }}><div><Voltar onClick={voltar} /></div><Aviso>{erroDe(p.error)}</Aviso></div>;
  if (!p.data || !d) return <p style={{ color: C.muted }}>Carregando o projeto…</p>;
  const pr = p.data, editar = pr.pode_editar;
  const setD = (f: (x: Dados) => Dados) => { if (!editar) return; setDados(x => x && f(x)); setSujo(true); salvar.reset(); };
  const comuns = { d, setD, projeto: pr, editar }, recarregar = () => qc.invalidateQueries({ queryKey: chave });
  const erros = pr.conferencia.filter(x => x.nivel === "erro").length;
  const sair = () => { if (!sujo || window.confirm("Há alterações não salvas. Sair sem salvar?")) voltar(); };
  const erroSalvar = salvar.error as any, detalhe = erroSalvar?.response?.data?.detail;
  return <div style={{ display: "grid", gap: 16, gridTemplateColumns: "minmax(0,1fr)" }}>
    <div style={{ display: "flex", justifyContent: "space-between", gap: 10, flexWrap: "wrap", position: "sticky", top: 0, zIndex: 5, background: "#f1f4f9", padding: "8px 0" }}><Voltar onClick={sair} />
      {editar && <div style={{ display: "flex", gap: 12, alignItems: "center" }}><span role="status" style={{ fontSize: 13, color: C.muted }}>{salvar.isPending ? "Salvando…" : sujo ? "Alterações não salvas" : `Salvo em ${quando(pr.atualizado_em)}`}</span>
        <button type="button" style={{ ...botao, opacity: sujo ? 1 : .55 }} disabled={!sujo || salvar.isPending} onClick={() => salvar.mutate()}>Salvar projeto</button></div>}</div>
    {salvar.isError && <Aviso>{typeof detalhe === "string" ? detalhe : Array.isArray(detalhe) ? "Há um campo com valor inválido. Confira CNES (7 números) e INE (10 números)." : "Não foi possível salvar. Tente novamente."}</Aviso>}
    <h1 style={{ margin: 0, fontSize: 22, color: C.navy }}>{titulo}</h1>
    <div role="tablist" aria-label="Partes do projeto" style={{ display: "flex", gap: 4, flexWrap: "wrap", borderBottom: `1px solid ${C.borda}` }}>{ABAS.map(([id, n]) => <button key={id} type="button" role="tab" aria-selected={aba === id} onClick={() => setAba(id)}
      style={{ background: "none", border: "none", borderBottom: `3px solid ${aba === id ? C.azul : "transparent"}`, padding: "10px 12px", fontSize: 14, fontWeight: aba === id ? 700 : 500, color: aba === id ? C.navy : C.muted, cursor: "pointer" }}>{n}</button>)}</div>
    {aba === "resumo" && <>
      <div style={grade(170)}><Numero rotulo="Comunidades" valor={inteiro(pr.soma.comunidades)} nota={`${d.comunidades.filter(c => c.ponto.lat != null).length} no mapa`} /><Numero rotulo="Pessoas" valor={inteiro(pr.soma.pessoas)} nota={`${inteiro(pr.soma.familias)} famílias`} />
        <Numero rotulo="Área coberta" valor={pr.cobertura.km2 == null ? "—" : `${pr.cobertura.km2.toLocaleString("pt-BR", { maximumFractionDigits: 0 })} km²`} nota={pr.cobertura.informada ? "Contorno informado" : "Contorno dos pontos marcados"} /><Numero rotulo="Incentivo mensal estimado" valor={pr.estimativa.total_mensal.toLocaleString("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 })} nota="Pela norma; depende de credenciamento" /></div>
      <Cartao titulo={erros ? `${erros} ${erros === 1 ? "item a corrigir" : "itens a corrigir"} antes de enviar` : "Sem erros encontrados"}>{sujo && <p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Salve para atualizar esta lista.</p>}
        <div style={{ display: "grid" }}>{pr.conferencia.map((x, i) => <div key={i} style={{ display: "flex", gap: 12, alignItems: "baseline", borderTop: i ? `1px solid ${C.borda}` : undefined, padding: "9px 0", fontSize: 14 }}>
          <strong style={{ flex: "0 0 66px", fontSize: 12.5, color: x.nivel === "erro" ? "#b91c1c" : "#92400e" }}>{x.nivel === "erro" ? "Corrigir" : "Atenção"}</strong><span style={{ flex: 1, minWidth: 0 }}>{x.texto}</span>
          <button type="button" style={{ ...secundario, padding: "4px 10px" }} onClick={() => setAba(ABA_DA_SECAO[x.secao])}>Abrir</button></div>)}</div></Cartao>
      <Cartao titulo="Gerar documento"><p style={{ margin: "0 0 12px", fontSize: 13.5, color: C.muted }}>{pr.nome_documento}. O que falta sai marcado como [INFORMAR].</p>
        {gerar.isError && <Aviso>{erroDe(gerar.error)}</Aviso>}{sujo && <Aviso>Salve o projeto antes de gerar.</Aviso>}
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>{[["docx", "Projeto em Word"], ["pdf", "Projeto em PDF"], ["png", "Só o mapa"]].map(([f, n]) => <button key={f} type="button" style={botao} disabled={sujo || gerar.isPending} onClick={() => gerar.mutate(f)}>{gerar.isPending && gerar.variables === f ? "Gerando…" : n}</button>)}
          <button type="button" style={secundario} disabled={sujo} onClick={() => baixar(new Blob([JSON.stringify({ formato: FORMATO, titulo, dados: d })], { type: "application/json" }), `projeto-esfr-${pid}.json`)}>Salvar cópia em arquivo</button></div></Cartao>
      <Cartao titulo="Estimativa do incentivo federal mensal"><div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5 }}><thead><tr><th style={th}>Item</th><th style={thD}>Qtd.</th><th style={thD}>Valor unitário</th><th style={thD}>Total</th><th style={th}>Norma</th></tr></thead>
        <tbody>{pr.estimativa.linhas.map(x => <tr key={x.item} style={{ borderTop: `1px solid ${C.borda}` }}><td style={td}>{x.item}</td><td style={tdD}>{x.quantidade}</td><td style={tdD}>{reais(x.unitario)}</td><td style={tdD}>{reais(x.total)}</td><td style={{ ...td, color: C.muted }}>{x.norma}</td></tr>)}</tbody></table></div>
        {pr.estimativa.implantacao && <p style={{ fontSize: 13.5, margin: "10px 0 0" }}>Implantação, em parcela única: {reais(pr.estimativa.implantacao.valor)}.</p>}
        <ul style={{ margin: "10px 0 0", paddingLeft: 18, fontSize: 13, color: C.muted, lineHeight: 1.6 }}>{pr.estimativa.nao_somado.map(x => <li key={x}>Não somado: {x}</li>)}</ul></Cartao>
      {editar && <Cartao titulo="Nome do projeto no sistema"><Texto rotulo="Nome" valor={titulo} onChange={v => { setTitulo(v); setSujo(true); }} />
        <div style={{ marginTop: 12 }}><button type="button" style={perigo} disabled={excluir.isPending} onClick={() => { if (window.confirm("Excluir este projeto?")) excluir.mutate(); }}>Excluir projeto</button></div>{excluir.isError && <Aviso>{erroDe(excluir.error)}</Aviso>}</Cartao>}
    </>}
    {aba === "mapa" && <Mapa {...comuns} />}
    {aba === "normas" && <NormasEnvio normas={pr.normas} sujo={sujo} abrir={setAba} />}
    <fieldset disabled={!editar} style={{ border: 0, padding: 0, margin: 0, minWidth: 0 }}>
      {aba === "equipe" && <EquipeGestao {...comuns} />}{aba === "comunidades" && <ListaComunidades {...comuns} />}{aba === "profissionais" && <Profissionais {...comuns} />}
      {aba === "viagens" && <Viagens {...comuns} />}{aba === "apoio" && <ApoioTransporte {...comuns} recarregar={recarregar} />}{aba === "textos" && <Textos {...comuns} recarregar={recarregar} />}</fieldset>
  </div>;
}
