// Agente Especialista em Propostas: InvestSUS › Propostas › Elaborar proposta com IA.
// O ERSUS360 não envia nada ao InvestSUS: a pessoa revisa, aprova e cola os campos no portal.
import { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle, Check, CheckCircle2, Clock, Copy, Download, ExternalLink, FileText, History, Plus, RefreshCw, Save,
  ShieldCheck, Sparkles, Trash2, XCircle,
} from "lucide-react";
import { api } from "../../lib/api";
import { baixar } from "../../pages/InvestSUSExecucao";
import { AbaAcoes } from "./AcoesProposta";

const URL_BASE = "/api/investsus/propostas-ia";
export const brl = (v: any) => v == null ? "—" : Number(v).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dataHora = (s?: string | null) => s ? new Date(s.endsWith("Z") ? s : s + "Z").toLocaleString("pt-BR") : "—";
export const numeroBR = (s: string) => {
  const t = s.trim();
  const n = Number(t.includes(",") ? t.replace(/\./g, "").replace(",", ".") : t);
  return t === "" || Number.isNaN(n) ? null : n;
};
const erroDe = (e: any) => {
  const d = e?.response?.data?.detail;
  return typeof d === "string" ? d : "Não foi possível concluir. Tente de novo.";
};

export const card: React.CSSProperties = { background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: 16, marginBottom: 12 };
export const rotulo: React.CSSProperties = { fontSize: 12, fontWeight: 700, color: "#374151", display: "block", marginBottom: 4 };
export const campo: React.CSSProperties = { width: "100%", border: "1px solid #d1d5db", borderRadius: 6, padding: "7px 10px", fontSize: 13, color: "#111827", background: "#fff", boxSizing: "border-box", fontFamily: "inherit" };
const th: React.CSSProperties = { textAlign: "left", fontSize: 11, color: "#6b7280", padding: "6px 8px", borderBottom: "1px solid #e5e7eb", whiteSpace: "nowrap" };
const td: React.CSSProperties = { fontSize: 12.5, color: "#111827", padding: "6px 8px", borderBottom: "1px solid #f3f4f6", verticalAlign: "top" };
export const btn = (bg?: string): React.CSSProperties => ({
  display: "inline-flex", alignItems: "center", gap: 6, border: bg ? "none" : "1px solid #d1d5db", background: bg ?? "#fff",
  color: bg ? "#fff" : "#374151", borderRadius: 6, padding: "7px 12px", fontSize: 12.5, fontWeight: 700, cursor: "pointer",
});

const SITUACAO: Record<string, { cor: string; bg: string; icone: React.ReactNode; txt: string }> = {
  ok: { cor: "#065f46", bg: "#f0fdf4", icone: <CheckCircle2 size={15} />, txt: "Conforme" },
  ajuste: { cor: "#92400e", bg: "#fffbeb", icone: <AlertTriangle size={15} />, txt: "Ajustar" },
  pendente: { cor: "#1e40af", bg: "#eff6ff", icone: <Clock size={15} />, txt: "Falta informação" },
  impedimento: { cor: "#991b1b", bg: "#fef2f2", icone: <XCircle size={15} />, txt: "Impedimento" },
};
const RESULTADO: Record<string, string> = {
  "APTO PARA REVISÃO FINAL": "#059669", "NECESSITA DE AJUSTES": "#d97706", "EXISTEM IMPEDIMENTOS": "#dc2626",
  "PENDENTE DE INFORMAÇÕES": "#2563eb",
};
const ESTADO: Record<string, string> = {
  em_elaboracao: "Em elaboração", gerando: "A IA está elaborando…", em_revisao: "Em revisão", aprovada: "Aprovada internamente",
};

// Avisa a tela quando há edição não salva, para não perder texto ao trocar de aba ou voltar
export const NaoSalvo = createContext<(sujo: boolean) => void>(() => {});

type Aba = "proposta" | "municipio" | "acoes" | "metas" | "plano" | "validacao" | "diagnostico" | "normas" | "documentos" | "diligencias" | "historico";

