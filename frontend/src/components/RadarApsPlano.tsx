// src/components/RadarApsPlano.tsx — Radar APS: plano de ação do município (/api/radar-aps/plano)
// Área restrita. Os alertas viram sugestões; só entra no plano o que o gestor escolher.
import { useState, type CSSProperties } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Aviso, C, Cartao, Filtro, Numero, botao, cartao, erroDe, linkBtn, lista, type Op } from "./radarApsUi";

type Campos = { categoria: string | null; evidencia: string | null; causa: string | null; acao: string; responsavel: string | null; prazo: string | null; meta: string | null;
  resultado_esperado: string | null; prioridade: string; ritmo: string; capacitacao: string | null };
type Sugestao = Campos & { chave: string | null; ine: string | null; equipe: string | null; tipo: string | null; unidade: string | null; indicador: string | null; problema: string; fonte: string | null };
type Acao = Sugestao & { id: number; status: string; status_nome: string; evidencia_conclusao: string | null; criado_em: string; criado_por: string | null; concluido_em: string | null;
  atrasada: boolean; pedir_atualizacao: boolean; acompanhamentos: { em: string; status: string; texto: string; por: string | null }[] };
type Painel = { acoes: Acao[]; temas: string[]; resumo: { abertas: number; atrasadas: number; pedir_atualizacao: number; concluidas: number } };

const PRIORIDADE: Op[] = [{ id: "alta", nome: "Alta" }, { id: "media", nome: "Média" }, { id: "baixa", nome: "Baixa" }];
const RITMO: Op[] = [{ id: "semanal", nome: "Semanal" }, { id: "mensal", nome: "Mensal" }, { id: "quadrimestral", nome: "Quadrimestral" }];
const STATUS: Op[] = [{ id: "nao_iniciada", nome: "Não iniciada" }, { id: "em_andamento", nome: "Em andamento" }, { id: "concluida", nome: "Concluída" }, { id: "cancelada", nome: "Cancelada" }];
const nomeDe = (ops: Op[], id: string) => ops.find(o => o.id === id)?.nome ?? id;
const data = (v: string | null) => v ? v.split("-").reverse().join("/") : "—";
const campo: CSSProperties = { padding: "8px 10px", border: "1px solid #c5d0dc", borderRadius: 8, fontSize: 14, fontFamily: "inherit", color: "#191919", background: "#fff", width: "100%", boxSizing: "border-box" };
const rot: CSSProperties = { fontSize: 12.5, color: C.muted, display: "grid", gap: 4, minWidth: 0 };
const secundario: CSSProperties = { ...botao, background: "#fff", color: "#1d4ed8", border: "1px solid #1d4ed8" };
const grade: CSSProperties = { display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,230px),1fr))" };
const onde = (a: Sugestao) => `${a.equipe ?? "Município"}${a.tipo ? ` (${a.tipo})` : ""}${a.unidade ? `, ${a.unidade}` : ""}`;