export function ElaborarPropostaIA({ id, pareceres, onVoltar }: { id: number; pareceres: any[]; onVoltar: () => void }) {
  const qc = useQueryClient();
  const chave = ["proposta-ia", id];
  const [aba, setAba] = useState<Aba>("proposta");
  const [aguardando, setAguardando] = useState(false);
  const sujo = useRef(false);
  const podeSair = () => !sujo.current || window.confirm("Há alterações não salvas. Sair sem salvar?");
  const [erro, setErro] = useState<string | null>(null);
  const [aprovando, setAprovando] = useState(false);
  const { data, isLoading, error } = useQuery({
    queryKey: chave, queryFn: () => api.get(`${URL_BASE}/${id}`).then(r => r.data), refetchOnWindowFocus: false,
  });
  const el = data?.elaboracao;
  const gerando = aguardando || el?.estado === "gerando";

  // Enquanto a IA trabalha, consulta só o estado (leve) e recarrega ao terminar
  useEffect(() => {
    if (!gerando) return;
    const t = setInterval(async () => {
      try {
        const r = (await api.get(`${URL_BASE}/${id}`, { params: { resumo: true } })).data;
        if (r.estado !== "gerando") { setAguardando(false); qc.invalidateQueries({ queryKey: chave }); }
      } catch { /* tenta de novo no próximo ciclo */ }
    }, 5000);
    return () => clearInterval(t);
  }, [gerando, id]); // eslint-disable-line react-hooks/exhaustive-deps

  const gravou = (d: any) => { setErro(null); if (d?.proposta) qc.setQueryData(chave, d); else qc.invalidateQueries({ queryKey: chave }); };
  const falhou = (e: any) => setErro(erroDe(e));
  const mGerar = useMutation({
    mutationFn: () => api.post(`${URL_BASE}/${id}/gerar`),
    onSuccess: () => { setErro(null); setAguardando(true); }, onError: falhou,
  });
  const mSalvar = useMutation({
    mutationFn: (corpo: any) => api.put(`${URL_BASE}/${id}`, { ...corpo, versao: el?.versao }).then(r => r.data),
    onSuccess: gravou, onError: falhou,
  });
  const mValidar = useMutation({ mutationFn: () => api.post(`${URL_BASE}/${id}/validar`).then(r => r.data), onSuccess: gravou, onError: falhou });
  const mReabrir = useMutation({ mutationFn: () => api.post(`${URL_BASE}/${id}/reabrir`), onSuccess: gravou, onError: falhou });

  const salvar = (corpo: any) => mSalvar.mutateAsync(corpo).then(() => true, () => false);
  const voltar = <button style={btn()} onClick={() => podeSair() && onVoltar()}>← Voltar</button>;

  if (isLoading) return <div>{voltar}<div style={{ padding: 40, textAlign: "center", color: "#6b7280" }}>Reunindo os dados do município…</div></div>;
  if (error || !data) return <div>{voltar}<div style={{ ...card, marginTop: 12, color: "#991b1b" }}>{erroDe(error)}</div></div>;

  const p = data.proposta, r = data.regra, v = el?.validacao;
  const abas: [Aba, string][] = [
    ["proposta", "Proposta"], ["municipio", "Informações do município"], ["acoes", `Ações (${el?.declaracoes?.acoes?.length ?? 0})`], ["metas", `Metas (${el?.metas?.length ?? 0})`],
    ["plano", "Plano de aplicação"], ["validacao", "Validação"], ["diagnostico", "Diagnóstico"], ["normas", "Normas"],
    ["documentos", "Documentos"], ["diligencias", `Diligências (${el?.diligencias?.length ?? 0})`], ["historico", "Histórico"],
  ];
  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap", marginBottom: 12 }}>
        {voltar}
        <div style={{ flex: 1, minWidth: 260 }}>
          <div style={{ fontSize: 15, fontWeight: 800, color: "#1e3a5f" }}>Elaborar proposta com IA · {p.numero}</div>
          <div style={{ fontSize: 12, color: "#6b7280" }}>{r.nome}</div>
        </div>
        <a href={data.link_investsus} target="_blank" rel="noreferrer" style={{ ...btn(), textDecoration: "none" }}><ExternalLink size={13} /> Abrir InvestSUS</a>
        {el?.estado === "aprovada"
          ? <button style={btn()} disabled={mReabrir.isPending} onClick={() => mReabrir.mutate()}><RefreshCw size={13} /> Reabrir revisão</button>
          : <button style={{ ...btn("#6d28d9"), opacity: gerando || mGerar.isPending ? .6 : 1 }} disabled={gerando || mGerar.isPending} onClick={() => podeSair() && mGerar.mutate()}>
              <Sparkles size={14} /> {gerando ? "Elaborando…" : el?.modelo_ia ? "Elaborar de novo" : "Elaborar com IA"}
            </button>}
      </div>

      <div style={{ ...card, display: "flex", gap: 22, flexWrap: "wrap", padding: "12px 16px" }}>
        <Info t="Valor indicado" v={brl(p.valor)} />
        <Info t="Valor aprovado" v={brl(p.valor_aprovado)} nota={p.valor_aprovado_situacao?.texto} />
        <Info t="Status oficial (InvestSUS)" v={p.situacao_oficial ?? "—"} />
        <Info t="Fase interna (ERSUS360)" v={p.fase_interna} />
        <Info t="Elaboração" v={`${gerando ? ESTADO.gerando : ESTADO[el?.estado] ?? "Não iniciada"}${el ? ` · versão ${el.versao}` : ""}`} nota={el?.aprovado_por ? `por ${el.aprovado_por} em ${dataHora(el.aprovado_em)}` : undefined} />
        {v && <div><div style={{ fontSize: 11, color: "#6b7280" }}>Validação</div>
          <button onClick={() => podeSair() && setAba("validacao")} style={{ border: "none", cursor: "pointer", background: RESULTADO[v.resultado], color: "#fff", borderRadius: 5, padding: "3px 9px", fontSize: 11.5, fontWeight: 800 }}>{v.resultado}</button></div>}
      </div>

      {gerando && <Aviso cor="#6d28d9" bg="#f5f3ff">A IA está lendo o diagnóstico e redigindo. Leva alguns minutos; você pode sair desta tela e voltar depois.</Aviso>}
      {erro && <Aviso cor="#991b1b" bg="#fef2f2">{erro}</Aviso>}
      {!gerando && el?.erro_geracao && <Aviso cor="#92400e" bg="#fffbeb">{el.erro_geracao}</Aviso>}
      {r.chave === "sem_regra" && <Aviso cor="#92400e" bg="#fffbeb">{r.motivo}</Aviso>}
      {(el?.pendencias_ia?.length ?? 0) > 0 && el.estado !== "aprovada" && (
        <details style={{ ...card, background: "#eff6ff", borderColor: "#bfdbfe" }}>
          <summary style={{ fontSize: 12.5, fontWeight: 700, color: "#1e40af", cursor: "pointer" }}>A IA apontou {el.pendencias_ia.length} informação(ões) que faltam</summary>
          <ul style={{ margin: "8px 0 0 18px", fontSize: 12.5, color: "#1e3a8a" }}>{el.pendencias_ia.map((x: string, i: number) => <li key={i}>{x}</li>)}</ul>
        </details>
      )}

      <div role="tablist" style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
        {abas.map(([k, t]) => (
          <button key={k} role="tab" aria-selected={aba === k} onClick={() => k !== aba && podeSair() && setAba(k)}
            style={{ ...btn(aba === k ? "#1e3a5f" : undefined), padding: "6px 11px", fontWeight: 600 }}>{t}</button>
        ))}
      </div>

      <NaoSalvo.Provider value={x => { sujo.current = x; }}>
      <fieldset disabled={gerando} style={{ border: "none", padding: 0, margin: 0, minWidth: 0 }} key={el?.versao ?? 0}>
        {aba === "proposta" && <AbaProposta data={data} salvar={salvar} salvando={mSalvar.isPending} />}
        {aba === "municipio" && <AbaMunicipio data={data} salvar={salvar} salvando={mSalvar.isPending} />}
        {aba === "acoes" && <AbaAcoes data={data} salvar={salvar} salvando={mSalvar.isPending} />}
        {aba === "metas" && <AbaMetas data={data} salvar={salvar} salvando={mSalvar.isPending} />}
        {aba === "plano" && <AbaPlano data={data} salvar={salvar} salvando={mSalvar.isPending} />}
        {aba === "validacao" && <AbaValidacao data={data} validar={() => mValidar.mutate()} validando={mValidar.isPending} confirmar={(c: string, ok: boolean) => salvar({ confirmar: { [c]: ok } })} salvando={mSalvar.isPending} aprovar={() => setAprovando(true)} />}
        {aba === "diagnostico" && <AbaDiagnostico d={data.diagnostico} />}
        {aba === "normas" && <AbaNormas r={r} />}
        {aba === "documentos" && <AbaDocumentos id={id} data={data} salvar={salvar} salvando={mSalvar.isPending} falhou={falhou} />}
        {aba === "diligencias" && <AbaDiligencias id={id} el={el} pareceres={pareceres} gravou={gravou} />}
        {aba === "historico" && <AbaHistorico id={id} versao={el?.versao} />}
      </fieldset>
      </NaoSalvo.Provider>

      {aprovando && el && <Aprovar id={id} versao={el.versao} fechar={() => setAprovando(false)} gravou={d => { setAprovando(false); gravou(d); }} />}
      <div style={{ fontSize: 11.5, color: "#6b7280", marginTop: 8 }}>{data.aviso}</div>
    </div>
  );
}

function Info({ t, v, nota }: { t: string; v: React.ReactNode; nota?: string | null }) {
  return <div style={{ maxWidth: 260 }}><div style={{ fontSize: 11, color: "#6b7280" }}>{t}</div>
    <div style={{ fontSize: 13.5, fontWeight: 700, color: "#111827" }}>{v}</div>
    {nota && <div style={{ fontSize: 11, color: "#92400e" }}>{nota}</div>}</div>;
}
export function Aviso({ cor, bg, children }: { cor: string; bg: string; children: React.ReactNode }) {
  return <div role="status" style={{ background: bg, color: cor, border: `1px solid ${cor}33`, borderRadius: 8, padding: "10px 14px", fontSize: 12.5, marginBottom: 12 }}>{children}</div>;
}
export function BotaoSalvar({ onClick, salvando, mudou }: { onClick: () => void; salvando: boolean; mudou: boolean }) {
  const avisar = useContext(NaoSalvo);
  useEffect(() => { avisar(mudou); return () => avisar(false); }, [mudou]); // eslint-disable-line react-hooks/exhaustive-deps
  return <button style={{ ...btn("#059669"), opacity: !mudou || salvando ? .55 : 1 }} disabled={!mudou || salvando} onClick={onClick}>
    <Save size={13} /> {salvando ? "Salvando…" : mudou ? "Salvar" : "Tudo salvo"}</button>;
}

// ── Proposta ──────────────────────────────────────────────────────────────────
const ORIGEM: Record<string, string> = { dado: "Dado registrado", ia: "Redigido pela IA", pessoa: "Editado pela equipe" };

function AbaProposta({ data, salvar, salvando }: any) {
  const campos = data.elaboracao?.campos ?? {};
  const [txt, setTxt] = useState<Record<string, string>>({});
  const [lim, setLim] = useState<Record<string, string>>({});
  const [copiado, setCopiado] = useState<string | null>(null);
  const mudou = Object.keys(txt).length + Object.keys(lim).length > 0;
  if (!data.elaboracao) return <div style={{ ...card, fontSize: 13, color: "#374151" }}>
    Clique em <b>Elaborar com IA</b> para gerar a primeira versão. Antes, preencha <b>Informações do município</b> e marque as opções em <b>Ações</b>: quanto mais dado real, menos lacunas no texto.</div>;
  const copiar = async (k: string, t: string) => {
    try { await navigator.clipboard.writeText(t); setCopiado(k); setTimeout(() => setCopiado(null), 1500); }
    catch { setCopiado("erro-" + k); }
  };
  const enviar = () => {
    const corpo: any = {};
    for (const k of new Set([...Object.keys(txt), ...Object.keys(lim)])) {
      corpo[k] = {};
      if (k in txt) corpo[k].texto = txt[k];
      if (k in lim) corpo[k].limite = lim[k] ? parseInt(lim[k], 10) : null;
    }
    salvar({ campos: corpo });
  };
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 8, position: "sticky", top: 0, zIndex: 5 }}><BotaoSalvar onClick={enviar} salvando={salvando} mudou={mudou} /></div>
      {data.regra.campos.map((c: any) => {
        const a = campos[c.chave] ?? {};
        const t = txt[c.chave] ?? a.texto ?? "";
        const l = lim[c.chave] ?? (a.limite ? String(a.limite) : "");
        const passou = l && t.length > parseInt(l, 10);
        return (
          <div key={c.chave} style={card}>
            <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", marginBottom: 6 }}>
              <label htmlFor={`f-${c.chave}`} style={{ fontSize: 13, fontWeight: 800, color: "#1e3a5f" }}>{c.rotulo}{c.obrigatorio && <span style={{ color: "#dc2626" }}> *</span>}</label>
              {a.origem && <span style={{ fontSize: 11, background: "#f3f4f6", color: "#4b5563", borderRadius: 4, padding: "1px 7px" }}>{ORIGEM[a.origem]}</span>}
              <span style={{ marginLeft: "auto", fontSize: 11.5, color: passou ? "#dc2626" : "#6b7280" }}>{t.length}{l && ` de ${l}`} caracteres</span>
              <input aria-label={`Limite de caracteres de ${c.rotulo}`} title="Limite deste campo no InvestSUS" placeholder="limite" value={l} inputMode="numeric"
                onChange={e => setLim(s => ({ ...s, [c.chave]: e.target.value.replace(/\D/g, "") }))} style={{ ...campo, width: 74, padding: "3px 7px", fontSize: 11.5 }} />
              <button style={{ ...btn(), padding: "4px 9px" }} onClick={() => copiar(c.chave, t)}><Copy size={12} /> {copiado === c.chave ? "Copiado" : copiado === "erro-" + c.chave ? "Selecione e copie" : "Copiar"}</button>
            </div>
            <textarea id={`f-${c.chave}`} value={t} onChange={e => setTxt(s => ({ ...s, [c.chave]: e.target.value }))}
              style={{ ...campo, height: Math.min(420, 34 + t.split("\n").reduce((n, x) => n + Math.max(1, Math.ceil(x.length / 120)), 0) * 20), resize: "vertical", lineHeight: 1.5, background: t.includes("[INFORMAR:") ? "#fffbeb" : "#fff" }} />
            {(a.avisos ?? []).map((x: string, i: number) => <div key={i} style={{ fontSize: 11.5, color: "#92400e", marginTop: 4 }}>⚠ {x}</div>)}
            {a.sugestao_ia && (
              <details style={{ marginTop: 6 }}>
                <summary style={{ fontSize: 12, color: "#6d28d9", cursor: "pointer" }}>Ver sugestão da IA (seu texto foi mantido)</summary>
                <div style={{ fontSize: 12.5, whiteSpace: "pre-wrap", background: "#f5f3ff", borderRadius: 6, padding: 10, marginTop: 6, color: "#374151" }}>{a.sugestao_ia}</div>
                {(a.avisos_sugestao ?? []).map((x: string, i: number) => <div key={i} style={{ fontSize: 11.5, color: "#92400e", marginTop: 4 }}>⚠ {x}</div>)}
                <button style={{ ...btn(), marginTop: 6 }} onClick={() => setTxt(s => ({ ...s, [c.chave]: a.sugestao_ia }))}>Usar a sugestão</button>
              </details>
            )}
          </div>
        );
      })}
    </div>
  );
}