export function PlanoAcao() {
  const { ibge } = useMunicipioAtivo();
  const qc = useQueryClient();
  const q = useQuery<Painel>({ queryKey: ["radar-aps-plano", ibge], queryFn: () => api.get("/api/radar-aps/plano").then(r => r.data) });
  const [parte, setParte] = useState<"" | "sugestoes" | "nova">("");
  const [status, setStatus] = useState("abertas");
  const [equipe, setEquipe] = useState("");
  const [ritmo, setRitmo] = useState("");
  const [aberta, setAberta] = useState<number | null>(null);
  const [aviso, setAviso] = useState("");
  const atualizar = (msg: string) => { setAviso(msg); ["radar-aps-plano", "radar-aps-sugestoes", "radar-aps-capacitacao"].forEach(k => qc.invalidateQueries({ queryKey: [k] })); };
  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando o plano de ação…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data!, r = d.resumo;
  const nomes = [...new Set(d.acoes.map(a => a.equipe ?? "Município"))].sort((a, b) => a.localeCompare(b, "pt-BR"));
  const vistas = d.acoes.filter(a => (!status || (status === "abertas" ? ["nao_iniciada", "em_andamento"].includes(a.status) : status === "atrasadas" ? a.atrasada : status === "atualizar" ? a.pedir_atualizacao : a.status === status))
    && (!equipe || (a.equipe ?? "Município") === equipe) && (!ritmo || a.ritmo === ritmo));
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <button style={parte === "sugestoes" ? secundario : botao} aria-expanded={parte === "sugestoes"} onClick={() => setParte(parte === "sugestoes" ? "" : "sugestoes")}>{parte === "sugestoes" ? "Fechar sugestões" : "Ver ações sugeridas"}</button>
        <button style={secundario} aria-expanded={parte === "nova"} onClick={() => setParte(parte === "nova" ? "" : "nova")}>{parte === "nova" ? "Fechar formulário" : "Criar outra ação"}</button>
      </div>
      {aviso && <Aviso ok>{aviso}</Aviso>}
      {parte === "sugestoes" && <Sugestoes ibge={ibge} feito={n => { setParte(""); atualizar(n); }} />}
      {parte === "nova" && <Nova temas={d.temas} feito={() => { setParte(""); atualizar("Ação criada."); }} />}
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))" }}>
        <Numero rotulo="Em aberto" valor={String(r.abertas)} nota="não iniciadas e em andamento" />
        <Numero rotulo="Atrasadas" valor={String(r.atrasadas)} nota="prazo vencido" />
        <Numero rotulo="Sem registro recente" valor={String(r.pedir_atualizacao)} nota="passou o ritmo de acompanhamento" />
        <Numero rotulo="Concluídas" valor={String(r.concluidas)} nota="com evidência registrada" />
      </div>
      {!d.acoes.length ? <Cartao><b>O plano ainda não tem ações.</b><p style={{ margin: "6px 0 0", color: C.muted }}>Abra as ações sugeridas e escolha quais entram no plano.</p></Cartao> : <>
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <Filtro rotulo="Situação" valor={status} onChange={setStatus} opcoes={[{ id: "abertas", nome: "Em aberto" }, { id: "atrasadas", nome: "Atrasadas" }, { id: "atualizar", nome: "Sem registro recente" }, ...STATUS, { id: "", nome: "Todas" }]} />
          <Filtro rotulo="Equipe" valor={equipe} onChange={setEquipe} opcoes={[{ id: "", nome: "Todas" }, ...nomes.map(n => ({ id: n, nome: n }))]} />
          <Filtro rotulo="Acompanhamento" valor={ritmo} onChange={setRitmo} opcoes={[{ id: "", nome: "Todos" }, ...RITMO]} />
        </div>
        <div role="status" style={{ fontSize: 13.5, color: C.muted }}>{vistas.length ? `${vistas.length} de ${d.acoes.length} ações` : "Nenhuma ação com estes filtros."}</div>
        {vistas.map(a => <Item key={a.id} a={a} temas={d.temas} aberta={aberta === a.id} abrir={() => setAberta(aberta === a.id ? null : a.id)} feito={atualizar} />)}
      </>}
    </div>
  );
}