// ── Informações do município ──────────────────────────────────────────────────
function AbaMunicipio({ data, salvar, salvando }: any) {
  const r = data.regra, diag = data.diagnostico;
  const [d, setD] = useState<any>(data.elaboracao?.declaracoes ?? {});
  const [saldo, setSaldo] = useState<string>(d.saldo_bloco_manutencao != null ? String(d.saldo_bloco_manutencao).replace(".", ",") : "");
  const [mudou, setMudou] = useState(false);
  const [busca, setBusca] = useState("");
  const set = (k: string, v: any) => { setD((s: any) => ({ ...s, [k]: v })); setMudou(true); };
  const alternar = (k: string, cod: string) => set(k, (d[k] ?? []).includes(cod) ? d[k].filter((x: string) => x !== cod) : [...(d[k] ?? []), cod]);
  const cnesSUS: any[] = diag?.blocos?.cnes?.dados?.estabelecimentos_sus ?? [];
  const escolhidos: any[] = d.cnes_beneficiados ?? [];
  const oficiais = (data.proposta.estabelecimentos ?? []).filter((x: any) => x.fonte === "InvestSUS");
  const filtra = (l: any[]) => {
    const b = busca.trim().toLowerCase();
    return l.filter(x => b ? `${x.codigo} ${x.descricao}`.toLowerCase().includes(b) : x.relacionada);
  };
  const enviar = () => {
    const corpo: any = {};
    for (const k of ["finalidades", "metas_pms", "acoes_pas", "cnes_beneficiados", "necessidades", "producao", "saldo_bloco_competencia", "emergencia", "duplicidade_justificada", "capacidade_confirmada"])
      if (d[k] !== undefined) corpo[k] = d[k];
    if (r.requer_saldo) corpo.saldo_bloco_manutencao = numeroBR(saldo);
    salvar({ declaracoes: corpo });
  };
  const lista = (titulo: string, k: string, itens: any[]) => {
    const marcados = itens.filter(x => (d[k] ?? []).includes(x.codigo));
    const mostrar = [...marcados, ...filtra(itens).filter(x => !marcados.includes(x))].slice(0, 80);
    return (
      <div style={card}>
        <div style={rotulo}>{titulo} <span style={{ fontWeight: 400, color: "#6b7280" }}>— {marcados.length} marcada(s) de {itens.length}</span></div>
        {itens.length === 0 ? <div style={{ fontSize: 12.5, color: "#6b7280" }}>Nada registrado no PMS Vivo para este exercício.</div> :
          <div style={{ maxHeight: 230, overflowY: "auto" }}>
            {mostrar.map(x => <label key={x.codigo} style={{ display: "flex", gap: 8, fontSize: 12.5, padding: "3px 0", color: "#111827" }}>
              <input type="checkbox" checked={(d[k] ?? []).includes(x.codigo)} onChange={() => alternar(k, x.codigo)} /> <span><b>{x.codigo}</b> {x.descricao}</span></label>)}
            {mostrar.length === 0 && <div style={{ fontSize: 12.5, color: "#6b7280" }}>Nenhum item parecido com o objeto. Use a busca.</div>}
          </div>}
      </div>
    );
  };
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: 8 }}><BotaoSalvar onClick={enviar} salvando={salvando} mudou={mudou} /></div>
      {r.finalidades.length > 0 && (
        <div style={card}>
          <div style={rotulo}>Finalidades que a proposta vai custear</div>
          {r.finalidades.map((f: any) => <label key={f.codigo} style={{ display: "flex", gap: 8, fontSize: 12.5, padding: "3px 0", color: "#111827" }}>
            <input type="checkbox" checked={(d.finalidades ?? []).includes(f.codigo)} onChange={() => alternar("finalidades", f.codigo)} />
            <span>{f.rotulo} <span style={{ color: "#6b7280" }}>({f.dispositivo})</span></span></label>)}
        </div>
      )}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: 12 }}>
        <div style={card}><label style={rotulo} htmlFor="nec">Necessidades que justificam a proposta</label>
          <textarea id="nec" style={{ ...campo, minHeight: 110 }} value={d.necessidades ?? ""} onChange={e => set("necessidades", e.target.value)} placeholder="Filas, vazios assistenciais, distância, serviço que precisa ser mantido ou ampliado" /></div>
        <div style={card}><label style={rotulo} htmlFor="prod">Produção e capacidade, com fonte e período</label>
          <textarea id="prod" style={{ ...campo, minHeight: 110 }} value={d.producao ?? ""} onChange={e => set("producao", e.target.value)} placeholder="Ex.: internações, exames e consultas (SIA/SIH), com o período. Sem nome ou CPF de paciente." /></div>
      </div>
      <div style={card}>
        <div style={rotulo}>Estabelecimentos beneficiados</div>
        {oficiais.map((x: any) => <div key={x.cnes} style={{ fontSize: 12.5, color: "#111827" }}>CNES {x.cnes} — {x.nome} <span style={{ color: "#6b7280" }}>(InvestSUS)</span></div>)}
        {cnesSUS.length === 0 ? <div style={{ fontSize: 12.5, color: "#92400e" }}>{diag?.blocos?.cnes?.motivo ?? "Sem retrato do CNES."}</div> :
          <div style={{ maxHeight: 200, overflowY: "auto", marginTop: 4 }}>
            {cnesSUS.filter(x => !oficiais.some((o: any) => o.cnes === x.cnes)).map(x => <label key={x.cnes} style={{ display: "flex", gap: 8, fontSize: 12.5, padding: "2px 0", color: "#111827" }}>
              <input type="checkbox" checked={escolhidos.some(e => e.cnes === x.cnes)}
                onChange={() => set("cnes_beneficiados", escolhidos.some(e => e.cnes === x.cnes) ? escolhidos.filter(e => e.cnes !== x.cnes) : [...escolhidos, { cnes: x.cnes, nome: x.nome }])} />
              <span>{x.cnes} — {x.nome}</span></label>)}
          </div>}
      </div>
      <input style={{ ...campo, marginBottom: 12 }} placeholder="Buscar meta ou ação do PMS/PAS (sem busca, aparecem as ligadas ao componente)" value={busca} onChange={e => setBusca(e.target.value)} aria-label="Buscar meta ou ação" />
      {lista("Metas do Plano Municipal de Saúde", "metas_pms", diag?.metas_pms ?? [])}
      {lista("Ações da Programação Anual de Saúde", "acoes_pas", diag?.acoes_pas ?? [])}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: 12 }}>
        {r.requer_saldo && <div style={card}>
          <label style={rotulo} htmlFor="saldo">Saldo do Bloco de Manutenção (R$)</label>
          <input id="saldo" style={campo} value={saldo} inputMode="decimal" onChange={e => { setSaldo(e.target.value); setMudou(true); }} placeholder="Painel do FNS, última competência" />
          <label style={{ ...rotulo, marginTop: 8 }} htmlFor="comp">Competência</label>
          <input id="comp" style={campo} value={d.saldo_bloco_competencia ?? ""} onChange={e => set("saldo_bloco_competencia", e.target.value)} placeholder="mm/aaaa" />
          <div style={{ fontSize: 11.5, color: "#6b7280", marginTop: 4 }}>Repasses de 12 meses no ERSUS360: {brl(diag?.repasses_manutencao_12m)}</div>
        </div>}
        {r.requer_emergencia && <div style={card}><label style={rotulo} htmlFor="eme">Emergência ou calamidade declarada (ato e data)</label>
          <input id="eme" style={campo} value={d.emergencia ?? ""} onChange={e => set("emergencia", e.target.value)} placeholder="Deixe em branco se não houver" /></div>}
        <div style={card}><label style={rotulo} htmlFor="dup">Por que não há duplicidade de financiamento</label>
          <textarea id="dup" style={{ ...campo, minHeight: 64 }} value={d.duplicidade_justificada ?? ""} onChange={e => set("duplicidade_justificada", e.target.value)} placeholder="Só se a validação apontar proposta com o mesmo objeto" /></div>
        <div style={card}><label style={{ display: "flex", gap: 8, fontSize: 12.5, color: "#111827" }}>
          <input type="checkbox" checked={!!d.capacidade_confirmada} onChange={e => set("capacidade_confirmada", e.target.checked)} />
          <span>Confirmo que a rede tem capacidade operacional para cumprir as metas.</span></label></div>
      </div>
    </div>
  );
}

// ── Metas ─────────────────────────────────────────────────────────────────────
function AbaMetas({ data, salvar, salvando }: any) {
  const [l, setL] = useState<any[]>(data.elaboracao?.metas ?? []);
  const [mudou, setMudou] = useState(false);
  const set = (i: number, k: string, v: any) => { setL(s => s.map((m, j) => j === i ? { ...m, [k]: v, origem: "pessoa" } : m)); setMudou(true); };
  return (
    <div>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}>
        <button style={btn()} onClick={() => { setL(s => [...s, { tipo: "quantitativa", descricao: "", indicador: "", forma_apuracao: "", acoes: "", origem: "pessoa" }]); setMudou(true); }}><Plus size={13} /> Adicionar meta</button>
        <BotaoSalvar onClick={() => salvar({ metas: l })} salvando={salvando} mudou={mudou} />
      </div>
      {l.length === 0 && <div style={{ ...card, fontSize: 13, color: "#6b7280" }}>Nenhuma meta ainda. A quantidade só vem preenchida quando a meta existe no PMS.</div>}
      {l.map((m, i) => (
        <div key={i} style={card}>
          <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 8, flexWrap: "wrap" }}>
            <b style={{ fontSize: 13, color: "#1e3a5f" }}>Meta {i + 1}</b>
            {m.fonte && <span style={{ fontSize: 11, background: "#f0fdf4", color: "#065f46", borderRadius: 4, padding: "1px 7px" }}>{m.fonte}</span>}
            <select aria-label="Tipo da meta" style={{ ...campo, width: 140 }} value={m.tipo ?? "quantitativa"} onChange={e => set(i, "tipo", e.target.value)}><option value="quantitativa">Quantitativa</option><option value="qualitativa">Qualitativa</option></select>
            <button aria-label={`Excluir meta ${i + 1}`} style={{ ...btn(), marginLeft: "auto" }} onClick={() => { setL(s => s.filter((_, j) => j !== i)); setMudou(true); }}><Trash2 size={13} /></button>
          </div>
          <label style={rotulo}>Descrição<textarea style={{ ...campo, minHeight: 48, fontWeight: 400 }} value={m.descricao ?? ""} onChange={e => set(i, "descricao", e.target.value)} /></label>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))", gap: 8 }}>
            {[["indicador", "Indicador"], ["linha_base", "Linha de base"], ["quantidade", "Quantidade"], ["unidade", "Unidade"], ["forma_apuracao", "Como será apurada"]].map(([k, t]) =>
              <label key={k} style={rotulo}>{t}<input style={{ ...campo, fontWeight: 400 }} value={m[k] ?? ""} onChange={e => set(i, k, e.target.value)} /></label>)}
          </div>
          <label style={rotulo}>Ações que alcançam a meta<textarea style={{ ...campo, minHeight: 48, fontWeight: 400 }} value={m.acoes ?? ""} onChange={e => set(i, "acoes", e.target.value)} /></label>
          {(m.avisos ?? []).map((x: string, j: number) => <div key={j} style={{ fontSize: 11.5, color: "#92400e" }}>⚠ {x}</div>)}
        </div>
      ))}
    </div>
  );
}

// ── Plano de aplicação ────────────────────────────────────────────────────────
function AbaPlano({ data, salvar, salvando }: any) {
  const fin = data.regra.finalidades as any[];
  const [l, setL] = useState<any[]>((data.elaboracao?.plano ?? []).map((x: any) => ({ ...x, txt: String(x.valor ?? "").replace(".", ",") })));
  const [mudou, setMudou] = useState(false);
  const set = (i: number, k: string, v: any) => { setL(s => s.map((m, j) => j === i ? { ...m, [k]: v } : m)); setMudou(true); };
  const soma = useMemo(() => l.reduce((a, x) => a + (numeroBR(x.txt ?? "") ?? 0), 0), [l]);
  const dif = Math.round((soma - data.proposta.valor) * 100) / 100;
  return (
    <div style={card}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 10, gap: 8, flexWrap: "wrap" }}>
        <button style={btn()} onClick={() => { setL(s => [...s, { natureza: "", descricao: "", finalidade: null, txt: "", fonte: "Município" }]); setMudou(true); }}><Plus size={13} /> Adicionar despesa</button>
        <BotaoSalvar onClick={() => salvar({ plano: l.map(x => ({ natureza: x.natureza, descricao: x.descricao, finalidade: x.finalidade, fonte: x.fonte, valor: numeroBR(x.txt ?? "") ?? 0 })) })} salvando={salvando} mudou={mudou} />
      </div>
      <div style={{ fontSize: 12, color: "#6b7280", marginBottom: 8 }}>{data.regra.permitidas} {data.regra.vedacoes.length > 0 && <>Vedado: {data.regra.vedacoes.map((v: any) => v.rotulo).join("; ")}.</>} Os valores são do município ou do InvestSUS; a IA não distribui dinheiro.</div>
      <div style={{ overflowX: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse", minWidth: 680 }}>
          <thead><tr><th style={th}>Natureza</th><th style={th}>Descrição</th>{fin.length > 0 && <th style={th}>Finalidade na norma</th>}<th style={th}>Valor (R$)</th><th style={th} /></tr></thead>
          <tbody>
            {l.map((x, i) => <tr key={i}>
              <td style={{ ...td, width: 110 }}><input aria-label="Natureza" style={campo} value={x.natureza ?? ""} placeholder="339039" onChange={e => set(i, "natureza", e.target.value)} /></td>
              <td style={td}><input aria-label="Descrição" style={campo} value={x.descricao ?? ""} onChange={e => set(i, "descricao", e.target.value)} /></td>
              {fin.length > 0 && <td style={td}><select aria-label="Finalidade" style={campo} value={x.finalidade ?? ""} onChange={e => set(i, "finalidade", e.target.value || null)}><option value="">Escolher</option>{fin.map(f => <option key={f.codigo} value={f.codigo}>{f.rotulo}</option>)}</select></td>}
              <td style={{ ...td, width: 140 }}><input aria-label="Valor" style={{ ...campo, textAlign: "right" }} inputMode="decimal" value={x.txt ?? ""} onChange={e => set(i, "txt", e.target.value)} /></td>
              <td style={{ ...td, width: 40 }}><button aria-label="Excluir despesa" style={{ ...btn(), padding: 6 }} onClick={() => { setL(s => s.filter((_, j) => j !== i)); setMudou(true); }}><Trash2 size={13} /></button></td>
            </tr>)}
            {l.length === 0 && <tr><td style={td} colSpan={5}>Nenhuma despesa lançada.</td></tr>}
          </tbody>
        </table>
      </div>
      <div style={{ marginTop: 10, fontSize: 13, color: dif === 0 ? "#065f46" : "#92400e", fontWeight: 700 }}>
        Soma {brl(soma)} · proposta {brl(data.proposta.valor)} {dif === 0 ? "· confere" : `· diferença ${brl(dif)}`}</div>
    </div>
  );
}

// ── Validação e aprovação ─────────────────────────────────────────────────────
function AbaValidacao({ data, validar, validando, aprovar, confirmar, salvando }: any) {
  const v = data.elaboracao?.validacao;
  const ordem = ["impedimento", "ajuste", "pendente", "ok"];
  return (
    <div>
      <div style={{ display: "flex", gap: 8, marginBottom: 10, flexWrap: "wrap", alignItems: "center" }}>
        <button style={btn("#1e3a5f")} disabled={validando} onClick={validar}><RefreshCw size={13} /> {validando ? "Validando…" : "Validar agora"}</button>
        {data.elaboracao && data.elaboracao.estado !== "aprovada" && <button style={{ ...btn("#059669"), opacity: v?.resultado === "APTO PARA REVISÃO FINAL" ? 1 : .55 }} disabled={v?.resultado !== "APTO PARA REVISÃO FINAL"} onClick={aprovar}><ShieldCheck size={13} /> Aprovar proposta</button>}
        {v && <span style={{ fontSize: 12, color: "#6b7280" }}>{v.contagem.impedimento} impedimento(s) · {v.contagem.ajuste} ajuste(s) · {v.contagem.pendente} sem informação · {v.contagem.ok} conforme(s) · {dataHora(v.validado_em)}</span>}
      </div>
      {!v && <div style={{ ...card, fontSize: 13, color: "#6b7280" }}>Ainda não validada.</div>}
      {v?.observacao && <Aviso cor="#92400e" bg="#fffbeb">{v.observacao}</Aviso>}
      {v && [...v.checagens].sort((a: any, b: any) => ordem.indexOf(a.situacao) - ordem.indexOf(b.situacao)).map((c: any) => {
        const s = SITUACAO[c.situacao];
        return (
          <div key={c.codigo} style={{ ...card, background: s.bg, padding: "10px 14px", marginBottom: 6 }}>
            <div style={{ display: "flex", gap: 8, alignItems: "center", color: s.cor, fontSize: 13, fontWeight: 700 }}>{s.icone} {c.titulo}<span style={{ marginLeft: "auto", fontSize: 11 }}>{s.txt}</span></div>
            <div style={{ fontSize: 12.5, color: "#374151", marginTop: 3 }}>{c.detalhe}</div>
            {c.confirmavel && <button style={{ ...btn(), marginTop: 6, padding: "4px 9px" }} disabled={salvando} onClick={() => confirmar(c.codigo, !c.confirmado)}><Check size={12} /> {c.confirmado ? "Desfazer confirmação" : "Conferi e confirmo"}</button>}
            {(c.fonte || c.dispositivos.length > 0) && <div style={{ fontSize: 11.5, color: "#6b7280", marginTop: 3 }}>
              {c.fonte && <>Fonte: {c.fonte}. </>}
              {c.dispositivos.map((x: any, i: number) => <a key={i} href={x.url} target="_blank" rel="noreferrer" title={x.resumo} style={{ color: "#1d4ed8", marginRight: 8 }}>{x.norma}, {x.dispositivo}</a>)}</div>}
          </div>
        );
      })}
    </div>
  );
}