function Sugestoes({ ibge, feito }: { ibge: string; feito: (msg: string) => void }) {
  const q = useQuery<{ sugestoes: Sugestao[] }>({ queryKey: ["radar-aps-sugestoes", ibge], queryFn: () => api.get("/api/radar-aps/plano/sugestoes").then(r => r.data) });
  const [marcadas, setMarcadas] = useState<Set<string>>(new Set());
  const [prio, setPrio] = useState("");
  const salvar = useMutation({ mutationFn: (acoes: Sugestao[]) => api.post("/api/radar-aps/plano", { acoes }).then(r => r.data as { criadas: number; ja_no_plano: number }),
    onSuccess: r => feito(`${r.criadas} ${r.criadas === 1 ? "ação adicionada" : "ações adicionadas"} ao plano.${r.ja_no_plano ? ` ${r.ja_no_plano} já estavam.` : ""}`) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Lendo os alertas da auditoria…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const todas = q.data!.sugestoes;
  if (!todas.length) return <Cartao>Nenhuma sugestão nova: os problemas encontrados já têm ação em aberto, ou não há alerta.</Cartao>;
  const lst = todas.filter(s => !prio || s.prioridade === prio);
  const marcar = (c: string) => setMarcadas(m => { const n = new Set(m); n.has(c) ? n.delete(c) : n.add(c); return n; });
  const todasVistas = lst.length > 0 && lst.every(s => marcadas.has(s.chave!));
  return <Cartao titulo="Ações sugeridas pela auditoria">
    <p style={{ margin: "0 0 12px", fontSize: 13.5, color: C.muted }}>Prazo, meta e responsável são sugestões do ERSUS360, e não norma. Você pode mudar tudo depois de adicionar.</p>
    <div style={{ display: "flex", gap: 14, flexWrap: "wrap", alignItems: "end", marginBottom: 8 }}>
      <Filtro rotulo="Prioridade" valor={prio} onChange={setPrio} opcoes={[{ id: "", nome: `Todas (${todas.length})` }, ...PRIORIDADE.map(p => ({ id: p.id, nome: `${p.nome} (${todas.filter(s => s.prioridade === p.id).length})` }))]} />
      <label style={{ fontSize: 13.5, display: "flex", gap: 8, alignItems: "center", padding: "8px 0" }}><input type="checkbox" checked={todasVistas}
        onChange={() => setMarcadas(m => { const n = new Set(m); lst.forEach(s => todasVistas ? n.delete(s.chave!) : n.add(s.chave!)); return n; })} />Marcar as {lst.length} da lista</label>
    </div>
    <div style={{ maxHeight: 460, overflowY: "auto", borderTop: `1px solid ${C.borda}` }}>
      {lst.map(s => <label key={s.chave} style={{ display: "flex", gap: 12, padding: "12px 4px", borderBottom: `1px solid ${C.borda}`, fontSize: 13.5, cursor: "pointer" }}>
        <input type="checkbox" checked={marcadas.has(s.chave!)} onChange={() => marcar(s.chave!)} style={{ marginTop: 3 }} />
        <span><b>{onde(s)}: {s.problema}</b><br />{s.evidencia}<br />{s.acao}
          <span style={{ display: "block", marginTop: 4, fontSize: 12.5, color: C.muted }}>Prioridade {nomeDe(PRIORIDADE, s.prioridade).toLowerCase()}, prazo {data(s.prazo)}, {s.responsavel}</span></span></label>)}
    </div>
    {salvar.isError && <div style={{ marginTop: 12 }}><Aviso>{erroDe(salvar.error)}</Aviso></div>}
    <button style={{ ...botao, marginTop: 14, opacity: marcadas.size ? 1 : .55 }} disabled={!marcadas.size || salvar.isPending}
      onClick={() => salvar.mutate(todas.filter(s => marcadas.has(s.chave!)))}>{salvar.isPending ? "Adicionando…" : marcadas.size ? `Adicionar ${marcadas.size} ao plano` : "Escolha as ações"}</button>
  </Cartao>;
}

function Formulario({ v, mudar, temas }: { v: Campos; mudar: (k: keyof Campos, x: string | null) => void; temas: string[] }) {
  const longo = (k: keyof Campos, nome: string) => <label style={rot}>{nome}<textarea rows={2} style={campo} maxLength={4000} value={v[k] ?? ""} onChange={e => mudar(k, e.target.value || null)} /></label>;
  const curto = (k: keyof Campos, nome: string) => <label style={rot}>{nome}<input style={campo} maxLength={200} value={v[k] ?? ""} onChange={e => mudar(k, e.target.value || null)} /></label>;
  return <div style={{ display: "grid", gap: 12, gridTemplateColumns: "minmax(0,1fr)" }}>
    {longo("acao", "Ação corretiva")}
    <div style={grade}>{curto("responsavel", "Responsável (cargo ou setor)")}{curto("categoria", "Categoria profissional")}
      <label style={rot}>Prazo<input type="date" style={campo} value={v.prazo ?? ""} onChange={e => mudar("prazo", e.target.value || null)} /></label></div>
    <div style={grade}><Filtro rotulo="Prioridade" valor={v.prioridade} onChange={x => mudar("prioridade", x)} opcoes={PRIORIDADE} />
      <Filtro rotulo="Acompanhamento" valor={v.ritmo} onChange={x => mudar("ritmo", x)} opcoes={RITMO} />
      <Filtro rotulo="Capacitação na Academia" valor={v.capacitacao ?? ""} onChange={x => mudar("capacitacao", x || null)} opcoes={[{ id: "", nome: "Não precisa" }, ...temas.map(t => ({ id: t, nome: t }))]} /></div>
    <div style={grade}>{longo("meta", "Meta")}{longo("resultado_esperado", "Resultado esperado")}</div>
    <div style={grade}>{longo("evidencia", "Evidência do problema")}{longo("causa", "Causa provável")}</div>
    <p style={{ margin: 0, fontSize: 12.5, color: C.muted }}>Não escreva nome, CPF, CNS nem outro dado de paciente.</p>
  </div>;
}

const VAZIA: Campos = { categoria: null, evidencia: null, causa: null, acao: "", responsavel: null, prazo: null, meta: null, resultado_esperado: null, prioridade: "media", ritmo: "mensal", capacitacao: null };

function Nova({ temas, feito }: { temas: string[]; feito: () => void }) {
  const { ibge } = useMunicipioAtivo();
  const eqs = useQuery<{ equipes: { ine: string; nome: string; tipo: string | null; ubs: string | null }[] }>({ queryKey: ["radar-aps-painel", ibge, ""], queryFn: () => api.get("/api/radar-aps/painel").then(r => r.data) });
  const [v, setV] = useState<Campos>(VAZIA);
  const [problema, setProblema] = useState("");
  const [ine, setIne] = useState("");
  const e = eqs.data?.equipes.find(x => x.ine === ine);
  const salvar = useMutation({ mutationFn: () => api.post("/api/radar-aps/plano", { acoes: [{ ...v, problema, ine: ine || null, equipe: e?.nome ?? null, tipo: e?.tipo ?? null, unidade: e?.ubs ?? null }] }), onSuccess: feito });
  const ok = problema.trim().length > 2 && v.acao.trim().length > 2;
  return <Cartao titulo="Nova ação">
    <div style={{ display: "grid", gap: 12, gridTemplateColumns: "minmax(0,1fr)" }}>
      <div style={grade}><label style={rot}>Problema identificado<input style={campo} maxLength={300} value={problema} onChange={x => setProblema(x.target.value)} /></label>
        <Filtro rotulo="Equipe" valor={ine} onChange={setIne} opcoes={[{ id: "", nome: "Município todo" }, ...(eqs.data?.equipes ?? []).map(x => ({ id: x.ine, nome: `${x.nome}${x.tipo ? ` (${x.tipo})` : ""}` }))]} /></div>
      <Formulario v={v} mudar={(k, x) => setV({ ...v, [k]: x ?? (k === "acao" ? "" : null) })} temas={temas} />
      {salvar.isError && <Aviso>{erroDe(salvar.error)}</Aviso>}
      <div><button style={{ ...botao, opacity: ok ? 1 : .55 }} disabled={!ok || salvar.isPending} onClick={() => salvar.mutate()}>{salvar.isPending ? "Salvando…" : "Criar ação"}</button></div>
    </div></Cartao>;
}

function Item({ a, temas, aberta, abrir, feito }: { a: Acao; temas: string[]; aberta: boolean; abrir: () => void; feito: (msg: string) => void }) {
  const [edicao, setEdicao] = useState<Campos | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const [st, setSt] = useState(a.status === "nao_iniciada" ? "em_andamento" : a.status);
  const [texto, setTexto] = useState("");
  const [prova, setProva] = useState("");
  const editar = useMutation({ mutationFn: (c: Campos) => api.put(`/api/radar-aps/plano/${a.id}`, c), onSuccess: () => { setEdicao(null); feito("Ação alterada."); } });
  const registrar = useMutation({ mutationFn: () => api.post(`/api/radar-aps/plano/${a.id}/acompanhamento`, { status: st, texto, evidencia_conclusao: st === "concluida" ? prova : null }),
    onSuccess: () => { setTexto(""); setProva(""); feito("Andamento registrado."); } });
  const excluir = useMutation({ mutationFn: () => api.delete(`/api/radar-aps/plano/${a.id}`), onSuccess: () => feito("Ação excluída.") });
  const erro = editar.error ?? registrar.error ?? excluir.error;
  const podeRegistrar = texto.trim().length > 2 && (st !== "concluida" || !!prova.trim());
  const dados: [string, string | null][] = [["Evidência", a.evidencia], ["Causa provável", a.causa], ["Meta", a.meta], ["Resultado esperado", a.resultado_esperado], ["Categoria profissional", a.categoria],
    ["Indicador", a.indicador], ["Fonte", a.fonte], ["Acompanhamento", nomeDe(RITMO, a.ritmo)], ["Evidência de conclusão", a.evidencia_conclusao], ["Criada em", `${data(a.criado_em)}${a.criado_por ? `, por ${a.criado_por}` : ""}`]];
  return <section style={cartao}>
    <div style={{ display: "flex", gap: 10, flexWrap: "wrap", justifyContent: "space-between", alignItems: "baseline" }}>
      <h2 style={{ margin: 0, fontSize: 15, color: C.navy }}>{a.problema}</h2>
      <span style={{ fontSize: 13 }}>{a.status_nome}{a.atrasada && <b style={{ color: "#b91c1c" }}>, atrasada</b>}</span></div>
    <p style={{ margin: "4px 0 8px", fontSize: 13.5, color: C.muted }}>{onde(a)}</p>
    <p style={{ margin: "0 0 8px", fontSize: 14 }}>{a.acao}</p>
    <p style={{ margin: 0, fontSize: 13.5 }}>{a.responsavel ?? "Sem responsável"}. Prazo {data(a.prazo)}. Prioridade {nomeDe(PRIORIDADE, a.prioridade).toLowerCase()}.
      {a.pedir_atualizacao && <span style={{ color: "#92400e" }}> Sem registro recente.</span>}{" "}
      <button style={linkBtn} aria-expanded={aberta} onClick={abrir}>{aberta ? "Fechar" : "Abrir"}</button></p>
    {aberta && <div style={{ marginTop: 14, paddingTop: 14, borderTop: `1px solid ${C.borda}`, display: "grid", gap: 16, gridTemplateColumns: "minmax(0,1fr)" }}>
      {erro && <Aviso>{erroDe(erro)}</Aviso>}
      {edicao ? <><Formulario v={edicao} mudar={(k, x) => setEdicao({ ...edicao, [k]: x ?? (k === "acao" ? "" : null) })} temas={temas} />
        <div style={{ display: "flex", gap: 10 }}><button style={botao} disabled={editar.isPending || edicao.acao.trim().length < 3} onClick={() => editar.mutate(edicao)}>Salvar</button>
          <button style={secundario} onClick={() => setEdicao(null)}>Cancelar</button></div></> : <>
        <dl style={{ display: "grid", gap: "10px 20px", gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))", margin: 0, fontSize: 13.5 }}>
          {dados.filter(([, v]) => v).map(([t, v]) => <div key={t}><dt style={{ fontSize: 12.5, color: C.muted }}>{t}</dt><dd style={{ margin: 0 }}>{v}</dd></div>)}
          {a.capacitacao && <div><dt style={{ fontSize: 12.5, color: C.muted }}>Capacitação</dt><dd style={{ margin: 0 }}><Link to="/academia" style={{ color: "#1757ac" }}>{a.capacitacao}</Link></dd></div>}
        </dl>
        <div style={{ display: "grid", gap: 12, gridTemplateColumns: "minmax(0,1fr)" }}>
          <h3 style={{ margin: 0, fontSize: 14, color: C.navy }}>Registrar andamento</h3>
          <div style={grade}><Filtro rotulo="Nova situação" valor={st} onChange={setSt} opcoes={STATUS} />
            <label style={rot}>O que foi feito<textarea rows={2} maxLength={2000} style={campo} value={texto} onChange={e => setTexto(e.target.value)} /></label>
            {st === "concluida" && <label style={rot}>Evidência de conclusão<textarea rows={2} maxLength={2000} style={campo} value={prova} onChange={e => setProva(e.target.value)} /></label>}</div>
          <div><button style={{ ...botao, opacity: podeRegistrar ? 1 : .55 }} disabled={!podeRegistrar || registrar.isPending} onClick={() => registrar.mutate()}>{registrar.isPending ? "Registrando…" : "Registrar"}</button></div>
          {a.acompanhamentos.length > 0 && <ul style={lista}>{a.acompanhamentos.map((r, i) => <li key={i}>{data(r.em)}, {r.status}: {r.texto}{r.por && ` (${r.por})`}</li>)}</ul>}
        </div>
        <div style={{ display: "flex", gap: 14, flexWrap: "wrap", fontSize: 13.5 }}>
          <button style={linkBtn} onClick={() => setEdicao({ categoria: a.categoria, evidencia: a.evidencia, causa: a.causa, acao: a.acao, responsavel: a.responsavel, prazo: a.prazo, meta: a.meta,
            resultado_esperado: a.resultado_esperado, prioridade: a.prioridade, ritmo: a.ritmo, capacitacao: a.capacitacao })}>Editar ação</button>
          {confirmar ? <span>Excluir esta ação do plano? <button style={{ ...linkBtn, color: "#b91c1c" }} disabled={excluir.isPending} onClick={() => excluir.mutate()}>Excluir</button>{" "}
            <button style={linkBtn} onClick={() => setConfirmar(false)}>Manter</button></span> : <button style={{ ...linkBtn, color: "#b91c1c" }} onClick={() => setConfirmar(true)}>Excluir ação</button>}</div></>}
    </div>}
  </section>;
}