function Aprovar({ id, versao, fechar, gravou }: { id: number; versao: number; fechar: () => void; gravou: (d: any) => void }) {
  const [nota, setNota] = useState(""), [ok, setOk] = useState(false);
  const m = useMutation({ mutationFn: () => api.post(`${URL_BASE}/${id}/aprovar`, { nota: nota || null, confirmo_revisao: ok, versao }).then(r => r.data), onSuccess: gravou });
  return (
    <div role="dialog" aria-modal="true" aria-label="Aprovar proposta" style={{ position: "fixed", inset: 0, background: "rgba(15,23,42,.55)", zIndex: 1000, display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }}>
      <div style={{ background: "#fff", borderRadius: 12, padding: 20, maxWidth: 460, width: "100%" }}>
        <div style={{ fontSize: 15, fontWeight: 800, color: "#1e3a5f", marginBottom: 8 }}>Aprovar a versão {versao}</div>
        <p style={{ fontSize: 13, color: "#374151", margin: "0 0 10px" }}>Seu nome fica registrado como responsável pela revisão. A aprovação é interna: nada é enviado ao InvestSUS.</p>
        <label style={{ display: "flex", gap: 8, fontSize: 13, color: "#111827", marginBottom: 10 }}><input type="checkbox" checked={ok} onChange={e => setOk(e.target.checked)} /> Revisei textos, números, metas, plano e documentos.</label>
        <label style={rotulo}>Observação<textarea style={{ ...campo, minHeight: 60, fontWeight: 400 }} value={nota} onChange={e => setNota(e.target.value)} /></label>
        {m.error && <Aviso cor="#991b1b" bg="#fef2f2">{erroDe(m.error)}</Aviso>}
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end", marginTop: 10 }}>
          <button style={btn()} onClick={fechar}>Voltar</button>
          <button style={{ ...btn("#059669"), opacity: ok && !m.isPending ? 1 : .55 }} disabled={!ok || m.isPending} onClick={() => m.mutate()}><Check size={13} /> Aprovar</button>
        </div>
      </div>
    </div>
  );
}

// ── Diagnóstico, normas, documentos, diligências e histórico ──────────────────
const ROT: Record<string, string> = {
  cnpj_fundo: "CNPJ do Fundo", populacao_cadastrada: "População cadastrada", ibge: "IBGE", nome: "Nome", uf: "UF", limite: "Limite", utilizado: "Utilizado",
  saldo: "Saldo", situacao: "Situação", indicado_investsus: "Indicado no InvestSUS", capturado_em: "Capturado em", portarias: "Portaria",
  valor_12_meses: "Valor em 12 meses", modalidade: "Modalidade", numero: "Número", valor: "Valor", pago: "Pago", item: "Item", classificacao: "Classificação",
  evidencia: "Evidência", codigo: "Código", cnes: "CNES", gestao: "Gestão", descricao: "Descrição", fase: "Fase", objeto: "Objeto", tipo: "Tipo", componente: "Componente",
};
const DINHEIRO = new Set(["limite", "utilizado", "saldo", "indicado_investsus", "valor_12_meses", "valor", "pago"]);
const OCULTAR = new Set(["id", "relacionada", "validado", "natureza", "vazio_assistencial", "justificativa", "ano_linha_base"]);
const nomeDe = (k: string) => ROT[k] ?? k.replace(/_/g, " ").replace(/^./, c => c.toUpperCase());
function Valor({ k, v }: { k: string; v: any }) {
  if (v == null || v === "") return <>—</>;
  if (Array.isArray(v)) {
    if (v.length === 0) return <>—</>;
    if (typeof v[0] !== "object") return <>{v.join(", ")}</>;
    const cols = Object.keys(v[0]).filter(c => !OCULTAR.has(c));
    return <div style={{ overflowX: "auto", maxHeight: 280, overflowY: "auto" }}><table style={{ borderCollapse: "collapse", width: "100%" }}>
      <thead><tr>{cols.map(c => <th key={c} style={th}>{nomeDe(c)}</th>)}</tr></thead>
      <tbody>{v.map((ln, i) => <tr key={i}>{cols.map(c => <td key={c} style={td}><Valor k={c} v={ln[c]} /></td>)}</tr>)}</tbody></table></div>;
  }
  if (typeof v === "object") return <>{Object.entries(v).filter(([c]) => !OCULTAR.has(c)).map(([c, x]) => <div key={c} style={{ marginBottom: 3 }}><b>{nomeDe(c)}:</b> <Valor k={c} v={x} /></div>)}</>;
  if (typeof v === "boolean") return <>{v ? "Sim" : "Não"}</>;
  if (DINHEIRO.has(k) && typeof v === "number") return <>{brl(v)}</>;
  return <>{String(v)}</>;
}
function AbaDiagnostico({ d }: { d: any }) {
  if (!d) return null;
  return (
    <div>
      {Object.entries(d.blocos).map(([k, b]: any) => (
        <details key={k} style={card} open={["municipio", "limite"].includes(k)}>
          <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 800, color: "#1e3a5f" }}>{b.titulo} {!b.disponivel && <span style={{ fontWeight: 600, color: "#92400e" }}>· não disponível</span>}</summary>
          <div style={{ fontSize: 11.5, color: "#6b7280", margin: "4px 0 8px" }}>Fonte: {b.fonte}{b.competencia ? ` · ${b.competencia}` : ""}</div>
          <div style={{ fontSize: 12.5, color: "#111827" }}>{b.disponivel ? <Valor k="" v={b.dados} /> : b.motivo}</div>
        </details>
      ))}
      <div style={{ ...card, background: "#f9fafb" }}>
        <div style={rotulo}>Bases sem integração automática</div>
        {d.nao_integradas.map((x: any) => <div key={x.fonte} style={{ fontSize: 12.5, color: "#374151" }}><b>{x.fonte}:</b> {x.motivo}</div>)}
      </div>
    </div>
  );
}
function AbaNormas({ r }: { r: any }) {
  if (!r.norma) return <div style={{ ...card, fontSize: 13, color: "#92400e" }}>{r.motivo}</div>;
  return (
    <div style={card}>
      <div style={{ fontSize: 14, fontWeight: 800, color: "#1e3a5f" }}>{r.norma.nome}</div>
      <div style={{ fontSize: 12.5, color: "#374151", margin: "4px 0" }}>{r.norma.ementa}</div>
      <div style={{ fontSize: 12, color: "#6b7280" }}>Exercício {r.norma.exercicio} · conferida em {r.conferido_em} · <a href={r.norma.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{r.norma.fonte}</a>
        {r.norma.url_dou && <> · <a href={r.norma.url_dou} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>Diário Oficial</a></>}</div>
      {r.norma.observacao && <div style={{ fontSize: 12, color: "#92400e", marginTop: 4 }}>{r.norma.observacao}</div>}
      {r.cib && <div style={{ fontSize: 12.5, color: "#1e40af", marginTop: 6 }}>{r.cib}</div>}
      <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 10 }}>
        <thead><tr><th style={th}>Dispositivo</th><th style={th}>O que diz</th><th style={th}>Redação</th></tr></thead>
        <tbody>{r.dispositivos.map((d: any) => <tr key={d.chave}><td style={{ ...td, whiteSpace: "nowrap" }}><a href={d.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{d.dispositivo}</a></td><td style={td}>{d.resumo}</td><td style={{ ...td, color: "#6b7280" }}>{d.redacao}</td></tr>)}</tbody>
      </table>
    </div>
  );
}
function AbaDocumentos({ id, data, salvar, salvando, falhou }: any) {
  const exigidos = data.regra.documentos as any[];
  const [d, setD] = useState<any>(data.elaboracao?.documentos ?? {});
  const [mudou, setMudou] = useState(false);
  const [baixando, setBaixando] = useState<string | null>(null);
  const set = (c: string, k: string, v: any) => { setD((s: any) => ({ ...s, [c]: { situacao: "pendente", referencia: "", ...s[c], [k]: v } })); setMudou(true); };
  const pegar = async (c: string, f: string) => {
    setBaixando(c + f);
    try { await baixar(`${URL_BASE}/${id}/documentos/${c}?formato=${f}`, `${c.replace(/_/g, "-")}-${data.proposta.numero}.${f}`); }
    catch (e) { falhou(e); } finally { setBaixando(null); }
  };
  return (
    <div>
      {exigidos.length > 0 && <div style={card}>
        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 8 }}><b style={{ fontSize: 13, color: "#1e3a5f" }}>Documentação exigida</b><BotaoSalvar onClick={() => salvar({ documentos: d })} salvando={salvando} mudou={mudou} /></div>
        {exigidos.map(x => (
          <div key={x.codigo} style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", padding: "5px 0", borderTop: "1px solid #f3f4f6" }}>
            <label style={{ display: "flex", gap: 8, fontSize: 12.5, color: "#111827", flex: "1 1 280px" }}>
              <input type="checkbox" checked={d[x.codigo]?.situacao === "apresentado"} onChange={e => set(x.codigo, "situacao", e.target.checked ? "apresentado" : "pendente")} />
              <span>{x.nome} <a href={x.norma.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8", fontSize: 11.5 }}>{x.norma.dispositivo}</a></span></label>
            <input aria-label={`Referência de ${x.nome}`} style={{ ...campo, flex: "1 1 220px", width: "auto" }} placeholder="Número, data e link do documento" value={d[x.codigo]?.referencia ?? ""} onChange={e => set(x.codigo, "referencia", e.target.value)} />
          </div>
        ))}
      </div>}
      <div style={card}>
        <b style={{ fontSize: 13, color: "#1e3a5f" }}>Gerar documentos</b>
        {!data.elaboracao && <div style={{ fontSize: 12.5, color: "#6b7280", marginTop: 6 }}>Elabore a proposta primeiro.</div>}
        {data.documentos.map((x: any) => (
          <div key={x.codigo} style={{ display: "flex", gap: 8, alignItems: "center", padding: "6px 0", borderTop: "1px solid #f3f4f6", flexWrap: "wrap" }}>
            <FileText size={14} color="#6b7280" /><span style={{ fontSize: 12.5, color: x.disponivel ? "#111827" : "#9ca3af", flex: 1, minWidth: 200 }}>{x.nome}{x.motivo && <span> — {x.motivo}</span>}</span>
            {x.disponivel && ["docx", "pdf"].map(f => <button key={f} style={btn()} disabled={!!baixando} onClick={() => pegar(x.codigo, f)}><Download size={12} /> {baixando === x.codigo + f ? "Gerando…" : f === "docx" ? "Word" : "PDF"}</button>)}
          </div>
        ))}
      </div>
    </div>
  );
}
function AbaDiligencias({ id, el, pareceres, gravou }: { id: number; el: any; pareceres: any[]; gravou: (d?: any) => void }) {
  const dils = pareceres.filter(x => x.eh_diligencia);
  const [pid, setPid] = useState<string>(dils[0] ? String(dils[dils.length - 1].id) : "");
  const [teor, setTeor] = useState("");
  const m = useMutation({ mutationFn: () => api.post(`${URL_BASE}/${id}/diligencia`, { parecer_id: pid ? Number(pid) : null, teor }, { timeout: 300_000 }).then(r => r.data), onSuccess: () => { setTeor(""); gravou(); } });
  return (
    <div>
      <div style={card}>
        <b style={{ fontSize: 13, color: "#1e3a5f" }}>Analisar diligência ou parecer</b>
        {dils.length > 0 && <label style={{ ...rotulo, marginTop: 8 }}>Parecer registrado<select style={campo} value={pid} onChange={e => setPid(e.target.value)}><option value="">Nenhum</option>{dils.map(x => <option key={x.id} value={x.id}>{x.data_parecer ?? "sem data"} — {x.sigla_area ?? x.area_responsavel ?? "Ministério da Saúde"}{x.prazo_resposta ? ` · prazo ${x.prazo_resposta}` : ""}</option>)}</select></label>}
        <label style={{ ...rotulo, marginTop: 8 }}>Teor da diligência (cole o texto do InvestSUS)<textarea style={{ ...campo, minHeight: 110, fontWeight: 400 }} value={teor} onChange={e => setTeor(e.target.value)} /></label>
        {m.error && <Aviso cor="#991b1b" bg="#fef2f2">{erroDe(m.error)}</Aviso>}
        <button style={{ ...btn("#6d28d9"), opacity: m.isPending || (!teor.trim() && !pid) ? .55 : 1 }} disabled={m.isPending || (!teor.trim() && !pid)} onClick={() => m.mutate()}><Sparkles size={13} /> {m.isPending ? "Analisando… (pode levar alguns minutos)" : "Analisar e minutar resposta"}</button>
      </div>
      {[...(el?.diligencias ?? [])].reverse().map((x: any, i: number) => (
        <div key={i} style={card}>
          <div style={{ fontSize: 11.5, color: "#6b7280" }}>{dataHora(x.criado_em)} · {x.criado_por}{x.prazo_resposta ? ` · prazo ${x.prazo_resposta}` : ""}</div>
          {[["Motivo", x.motivo], ["Exigência", x.exigencia], ["Resposta sugerida", x.resposta]].map(([t, v]) => <div key={t} style={{ marginTop: 6 }}><div style={rotulo}>{t}</div><div style={{ fontSize: 12.5, whiteSpace: "pre-wrap", color: "#111827" }}>{v}</div></div>)}
          {[["Informações incorretas ou ausentes", x.informacoes_incorretas_ou_ausentes], ["Correções", x.correcoes], ["Documentos", x.documentos], ["Falta confirmar", x.pendencias], ["Conferir", x.avisos]].filter(([, l]) => l?.length).map(([t, l]) =>
            <div key={t as string} style={{ marginTop: 6 }}><div style={rotulo}>{t as string}</div><ul style={{ margin: "0 0 0 18px", fontSize: 12.5, color: "#111827" }}>{(l as string[]).map((z, j) => <li key={j}>{z}</li>)}</ul></div>)}
          {x.base_legal.map((b: any, j: number) => <div key={j} style={{ fontSize: 12, marginTop: 4 }}><a href={b.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{b.norma}, {b.dispositivo}</a>: {b.como_se_aplica}</div>)}
        </div>
      ))}
    </div>
  );
}
function AbaHistorico({ id, versao }: { id: number; versao?: number }) {
  const { data } = useQuery({ queryKey: ["proposta-ia-versoes", id, versao], queryFn: () => api.get(`${URL_BASE}/${id}/versoes`).then(r => r.data) });
  const [aberta, setAberta] = useState<any>(null);
  const abrir = async (v: number) => setAberta(aberta?.versao === v ? null : (await api.get(`${URL_BASE}/${id}/versoes/${v}`)).data);
  if (!data?.length) return <div style={{ ...card, fontSize: 13, color: "#6b7280" }}>Nenhuma versão registrada.</div>;
  return <div>{data.map((v: any) => (
    <div key={v.versao} style={card}>
      <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap", fontSize: 12.5, color: "#111827" }}>
        <History size={14} color="#6b7280" /><b>Versão {v.versao}</b> {v.evento}<span style={{ color: "#6b7280" }}>· {v.autor} · {dataHora(v.criado_em)}</span>
        <button style={{ ...btn(), marginLeft: "auto", padding: "4px 9px" }} onClick={() => abrir(v.versao)}>{aberta?.versao === v.versao ? "Fechar" : "Ver conteúdo"}</button></div>
      {v.fontes.length > 0 && <div style={{ fontSize: 11.5, color: "#6b7280", marginTop: 4 }}>Fontes: {v.fontes.filter((f: any) => f.tipo === "dado").map((f: any) => f.titulo).join("; ")} · {v.fontes.filter((f: any) => f.tipo === "norma").length} dispositivos</div>}
      {aberta?.versao === v.versao && <div style={{ marginTop: 8, fontSize: 12.5, color: "#374151" }}>{Object.entries(aberta.conteudo.campos ?? {}).map(([k, c]: any) => c?.texto && <div key={k} style={{ marginBottom: 6 }}><b>{nomeDe(k)}</b><div style={{ whiteSpace: "pre-wrap" }}>{c.texto}</div></div>)}</div>}
    </div>
  ))}</div>;
}

// ── Oportunidades (aba Recursos Disponíveis) ──────────────────────────────────
const COR_ELEG: Record<string, string> = {
  "Município elegível": "#059669", "Potencialmente elegível, mediante adequações": "#d97706", "Município não elegível": "#dc2626",
  "Elegibilidade pendente de confirmação": "#2563eb",
};
export function OportunidadesCaptacao({ exercicio }: { exercicio?: number }) {
  const { data, isLoading, error } = useQuery({ queryKey: ["oportunidades-ia", exercicio], queryFn: () => api.get(`${URL_BASE}/oportunidades`, { params: exercicio ? { exercicio } : {} }).then(r => r.data) });
  const [aberto, setAberto] = useState<number | null>(null);
  if (isLoading || error || !data) return error ? <Aviso cor="#991b1b" bg="#fef2f2">{erroDe(error)}</Aviso> : null;
  return (
    <div style={card}>
      <div style={{ fontSize: 14, fontWeight: 800, color: "#1e3a5f" }}>Oportunidades de captação · {data.exercicio}</div>
      <div style={{ fontSize: 12, color: "#6b7280", margin: "3px 0 10px" }}>{data.aviso}</div>
      {data.oportunidades.length === 0 && <div style={{ fontSize: 12.5, color: "#6b7280" }}>Nenhum limite capturado para o exercício. Atualize a aba Limites.</div>}
      {data.oportunidades.map((o: any, i: number) => (
        <div key={i} style={{ borderTop: "1px solid #f3f4f6", padding: "8px 0" }}>
          <button onClick={() => setAberto(aberto === i ? null : i)} aria-expanded={aberto === i} style={{ all: "unset", cursor: "pointer", display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap", width: "100%" }}>
            <span style={{ fontSize: 12.5, fontWeight: 700, color: "#111827", flex: "1 1 300px" }}>{o.programa}</span>
            <span style={{ fontSize: 12.5, color: "#374151" }}>Saldo do limite: <b>{brl(o.valor_disponivel_limite)}</b></span>
            <span style={{ fontSize: 11, color: "#fff", background: COR_ELEG[o.elegibilidade], borderRadius: 4, padding: "2px 8px", fontWeight: 700 }}>{o.elegibilidade}</span>
          </button>
          {o.rotulos.length > 0 && <div style={{ fontSize: 11.5, color: "#92400e", marginTop: 2 }}>{o.rotulos.join(" · ")}</div>}
          {aberto === i && <div style={{ fontSize: 12.5, color: "#374151", marginTop: 6, lineHeight: 1.6 }}>
            <div><b>Norma:</b> {o.norma_url ? <a href={o.norma_url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{o.portaria}</a> : o.portaria ?? "não conferida"}</div>
            <div><b>Objeto financiável:</b> {o.objeto_financiavel ?? "não conferido"}</div>
            <div><b>Limite:</b> {brl(o.limite)} · <b>Indicado:</b> {brl(o.indicado)} · <b>Prazo:</b> {o.prazo}</div>
            {o.motivo_elegibilidade && <div style={{ color: "#92400e" }}>{o.motivo_elegibilidade}</div>}
            {o.requisitos_atendidos.length > 0 && <div><b>Requisitos atendidos:</b> {o.requisitos_atendidos.join("; ")}</div>}
            {o.pendencias.map((x: string, j: number) => <div key={j}>• {x}</div>)}
            {o.documentos.length > 0 && <div><b>Documentos:</b> {o.documentos.join("; ")}</div>}
            {o.providencias.length > 0 && <div><b>Providências:</b> {o.providencias.join(" ")}</div>}
          </div>}
        </div>
      ))}
      {data.em_elaboracao.length > 0 && <div style={{ marginTop: 10, fontSize: 12.5, color: "#374151" }}><b>Propostas em elaboração:</b> {data.em_elaboracao.map((x: any) => `${x.numero} (${brl(x.valor_indicado)} indicado)`).join("; ")}</div>}
      {data.prazos_proximos.length > 0 && <div style={{ marginTop: 6, fontSize: 12.5, color: "#b45309" }}><b>Prazos próximos:</b> {data.prazos_proximos.map((x: any) => `${x.numero}: ${x.dias} dia(s)`).join("; ")}</div>}
      <details style={{ marginTop: 10 }}>
        <summary style={{ fontSize: 12.5, fontWeight: 700, color: "#1e3a5f", cursor: "pointer" }}>Atos e ciclos acompanhados ({data.novidades.length} novidade(s) no DOU em 60 dias)</summary>
        <div style={{ fontSize: 12.5, color: "#374151", marginTop: 6 }}>
          {data.novidades.map((n: any, i: number) => <div key={i} style={{ marginBottom: 4 }}>{n.altera_base && <b style={{ color: "#b45309" }}>Altera norma · </b>}{n.url ? <a href={n.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{n.titulo}</a> : n.titulo} ({n.data})</div>)}
          {data.atos_correlatos.map((a: any) => <div key={a.nome} style={{ marginBottom: 4 }}><a href={a.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{a.nome}</a>: {a.resumo} <i>({a.situacao})</i></div>)}
          <div>Ciclos da parcela suplementar (lidos em {data.ciclos.lido_em}): {data.ciclos.ciclos.map((c: any) => `${c[0]} ${c[1].split("-").reverse().join("/")} a ${c[2].split("-").reverse().join("/")}`).join("; ")}. <a href={data.ciclos.url} target="_blank" rel="noreferrer" style={{ color: "#1d4ed8" }}>{data.ciclos.fonte}</a></div>
        </div>
      </details>
    </div>
  );
}
