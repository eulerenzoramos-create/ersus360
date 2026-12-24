// INVESTSUS 360 — propostas FEDERAIS do Fundo Municipal de Saúde
// Escopo: Emendas RP 6 (individual), RP 7 (bancada), RP 8 (comissão) e Recursos de
// Programa (Outros) do Ministério da Saúde. Emendas estaduais estão fora do escopo.
import { useState, useRef, useEffect, useMemo, Fragment } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import TetosMunicipais from "./InvestSUSTetos";
import { TetoTresValores, valoresDoCard, ResumoGerencialTetos, SeletorExercicio } from "../components/investsus/TetoFinanceiro";
import { INVESTSUS_API, cabecalhosInvestSUS, capturarLimites, fetchInvestSUS } from "../components/investsus/relay";
import { PlanoSimulacao } from "../components/investsus/PlanoSimulacao";
import { LimitesInvestSUS, AbaLimites } from "../components/investsus/LimitesInvestSUS";
import { ExecucaoFinanceira, AlertasExecucao, RelatoriosExecucao, RepassesPlanos, baixar } from "./InvestSUSExecucao";
import RegularizacaoContas from "../components/investsus/RegularizacaoContas";
import { ElaborarPropostaIA, OportunidadesCaptacao } from "../components/investsus/ElaborarPropostaIA";
import MonitoramentoExecucao, { capturarMonitoramento } from "../components/investsus/MonitoramentoExecucao";
import {
  Landmark, Plus, RefreshCw, AlertTriangle, CheckCircle2, Clock,
  ChevronDown, ChevronRight, FileText, Upload, Search, X, Check,
  TrendingUp, DollarSign, BarChart3, Bell, Info, Eye, Calendar,
  Building2, ClipboardList, Activity, Filter, Download, Users, Wrench, ShieldCheck, History, ArrowDownWideNarrow, Sparkles,
} from "lucide-react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend,
} from "recharts";

// ── Paleta de cores ───────────────────────────────────────────────────────────
const CORES = {
  indicado:  "#7c3aed",
  aprovado:  "#0284c7",
  empenhado: "#0891b2",
  pago:      "#059669",
  executado: "#16a34a",
  alerta:    "#d97706",
  critico:   "#dc2626",
  urgente:   "#ea580c",
  info:      "#6366f1",
};

const SITUACAO_MAP: Record<string, { label: string; cor: string; bg: string }> = {
  recurso_disponivel:               { label: "Recurso Disponível",             cor: "#6b7280", bg: "#f3f4f6" },
  recurso_programado:               { label: "Programado",                     cor: "#6b7280", bg: "#f3f4f6" },
  indicacao_parlamentar:            { label: "Indicação Parlamentar",          cor: "#7c3aed", bg: "#f5f3ff" },
  beneficiario_indicado:            { label: "Beneficiário Indicado",          cor: "#7c3aed", bg: "#f5f3ff" },
  prazo_cadastramento:              { label: "Prazo de Cadastramento",         cor: "#d97706", bg: "#fffbeb" },
  proposta_elaboracao:              { label: "Em Elaboração",                  cor: "#0891b2", bg: "#ecfeff" },
  proposta_cadastrada:              { label: "Proposta Cadastrada",            cor: "#0891b2", bg: "#ecfeff" },
  proposta_enviada:                 { label: "Proposta Enviada",               cor: "#0284c7", bg: "#eff6ff" },
  em_analise:                       { label: "Em Análise",                     cor: "#0284c7", bg: "#eff6ff" },
  em_diligencia:                    { label: "Em Diligência",                  cor: "#d97706", bg: "#fffbeb" },
  aguardando_complementacao:        { label: "Aguardando Complementação",      cor: "#d97706", bg: "#fffbeb" },
  complementacao_enviada:           { label: "Complementação Enviada",         cor: "#0284c7", bg: "#eff6ff" },
  em_reanalize:                     { label: "Em Reanálise",                   cor: "#0284c7", bg: "#eff6ff" },
  aprovada:                         { label: "Aprovada",                       cor: "#059669", bg: "#f0fdf4" },
  rejeitada:                        { label: "Rejeitada",                      cor: "#dc2626", bg: "#fef2f2" },
  cancelada:                        { label: "Cancelada",                      cor: "#9ca3af", bg: "#f9fafb" },
  empenhada:                        { label: "Empenhada",                      cor: "#0891b2", bg: "#ecfeff" },
  empenhada_aguardando_formalizacao: { label: "Empenhada — Ag. Formalização",  cor: "#ea580c", bg: "#fff7ed" },
  formalizada:                      { label: "Formalizada",                    cor: "#059669", bg: "#f0fdf4" },
  portaria_publicada:               { label: "Portaria Publicada",             cor: "#059669", bg: "#f0fdf4" },
  aguardando_pagamento:             { label: "Aguardando Pagamento",           cor: "#d97706", bg: "#fffbeb" },
  parcialmente_paga:                { label: "Parcialmente Paga",              cor: "#0891b2", bg: "#ecfeff" },
  totalmente_paga:                  { label: "Totalmente Paga",                cor: "#059669", bg: "#f0fdf4" },
  execucao_nao_iniciada:            { label: "Execução Não Iniciada",          cor: "#9ca3af", bg: "#f9fafb" },
  em_execucao:                      { label: "Em Execução",                    cor: "#0284c7", bg: "#eff6ff" },
  execucao_atrasada:                { label: "Execução Atrasada",              cor: "#dc2626", bg: "#fef2f2" },
  execucao_paralisada:              { label: "Execução Paralisada",            cor: "#dc2626", bg: "#fef2f2" },
  execucao_fisica_concluida:        { label: "Execução Física Concluída",      cor: "#059669", bg: "#f0fdf4" },
  execucao_financeira_concluida:    { label: "Execução Financeira Concluída",  cor: "#059669", bg: "#f0fdf4" },
  monitoramento_pendente:           { label: "Monitoramento Pendente",         cor: "#d97706", bg: "#fffbeb" },
  monitoramento_preenchido:         { label: "Monitoramento Preenchido",       cor: "#059669", bg: "#f0fdf4" },
  prestacao_contas_pendente:        { label: "Prestação de Contas Pendente",   cor: "#dc2626", bg: "#fef2f2" },
  prestacao_contas_enviada:         { label: "Prestação de Contas Enviada",    cor: "#059669", bg: "#f0fdf4" },
  devolucao_saldo_pendente:         { label: "Devolução de Saldo Pendente",    cor: "#dc2626", bg: "#fef2f2" },
  instrumento_concluido:            { label: "Instrumento Concluído",          cor: "#059669", bg: "#f0fdf4" },
};

const NIVEL_ALERTA: Record<string, { label: string; cor: string; icone: React.ReactNode }> = {
  informativo: { label: "Informativo", cor: "#6366f1", icone: <Info size={14} /> },
  atencao:     { label: "Atenção",     cor: "#d97706", icone: <AlertTriangle size={14} /> },
  urgente:     { label: "Urgente",     cor: "#ea580c", icone: <AlertTriangle size={14} /> },
  critico:     { label: "Crítico",     cor: "#dc2626", icone: <AlertTriangle size={14} /> },
};

const fmt = (v: number) => v?.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const fmtPct = (v: number) => `${(v ?? 0).toFixed(1)}%`;
const MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];

// Identificador de Resultado Primário (RP) — classificação padrão do orçamento
// federal (MTO/LOA). Fonte: referência — confirme contra o MTO vigente se precisar
// de valor oficial para auditoria.
const RP_LABELS: Record<string, string> = {
  RP0: "Não se aplica",
  RP1: "Pessoal e Encargos Sociais",
  RP2: "Juros e Encargos da Dívida",
  RP3: "Outras despesas correntes e de capital obrigatórias de caráter continuado",
  RP4: "Demais despesas correntes e de capital discricionárias",
  RP5: "Despesas discricionárias custeadas com recursos de operações de crédito",
  RP6: "Emendas Individuais (impositivas)",
  RP7: "Emendas de Bancada Estadual (impositivas)",
  RP8: "Emendas de Comissão / Transferências Especiais",
  RP9: "Emendas de Relator-Geral",
};
const rpTooltip = (rp: string) => {
  const chave = (rp || "").toUpperCase().replace(/\s+/g, "");
  const label = RP_LABELS[chave];
  return label ? `${chave} — ${label} (referência MTO/LOA)` : rp;
};

// ── Styles ────────────────────────────────────────────────────────────────────
const S = {
  page:  { padding: 20, fontFamily: "system-ui, -apple-system, sans-serif" } as React.CSSProperties,
  card:  { background: "#fff", borderRadius: 10, border: "1px solid #e5e7eb", padding: 16, marginBottom: 14 } as React.CSSProperties,
  title: { fontSize: 14, fontWeight: 700, marginBottom: 12, color: "#111827" } as React.CSSProperties,
  tab:   (a: boolean) => ({ padding: "7px 14px", borderRadius: 6, border: "none", cursor: "pointer", fontSize: 12, fontWeight: 600, background: a ? "#1e3a5f" : "#f3f4f6", color: a ? "#fff" : "#374151", transition: "all .15s" }) as React.CSSProperties,
  btn:   (cor?: string) => ({ padding: "7px 14px", borderRadius: 6, border: "none", cursor: "pointer", fontSize: 12, fontWeight: 600, background: cor ?? "#f3f4f6", color: cor ? "#fff" : "#374151", display: "flex", alignItems: "center", gap: 5 }) as React.CSSProperties,
  input: { border: "1px solid #d1d5db", borderRadius: 6, padding: "7px 10px", fontSize: 13, width: "100%", boxSizing: "border-box" as const, outline: "none" },
  label: { fontSize: 11, color: "#6b7280", display: "block", marginBottom: 3, fontWeight: 500 } as React.CSSProperties,
};

// ── Badges ─────────────────────────────────────────────────────────────────────
function SituacaoBadge({ situacao }: { situacao: string }) {
  const cfg = SITUACAO_MAP[situacao] ?? { label: situacao, cor: "#6b7280", bg: "#f3f4f6" };
  return (
    <span style={{ background: cfg.bg, color: cfg.cor, borderRadius: 5, padding: "2px 8px", fontSize: 11, fontWeight: 700, whiteSpace: "nowrap" as const }}>
      {cfg.label}
    </span>
  );
}

function NivelBadge({ nivel }: { nivel: string }) {
  const cfg = NIVEL_ALERTA[nivel] ?? NIVEL_ALERTA.atencao;
  return (
    <span style={{ color: cfg.cor, display: "flex", alignItems: "center", gap: 3, fontSize: 11, fontWeight: 700 }}>
      {cfg.icone} {cfg.label}
    </span>
  );
}

// ── KPI Card ──────────────────────────────────────────────────────────────────
function KPICard({ label, valor, cor, sub }: { label: string; valor: string; cor: string; sub?: string }) {
  return (
    <div style={{ background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: "14px 16px", borderTop: `3px solid ${cor}` }}>
      <div style={{ fontSize: 18, fontWeight: 800, color: cor }}>{valor}</div>
      <div style={{ fontSize: 11, color: "#6b7280", marginTop: 2 }}>{label}</div>
      {sub && <div style={{ fontSize: 10, color: "#9ca3af", marginTop: 1 }}>{sub}</div>}
    </div>
  );
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
// Filtro "tipo de recurso": mesma regra do backend (modalidade RP e componente/tipo oficial
// gravados pela sincronização; nunca o texto do objeto). Vale para cards, lista e relatórios.
export const TIPOS_RECURSO: [string, string][] = [
  ["pap", "PAP"], ["mac", "MAC"], ["programa", "Programa"],
  ["coletivas", "Emendas coletivas (RP 7 + RP 8)"], ["rp6", "Emendas individuais (RP 6)"],
  ["rp7", "Emenda de bancada (RP 7)"], ["rp8", "Emenda de comissão (RP 8)"],
  ["programa_outros", "Recursos de programa / outros"],
];
const DICA_TIPO_RECURSO = "PAP/MAC: componente ou tipo oficial gravado do InvestSUS/FNS, ou nome oficial exato do programa "
  + "(Custeio da Atenção Primária à Saúde / Custeio da Média e Alta Complexidade). Programa MS: proposta de Programa do Ministério da Saúde (Outros tipos no InvestSUS). "
  + "Recursos de programa / outros: tudo que não é emenda RP 6/7/8.";

function SeletorTipoRecurso({ valor, onChange, largura = 250 }: { valor: string; onChange: (v: string) => void; largura?: number }) {
  return (
    <label style={{ fontSize: 12, color: "#374151", display: "flex", alignItems: "center", gap: 6 }} title={DICA_TIPO_RECURSO}>
      Tipo de recurso
      <select style={{ ...S.input, width: largura }} value={valor} onChange={e => onChange(e.target.value)} aria-label="Filtrar por tipo de recurso">
        <option value="">Todos</option>
        {TIPOS_RECURSO.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>
    </label>
  );
}

function BarraTipoRecurso({ valor, onChange }: { valor: string; onChange: (v: string) => void }) {
  return (
    <div style={{ ...S.card, display: "flex", flexWrap: "wrap" as const, alignItems: "center", gap: 10, padding: "10px 16px" }}>
      <SeletorTipoRecurso valor={valor} onChange={onChange} />
      {valor && (
        <button style={{ ...S.btn(), padding: "5px 10px", fontSize: 11 }} onClick={() => onChange("")}>
          <X size={12} /> Limpar
        </button>
      )}
      <span style={{ fontSize: 11.5, color: "#6b7280" }}>O mesmo filtro vale para o painel, a lista de propostas e os relatórios.</span>
    </div>
  );
}

function DashboardInvestSUS({ municipio_id, onSelect, tipoRecurso, setTipoRecurso }: {
  municipio_id: number; onSelect?: (p: any) => void; tipoRecurso: string; setTipoRecurso: (v: string) => void;
}) {
  const qc = useQueryClient();
  const [ano, setAno] = useState("");
  const [mes, setMes] = useState("");
  const { data, isLoading, error } = useQuery({
    queryKey: ["investsus-dashboard", municipio_id, ano, mes, tipoRecurso],
    queryFn: () => {
      const q = new URLSearchParams({ municipio_id: String(municipio_id) });
      if (ano) q.set("exercicio", ano);
      if (ano && mes) q.set("mes", mes);
      if (tipoRecurso) q.set("tipo_recurso", tipoRecurso);
      return api.get(`/api/investsus/dashboard?${q}`).then(r => r.data);
    },
    placeholderData: (anterior: any) => anterior,
    retry: 1,
  });
  // Exercício do teto: escolhido no próprio quadro; senão acompanha o filtro de ano.
  const [anoTetoSel, setAnoTetoSel] = useState<number | null>(null);
  const anoTeto = anoTetoSel ? String(anoTetoSel) : ano;
  const { data: tetos } = useQuery({
    queryKey: ["investsus-tetos", municipio_id, anoTeto],
    queryFn: () => api.get(`/api/investsus/tetos${anoTeto ? `?exercicio=${anoTeto}` : ""}`).then(r => r.data),
    retry: 1,
  });
  const [anosConhecidos, setAnosConhecidos] = useState<number[]>([]);
  useEffect(() => {
    if (data?.anos_disponiveis?.length) setAnosConhecidos(data.anos_disponiveis);
  }, [data?.anos_disponiveis]);

  const seedMutation = useMutation({
    mutationFn: () => api.post("/api/investsus/seed-exemplo-apui").then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investsus"] }),
  });

  if (isLoading) return <div style={{ padding: 40, textAlign: "center", color: "#9ca3af" }}>Carregando...</div>;

  if (error || !data) {
    return (
      <div style={{ ...S.card, borderLeft: "4px solid #d97706", background: "#fffbeb" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12 }}>
          <AlertTriangle size={18} color="#d97706" />
          <span style={{ fontWeight: 700, color: "#92400e" }}>Nenhuma proposta cadastrada</span>
        </div>
        <p style={{ fontSize: 13, color: "#78350f", marginBottom: 16 }}>
          O módulo InvestSUS está pronto. Cadastre propostas manualmente, importe via CSV ou carregue o exemplo real de Apuí para validação.
        </p>
        <div style={{ display: "flex", gap: 8 }}>
          <button style={S.btn("#1e3a5f")} onClick={() => seedMutation.mutate()}>
            {seedMutation.isPending ? "Carregando..." : "Carregar exemplo Apuí (36000820396202600)"}
          </button>
        </div>
        {seedMutation.isSuccess && <div style={{ marginTop: 8, color: "#059669", fontSize: 12 }}>✓ Exemplo carregado — atualize a página.</div>}
      </div>
    );
  }

  const pct = (parte: number, todo: number) => (todo > 0 ? (100 * parte) / todo : 0);
  const percAprovado = pct(data.total_aprovado, data.total_indicado);
  const grade = (min: number) => ({ display: "grid", gridTemplateColumns: `repeat(auto-fit, minmax(min(${min}px, 100%), 1fr))`, gap: 12, marginBottom: 14 }) as React.CSSProperties;
  const situacoes = [...(data.por_situacao ?? [])].sort((a: any, b: any) => b.qtd - a.qtd);
  const maxSituacao = Math.max(1, ...situacoes.map((s: any) => s.qtd));
  const modalidades = (data.por_modalidade ?? []).filter((m: any) => m.qtd > 0);
  const porMes = !!(ano && mes);
  const rotuloPago = porMes ? `Pago em ${MESES[Number(mes) - 1]}/${ano}` : "Total Pago";
  const fora = data.desconsideradas ?? { qtd: 0, valor_indicado: 0, por_fase: [] };
  const fases = (data.por_fase ?? []).filter((f: any) => f.qtd > 0);
  const maxFase = Math.max(1, ...fases.map((f: any) => f.qtd));
  const cardsTeto: any[] = tetos?.cards ?? [];
  const tetoDe = (grupo: string, comp: string) => cardsTeto.find(c => c.grupo === grupo && c.componente === comp);

  return (
    <div>
      <EscopoFederalAviso />

      {/* Filtro por ano (exercício) e mês do repasse */}
      <div style={{ ...S.card, display: "flex", flexWrap: "wrap" as const, alignItems: "center", gap: 10, padding: "12px 16px" }}>
        <span style={{ fontSize: 13, fontWeight: 700, color: "#1e3a5f" }}>Filtrar emendas</span>
        <label style={{ fontSize: 12, color: "#374151", display: "flex", alignItems: "center", gap: 6 }}>
          Ano
          <select style={{ ...S.input, width: 110 }} value={ano}
            onChange={e => { setAno(e.target.value); if (!e.target.value) setMes(""); }}>
            <option value="">Todos</option>
            {anosConhecidos.map(a => <option key={a} value={a}>{a}</option>)}
          </select>
        </label>
        <label style={{ fontSize: 12, color: ano ? "#374151" : "#9ca3af", display: "flex", alignItems: "center", gap: 6 }}
          title={ano ? "" : "Escolha o ano primeiro"}>
          Mês do pagamento
          <select style={{ ...S.input, width: 140 }} value={mes} disabled={!ano} onChange={e => setMes(e.target.value)}>
            <option value="">Todos</option>
            {MESES.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
          </select>
        </label>
        <SeletorTipoRecurso valor={tipoRecurso} onChange={setTipoRecurso} largura={240} />
        {(ano || mes || tipoRecurso) && (
          <button style={{ ...S.btn(), padding: "5px 10px", fontSize: 11 }} onClick={() => { setAno(""); setMes(""); setTipoRecurso(""); }}>
            <X size={12} /> Limpar
          </button>
        )}
        <div style={{ flexBasis: "100%", fontSize: 11.5, color: "#6b7280", lineHeight: 1.6 }}>
          {porMes
            ? <>Mostrando as propostas com repasse do FNS em <strong>{MESES[Number(mes) - 1]}/{ano}</strong> (de qualquer exercício).
                "Pago" é só o valor repassado no mês; indicado, aprovado e executado são os totais dessas propostas.</>
            : ano
              ? <>Mostrando as propostas do exercício <strong>{ano}</strong>. Escolha um mês para ver os repasses daquele mês.</>
              : <>Ano = exercício da emenda. Mês = mês em que o FNS repassou o dinheiro (data do repasse no InvestSUS).</>}
          {porMes && data.filtro?.sem_data_pagamento > 0 && (
            <div style={{ color: "#b45309" }}>
              {data.filtro.sem_data_pagamento} proposta(s) paga(s) sem data de repasse gravada não entram no filtro por mês —
              use Sincronizar → Atualizar do InvestSUS para trazer os repasses.
            </div>
          )}
        </div>
      </div>

      {porMes && data.total_propostas === 0 && (
        <div style={{ ...S.card, textAlign: "center" as const, color: "#6b7280", fontSize: 13 }}>
          Nenhum repasse do FNS registrado em {MESES[Number(mes) - 1]}/{ano}.
        </div>
      )}

      <div style={{ fontSize: 12, color: "#1e3a5f", background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 8, padding: "8px 14px", marginBottom: 14 }}>
        <strong>Exercícios {(data.exercicios_acompanhados ?? []).slice().sort().join(" e ")} — as mesmas propostas da lista do InvestSUS.</strong>{" "}
        Canceladas e propostas que não estão no InvestSUS ficam ocultas (continuam gravadas).
      </div>

      {/* Indicadores principais */}
      <div style={grade(170)}>
        <KPICard label="Propostas" valor={`${data.total_investsus ?? data.total_propostas}`} cor="#1e3a5f"
          sub={fora.qtd > 0 ? `${data.total_propostas} ativas · ${fora.qtd} rejeitada(s), sem valor nos totais` : "como na lista do InvestSUS"} />
        <KPICard label="Total Indicado"   valor={fmt(data.total_indicado)}   cor={CORES.indicado} sub={`${fmt(data.total_aprovado)} aprovado (${fmtPct(percAprovado)})`} />
        <KPICard label={rotuloPago}       valor={fmt(data.total_pago)}       cor={CORES.pago}     sub={`${fmtPct(data.perc_pago)} do indicado`} />
        <KPICard label="A receber do FNS" valor={fmt(data.saldo_a_receber ?? 0)} cor={CORES.aprovado} sub="aprovado (ou indicado) − pago" />
        <KPICard label="Saldo a executar" valor={fmt(data.saldo_executar)}   cor={CORES.alerta}   sub={`${fmtPct(data.perc_executado)} do pago já executado`} />
        <KPICard label="Alertas abertos"  valor={`${data.alertas_abertos}`}  cor={data.alertas_criticos > 0 ? CORES.critico : "#6b7280"}
          sub={data.alertas_criticos > 0 ? `${data.alertas_criticos} crítico${data.alertas_criticos !== 1 ? "s" : ""}` : "nenhum crítico"} />
      </div>

      {/* Tetos PAP/MAC por tipo de emenda — teto total · utilizado · saldo disponível */}
      <div style={S.card}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap" as const, gap: 8, marginBottom: 12 }}>
          <div>
            <div style={{ ...S.title, marginBottom: 0 }}>Tetos PAP e MAC{tetos?.exercicio ? ` — exercício ${tetos.exercicio}` : ""}</div>
            <span style={{ fontSize: 11, color: "#6b7280" }}>Teto oficial FNS − valor utilizado (custeio Incremento Temporário) = saldo disponível</span>
          </div>
          {tetos && (
            <SeletorExercicio valor={tetos.exercicio} anos={tetos.exercicios_disponiveis ?? [tetos.exercicio]}
              comTeto={tetos.exercicios_com_teto_oficial} onChange={setAnoTetoSel} />
          )}
        </div>
        <div style={{ ...grade(320), marginBottom: 0 }}>
          {[
            { grupo: "individual", titulo: "Emendas Individuais", sub: "RP 6", cor: GRUPO_CONFIG.rp6.cor },
            { grupo: "coletiva",   titulo: "Emendas Coletivas",   sub: "RP 7 Bancada + RP 8 Comissão (teto compartilhado)", cor: GRUPO_CONFIG.rp7.cor },
          ].map(g => (
            <div key={g.grupo} style={{ border: "1px solid #e5e7eb", borderRadius: 10, padding: 14, borderLeft: `4px solid ${g.cor}` }}>
              <div style={{ fontSize: 13, fontWeight: 800, color: g.cor }}>{g.titulo}</div>
              <div style={{ fontSize: 11, color: "#6b7280", marginBottom: 10 }}>{g.sub}</div>
              {(["pap", "mac"] as const).map(comp => {
                const c = tetoDe(g.grupo, comp);
                return (
                  <div key={comp} style={{ padding: "8px 0", borderTop: comp === "mac" ? "1px dashed #e5e7eb" : undefined, display: "flex", flexDirection: "column" as const, gap: 6 }}>
                    <span style={{ fontSize: 12, fontWeight: 700, color: "#374151" }}>
                      {comp === "pap" ? "PAP — Atenção Primária" : "MAC — Média e Alta Complexidade"}
                    </span>
                    <TetoTresValores v={valoresDoCard(c)} compacto />
                    {c?.investsus_limites?.validado ? (
                      <div style={{ fontSize: 10.5, color: "#047857", fontWeight: 600 }}>✓ Conferido com a tela Limites do InvestSUS</div>
                    ) : c?.investsus_limites?.disponivel ? (
                      <div style={{ fontSize: 10.5, color: "#b45309" }}>
                        Diverge da tela Limites do InvestSUS
                        {!c.investsus_limites.indicado_confere && ` — Valor Indicado lá: ${fmt(c.investsus_limites.valor_indicado)}`}
                        {!c.investsus_limites.limite_confere && ` — Limite lá: ${fmt(c.investsus_limites.limite)}`}
                      </div>
                    ) : c?.situacao === "pendente_validacao" && (
                      <div style={{ fontSize: 10.5, color: "#b45309" }}>Pendente de validação — clique em Atualizar Limites abaixo para conferir com o InvestSUS</div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      </div>

      {tetos && (
        <div style={S.card}>
          <LimitesInvestSUS exercicio={tetos.exercicio} limites={tetos.limites_investsus ?? []} cards={tetos.cards} />
        </div>
      )}

      {tetos?.resumo && <div style={{ marginBottom: 14 }}><ResumoGerencialTetos resumo={tetos.resumo} exercicio={tetos.exercicio} /></div>}

      {/* Saldo de cada tipo de emenda */}
      <div style={S.card}>
        <div style={S.title}>Saldo por emenda</div>
        {!modalidades.length && <div style={{ fontSize: 12, color: "#9ca3af" }}>Sem propostas ativas.</div>}
        <div style={{ ...grade(230), marginBottom: 0 }}>
          {modalidades.map((m: any) => {
            const cfg = GRUPO_CONFIG[m.modalidade] ?? { label: m.rotulo, cor: "#9ca3af", bg: "#f9fafb", icone: "" };
            const pPago = pct(m.valor_pago, m.valor_pago + (m.saldo_a_receber ?? 0));
            return (
              <div key={m.modalidade} style={{ background: cfg.bg, border: `1px solid ${cfg.cor}33`, borderRadius: 10, padding: 14 }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 6, alignItems: "baseline" }}>
                  <span style={{ fontSize: 12.5, fontWeight: 800, color: cfg.cor }}>{cfg.label}</span>
                  <span style={{ fontSize: 11, color: "#6b7280", whiteSpace: "nowrap" as const }}>{m.qtd} proposta{m.qtd !== 1 ? "s" : ""}</span>
                </div>
                <div style={{ fontSize: 11, color: "#6b7280", marginTop: 8 }}>Saldo a receber</div>
                <div style={{ fontSize: 20, fontWeight: 800, color: m.saldo_a_receber > 0 ? "#111827" : "#047857" }}>{fmt(m.saldo_a_receber ?? 0)}</div>
                <div style={{ height: 8, background: "#fff", borderRadius: 99, overflow: "hidden", margin: "8px 0 6px", border: "1px solid #e5e7eb" }}>
                  <div style={{ width: `${Math.min(100, pPago)}%`, height: "100%", background: CORES.pago }} />
                </div>
                <div style={{ display: "grid", gridTemplateColumns: "1fr auto", gap: "2px 8px", fontSize: 11, color: "#4b5563" }}>
                  <span>Indicado</span><b style={{ textAlign: "right" as const, color: "#111827" }}>{fmt(m.valor_indicado)}</b>
                  <span>Aprovado</span><b style={{ textAlign: "right" as const, color: "#111827" }}>{fmt(m.valor_aprovado ?? 0)}</b>
                  <span>Pago ({fmtPct(pPago)})</span><b style={{ textAlign: "right" as const, color: CORES.pago }}>{fmt(m.valor_pago)}</b>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Funil */}
      <div style={S.card}>
        <div style={S.title}>Do indicado ao executado</div>
        {[
          { label: "Indicado",  valor: data.total_indicado,  perc: 100,                 base: "",            cor: CORES.indicado },
          { label: "Aprovado",  valor: data.total_aprovado,  perc: percAprovado,        base: "do indicado", cor: CORES.aprovado },
          { label: porMes ? rotuloPago : "Pago", valor: data.total_pago, perc: data.perc_pago, base: "do indicado", cor: CORES.pago },
          { label: "Executado", valor: data.total_executado, perc: data.perc_executado, base: "do pago",     cor: CORES.executado },
        ].map((item, i) => (
          <div key={item.label} style={{ display: "grid", gridTemplateColumns: "90px 1fr", alignItems: "center", gap: 10, marginBottom: 8 }}>
            <span style={{ fontSize: 12, fontWeight: 700, color: item.cor }}>{item.label}</span>
            <div style={{ height: 24, background: "#f3f4f6", borderRadius: 6, overflow: "hidden", position: "relative" as const }}>
              <div style={{ width: `${Math.min(100, pct(item.valor, data.total_indicado))}%`, height: "100%", background: item.cor + "40", borderRight: `3px solid ${item.cor}` }} />
              <span style={{ position: "absolute" as const, left: 8, top: 4, fontSize: 12, fontWeight: 800, color: "#111827", whiteSpace: "nowrap" as const }}>
                {fmt(item.valor)} <span style={{ fontWeight: 500, color: "#374151" }}>· {i === 0 ? "100%" : `${fmtPct(item.perc)} ${item.base}`}</span>
              </span>
            </div>
          </div>
        ))}
      </div>

      <div style={grade(320)}>
        {/* Fases de acompanhamento (sem canceladas e rejeitadas) */}
        <div style={{ ...S.card, marginBottom: 0 }}>
          <div style={S.title}>Propostas por fase</div>
          {!fases.length && <div style={{ fontSize: 12, color: "#9ca3af" }}>Sem propostas ativas.</div>}
          {fases.map((f: any) => (
            <div key={f.fase} style={{ marginBottom: 8 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
                <span style={{ color: "#374151", fontWeight: 600 }}>{f.rotulo}</span>
                <span style={{ color: "#111827", fontWeight: 800 }}>{f.qtd}</span>
              </div>
              <div style={{ height: 8, background: "#f3f4f6", borderRadius: 4, overflow: "hidden" }}>
                <div style={{ width: `${(100 * f.qtd) / maxFase}%`, height: "100%", background: "#1e3a5f", borderRadius: 4 }} />
              </div>
            </div>
          ))}
        </div>

        {/* Situação oficial — barras com o número (sem rótulos sobrepostos) */}
        <div style={{ ...S.card, marginBottom: 0 }}>
          <div style={S.title}>Situação no InvestSUS</div>
          {!situacoes.length && <div style={{ fontSize: 12, color: "#9ca3af" }}>Sem propostas.</div>}
          {situacoes.map((s: any) => {
            const cfg = SITUACAO_MAP[s.situacao] ?? { label: s.situacao || "Não identificada", cor: "#6b7280", bg: "#f3f4f6" };
            return (
              <div key={s.situacao ?? "nd"} style={{ marginBottom: 8 }}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3 }}>
                  <span style={{ color: "#374151", fontWeight: 600 }}>{cfg.label}</span>
                  <span style={{ color: "#111827", fontWeight: 800 }}>{s.qtd}</span>
                </div>
                <div style={{ height: 8, background: "#f3f4f6", borderRadius: 4, overflow: "hidden" }}>
                  <div style={{ width: `${(100 * s.qtd) / maxSituacao}%`, height: "100%", background: cfg.cor, borderRadius: 4 }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {(() => {
        const grupos = [
          { titulo: "Por programa (valor)", itens: (data.por_programa ?? []).map((x: any) => ({ nome: x.programa, valor: x.valor })) },
          { titulo: "Por componente (PAP/MAC)", itens: (data.por_componente ?? []).map((x: any) => ({ nome: x.componente, valor: x.valor })) },
        ].filter(g => g.itens.some((i: any) => i.nome && i.nome !== "Não informado"));
        if (!grupos.length) return null;
        return (
          <div style={grade(320)}>
            {grupos.map(g => {
              const total = g.itens.reduce((acc: number, x: any) => acc + (x.valor || 0), 0);
              return (
                <div key={g.titulo} style={{ ...S.card, marginBottom: 0 }}>
                  <div style={S.title}>{g.titulo}</div>
                  {[...g.itens].sort((a: any, b: any) => b.valor - a.valor).slice(0, 8).map((c: any, i: number) => {
                    const p = pct(c.valor, total);
                    const cor = ["#1e3a5f", "#0284c7", "#059669", "#7c3aed", "#d97706", "#dc2626"][i % 6];
                    return (
                      <div key={(c.nome ?? "") + i} style={{ marginBottom: 10 }}>
                        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, marginBottom: 3, gap: 8 }}>
                          <span style={{ fontWeight: 600, color: "#374151" }}>{c.nome || "Não informado"}</span>
                          <span style={{ color: cor, fontWeight: 700, whiteSpace: "nowrap" as const }}>{fmt(c.valor)}</span>
                        </div>
                        <div style={{ height: 6, background: "#f3f4f6", borderRadius: 3, overflow: "hidden" }}>
                          <div style={{ width: `${p}%`, height: "100%", background: cor }} />
                        </div>
                        <div style={{ fontSize: 10, color: "#6b7280", marginTop: 1 }}>{p.toFixed(1)}% do total</div>
                      </div>
                    );
                  })}
                </div>
              );
            })}
          </div>
        );
      })()}

      <TodasPropostasPainel onSelect={onSelect} tipoRecurso={tipoRecurso} />
    </div>
  );
}

// Todas as propostas do município numa tabela única (clique abre o detalhe)
function TodasPropostasPainel({ onSelect, tipoRecurso }: { onSelect?: (p: any) => void; tipoRecurso: string }) {
  const [filtro, setFiltro] = useState<string>("todas");
  const [busca, setBusca] = useState("");
  const [ordem, setOrdem] = useState<"valor" | "pago" | "numero">("valor");
  const [verForaDoPainel, setVerForaDoPainel] = useState(false);
  const [ano, setAno] = useState<string>("todos");
  const [agruparPorAno, setAgruparPorAno] = useState(true);
  const { data, isLoading } = useQuery({
    queryKey: ["investsus-propostas", "painel", tipoRecurso],
    queryFn: () => api.get(`/api/investsus/propostas?tamanho=200${tipoRecurso ? `&tipo_recurso=${tipoRecurso}` : ""}`).then(r => r.data),
    placeholderData: (anterior: any) => anterior,
  });
  const foraDoPainel = (p: any) => p.fase === "cancelada" || p.fase === "rejeitada";
  const qtdFora = (data?.propostas ?? []).filter(foraDoPainel).length;
  const todas: any[] = (data?.propostas ?? []).filter((p: any) => verForaDoPainel || !foraDoPainel(p));
  const modalidadeDaLinha = (p: any) => p.modalidade ?? "a_classificar";
  // Exercício oficial da proposta (campo do InvestSUS); sem exercício fica em grupo próprio
  const anoDaLinha = (p: any) => (p.exercicio ? String(p.exercicio) : "sem");
  const anos = useMemo(() => Array.from(new Set(todas.map(anoDaLinha)))
    .sort((a, b) => (a === "sem" ? 1 : b === "sem" ? -1 : Number(b) - Number(a))), [todas]);
  const daModalidade = todas.filter(p => filtro === "todas" || modalidadeDaLinha(p) === filtro);
  const resumoAno = (a: string) => {
    const ps = daModalidade.filter(p => anoDaLinha(p) === a);
    return {
      qtd: ps.length,
      indicado: ps.reduce((s, p) => s + (p.valor_indicado ?? 0), 0),
      pago: ps.reduce((s, p) => s + (p.valor_pago ?? 0), 0),
    };
  };
  const rotuloAno = (a: string) => (a === "sem" ? "Sem exercício" : `Exercício ${a}`);
  const lista = useMemo(() => {
    const t = busca.trim().toLowerCase();
    return todas
      .filter(p => filtro === "todas" || modalidadeDaLinha(p) === filtro)
      .filter(p => ano === "todos" || anoDaLinha(p) === ano)
      .filter(p => !t || [p.numero_proposta, p.objeto, p.numero_emenda].some(v => String(v ?? "").toLowerCase().includes(t)))
      .sort((a, b) => ordem === "numero" ? String(b.numero_proposta).localeCompare(String(a.numero_proposta))
        : ordem === "pago" ? (b.valor_pago ?? 0) - (a.valor_pago ?? 0)
        : (b.valor_indicado ?? 0) - (a.valor_indicado ?? 0));
  }, [todas, filtro, busca, ordem, ano]);
  const contagem = (m: string) => todas.filter(p => modalidadeDaLinha(p) === m && (ano === "todos" || anoDaLinha(p) === ano)).length;
  const totalNoAno = todas.filter(p => ano === "todos" || anoDaLinha(p) === ano).length;
  const gruposAno = agruparPorAno && ano === "todos"
    ? anos.map(a => ({ ano: a, itens: lista.filter(p => anoDaLinha(p) === a) })).filter(g => g.itens.length)
    : [{ ano: "", itens: lista }];
  const th: React.CSSProperties = { padding: "7px 8px", textAlign: "left", color: "#4b5563", fontWeight: 700, fontSize: 11, borderBottom: "1px solid #e5e7eb", whiteSpace: "nowrap" };
  const td: React.CSSProperties = { padding: "7px 8px", verticalAlign: "top" };

  return (
    <div style={{ ...S.card, marginTop: 14 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap" as const, gap: 8, marginBottom: 10 }}>
        <div style={{ ...S.title, marginBottom: 0 }}>
          Todas as propostas ({lista.length}{lista.length !== todas.length ? ` de ${todas.length}` : ""})
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" as const }}>
          <input style={{ ...S.input, width: 220 }} placeholder="Buscar nº, objeto ou emenda…" value={busca} onChange={e => setBusca(e.target.value)} />
          <select style={{ ...S.input, width: 170 }} value={ordem} onChange={e => setOrdem(e.target.value as typeof ordem)}>
            <option value="valor">Maior valor indicado</option>
            <option value="pago">Maior valor pago</option>
            <option value="numero">Mais recentes</option>
          </select>
          {qtdFora > 0 && (
            <label style={{ fontSize: 12, color: "#4b5563", display: "flex", alignItems: "center", gap: 5, cursor: "pointer" }}>
              <input type="checkbox" checked={verForaDoPainel} onChange={e => setVerForaDoPainel(e.target.checked)} />
              Mostrar canceladas/rejeitadas ({qtdFora})
            </label>
          )}
        </div>
      </div>
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" as const, marginBottom: 10 }}>
        {["todas", ...MODALIDADES_FEDERAIS, "a_classificar"].filter(m => m === "todas" || m === filtro || contagem(m) > 0).map(m => (
          <button key={m} style={S.tab(filtro === m)} onClick={() => setFiltro(m)}>
            {m === "todas" ? `Todas (${totalNoAno})` : `${GRUPO_CONFIG[m]?.label ?? m} (${contagem(m)})`}
          </button>
        ))}
      </div>
      {anos.length > 0 && (
        <div style={{ marginBottom: 12 }}>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap" as const, alignItems: "center", marginBottom: 8 }}>
            <span style={{ fontSize: 12, fontWeight: 700, color: "#4b5563" }}>Ano (exercício):</span>
            {["todos", ...anos].map(a => (
              <button key={a} style={S.tab(ano === a)} onClick={() => setAno(a)}>
                {a === "todos" ? `Todos os anos (${daModalidade.length})` : `${a === "sem" ? "Sem exercício" : a} (${resumoAno(a).qtd})`}
              </button>
            ))}
            {ano === "todos" && (
              <label style={{ fontSize: 12, color: "#4b5563", display: "flex", alignItems: "center", gap: 5, cursor: "pointer", marginLeft: 4 }}>
                <input type="checkbox" checked={agruparPorAno} onChange={e => setAgruparPorAno(e.target.checked)} />
                Separar a tabela por ano
              </label>
            )}
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(230px, 100%), 1fr))", gap: 8 }}>
            {anos.filter(a => ano === "todos" || a === ano).map(a => {
              const r = resumoAno(a);
              const pct = r.indicado > 0 ? (100 * r.pago) / r.indicado : 0;
              return (
                <button key={a} onClick={() => setAno(ano === a ? "todos" : a)} title="Clique para filtrar este ano"
                  style={{ textAlign: "left" as const, border: `1px solid ${ano === a ? "#1e3a5f" : "#e5e7eb"}`, background: ano === a ? "#eff6ff" : "#fff", borderRadius: 8, padding: "8px 10px", cursor: "pointer" }}>
                  <div style={{ fontSize: 12.5, fontWeight: 800, color: "#1e3a5f" }}>{rotuloAno(a)} · {r.qtd} proposta{r.qtd !== 1 ? "s" : ""}</div>
                  <div style={{ fontSize: 11.5, color: "#374151", marginTop: 3, whiteSpace: "nowrap" as const }}>Indicado: <b>{fmt(r.indicado)}</b></div>
                  <div style={{ fontSize: 11.5, color: CORES.pago, whiteSpace: "nowrap" as const }}>Pago: <b>{fmt(r.pago)}</b> ({fmtPct(pct)})</div>
                </button>
              );
            })}
          </div>
        </div>
      )}
      {isLoading ? <div style={{ color: "#9ca3af", fontSize: 13 }}>Carregando...</div> : !lista.length ? (
        <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhuma proposta encontrada.</div>
      ) : (
        <div style={{ overflowX: "auto" as const }}>
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12, minWidth: 760 }}>
            <thead>
              <tr style={{ background: "#f9fafb" }}>
                {["Proposta", "Objeto", "Modalidade", "Situação (InvestSUS)", "Indicado", "Pago", "% pago", "Alertas"].map(h => <th key={h} style={th}>{h}</th>)}
              </tr>
            </thead>
            <tbody>
              {gruposAno.map(g => (
                <Fragment key={g.ano || "lista"}>
                  {g.ano && (() => {
                    const r = { qtd: g.itens.length, indicado: g.itens.reduce((s, p) => s + (p.valor_indicado ?? 0), 0), pago: g.itens.reduce((s, p) => s + (p.valor_pago ?? 0), 0) };
                    return (
                      <tr style={{ background: "#eef2f7" }}>
                        <td colSpan={4} style={{ ...td, fontWeight: 800, color: "#1e3a5f" }}>{rotuloAno(g.ano)} — {r.qtd} proposta{r.qtd !== 1 ? "s" : ""}</td>
                        <td style={{ ...td, textAlign: "right" as const, fontWeight: 800, whiteSpace: "nowrap" as const }}>{fmt(r.indicado)}</td>
                        <td style={{ ...td, textAlign: "right" as const, fontWeight: 800, color: CORES.pago, whiteSpace: "nowrap" as const }}>{fmt(r.pago)}</td>
                        <td colSpan={2} style={{ ...td, fontSize: 11, color: "#4b5563" }}>{fmtPct(r.indicado > 0 ? (100 * r.pago) / r.indicado : 0)} pago</td>
                      </tr>
                    );
                  })()}
              {g.itens.map(p => {
                const cfg = GRUPO_CONFIG[modalidadeDaLinha(p)] ?? GRUPO_CONFIG.a_classificar;
                const pPago = (p.valor_indicado ?? 0) > 0 ? (100 * (p.valor_pago ?? 0)) / p.valor_indicado : 0;
                return (
                  <tr key={p.id} onClick={() => onSelect?.(p)}
                    style={{ borderBottom: "1px solid #f3f4f6", cursor: onSelect ? "pointer" : "default", color: "#111827" }}
                    onMouseEnter={e => (e.currentTarget.style.background = "#f8fafc")}
                    onMouseLeave={e => (e.currentTarget.style.background = "")}>
                    <td style={{ ...td, fontFamily: "monospace", fontWeight: 700, color: "#1e3a5f", whiteSpace: "nowrap" as const }}>
                      {p.numero_proposta}
                      {p.exercicio && <div style={{ fontFamily: "system-ui", fontSize: 10, color: "#6b7280", fontWeight: 400 }}>Exercício {p.exercicio}</div>}
                    </td>
                    <td style={{ ...td, minWidth: 200, maxWidth: 320 }}>{p.objeto ?? "—"}</td>
                    <td style={td}>
                      <span style={{ fontSize: 11, fontWeight: 700, color: cfg.cor, background: cfg.bg, borderRadius: 4, padding: "2px 6px", whiteSpace: "nowrap" as const }}>{cfg.label}</span>
                    </td>
                    <td style={{ ...td, fontSize: 11 }}>{p.situacao_original ?? "—"}</td>
                    <td style={{ ...td, textAlign: "right" as const, whiteSpace: "nowrap" as const }}>{fmt(p.valor_indicado ?? 0)}</td>
                    <td style={{ ...td, textAlign: "right" as const, whiteSpace: "nowrap" as const, color: CORES.pago, fontWeight: 700 }}>{fmt(p.valor_pago ?? 0)}</td>
                    <td style={{ ...td, minWidth: 90 }}>
                      <div style={{ height: 6, background: "#e5e7eb", borderRadius: 3, overflow: "hidden", marginTop: 4 }}>
                        <div style={{ width: `${Math.min(100, pPago)}%`, height: "100%", background: CORES.pago }} />
                      </div>
                      <div style={{ fontSize: 10, color: "#4b5563", marginTop: 2 }}>{fmtPct(pPago)}</div>
                    </td>
                    <td style={{ ...td, textAlign: "center" as const }}>
                      {p.total_alertas_abertos > 0
                        ? <span style={{ fontSize: 11, fontWeight: 700, color: "#fff", background: CORES.urgente, borderRadius: 10, padding: "1px 7px" }}>{p.total_alertas_abertos}</span>
                        : <span style={{ color: "#d1d5db" }}>—</span>}
                    </td>
                  </tr>
                );
              })}
                </Fragment>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ── Botão de seed Apuí (só aparece quando lista vazia) ───────────────────────
function SeedApuiBtn() {
  const qc = useQueryClient();
  const mut = useMutation({
    mutationFn: () => api.post("/api/investsus/seed-exemplo-apui").then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investsus"] }),
  });
  return (
    <div style={{ marginTop: 20 }}>
      <button
        onClick={() => mut.mutate()}
        disabled={mut.isPending || mut.isSuccess}
        style={{ background: "#1e3a5f", color: "#fff", border: "none", borderRadius: 6,
                 padding: "8px 18px", fontSize: 12, fontWeight: 700, cursor: "pointer" }}>
        {mut.isPending ? "Carregando…" : mut.isSuccess ? "✓ Carregado — atualize a página" : "⚡ Carregar proposta real de Apuí (36000820396202600)"}
      </button>
      {mut.isError && (
        <div style={{ marginTop: 6, fontSize: 11, color: "#dc2626" }}>
          Erro ao carregar. Tente novamente ou use "Nova Proposta".
        </div>
      )}
    </div>
  );
}

// ── Mapa: tipo_emenda raw → grupo canônico ─────────────────────────────────────
const TIPO_EMENDA_GRUPO: Record<string, string> = {
  // Emenda Individual
  individual: "individual",
  "emenda individual": "individual",
  "incremento individual": "individual",
  ei: "individual",
  // Emenda de Bancada
  bancada: "bancada",
  "emenda de bancada": "bancada",
  "emenda bancada": "bancada",
  eb: "bancada",
  "incremento bancada": "bancada",
  // Emenda de Comissão
  comissao: "comissao",
  "emenda de comissao": "comissao",
  "emenda comissão": "comissao",
  ec: "comissao",
  // Programas / Transferência Especial
  programa: "programa",
  "transferência especial": "programa",
  "transferencia especial": "programa",
  te: "programa",
  "emenda de relator": "programa",
  "recurso programado": "programa",
};

function normalizarGrupoEmenda(raw: string): string {
  if (!raw) return "individual";
  const key = raw.toLowerCase().trim().replace(/[çã]/g, c => c === "ç" ? "c" : "a");
  return TIPO_EMENDA_GRUPO[key] ?? "individual";
}

// Modalidades federais (campo `modalidade` da API — services/investsus_federal.py)
const GRUPO_CONFIG: Record<string, { label: string; cor: string; bg: string; icone: string }> = {
  rp6:           { label: "Emenda Individual (RP 6)",     cor: "#7c3aed", bg: "#f5f3ff", icone: "👤" },
  rp7:           { label: "Emenda de Bancada (RP 7)",     cor: "#0284c7", bg: "#eff6ff", icone: "🏛️" },
  rp8:           { label: "Emenda de Comissão (RP 8)",    cor: "#059669", bg: "#f0fdf4", icone: "⚖️" },
  programa:      { label: "Programa do Ministério da Saúde (Outros tipos)", cor: "#d97706", bg: "#fffbeb", icone: "📋" },
  a_classificar: { label: "Emenda federal a classificar", cor: "#6b7280", bg: "#f9fafb", icone: "❔" },
};
const MODALIDADES_FEDERAIS = ["rp6", "rp7", "rp8", "programa"];

// Fases de acompanhamento (campo `fase` da API) — o status oficial é sempre exibido junto
const FASES: Record<string, string> = {
  a_cadastrar: "Disponível / a cadastrar", rascunho: "Rascunho", cadastrada: "Cadastrada", enviada: "Enviada",
  em_analise: "Em análise", em_diligencia: "Em diligência", em_reanalise: "Em reanálise",
  aprovada: "Aprovada", rejeitada: "Rejeitada", cancelada: "Cancelada", empenhada: "Empenhada",
  paga: "Paga", em_execucao: "Em execução", concluida: "Concluída",
};

// Registros anteriores ao campo `modalidade` derivam do tipo legado
const LEGADO_PARA_MODALIDADE: Record<string, string> = {
  individual: "rp6", bancada: "rp7", comissao: "rp8", programa: "programa",
};
function modalidadeDe(p: any): string {
  if (p.modalidade && GRUPO_CONFIG[p.modalidade]) return p.modalidade;
  return LEGADO_PARA_MODALIDADE[normalizarGrupoEmenda(p.tipo_emenda ?? "")] ?? "a_classificar";
}

function EscopoFederalAviso() {
  return (
    <div style={{ display: "flex", gap: 8, alignItems: "flex-start", background: "#eff6ff", border: "1px solid #bfdbfe",
      borderRadius: 8, padding: "9px 12px", marginBottom: 14, fontSize: 12, color: "#1e3a8a" }}>
      <Info size={14} style={{ flexShrink: 0, marginTop: 1 }} />
      <span>
        <strong>Escopo federal.</strong> São acompanhadas emendas parlamentares federais RP 6, RP 7 e RP 8 e
        Recursos de Programa do Ministério da Saúde (InvestSUS). Emendas estaduais não são captadas nesta etapa.
      </span>
    </div>
  );
}

// Bloco de financiamento (componente)
const BLOCO_CONFIG: Record<string, { label: string; cor: string }> = {
  PAP:  { label: "Atenção Primária (PAP/APS)",     cor: "#059669" },
  MAC:  { label: "Média e Alta Complexidade (MAC)", cor: "#0284c7" },
  "Vigilância em Saúde": { label: "Vigilância em Saúde",    cor: "#d97706" },
  "Assistência Farmacêutica": { label: "Assistência Farmacêutica", cor: "#7c3aed" },
  Gestão: { label: "Gestão em Saúde",              cor: "#6b7280" },
  Outro:  { label: "Outros",                        cor: "#9ca3af" },
};

function normalizarBloco(comp: string): string {
  if (!comp) return "Outro";
  const c = comp.toUpperCase().normalize("NFD").replace(/[̀-ͯ]/g, "");
  // MAC antes de PAP: "Atenção Especializada" também contém "ATEN".
  if (/MAC|MEDIA E ALTA|ALTA COMPLEXIDADE|ESPECIALIZADA|2E90/.test(c)) return "MAC";
  if (/PAP|APS|ATENCAO PRIMARIA|ATENCAO BASICA|PRIMARIA|2E89/.test(c)) return "PAP";
  if (c.includes("VIGIL")) return "Vigilância em Saúde";
  if (c.includes("FARM")) return "Assistência Farmacêutica";
  if (c.includes("GEST")) return "Gestão";
  return comp in BLOCO_CONFIG ? comp : "Outro";
}

// Componente da proposta: primeiro o campo próprio; se vazio (comum em Recurso de Programa),
// o bloco, o programa, a ação orçamentária e por fim o objeto ("CUSTEIO DA ATENÇÃO PRIMÁRIA...").
function blocoDaProposta(p: any): string {
  for (const campo of [p.componente, p.bloco_financiamento, p.programa_nome, p.acao_orcamentaria, p.objeto]) {
    const b = normalizarBloco(campo ?? "");
    if (b !== "Outro") return b;
  }
  return "Outro";
}

// ── Propostas detalhadas (visão InvestSUS real) ────────────────────────────────
function PropostasDetalhadas({ municipio_id, onSelect, tipoRecurso, setTipoRecurso }: {
  municipio_id: number; onSelect: (p: any) => void; tipoRecurso: string; setTipoRecurso: (v: string) => void;
}) {
  const [busca, setBusca] = useState("");
  const [faseFiltro, setFaseFiltro] = useState("");
  const [grupoAberto, setGrupoAberto] = useState<Record<string, boolean>>({
    rp6: true, rp7: true, rp8: true, programa: true, a_classificar: true,
  });
  const [blocoAberto, setBlocoAberto] = useState<Record<string, boolean>>({});

  const { data, isLoading } = useQuery({
    queryKey: ["investsus-propostas", municipio_id, "todas", tipoRecurso],
    queryFn: () => api.get(`/api/investsus/propostas?municipio_id=${municipio_id}&tamanho=200${tipoRecurso ? `&tipo_recurso=${tipoRecurso}` : ""}`).then(r => r.data),
    placeholderData: { total: 0, propostas: [] },
  });

  // normaliza nomes usados nesta tela a partir dos campos reais da API
  // (a API retorna valor_aprovado/valor_pago/programa{nome}, não valor_global/valor_repassado/programa string)
  const todas: any[] = (data?.propostas ?? []).map((p: any) => ({
    ...p,
    valor_global: p.valor_aprovado || p.valor_proposta || p.valor_indicado || 0,
    valor_repassado: p.valor_pago || 0,
    programa_nome: p.programa?.nome ?? "",
  }));

  // Agrupa: grupo → bloco → propostas
  const agrupado = useMemo(() => {
    const filtradas = todas
      .filter(p => !faseFiltro || p.fase === faseFiltro)
      .filter(p => !busca ||
          [p.numero_proposta, p.objeto, p.parlamentar?.nome, p.entidade_nome, p.programa_nome, p.situacao_original]
            .join(" ").toLowerCase().includes(busca.toLowerCase()));

    const grupos: Record<string, Record<string, any[]>> = {
      rp6: {}, rp7: {}, rp8: {}, programa: {}, a_classificar: {},
    };
    for (const p of filtradas) {
      const g = modalidadeDe(p);
      const b = blocoDaProposta(p);
      if (!grupos[g][b]) grupos[g][b] = [];
      grupos[g][b].push(p);
    }
    return grupos;
  }, [todas, busca, faseFiltro]);

  const totalGrupo = (g: string) =>
    Object.values(agrupado[g] ?? {}).flat().length;

  const somaGrupo = (g: string, campo: string) =>
    Object.values(agrupado[g] ?? {}).flat()
      .reduce((acc, p) => acc + (Number(p[campo]) || 0), 0);

  const toggleGrupo = (g: string) =>
    setGrupoAberto(prev => ({ ...prev, [g]: !prev[g] }));

  const toggleBloco = (key: string) =>
    setBlocoAberto(prev => ({ ...prev, [key]: prev[key] === false ? true : false }));

  if (isLoading) return <div style={{ textAlign: "center", padding: 40, color: "#9ca3af" }}>Carregando propostas…</div>;

  return (
    <div>
      <EscopoFederalAviso />

      {/* Busca global + filtro de fase */}
      <div style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap" as const }}>
        <div style={{ position: "relative" as const, flex: "1 1 260px" }}>
          <Search size={14} style={{ position: "absolute", left: 10, top: "50%", transform: "translateY(-50%)", color: "#9ca3af" }} />
          <input style={{ ...S.input, paddingLeft: 32, fontSize: 13 }}
            placeholder="Buscar por número, objeto, parlamentar, entidade, situação…"
            value={busca} onChange={e => setBusca(e.target.value)} />
        </div>
        <select style={{ ...S.input, width: 220 }} value={faseFiltro} onChange={e => setFaseFiltro(e.target.value)}
          aria-label="Filtrar por fase">
          <option value="">Todas as fases</option>
          {Object.entries(FASES).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select style={{ ...S.input, width: 270 }} value={tipoRecurso} onChange={e => setTipoRecurso(e.target.value)}
          aria-label="Filtrar por tipo de recurso" title={DICA_TIPO_RECURSO}>
          <option value="">Todos os tipos (emendas e programas)</option>
          {TIPOS_RECURSO.map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        {(busca || faseFiltro || tipoRecurso) && (
          <button style={{ ...S.btn(), padding: "5px 10px", fontSize: 11 }}
            onClick={() => { setBusca(""); setFaseFiltro(""); setTipoRecurso(""); }}>
            <X size={12} /> Limpar
          </button>
        )}
      </div>

      {/* Totalizador geral */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 10, marginBottom: 18 }}>
        {Object.entries(GRUPO_CONFIG)
          .filter(([g]) => tipoRecurso ? totalGrupo(g) > 0 : (MODALIDADES_FEDERAIS.includes(g) || totalGrupo(g) > 0))
          .map(([g, cfg]) => (
          <div key={g} style={{ background: cfg.bg, borderRadius: 8, padding: "12px 14px", borderLeft: `3px solid ${cfg.cor}` }}>
            <div style={{ fontSize: 10, color: cfg.cor, fontWeight: 700, marginBottom: 4 }}>{cfg.icone} {cfg.label.toUpperCase()}</div>
            <div style={{ fontSize: 16, fontWeight: 800, color: "#111827" }}>{totalGrupo(g)}</div>
            <div style={{ fontSize: 11, color: "#6b7280" }}>propostas</div>
            <div style={{ fontSize: 12, fontWeight: 700, color: cfg.cor, marginTop: 4 }}>{fmt(somaGrupo(g, "valor_global"))}</div>
          </div>
        ))}
      </div>

      {/* Grupos por tipo de emenda */}
      {Object.entries(GRUPO_CONFIG).map(([grupo, gcfg]) => {
        const blocos = agrupado[grupo];
        const total = totalGrupo(grupo);
        if (total === 0 && (tipoRecurso || !(busca || faseFiltro) || !MODALIDADES_FEDERAIS.includes(grupo))) return null;
        const aberto = grupoAberto[grupo] !== false;

        return (
          <div key={grupo} style={{ marginBottom: 16 }}>
            {/* Header do grupo */}
            <button
              onClick={() => toggleGrupo(grupo)}
              style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "space-between",
                background: gcfg.bg, border: `1px solid ${gcfg.cor}33`, borderRadius: aberto ? "8px 8px 0 0" : 8,
                padding: "12px 16px", cursor: "pointer", textAlign: "left" as const }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                <span style={{ fontSize: 16 }}>{gcfg.icone}</span>
                <span style={{ fontWeight: 700, color: gcfg.cor, fontSize: 14 }}>{gcfg.label}</span>
                <span style={{ background: gcfg.cor, color: "#fff", borderRadius: 10, padding: "1px 8px", fontSize: 11, fontWeight: 700 }}>
                  {total} proposta{total !== 1 ? "s" : ""}
                </span>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                <span style={{ fontSize: 13, fontWeight: 700, color: gcfg.cor }}>{fmt(somaGrupo(grupo, "valor_global"))}</span>
                {aberto ? <ChevronDown size={16} color={gcfg.cor} /> : <ChevronRight size={16} color={gcfg.cor} />}
              </div>
            </button>

            {aberto && (
              <div style={{ border: `1px solid ${gcfg.cor}33`, borderTop: "none", borderRadius: "0 0 8px 8px", overflow: "hidden" }}>
                {Object.keys(blocos).length === 0 && (
                  <div style={{ padding: "20px 16px", color: "#9ca3af", fontSize: 12, textAlign: "center" }}>
                    Nenhuma proposta{busca || faseFiltro ? " encontrada" : ""} nesta modalidade.
                  </div>
                )}

                {/* Sub-grupos por bloco de financiamento */}
                {Object.entries(blocos).map(([bloco, props]) => {
                  const bkey = `${grupo}__${bloco}`;
                  const bAberto = blocoAberto[bkey] !== false;
                  const bcfg = BLOCO_CONFIG[bloco] ?? BLOCO_CONFIG.Outro;
                  const somaBloco = props.reduce((a, p) => a + (Number(p.valor_global) || 0), 0);

                  return (
                    <div key={bloco}>
                      {/* Sub-header bloco */}
                      <button
                        onClick={() => toggleBloco(bkey)}
                        style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "space-between",
                          background: "#f8fafc", border: "none", borderBottom: "1px solid #e5e7eb",
                          padding: "9px 20px", cursor: "pointer", textAlign: "left" as const }}>
                        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                          <div style={{ width: 8, height: 8, borderRadius: "50%", background: bcfg.cor, flexShrink: 0 }} />
                          <span style={{ fontWeight: 600, color: "#374151", fontSize: 12 }}>{bcfg.label}</span>
                          <span style={{ fontSize: 11, color: "#6b7280" }}>({props.length})</span>
                        </div>
                        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                          <span style={{ fontSize: 12, fontWeight: 700, color: bcfg.cor }}>{fmt(somaBloco)}</span>
                          {bAberto ? <ChevronDown size={13} color="#9ca3af" /> : <ChevronRight size={13} color="#9ca3af" />}
                        </div>
                      </button>

                      {/* Tabela de propostas do bloco */}
                      {bAberto && (
                        <div style={{ overflowX: "auto" as const }}>
                          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13, color: "#111827" }}>
                            <thead>
                              <tr style={{ background: "#f1f5f9" }}>
                                <th style={TH}>Nº Proposta</th>
                                <th style={TH}>Parlamentar / Autoria</th>
                                <th style={TH}>Objeto / Programa</th>
                                <th style={TH}>Situação</th>
                                <th style={{ ...TH, textAlign: "right" as const }}>Valor Global</th>
                                <th style={{ ...TH, textAlign: "right" as const, minWidth: 150 }}>Repassado</th>
                                <th style={{ ...TH, textAlign: "center" as const }}>Ano</th>
                              </tr>
                            </thead>
                            <tbody>
                              {props.map((p: any, i: number) => {
                                const perc = p.valor_global > 0 ? Math.min(100, (p.valor_repassado / p.valor_global) * 100) : 0;
                                const pcor = perc >= 99.5 ? "#047857" : perc >= 30 ? "#b45309" : "#6b7280";
                                const zebra = i % 2 === 0 ? "#fff" : "#f9fafb";
                                const partido = [p.parlamentar?.partido, p.parlamentar?.uf].filter(Boolean).join("/");
                                const objeto = p.objeto || p.programa_nome || "—";
                                const objUp = String(objeto).toUpperCase();
                                const tipo = objUp.includes("MÉDIA E ALTA") || objUp.includes("MEDIA E ALTA") ? { t: "MAC", c: "#7c3aed", bg: "#f3e8ff" }
                                  : objUp.includes("ATENÇÃO PRIM") || objUp.includes("ATENCAO PRIM") ? { t: "PAP", c: "#0369a1", bg: "#e0f2fe" } : null;
                                return (
                                  <tr key={p.id ?? i}
                                    onClick={() => onSelect(p)}
                                    onKeyDown={e => { if (e.key === "Enter") onSelect(p); }}
                                    tabIndex={0}
                                    title="Abrir detalhes da proposta"
                                    onMouseEnter={e => (e.currentTarget.style.background = "#eff6ff")}
                                    onMouseLeave={e => (e.currentTarget.style.background = zebra)}
                                    style={{ background: zebra, cursor: "pointer" }}>
                                    <td style={TD}>
                                      <span style={{ fontFamily: "ui-monospace, Consolas, monospace", fontSize: 12, color: "#1f2937",
                                        background: "#eef2f7", border: "1px solid #dbe3ee", borderRadius: 4,
                                        padding: "2px 7px", fontWeight: 600, whiteSpace: "nowrap" as const, letterSpacing: 0.2 }}>
                                        {p.numero_proposta || "—"}
                                      </span>
                                      {p.numero_instrumento && (
                                        <div style={{ fontSize: 11, color: "#4b5563", marginTop: 4 }}>Instrumento {p.numero_instrumento}</div>
                                      )}
                                    </td>
                                    <td style={TD}>
                                      <div style={{ fontWeight: 700, color: "#111827", whiteSpace: "nowrap" as const }}>
                                        {p.parlamentar?.nome || p.parlamentar || "—"}
                                      </div>
                                      {partido && (
                                        <span style={{ display: "inline-block", marginTop: 3, fontSize: 11, fontWeight: 600, color: "#374151",
                                          background: "#f3f4f6", borderRadius: 4, padding: "1px 6px" }}>{partido}</span>
                                      )}
                                    </td>
                                    <td style={{ ...TD, maxWidth: 320 }} title={objeto}>
                                      {tipo && (
                                        <span style={{ fontSize: 10, fontWeight: 800, color: tipo.c, background: tipo.bg,
                                          borderRadius: 4, padding: "1px 6px" }}>{tipo.t}</span>
                                      )}
                                      <span style={{ color: "#1f2937", fontSize: 12, lineHeight: 1.35, display: "-webkit-box",
                                        WebkitLineClamp: 2, WebkitBoxOrient: "vertical" as const, overflow: "hidden", marginTop: tipo ? 3 : 0 }}>
                                        {objeto}
                                      </span>
                                    </td>
                                    <td style={TD}>
                                      <SituacaoBadge situacao={p.situacao_normalizada ?? ""} />
                                      {p.situacao_original && (
                                        <div style={{ fontSize: 11, color: "#4b5563", marginTop: 3 }} title="Status oficial na fonte">
                                          Oficial: {p.situacao_original}
                                        </div>
                                      )}
                                    </td>
                                    <td style={{ ...TD, textAlign: "right" as const, fontWeight: 700, color: "#111827",
                                      whiteSpace: "nowrap" as const, fontVariantNumeric: "tabular-nums" }}>
                                      {fmt(p.valor_global)}
                                    </td>
                                    <td style={{ ...TD, textAlign: "right" as const, whiteSpace: "nowrap" as const, fontVariantNumeric: "tabular-nums" }}>
                                      <div style={{ color: pcor, fontWeight: 700 }}>{fmt(p.valor_repassado)}</div>
                                      <div style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 4, justifyContent: "flex-end" }}>
                                        <div style={{ width: 70, height: 5, background: "#e5e7eb", borderRadius: 3, overflow: "hidden" }}
                                          role="progressbar" aria-valuenow={Math.round(perc)} aria-valuemin={0} aria-valuemax={100}>
                                          <div style={{ width: `${perc}%`, height: "100%", background: pcor }} />
                                        </div>
                                        <span style={{ fontSize: 11, color: "#4b5563", minWidth: 30 }}>{perc.toFixed(0)}%</span>
                                      </div>
                                    </td>
                                    <td style={{ ...TD, textAlign: "center" as const, color: "#374151", fontWeight: 600 }}>
                                      {p.exercicio}
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                            <tfoot>
                              <tr style={{ background: "#f1f5f9", fontWeight: 700 }}>
                                <td style={TD} colSpan={4}>Total {bcfg.label} — {grupo && GRUPO_CONFIG[grupo]?.label}</td>
                                <td style={{ ...TD, textAlign: "right" as const }}>{fmt(somaBloco)}</td>
                                <td style={{ ...TD, textAlign: "right" as const }}>
                                  {fmt(props.reduce((a, p) => a + (Number(p.valor_repassado) || 0), 0))}
                                </td>
                                <td style={TD} />
                              </tr>
                            </tfoot>
                          </table>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        );
      })}

      {todas.length === 0 && tipoRecurso && (
        <div style={{ ...S.card, textAlign: "center", color: "#4b5563", fontSize: 13 }}>
          Nenhuma proposta do tipo <strong>{TIPOS_RECURSO.find(([k]) => k === tipoRecurso)?.[1]}</strong> nos exercícios acompanhados.
        </div>
      )}
      {todas.length === 0 && !tipoRecurso && (
        <div style={{ textAlign: "center", padding: 60, color: "#9ca3af" }}>
          <Landmark size={36} style={{ marginBottom: 12 }} />
          <div style={{ fontWeight: 600, marginBottom: 4 }}>Nenhuma proposta no banco</div>
          <div style={{ fontSize: 12 }}>Use o botão <strong>Sincronizar</strong> no cabeçalho para importar do portal InvestSUS.</div>
        </div>
      )}
    </div>
  );
}

const TH: React.CSSProperties = { padding: "9px 12px", textAlign: "left", fontWeight: 700, color: "#374151", fontSize: 11,
  whiteSpace: "nowrap", textTransform: "uppercase", letterSpacing: 0.4, borderBottom: "1px solid #e2e8f0" };
const TD: React.CSSProperties = { padding: "10px 12px", borderBottom: "1px solid #eef0f3", verticalAlign: "middle", color: "#111827" };

// ── Recursos Disponíveis — parlamentares e programas para novas propostas ─────
function RecursosDisponiveis({ municipio_id, onSincronizar }: { municipio_id: number; onSincronizar?: () => void }) {
  const qc = useQueryClient();
  const [novoParlamentar, setNovoParlamentar] = useState({ nome: "", partido: "", uf: "", cargo: "" });
  const [novoPrograma, setNovoPrograma] = useState({ nome: "", codigo: "", bloco: "" });
  const [addParl, setAddParl] = useState(false);
  const [addProg, setAddProg] = useState(false);

  const { data: parlamentares = [], isLoading: lParl } = useQuery({
    queryKey: ["investsus-parlamentares"],
    queryFn: () => api.get("/api/investsus/parlamentares").then(r => r.data),
  });
  const { data: programas = [], isLoading: lProg } = useQuery({
    queryKey: ["investsus-programas"],
    queryFn: () => api.get("/api/investsus/programas").then(r => r.data),
  });

  const mutParl = useMutation({
    mutationFn: () => api.post("/api/investsus/parlamentares", novoParlamentar).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["investsus-parlamentares"] });
      setNovoParlamentar({ nome: "", partido: "", uf: "", cargo: "" });
      setAddParl(false);
    },
  });
  const [resumoParl, setResumoParl] = useState<any>(null);
  const atualizarParl = useMutation({
    mutationFn: () => api.post("/api/investsus/parlamentares/atualizar").then(r => r.data),
    onSuccess: (r: any) => {
      setResumoParl(r);
      qc.invalidateQueries({ queryKey: ["investsus-parlamentares"] });
    },
  });
  const mutProg = useMutation({
    mutationFn: () => api.post("/api/investsus/programas", novoPrograma).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["investsus-programas"] });
      setNovoPrograma({ nome: "", codigo: "", bloco: "" });
      setAddProg(false);
    },
  });

  return (
    <>
    <TetosMunicipais onSincronizar={onSincronizar} />
    <OportunidadesCaptacao />
    <div style={{ fontSize: 12, fontWeight: 700, color: "#6b7280", margin: "4px 0 8px" }}>Cadastros auxiliares</div>
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
      {/* Parlamentares */}
      <div style={S.card}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <div style={{ ...S.title, display: "flex", alignItems: "center", gap: 6 }}>
            <Users size={14} /> Parlamentares ({parlamentares.length})
          </div>
          <div style={{ display: "flex", gap: 6 }}>
            <button style={{ ...S.btn(), padding: "4px 10px", fontSize: 11 }} disabled={atualizarParl.isPending}
              title="Partido, UF e cargo pelos dados abertos da Câmara dos Deputados e do Senado Federal"
              onClick={() => atualizarParl.mutate()}>
              <RefreshCw size={12} style={{ animation: atualizarParl.isPending ? "spin 1s linear infinite" : "none" }} />
              {atualizarParl.isPending ? "Consultando..." : "Completar dados"}
            </button>
            <button style={{ ...S.btn(), padding: "4px 10px", fontSize: 11 }} onClick={() => setAddParl(v => !v)}>
              <Plus size={12} /> Novo
            </button>
          </div>
        </div>
        {atualizarParl.isError && (
          <div style={{ fontSize: 11.5, color: "#b91c1c", background: "#fef2f2", borderRadius: 6, padding: "6px 10px", marginBottom: 8 }}>
            {(atualizarParl.error as any)?.response?.data?.detail || "Não foi possível consultar a Câmara e o Senado."}
          </div>
        )}
        {resumoParl && (
          <div style={{ fontSize: 11.5, color: "#374151", background: "#f0fdf4", borderRadius: 6, padding: "6px 10px", marginBottom: 8, lineHeight: 1.6 }}>
            {resumoParl.atualizados} atualizado(s), {resumoParl.sem_mudanca} já em dia
            {resumoParl.coletivos ? `, ${resumoParl.coletivos} bancada(s)/comissão(ões) sem consulta` : ""}.
            {resumoParl.nao_encontrados?.length > 0 && <div>Não encontrados na Câmara/Senado: {resumoParl.nao_encontrados.join(", ")}.</div>}
            {resumoParl.ambiguos?.length > 0 && <div>Nome com mais de um parlamentar (não preenchido): {resumoParl.ambiguos.join(", ")}.</div>}
            {resumoParl.avisos?.length > 0 && <div style={{ color: "#b45309" }}>Aviso: {resumoParl.avisos.join("; ")}</div>}
            <div style={{ color: "#6b7280" }}>Fonte: {resumoParl.fontes?.join(" · ")}</div>
          </div>
        )}
        {addParl && (
          <div style={{ display: "flex", flexDirection: "column" as const, gap: 6, marginBottom: 10, padding: 10, background: "#f8fafc", borderRadius: 6 }}>
            <input style={S.input} placeholder="Nome" value={novoParlamentar.nome} onChange={e => setNovoParlamentar(v => ({ ...v, nome: e.target.value }))} />
            <div style={{ display: "flex", gap: 6 }}>
              <input style={S.input} placeholder="Partido" value={novoParlamentar.partido} onChange={e => setNovoParlamentar(v => ({ ...v, partido: e.target.value }))} />
              <input style={{ ...S.input, width: 70 }} placeholder="UF" value={novoParlamentar.uf} onChange={e => setNovoParlamentar(v => ({ ...v, uf: e.target.value }))} />
            </div>
            <input style={S.input} placeholder="Cargo (Deputado Federal, Senador...)" value={novoParlamentar.cargo} onChange={e => setNovoParlamentar(v => ({ ...v, cargo: e.target.value }))} />
            <button style={S.btn("#1e3a5f")} disabled={!novoParlamentar.nome || mutParl.isPending} onClick={() => mutParl.mutate()}>
              {mutParl.isPending ? "Salvando..." : "Salvar"}
            </button>
          </div>
        )}
        {lParl ? <div style={{ color: "#9ca3af", fontSize: 12 }}>Carregando...</div> : parlamentares.length === 0 ? (
          <div style={{ color: "#9ca3af", fontSize: 12, textAlign: "center" as const, padding: 16 }}>Nenhum parlamentar cadastrado.</div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column" as const, gap: 6, maxHeight: 360, overflowY: "auto" as const }}>
            {parlamentares.map((p: any) => (
              <div key={p.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 10px", background: "#f9fafb", borderRadius: 6 }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 12.5, color: "#111827" }}>{p.nome}</div>
                  <div style={{ fontSize: 11, color: "#6b7280" }}>
                    {p.cargo || "Cargo não informado"}{p.partido ? ` · ${p.partido}` : ""}{p.uf ? `/${p.uf}` : ""}
                  </div>
                </div>
                {p.qtd_propostas > 0 && (
                  <div style={{ textAlign: "right" as const, fontSize: 11, color: "#6b7280", whiteSpace: "nowrap" as const }}>
                    <div style={{ fontWeight: 700, fontSize: 12, color: "#111827" }}>{fmt(p.valor)}</div>
                    <div>{p.qtd_propostas} proposta(s){p.exercicios?.length ? ` · ${p.exercicios.join(", ")}` : ""}</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Programas */}
      <div style={S.card}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <div style={{ ...S.title, display: "flex", alignItems: "center", gap: 6 }}>
            <ClipboardList size={14} /> Programas / Modalidades ({programas.length})
          </div>
          <button style={{ ...S.btn(), padding: "4px 10px", fontSize: 11 }} onClick={() => setAddProg(v => !v)}>
            <Plus size={12} /> Novo
          </button>
        </div>
        {addProg && (
          <div style={{ display: "flex", flexDirection: "column" as const, gap: 6, marginBottom: 10, padding: 10, background: "#f8fafc", borderRadius: 6 }}>
            <input style={S.input} placeholder="Nome do programa" value={novoPrograma.nome} onChange={e => setNovoPrograma(v => ({ ...v, nome: e.target.value }))} />
            <div style={{ display: "flex", gap: 6 }}>
              <input style={S.input} placeholder="Código" value={novoPrograma.codigo} onChange={e => setNovoPrograma(v => ({ ...v, codigo: e.target.value }))} />
              <input style={S.input} placeholder="Bloco (PAP, MAC...)" value={novoPrograma.bloco} onChange={e => setNovoPrograma(v => ({ ...v, bloco: e.target.value }))} />
            </div>
            <button style={S.btn("#1e3a5f")} disabled={!novoPrograma.nome || mutProg.isPending} onClick={() => mutProg.mutate()}>
              {mutProg.isPending ? "Salvando..." : "Salvar"}
            </button>
          </div>
        )}
        {lProg ? <div style={{ color: "#9ca3af", fontSize: 12 }}>Carregando...</div> : programas.length === 0 ? (
          <div style={{ color: "#9ca3af", fontSize: 12, textAlign: "center" as const, padding: 16 }}>Nenhum programa cadastrado.</div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column" as const, gap: 6, maxHeight: 360, overflowY: "auto" as const }}>
            {programas.map((p: any) => (
              <div key={p.id} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "8px 10px", background: "#f9fafb", borderRadius: 6 }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 12.5, color: "#111827" }}>{p.nome}</div>
                  <div style={{ fontSize: 11, color: "#6b7280" }}>{p.bloco || "—"} {p.codigo ? `· ${p.codigo}` : ""}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
    </>
  );
}

// ── Detalhe da Proposta ───────────────────────────────────────────────────────
function DetalheProposta({ id, municipio_id, onVoltar }: { id: number; municipio_id: number; onSelect?: any; onVoltar: () => void }) {
  const [secoes, setSecoes] = useState<Record<string, boolean>>({
    interno: true, execucao: true, objeto: false, entidade: false, digisus: false, unidades: false,
    naturezas: false, planos: false, pareceres: true, pagamentos: false, alertas: true,
    historico: true, atualizacoes: false,
  });
  const [addParecer, setAddParecer] = useState(false);
  const [addPagamento, setAddPagamento] = useState(false);
  const [addAtualizacao, setAddAtualizacao] = useState(false);
  const [elaborandoIA, setElaborandoIA] = useState(false);
  const [simulando, setSimulando] = useState(false);
  const [atualizandoSituacao, setAtualizandoSituacao] = useState(false);
  const [novaSituacao, setNovaSituacao] = useState("");
  const [parecerForm, setParecerForm] = useState({
    area_responsavel: "", sigla_area: "", data_parecer: "", tipo: "merito",
    resultado: "pendente", texto: "", eh_diligencia: false, prazo_resposta: "",
  });
  const [pgForm, setPgForm] = useState({ ordem_bancaria: "", data_pagamento: "", valor: 0, parcela: 1 });
  const [atForm, setAtForm] = useState({ data_consulta: "", situacao_encontrada: "", observacoes: "" });
  const qc = useQueryClient();

  const { data: p, isLoading } = useQuery({
    queryKey: ["investsus-proposta", id],
    queryFn: () => api.get(`/api/investsus/propostas/${id}`).then(r => r.data),
  });

  const mutParecer = useMutation({
    mutationFn: (body: typeof parecerForm) => api.post(`/api/investsus/propostas/${id}/pareceres`, body).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); setAddParecer(false); },
  });

  const mutPagamento = useMutation({
    mutationFn: (body: typeof pgForm) => api.post(`/api/investsus/propostas/${id}/pagamentos`, body).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); setAddPagamento(false); },
  });

  const mutAtualizacao = useMutation({
    mutationFn: (body: typeof atForm) => api.post(`/api/investsus/propostas/${id}/atualizacoes`, body).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); setAddAtualizacao(false); },
  });

  const mutSituacao = useMutation({
    mutationFn: (s: string) => api.put(`/api/investsus/propostas/${id}`, { situacao_normalizada: s }).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); setAtualizandoSituacao(false); },
  });

  const toggle = (k: string) => setSecoes(s => ({ ...s, [k]: !s[k] }));

  if (isLoading || !p) return <div style={{ padding: 40, textAlign: "center", color: "#9ca3af" }}>Carregando...</div>;

  if (elaborandoIA) return <ElaborarPropostaIA id={id} pareceres={p.pareceres ?? []}
    onVoltar={() => { setElaborandoIA(false); qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); }} />;

  if (simulando) return <PlanoSimulacao id={id}
    onVoltar={() => { setSimulando(false); qc.invalidateQueries({ queryKey: ["investsus-proposta", id] }); }} />;

  const secoesConfig = [
    { key: "interno",     label: `Informações Internas — ${p.modalidade_rotulo ?? "modalidade"} · ${p.fase_rotulo ?? "fase"}` },
    { key: "execucao",    label: "Execução Física e Financeira" },
    { key: "objeto",      label: "Objeto e Finalidade" },
    { key: "entidade",    label: "Entidade Beneficiária" },
    { key: "digisus",     label: "DigiSUS / PAS" },
    { key: "unidades",    label: `Unidades Beneficiadas (${p.unidades?.length ?? 0})` },
    { key: "naturezas",   label: `Naturezas de Despesa (${p.naturezas_despesa?.length ?? 0})` },
    { key: "planos",      label: `Planos de Trabalho (${p.planos_trabalho?.length ?? 0})` },
    { key: "pareceres",   label: `Pareceres e Diligências (${p.pareceres?.length ?? 0})` },
    { key: "pagamentos",  label: `Pagamentos (${p.pagamentos?.length ?? 0})` },
    { key: "alertas",     label: `Alertas (${(p.alertas ?? []).filter((a: any) => !a.resolvido).length} abertos)` },
    { key: "historico",   label: "Linha do Tempo" },
    { key: "atualizacoes", label: `Atualizações Manuais (${p.atualizacoes?.length ?? 0})` },
    ...(p.payload_original ? [{ key: "dados_brutos", label: "Dados Brutos da Fonte (depuração)" }] : []),
  ];

  return (
    <div>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 16, flexWrap: "wrap" as const }}>
        <button style={{ ...S.btn(), padding: "5px 10px", whiteSpace: "nowrap" as const }} onClick={onVoltar}>← Voltar</button>
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" as const }}>
            <span style={{ fontFamily: "monospace", fontSize: 13, fontWeight: 800, color: "#1e3a5f" }}>{p.numero_proposta}</span>
            <SituacaoBadge situacao={p.situacao_normalizada ?? ""} />
            {p.componente && <span style={{ fontSize: 11, background: "#eff6ff", color: "#1d4ed8", borderRadius: 4, padding: "2px 7px", fontWeight: 700 }}>{p.componente}</span>}
            {p.exercicio && <span style={{ fontSize: 11, color: "#9ca3af" }}>Exercício {p.exercicio}</span>}
          </div>
          <div style={{ fontSize: 12, color: "#6b7280", marginTop: 3 }}>{p.entidade_nome}</div>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8, flexWrap: "wrap" as const, justifyContent: "flex-end" }}>
          <button style={S.btn("#6d28d9")} onClick={() => setElaborandoIA(true)}>
            <Sparkles size={12} /> ELABORAR PROPOSTA COM IA
          </button>
          <button style={S.btn("#b45309")} onClick={() => setSimulando(true)}>
            <DollarSign size={12} /> PLANO DE TRABALHO E SIMULAÇÃO
          </button>
          <button style={S.btn("#1e3a5f")} onClick={() => setAtualizandoSituacao(v => !v)}>
            <RefreshCw size={12} /> Atualizar Situação
          </button>
          <button style={S.btn("#059669")} onClick={() => setAddAtualizacao(v => !v)}>
            <Calendar size={12} /> Registrar Consulta
          </button>
        </div>
      </div>

      {/* Valores */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 8, marginBottom: 14 }}>
        <KPICard label="Indicado"   valor={fmt(p.valor_indicado)}  cor={CORES.indicado} />
        <KPICard label="Aprovado"   valor={fmt(p.valor_aprovado)}  cor={CORES.aprovado}
          sub={p.valor_aprovado_situacao?.texto ?? undefined} />
        <KPICard label="Empenhado"  valor={fmt(p.valor_empenhado)} cor={CORES.pago} />
        <KPICard label="Pago"       valor={fmt(p.valor_pago)}      cor={CORES.executado} />
      </div>

      {/* Situação original */}
      {p.situacao_original && (
        <div style={{ ...S.card, background: "#f0fdf4", borderLeft: "4px solid #059669", marginBottom: 14 }}>
          <div style={{ fontSize: 11, color: "#065f46", fontWeight: 700, marginBottom: 2 }}>Situação InvestSUS (original)</div>
          <div style={{ fontSize: 13, color: "#065f46" }}>{p.situacao_original}</div>
          {p.ultima_consulta_investsus && (
            <div style={{ fontSize: 11, color: "#6b7280", marginTop: 4 }}>Última consulta: {p.ultima_consulta_investsus}</div>
          )}
        </div>
      )}

      {/* Atualizar situação inline */}
      {atualizandoSituacao && (
        <div style={{ ...S.card, background: "#f9fafb", borderLeft: "3px solid #1e3a5f", marginBottom: 14 }}>
          <div style={S.title}>Atualizar Situação Normalizada</div>
          <select style={{ ...S.input, marginBottom: 10 }} value={novaSituacao} onChange={e => setNovaSituacao(e.target.value)}>
            <option value="">Selecione...</option>
            {Object.entries(SITUACAO_MAP).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
          <div style={{ display: "flex", gap: 8 }}>
            <button style={S.btn("#1e3a5f")} onClick={() => novaSituacao && mutSituacao.mutate(novaSituacao)} disabled={!novaSituacao}>
              <Check size={12} /> Salvar
            </button>
            <button style={S.btn()} onClick={() => setAtualizandoSituacao(false)}><X size={12} /> Cancelar</button>
          </div>
        </div>
      )}

      {/* Registrar consulta manual */}
      {addAtualizacao && (
        <div style={{ ...S.card, background: "#f9fafb", borderLeft: "3px solid #059669", marginBottom: 14 }}>
          <div style={S.title}>Registrar Consulta ao InvestSUS</div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 2fr", gap: 10, marginBottom: 10 }}>
            <div>
              <label style={S.label}>Data da Consulta</label>
              <input type="date" style={S.input} value={atForm.data_consulta} onChange={e => setAtForm(f => ({ ...f, data_consulta: e.target.value }))} />
            </div>
            <div>
              <label style={S.label}>Situação Encontrada (texto do InvestSUS)</label>
              <input style={S.input} value={atForm.situacao_encontrada} onChange={e => setAtForm(f => ({ ...f, situacao_encontrada: e.target.value }))} />
            </div>
          </div>
          <div style={{ marginBottom: 10 }}>
            <label style={S.label}>Observações</label>
            <textarea style={{ ...S.input, minHeight: 50, resize: "vertical" as const }}
              value={atForm.observacoes} onChange={e => setAtForm(f => ({ ...f, observacoes: e.target.value }))} />
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button style={S.btn("#059669")} onClick={() => mutAtualizacao.mutate(atForm)}>
              {mutAtualizacao.isPending ? "Salvando..." : <><Check size={12} /> Registrar</>}
            </button>
            <button style={S.btn()} onClick={() => setAddAtualizacao(false)}><X size={12} /> Cancelar</button>
          </div>
        </div>
      )}

      {/* Verificações de consistência */}
      {(p.verificacoes ?? []).length > 0 && (
        <div style={{ marginBottom: 14 }}>
          {p.verificacoes.map((v: any, i: number) => (
            <div key={i} style={{ ...S.card, borderLeft: `4px solid ${v.nivel === "critico" ? "#dc2626" : "#d97706"}`, background: v.nivel === "critico" ? "#fef2f2" : "#fffbeb", marginBottom: 6 }}>
              <div style={{ display: "flex", gap: 6, alignItems: "center", fontSize: 12 }}>
                <AlertTriangle size={13} color={v.nivel === "critico" ? "#dc2626" : "#d97706"} />
                {v.msg}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Seções expansíveis */}
      {secoesConfig.map(({ key, label }) => (
        <div key={key} style={S.card}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", cursor: "pointer" }}
            onClick={() => toggle(key)}>
            <div style={{ ...S.title, marginBottom: 0 }}>{label}</div>
            {secoes[key] ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          </div>
          {secoes[key] && (
            <div style={{ marginTop: 14 }}>
              {key === "interno" && <SecaoInterna p={p} proposta_id={id} />}
              {key === "execucao" && <SecaoExecucao p={p} proposta_id={id} />}
              {key === "objeto" && <SecaoObjeto p={p} />}
              {key === "entidade" && <SecaoEntidade p={p} />}
              {key === "digisus" && <SecaoDigiSUS p={p} />}
              {key === "unidades" && <SecaoUnidades p={p} />}
              {key === "naturezas" && <SecaoNaturezas p={p} />}
              {key === "planos" && <SecaoPlanos p={p} proposta_id={id} />}
              {key === "pareceres" && (
                <>
                  <SecaoPareceres p={p} proposta_id={id} />
                  <button style={{ ...S.btn("#7c3aed"), marginTop: 10 }} onClick={() => setAddParecer(v => !v)}>
                    <Plus size={12} /> Adicionar Parecer / Diligência
                  </button>
                  {addParecer && (
                    <div style={{ marginTop: 12, background: "#f9fafb", borderRadius: 8, padding: 12 }}>
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10, marginBottom: 10 }}>
                        <div>
                          <label style={S.label}>Área Responsável</label>
                          <input style={S.input} value={parecerForm.area_responsavel}
                            onChange={e => setParecerForm(f => ({ ...f, area_responsavel: e.target.value }))} />
                        </div>
                        <div>
                          <label style={S.label}>Data do Parecer</label>
                          <input type="date" style={S.input} value={parecerForm.data_parecer}
                            onChange={e => setParecerForm(f => ({ ...f, data_parecer: e.target.value }))} />
                        </div>
                        <div>
                          <label style={S.label}>Resultado</label>
                          <select style={S.input} value={parecerForm.resultado}
                            onChange={e => setParecerForm(f => ({ ...f, resultado: e.target.value }))}>
                            <option value="pendente">Pendente</option>
                            <option value="favoravel">Favorável</option>
                            <option value="desfavoravel">Desfavorável</option>
                            <option value="diligencia">Diligência</option>
                          </select>
                        </div>
                      </div>
                      <div style={{ marginBottom: 10 }}>
                        <label style={S.label}>Texto do Parecer</label>
                        <textarea style={{ ...S.input, minHeight: 60, resize: "vertical" as const }}
                          value={parecerForm.texto} onChange={e => setParecerForm(f => ({ ...f, texto: e.target.value }))} />
                      </div>
                      <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, marginBottom: 10, cursor: "pointer" }}>
                        <input type="checkbox" checked={parecerForm.eh_diligencia}
                          onChange={e => setParecerForm(f => ({ ...f, eh_diligencia: e.target.checked, resultado: e.target.checked ? "diligencia" : f.resultado }))} />
                        É uma Diligência (aguarda complementação)
                      </label>
                      <div style={{ display: "flex", gap: 8 }}>
                        <button style={S.btn("#7c3aed")} onClick={() => mutParecer.mutate(parecerForm)}>
                          {mutParecer.isPending ? "Salvando..." : <><Check size={12} /> Salvar</>}
                        </button>
                        <button style={S.btn()} onClick={() => setAddParecer(false)}><X size={12} /> Cancelar</button>
                      </div>
                    </div>
                  )}
                </>
              )}
              {key === "pagamentos" && (
                <>
                  <SecaoPagamentos p={p} />
                  <button style={{ ...S.btn("#059669"), marginTop: 10 }} onClick={() => setAddPagamento(v => !v)}>
                    <Plus size={12} /> Registrar Pagamento
                  </button>
                  {addPagamento && (
                    <div style={{ marginTop: 12, background: "#f9fafb", borderRadius: 8, padding: 12 }}>
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10, marginBottom: 10 }}>
                        <div>
                          <label style={S.label}>Ordem Bancária</label>
                          <input style={S.input} value={pgForm.ordem_bancaria}
                            onChange={e => setPgForm(f => ({ ...f, ordem_bancaria: e.target.value }))} />
                        </div>
                        <div>
                          <label style={S.label}>Data do Pagamento</label>
                          <input type="date" style={S.input} value={pgForm.data_pagamento}
                            onChange={e => setPgForm(f => ({ ...f, data_pagamento: e.target.value }))} />
                        </div>
                        <div>
                          <label style={S.label}>Valor (R$)</label>
                          <input type="number" step="0.01" style={S.input} value={pgForm.valor}
                            onChange={e => setPgForm(f => ({ ...f, valor: Number(e.target.value) }))} />
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: 8 }}>
                        <button style={S.btn("#059669")} onClick={() => mutPagamento.mutate(pgForm)}>
                          {mutPagamento.isPending ? "Salvando..." : <><Check size={12} /> Salvar</>}
                        </button>
                        <button style={S.btn()} onClick={() => setAddPagamento(false)}><X size={12} /> Cancelar</button>
                      </div>
                    </div>
                  )}
                </>
              )}
              {key === "alertas" && <SecaoAlertas p={p} proposta_id={id} />}
              {key === "historico" && <SecaoHistorico p={p} />}
              {key === "atualizacoes" && <SecaoAtualizacoes p={p} />}
              {key === "dados_brutos" && (
                <pre style={{ fontSize: 11, background: "#111827", color: "#d1fae5", padding: 12, borderRadius: 8, overflowX: "auto" as const, maxHeight: 400 }}>
                  {JSON.stringify(p.payload_original, null, 2)}
                </pre>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

// ── Seções internas da proposta ───────────────────────────────────────────────

function SecaoExecucao({ p, proposta_id }: { p: any; proposta_id: number }) {
  const qc = useQueryClient();
  const [editando, setEditando] = useState(false);
  const [form, setForm] = useState({
    valor_executado: p.valor_executado ?? 0,
    saldo_bancario: p.saldo_bancario ?? 0,
    rendimentos: p.rendimentos ?? 0,
    perc_fisico: p.perc_fisico ?? 0,
    perc_financeiro: p.perc_financeiro ?? 0,
  });
  const salvar = useMutation({
    mutationFn: (body: typeof form) => api.put(`/api/investsus/propostas/${proposta_id}`, body).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", proposta_id] }); setEditando(false); },
  });

  const perc_exec = p.valor_pago > 0 ? (p.valor_executado / p.valor_pago) * 100 : 0;
  const perc_fisico = p.perc_fisico ?? 0;
  const perc_fin = p.perc_financeiro ?? 0;

  return (
    <div>
      {/* Barras de progresso */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 16 }}>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
            <span style={{ fontSize: 11, color: "#6b7280", fontWeight: 700 }}>EXECUÇÃO FINANCEIRA</span>
            <span style={{ fontSize: 13, fontWeight: 800, color: perc_exec >= 80 ? "#059669" : perc_exec >= 40 ? "#d97706" : "#dc2626" }}>{fmtPct(perc_exec)}</span>
          </div>
          <div style={{ height: 10, background: "#f3f4f6", borderRadius: 5, overflow: "hidden" }}>
            <div style={{ width: `${Math.min(perc_exec, 100)}%`, height: "100%", background: perc_exec >= 80 ? "#059669" : perc_exec >= 40 ? "#d97706" : "#dc2626", borderRadius: 5 }} />
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", marginTop: 4, fontSize: 11, color: "#6b7280" }}>
            <span>Executado: {fmt(p.valor_executado)}</span>
            <span>Pago: {fmt(p.valor_pago)}</span>
          </div>
        </div>
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
            <span style={{ fontSize: 11, color: "#6b7280", fontWeight: 700 }}>EXECUÇÃO FÍSICA</span>
            <span style={{ fontSize: 13, fontWeight: 800, color: perc_fisico >= 80 ? "#059669" : perc_fisico >= 40 ? "#d97706" : "#6b7280" }}>{fmtPct(perc_fisico)}</span>
          </div>
          <div style={{ height: 10, background: "#f3f4f6", borderRadius: 5, overflow: "hidden" }}>
            <div style={{ width: `${Math.min(perc_fisico, 100)}%`, height: "100%", background: perc_fisico >= 80 ? "#059669" : perc_fisico >= 40 ? "#d97706" : "#6b7280", borderRadius: 5 }} />
          </div>
          <div style={{ fontSize: 11, color: "#6b7280", marginTop: 4 }}>Percentual físico informado</div>
        </div>
      </div>

      {/* Grid de valores */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 8, marginBottom: 12 }}>
        {[
          { label: "Valor Executado",  valor: p.valor_executado,  cor: "#059669" },
          { label: "Saldo Bancário",   valor: p.saldo_bancario,   cor: "#0284c7" },
          { label: "Rendimentos",      valor: p.rendimentos,      cor: "#7c3aed" },
          { label: "Saldo a Executar", valor: p.saldo_executar,   cor: p.saldo_executar > 0 ? "#d97706" : "#059669" },
        ].map(({ label, valor, cor }) => (
          <div key={label} style={{ background: "#f9fafb", borderRadius: 8, padding: "10px 12px", borderTop: `3px solid ${cor}` }}>
            <div style={{ fontSize: 15, fontWeight: 800, color: cor }}>{fmt(valor ?? 0)}</div>
            <div style={{ fontSize: 11, color: "#6b7280", marginTop: 2 }}>{label}</div>
          </div>
        ))}
      </div>

      {/* Botão editar / form inline */}
      {!editando ? (
        <button style={S.btn("#1e3a5f")} onClick={() => setEditando(true)}>
          <RefreshCw size={12} /> Atualizar Execução
        </button>
      ) : (
        <div style={{ background: "#f9fafb", borderRadius: 8, padding: 12 }}>
          <div style={{ ...S.title, marginBottom: 12 }}>Atualizar Execução</div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10, marginBottom: 10 }}>
            {([
              ["valor_executado", "Valor Executado (R$)"],
              ["saldo_bancario",  "Saldo Bancário (R$)"],
              ["rendimentos",     "Rendimentos (R$)"],
              ["perc_fisico",     "% Físico (0-100)"],
              ["perc_financeiro", "% Financeiro (0-100)"],
            ] as [string, string][]).map(([k, lbl]) => (
              <div key={k}>
                <label style={S.label}>{lbl}</label>
                <input type="number" step="0.01" style={S.input} value={(form as any)[k]}
                  onChange={e => setForm(f => ({ ...f, [k]: Number(e.target.value) }))} />
              </div>
            ))}
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button style={S.btn("#059669")} onClick={() => salvar.mutate(form)}>
              {salvar.isPending ? "Salvando..." : <><Check size={12} /> Salvar</>}
            </button>
            <button style={S.btn()} onClick={() => setEditando(false)}><X size={12} /> Cancelar</button>
          </div>
        </div>
      )}
    </div>
  );
}

function SecaoPlanos({ p, proposta_id }: { p: any; proposta_id: number }) {
  const qc = useQueryClient();
  const [addPlano, setAddPlano] = useState(false);
  const [addAcao, setAddAcao] = useState<number | null>(null);
  const [planoForm, setPlanoForm] = useState({ versao: "1", objeto: "", valor_indicado: 0, data_elaboracao: "", responsavel: "", situacao: "elaboracao" });
  const [acaoForm, setAcaoForm] = useState({ categoria: "", descricao: "", tipo: "servico", meta_quantitativa: 0, unidade_medida: "", valor: 0, situacao_execucao: "nao_iniciada" });

  const mutPlano = useMutation({
    mutationFn: (b: typeof planoForm) => api.post(`/api/investsus/propostas/${proposta_id}/planos`, b).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", proposta_id] }); setAddPlano(false); },
  });
  const mutAcao = useMutation({
    mutationFn: ({ plano_id, body }: { plano_id: number; body: typeof acaoForm }) =>
      api.post(`/api/investsus/planos/${plano_id}/acoes`, body).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", proposta_id] }); setAddAcao(null); },
  });

  const planos: any[] = p.planos_trabalho ?? [];
  const SIT_LABEL: Record<string, string> = { elaboracao: "Em Elaboração", enviado: "Enviado", aprovado: "Aprovado", reprovado: "Reprovado", em_execucao: "Em Execução", concluido: "Concluído" };
  const EXEC_LABEL: Record<string, string> = { nao_iniciada: "Não Iniciada", em_andamento: "Em Andamento", concluida: "Concluída", cancelada: "Cancelada" };

  return (
    <div>
      {!planos.length && !addPlano && (
        <div style={{ color: "#9ca3af", fontSize: 13, marginBottom: 10 }}>Nenhum plano de trabalho cadastrado.</div>
      )}
      {planos.map((pt: any) => (
        <div key={pt.id} style={{ border: "1px solid #e5e7eb", borderRadius: 8, padding: 14, marginBottom: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 10 }}>
            <div>
              {pt.id_externo
                ? <span style={{ fontWeight: 700, fontSize: 13, color: "#111827" }}>Plano de Trabalho nº {pt.id_externo} (InvestSUS)</span>
                : <span style={{ fontWeight: 700, fontSize: 13, color: "#111827" }}>Versão {pt.versao}</span>}
              {pt.situacao && <span style={{ fontSize: 11, background: "#f0fdf4", color: "#059669", borderRadius: 4, padding: "1px 6px", marginLeft: 8, fontWeight: 700 }}>{SIT_LABEL[pt.situacao] ?? pt.situacao}</span>}
              {pt.unidade && (
                <div style={{ fontSize: 11, color: "#4b5563", marginTop: 3 }}>
                  Unidade: {pt.unidade.nome ?? "—"} · CNES {pt.unidade.cnes ?? "—"}
                </div>
              )}
            </div>
            <div style={{ fontSize: 12, color: "#6b7280", textAlign: "right" as const }}>
              <div>{fmt(pt.valor_indicado)}</div>
              {pt.data_aprovacao && <div>Aprovado: {pt.data_aprovacao}</div>}
            </div>
          </div>
          {pt.objeto && <div style={{ fontSize: 12, color: "#374151", marginBottom: 10 }}>{pt.objeto}</div>}
          {/* Ações */}
          {(pt.acoes ?? []).length > 0 && pt.id_externo && (
            <div style={{ fontSize: 11, fontWeight: 700, color: "#1e3a5f", marginBottom: 4 }}>Ações e Serviços — Metas Quantitativas</div>
          )}
          {(pt.acoes ?? []).length > 0 && (
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 11 }}>
              <thead>
                <tr style={{ background: "#f9fafb" }}>
                  {["Categoria", "Descrição", "Meta", "Valor", "Execução"].map(h => (
                    <th key={h} style={{ padding: "4px 6px", textAlign: "left" as const, color: "#6b7280", fontWeight: 700 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(pt.acoes ?? []).map((ac: any) => (
                  <tr key={ac.id} style={{ color: "#111827" }} title={ac.caminho ?? undefined}>
                    <td style={{ padding: "4px 6px" }}>{ac.categoria}</td>
                    <td style={{ padding: "4px 6px" }}>
                      {ac.descricao}
                      {ac.caminho && <div style={{ fontSize: 10, color: "#6b7280", marginTop: 2 }}>{ac.caminho}</div>}
                    </td>
                    <td style={{ padding: "4px 6px" }}>{ac.meta_quantitativa ?? ""} {ac.unidade_medida ?? ""}</td>
                    <td style={{ padding: "4px 6px", textAlign: "right" as const }}>{fmt(ac.valor)}</td>
                    <td style={{ padding: "4px 6px" }}>
                      <span style={{ fontSize: 10, background: "#f3f4f6", borderRadius: 3, padding: "1px 5px" }}>{EXEC_LABEL[ac.situacao_execucao] ?? ac.situacao_execucao}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {pt.justificativa && (
            <div style={{ marginTop: 10 }}>
              <div style={{ fontSize: 11, fontWeight: 700, color: "#1e3a5f", marginBottom: 4 }}>Justificativa</div>
              <div style={{ fontSize: 12, color: "#374151", whiteSpace: "pre-wrap" as const, lineHeight: 1.5 }}>{pt.justificativa}</div>
            </div>
          )}
          {pt.payload_original && (
            <details style={{ marginTop: 8 }}>
              <summary style={{ fontSize: 11, color: "#6b7280", cursor: "pointer" }}>Dados brutos do plano (InvestSUS)</summary>
              <pre style={{ fontSize: 11, background: "#111827", color: "#d1fae5", padding: 10, borderRadius: 6, overflowX: "auto" as const, maxHeight: 300 }}>
                {JSON.stringify(pt.payload_original, null, 2)}
              </pre>
            </details>
          )}
          <button style={{ ...S.btn(), marginTop: 8, fontSize: 11 }} onClick={() => setAddAcao(pt.id)}>
            <Plus size={11} /> Adicionar Ação/Meta
          </button>
          {addAcao === pt.id && (
            <div style={{ marginTop: 10, background: "#f9fafb", borderRadius: 6, padding: 10 }}>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8, marginBottom: 8 }}>
                <div><label style={S.label}>Categoria</label>
                  <select style={S.input} value={acaoForm.categoria} onChange={e => setAcaoForm(f => ({ ...f, categoria: e.target.value }))}>
                    <option value="">—</option>
                    <option value="capacitacao">Capacitação</option>
                    <option value="equipamento">Equipamento</option>
                    <option value="obra">Obra/Reforma</option>
                    <option value="servico">Serviço</option>
                    <option value="material">Material</option>
                  </select>
                </div>
                <div><label style={S.label}>Meta Quantitativa</label>
                  <input type="number" style={S.input} value={acaoForm.meta_quantitativa} onChange={e => setAcaoForm(f => ({ ...f, meta_quantitativa: Number(e.target.value) }))} />
                </div>
                <div><label style={S.label}>Unidade de Medida</label>
                  <input style={S.input} value={acaoForm.unidade_medida} onChange={e => setAcaoForm(f => ({ ...f, unidade_medida: e.target.value }))} />
                </div>
              </div>
              <div style={{ marginBottom: 8 }}>
                <label style={S.label}>Descrição</label>
                <input style={S.input} value={acaoForm.descricao} onChange={e => setAcaoForm(f => ({ ...f, descricao: e.target.value }))} />
              </div>
              <div style={{ display: "flex", gap: 8 }}>
                <button style={S.btn("#059669")} onClick={() => mutAcao.mutate({ plano_id: pt.id, body: acaoForm })}>
                  {mutAcao.isPending ? "..." : <><Check size={11} /> Salvar</>}
                </button>
                <button style={S.btn()} onClick={() => setAddAcao(null)}><X size={11} /></button>
              </div>
            </div>
          )}
        </div>
      ))}

      <button style={S.btn("#1e3a5f")} onClick={() => setAddPlano(v => !v)}>
        <Plus size={12} /> Novo Plano de Trabalho
      </button>
      {addPlano && (
        <div style={{ marginTop: 12, background: "#f9fafb", borderRadius: 8, padding: 12 }}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 10, marginBottom: 10 }}>
            <div><label style={S.label}>Versão</label>
              <input style={S.input} value={planoForm.versao} onChange={e => setPlanoForm(f => ({ ...f, versao: e.target.value }))} />
            </div>
            <div><label style={S.label}>Data Elaboração</label>
              <input type="date" style={S.input} value={planoForm.data_elaboracao} onChange={e => setPlanoForm(f => ({ ...f, data_elaboracao: e.target.value }))} />
            </div>
            <div><label style={S.label}>Valor Indicado (R$)</label>
              <input type="number" step="0.01" style={S.input} value={planoForm.valor_indicado} onChange={e => setPlanoForm(f => ({ ...f, valor_indicado: Number(e.target.value) }))} />
            </div>
          </div>
          <div style={{ marginBottom: 10 }}>
            <label style={S.label}>Objeto do Plano</label>
            <textarea style={{ ...S.input, minHeight: 50, resize: "vertical" as const }} value={planoForm.objeto} onChange={e => setPlanoForm(f => ({ ...f, objeto: e.target.value }))} />
          </div>
          <div style={{ display: "flex", gap: 8 }}>
            <button style={S.btn("#1e3a5f")} onClick={() => mutPlano.mutate(planoForm)}>
              {mutPlano.isPending ? "Salvando..." : <><Check size={12} /> Salvar</>}
            </button>
            <button style={S.btn()} onClick={() => setAddPlano(false)}><X size={12} /> Cancelar</button>
          </div>
        </div>
      )}
    </div>
  );
}

function Campo({ label, valor }: { label: string; valor: any }) {
  return (
    <div>
      <div style={{ fontSize: 10, color: "#9ca3af", fontWeight: 700, textTransform: "uppercase" as const, letterSpacing: "0.05em" }}>{label}</div>
      <div style={{ fontSize: 13, color: "#111827", marginTop: 2 }}>{valor ?? <span style={{ color: "#d1d5db" }}>—</span>}</div>
    </div>
  );
}

function SecaoObjeto({ p }: { p: any }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 14 }}>
      <div style={{ gridColumn: "1 / -1" }}><Campo label="Objeto" valor={p.objeto} /></div>
      <Campo label="Finalidade" valor={p.finalidade} />
      <Campo label="Tipo do Objeto" valor={p.tipo_objeto} />
      <Campo label="Modalidade de Transferência" valor={p.modalidade_transferencia} />
      <Campo label="Bloco de Financiamento" valor={p.bloco_financiamento} />
      <Campo label="Componente (PAP/MAC)" valor={p.componente} />
      <Campo label="Tipo de Financiamento" valor={p.tipo_financiamento} />
      <Campo label="Ação Orçamentária" valor={p.acao_orcamentaria} />
      <Campo label="Portaria" valor={p.portaria_numero ? `${p.portaria_numero} (${p.portaria_data ?? "sem data"})` : null} />
      <Campo label="Empenho" valor={p.empenho_numero ? `${p.empenho_numero} (${p.empenho_data ?? "sem data"})` : null} />
      <Campo label="Conta Bancária" valor={p.conta_bancaria} />
      <Campo label="Responsável Interno" valor={p.responsavel_interno} />
      <Campo label="Prazo de Vigência" valor={p.prazo_vigencia} />
      <Campo label="Fonte do Dado" valor={p.fonte_dado} />
    </div>
  );
}

function SecaoEntidade({ p }: { p: any }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 14 }}>
      <div style={{ gridColumn: "1 / -1" }}><Campo label="Entidade" valor={p.entidade_nome} /></div>
      <Campo label="CNPJ" valor={p.entidade_cnpj} />
      <Campo label="Município" valor={p.entidade_municipio ? `${p.entidade_municipio}/${p.entidade_uf}` : null} />
      <Campo label="Esfera Administrativa" valor={p.entidade_esfera} />
      <Campo label="Natureza Jurídica" valor={p.entidade_natureza_juridica} />
      <Campo label="Fundo de Saúde" valor={p.fundo_saude} />
      <Campo label="Responsável Legal" valor={p.responsavel_legal} />
      <Campo label="Situação Cadastral" valor={p.situacao_cadastral} />
      <Campo label="Situação Habilitação" valor={p.situacao_habilitacao} />
    </div>
  );
}

function SecaoDigiSUS({ p }: { p: any }) {
  const temVinculacao = p.digisus_diretriz || p.digisus_objetivo || p.digisus_meta;
  return (
    <div>
      {!temVinculacao && (
        <div style={{ background: "#fffbeb", border: "1px solid #fcd34d", borderRadius: 8, padding: 10, marginBottom: 12, fontSize: 12, color: "#92400e" }}>
          <AlertTriangle size={13} style={{ marginRight: 5 }} />
          Proposta sem vinculação à Programação Anual de Saúde (DigiSUS). Preencha as informações abaixo para regularizar.
        </div>
      )}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 14 }}>
        <Campo label="Exercício da PAS" valor={p.digisus_exercicio} />
        <Campo label="Situação da Vinculação" valor={p.digisus_situacao_vinculacao} />
        <Campo label="Verificado em" valor={p.digisus_verificado_em ? `${p.digisus_verificado_em} por ${p.digisus_verificado_por ?? "—"}` : null} />
        <div style={{ gridColumn: "1 / -1" }}><Campo label="Diretriz" valor={p.digisus_diretriz} /></div>
        <div style={{ gridColumn: "1 / -1" }}><Campo label="Objetivo" valor={p.digisus_objetivo} /></div>
        <div style={{ gridColumn: "1 / -1" }}><Campo label="Meta" valor={p.digisus_meta} /></div>
        <Campo label="Indicador" valor={p.digisus_indicador} />
        <Campo label="Ação Vinculada" valor={p.digisus_acao} />
        <div style={{ gridColumn: "1 / -1" }}><Campo label="Justificativa de Compatibilidade" valor={p.digisus_justificativa} /></div>
      </div>
    </div>
  );
}

function SecaoUnidades({ p }: { p: any }) {
  if (!(p.unidades ?? []).length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhuma unidade cadastrada.</div>;
  return (
    <div>
      {(p.unidades ?? []).map((u: any) => (
        <div key={u.id} style={{ padding: "10px 0", borderBottom: "1px solid #f3f4f6" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <div>
              <div style={{ fontSize: 13, fontWeight: 700 }}>{u.nome_estabelecimento}</div>
              <div style={{ fontSize: 11, color: "#6b7280" }}>CNES: {u.cnes ?? "—"} · {u.municipio ?? "—"} · {u.tipo_estabelecimento ?? "—"}</div>
              {u.objeto_destinado && <div style={{ fontSize: 12, color: "#374151", marginTop: 2 }}>{u.objeto_destinado}</div>}
            </div>
            <div style={{ textAlign: "right" as const }}>
              <div style={{ fontSize: 14, fontWeight: 800, color: "#1e3a5f" }}>{fmt(u.valor_destinado)}</div>
              {p.valor_aprovado > 0 && (
                <div style={{ fontSize: 11, color: "#6b7280" }}>
                  {((u.valor_destinado / p.valor_aprovado) * 100).toFixed(1)}%
                </div>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function SecaoNaturezas({ p }: { p: any }) {
  if (!(p.naturezas_despesa ?? []).length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhuma natureza cadastrada.</div>;
  return (
    <div style={{ overflowX: "auto" as const }}>
      <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
        <thead>
          <tr style={{ background: "#f9fafb" }}>
            {["Código", "Descrição", "Previsto", "Empenhado", "Liquidado", "Pago", "Saldo"].map(h => (
              <th key={h} style={{ padding: "6px 8px", textAlign: "left" as const, color: "#6b7280", fontWeight: 700, borderBottom: "1px solid #e5e7eb", fontSize: 11 }}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(p.naturezas_despesa ?? []).map((nd: any) => (
            <tr key={nd.id} style={{ color: "#111827" }}>
              <td style={{ padding: "6px 8px", fontFamily: "monospace", fontWeight: 700, color: "#374151" }}>{nd.codigo}</td>
              <td style={{ padding: "6px 8px", color: "#374151" }}>{nd.descricao}</td>
              <td style={{ padding: "6px 8px", textAlign: "right" as const }}>{fmt(nd.valor_previsto)}</td>
              <td style={{ padding: "6px 8px", textAlign: "right" as const }}>{fmt(nd.valor_empenhado_municipio)}</td>
              <td style={{ padding: "6px 8px", textAlign: "right" as const }}>{fmt(nd.valor_liquidado)}</td>
              <td style={{ padding: "6px 8px", textAlign: "right" as const, fontWeight: 700, color: "#059669" }}>{fmt(nd.valor_pago)}</td>
              <td style={{ padding: "6px 8px", textAlign: "right" as const, color: nd.saldo > 0 ? "#d97706" : "#059669" }}>{fmt(nd.saldo)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ── Informações internas (editáveis pelos técnicos; a sincronização não sobrescreve) ──
function SecaoInterna({ p, proposta_id }: { p: any; proposta_id: number }) {
  const qc = useQueryClient();
  const [editando, setEditando] = useState(false);
  const [form, setForm] = useState({
    modalidade: p.modalidade ?? "a_classificar",
    prioridade: p.prioridade ?? "",
    responsavel_interno: p.responsavel_interno ?? "",
    observacoes_internas: p.observacoes_internas ?? "",
  });
  const mut = useMutation({
    mutationFn: (body: typeof form) => api.put(`/api/investsus/propostas/${proposta_id}`, body).then(r => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["investsus-proposta", proposta_id] });
      qc.invalidateQueries({ queryKey: ["investsus-propostas"] });
      setEditando(false);
    },
  });
  const prioridadeLabel: Record<string, string> = { baixa: "Baixa", media: "Média", alta: "Alta" };

  if (!editando) {
    return (
      <div>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10 }}>
          <Campo label="Esfera" valor="Federal" />
          <Campo label="Modalidade" valor={p.modalidade_rotulo} />
          <Campo label="Fase de acompanhamento" valor={p.fase_rotulo} />
          <Campo label="Status oficial (fonte)" valor={p.situacao_original} />
          <Campo label="Prioridade" valor={prioridadeLabel[p.prioridade] ?? p.prioridade} />
          <Campo label="Responsável interno" valor={p.responsavel_interno} />
        </div>
        {p.observacoes_internas && (
          <div style={{ marginTop: 10, fontSize: 12, color: "#374151", whiteSpace: "pre-wrap" as const }}>
            <span style={S.label}>Observações internas</span>{p.observacoes_internas}
          </div>
        )}
        {p.modalidade === "a_classificar" && (
          <div style={{ marginTop: 10, fontSize: 12, color: "#92400e", background: "#fffbeb", borderRadius: 6, padding: "6px 10px" }}>
            A fonte oficial não informou se esta emenda é RP 6, RP 7 ou RP 8. Classifique-a para que entre nos painéis por modalidade.
          </div>
        )}
        <button style={{ ...S.btn("#1e3a5f"), marginTop: 12 }} onClick={() => setEditando(true)}>
          <Wrench size={13} /> Editar informações internas
        </button>
      </div>
    );
  }

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))", gap: 10 }}>
      <div>
        <label style={S.label}>Modalidade</label>
        <select style={S.input} value={form.modalidade} onChange={e => setForm(f => ({ ...f, modalidade: e.target.value }))}>
          {Object.entries(GRUPO_CONFIG).map(([k, cfg]) => <option key={k} value={k}>{cfg.label}</option>)}
        </select>
      </div>
      <div>
        <label style={S.label}>Prioridade</label>
        <select style={S.input} value={form.prioridade} onChange={e => setForm(f => ({ ...f, prioridade: e.target.value }))}>
          <option value="">—</option>
          <option value="baixa">Baixa</option>
          <option value="media">Média</option>
          <option value="alta">Alta</option>
        </select>
      </div>
      <div>
        <label style={S.label}>Responsável interno</label>
        <input style={S.input} value={form.responsavel_interno}
          onChange={e => setForm(f => ({ ...f, responsavel_interno: e.target.value }))} />
      </div>
      <div style={{ gridColumn: "1 / -1" }}>
        <label style={S.label}>Observações internas</label>
        <textarea style={{ ...S.input, minHeight: 70 }} value={form.observacoes_internas}
          onChange={e => setForm(f => ({ ...f, observacoes_internas: e.target.value }))} />
      </div>
      <div style={{ gridColumn: "1 / -1", display: "flex", gap: 8 }}>
        <button style={S.btn("#059669")} disabled={mut.isPending} onClick={() => mut.mutate(form)}>
          <Check size={13} /> {mut.isPending ? "Salvando…" : "Salvar"}
        </button>
        <button style={S.btn()} onClick={() => setEditando(false)}><X size={13} /> Cancelar</button>
        {mut.isError && <span style={{ fontSize: 12, color: "#dc2626", alignSelf: "center" }}>Não foi possível salvar.</span>}
      </div>
    </div>
  );
}

function RespostaDiligenciaForm({ proposta_id, parecer_id }: { proposta_id: number; parecer_id: number }) {
  const qc = useQueryClient();
  const [aberto, setAberto] = useState(false);
  const [form, setForm] = useState({ data_resposta: new Date().toISOString().slice(0, 10), resposta_texto: "" });
  const mut = useMutation({
    mutationFn: () => api.post(`/api/investsus/propostas/${proposta_id}/pareceres/${parecer_id}/resposta`, form).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["investsus-proposta", proposta_id] }); setAberto(false); },
  });
  if (!aberto) {
    return (
      <button style={{ ...S.btn("#d97706"), marginTop: 8 }} onClick={() => setAberto(true)}>
        <CheckCircle2 size={13} /> Registrar resposta à diligência
      </button>
    );
  }
  return (
    <div style={{ marginTop: 8, display: "grid", gap: 6 }}>
      <div>
        <label style={S.label}>Data da resposta (enviada no InvestSUS)</label>
        <input type="date" style={{ ...S.input, width: 180 }} value={form.data_resposta}
          onChange={e => setForm(f => ({ ...f, data_resposta: e.target.value }))} />
      </div>
      <textarea style={{ ...S.input, minHeight: 60 }} placeholder="Resumo da resposta / documentos enviados"
        value={form.resposta_texto} onChange={e => setForm(f => ({ ...f, resposta_texto: e.target.value }))} />
      <div style={{ display: "flex", gap: 8 }}>
        <button style={S.btn("#059669")} disabled={mut.isPending || !form.data_resposta} onClick={() => mut.mutate()}>
          <Check size={13} /> {mut.isPending ? "Salvando…" : "Salvar resposta"}
        </button>
        <button style={S.btn()} onClick={() => setAberto(false)}><X size={13} /> Cancelar</button>
      </div>
      <div style={{ fontSize: 11, color: "#6b7280" }}>
        Registro interno: o status oficial muda quando o Ministério da Saúde registrar a reanálise.
      </div>
    </div>
  );
}

function SecaoPareceres({ p, proposta_id }: { p: any; proposta_id: number }) {
  if (!(p.pareceres ?? []).length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhum parecer registrado.</div>;
  return (
    <div>
      {[...(p.pareceres ?? [])].sort((a: any, b: any) => (a.data_parecer ?? "").localeCompare(b.data_parecer ?? "")).map((pa: any) => {
        const res_cor = pa.resultado === "favoravel" ? "#059669" : pa.resultado === "diligencia" ? "#d97706" : pa.resultado === "desfavoravel" ? "#dc2626" : "#6b7280";
        const res_label = { favoravel: "Favorável", desfavoravel: "Desfavorável", diligencia: "Diligência", pendente: "Pendente" }[pa.resultado] ?? pa.resultado;
        return (
          <div key={pa.id} style={{ padding: "10px 12px", borderRadius: 8, border: `1px solid ${res_cor}30`, background: `${res_cor}08`, marginBottom: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 4 }}>
              <div>
                <span style={{ fontSize: 11, fontWeight: 700, color: res_cor }}>{res_label.toUpperCase()}</span>
                {pa.eh_diligencia && <span style={{ fontSize: 10, background: "#fef3c7", color: "#92400e", borderRadius: 4, padding: "1px 5px", marginLeft: 6, fontWeight: 700 }}>DILIGÊNCIA</span>}
                <span style={{ fontSize: 11, color: "#9ca3af", marginLeft: 8 }}>{pa.sigla_area ?? pa.area_responsavel}</span>
              </div>
              <div style={{ fontSize: 11, color: "#9ca3af" }}>{pa.data_parecer}</div>
            </div>
            {pa.texto && <div style={{ fontSize: 12, color: "#374151" }}>{pa.texto}</div>}
            {pa.prazo_resposta && <div style={{ fontSize: 11, color: "#9ca3af", marginTop: 4 }}>Prazo resposta: {pa.prazo_resposta}</div>}
            {pa.eh_diligencia && pa.data_resposta && (
              <div style={{ fontSize: 11, color: "#059669", marginTop: 4 }}>
                Respondida em {pa.data_resposta}{pa.respondido_por ? ` por ${pa.respondido_por}` : ""}
                {pa.resposta_texto ? ` — ${pa.resposta_texto}` : ""}
              </div>
            )}
            {pa.eh_diligencia && !pa.data_resposta && <RespostaDiligenciaForm proposta_id={proposta_id} parecer_id={pa.id} />}
          </div>
        );
      })}
    </div>
  );
}

function SecaoPagamentos({ p }: { p: any }) {
  if (!(p.pagamentos ?? []).length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhum pagamento registrado.</div>;
  return (
    <div>
      {(p.pagamentos ?? []).map((pg: any) => (
        <div key={pg.id} style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid #f3f4f6", fontSize: 12 }}>
          <div>
            <span style={{ fontWeight: 700 }}>{pg.ordem_bancaria ?? "OB não informada"}</span>
            {pg.parcela && <span style={{ color: "#6b7280", marginLeft: 6 }}>Parcela {pg.parcela}</span>}
            <div style={{ color: "#6b7280" }}>
              {pg.data_pagamento}
              {pg.numero_processo && <> · Processo {pg.numero_processo}</>}
            </div>
          </div>
          <div style={{ fontWeight: 800, color: "#059669", fontSize: 14 }}>{fmt(pg.valor)}</div>
        </div>
      ))}
      <div style={{ display: "flex", justifyContent: "flex-end", marginTop: 8, paddingTop: 8, borderTop: "2px solid #e5e7eb" }}>
        <span style={{ fontWeight: 800, fontSize: 14 }}>Total: {fmt((p.pagamentos ?? []).reduce((a: number, x: any) => a + x.valor, 0))}</span>
      </div>
    </div>
  );
}

function SecaoAlertas({ p, proposta_id }: { p: any; proposta_id: number }) {
  const qc = useQueryClient();
  const resolver = useMutation({
    mutationFn: (id: number) => api.post(`/api/investsus/alertas/${id}/resolver`, {}).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investsus-proposta", proposta_id] }),
  });

  const alertas = (p.alertas ?? []).filter((a: any) => !a.resolvido);
  if (!alertas.length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhum alerta aberto.</div>;

  return (
    <div>
      {alertas.map((al: any) => {
        const nivel = NIVEL_ALERTA[al.nivel] ?? NIVEL_ALERTA.atencao;
        return (
          <div key={al.id} style={{ borderLeft: `4px solid ${nivel.cor}`, background: `${nivel.cor}10`, borderRadius: 6, padding: "10px 12px", marginBottom: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
                  <NivelBadge nivel={al.nivel} />
                  <span style={{ fontSize: 13, fontWeight: 700, color: "#111827" }}>{al.titulo}</span>
                </div>
                {al.descricao && <div style={{ fontSize: 12, color: "#374151" }}>{al.descricao}</div>}
                {al.providencia && <div style={{ fontSize: 11, color: "#6b7280", marginTop: 4 }}>Providência: {al.providencia}</div>}
                {al.prazo && <div style={{ fontSize: 11, color: "#9ca3af" }}>Prazo: {al.prazo}</div>}
              </div>
              <button style={{ ...S.btn("#059669"), fontSize: 11, padding: "4px 8px", flexShrink: 0 }} onClick={() => resolver.mutate(al.id)}>
                <Check size={11} /> Resolver
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}

function SecaoHistorico({ p }: { p: any }) {
  if (!(p.historico ?? []).length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Sem histórico.</div>;
  return (
    <div style={{ position: "relative" as const }}>
      {[...(p.historico ?? [])].reverse().map((h: any, i: number) => (
        <div key={h.id} style={{ display: "flex", gap: 12, marginBottom: 12 }}>
          <div style={{ display: "flex", flexDirection: "column" as const, alignItems: "center" }}>
            <div style={{ width: 10, height: 10, borderRadius: "50%", background: i === 0 ? "#059669" : "#d1d5db", flexShrink: 0, marginTop: 3 }} />
            {i < (p.historico ?? []).length - 1 && <div style={{ width: 2, flex: 1, background: "#e5e7eb", marginTop: 3 }} />}
          </div>
          <div style={{ flex: 1, paddingBottom: 8 }}>
            <div style={{ fontSize: 12, fontWeight: 700, color: "#111827" }}>{h.situacao_nova}</div>
            {h.situacao_anterior && <div style={{ fontSize: 11, color: "#9ca3af" }}>De: {h.situacao_anterior}</div>}
            {h.observacao && <div style={{ fontSize: 11, color: "#374151", marginTop: 2 }}>{h.observacao}</div>}
            <div style={{ fontSize: 10, color: "#9ca3af", marginTop: 2 }}>
              {h.data_evento?.substring(0, 10)} · {h.usuario ?? "sistema"} · {h.origem}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

function SecaoAtualizacoes({ p }: { p: any }) {
  if (!(p.atualizacoes ?? []).length) return <div style={{ color: "#9ca3af", fontSize: 13 }}>Nenhuma atualização manual registrada.</div>;
  return (
    <div>
      {(p.atualizacoes ?? []).map((at: any) => (
        <div key={at.id} style={{ padding: "10px 0", borderBottom: "1px solid #f3f4f6" }}>
          <div style={{ display: "flex", justifyContent: "space-between" }}>
            <div>
              <div style={{ fontSize: 12, fontWeight: 700 }}>Consulta em {at.data_consulta}</div>
              {at.situacao_encontrada && <div style={{ fontSize: 12, color: "#374151", marginTop: 2 }}>Situação: {at.situacao_encontrada}</div>}
              {at.situacao_anterior && <div style={{ fontSize: 11, color: "#9ca3af" }}>Anterior: {at.situacao_anterior}</div>}
              {at.observacoes && <div style={{ fontSize: 12, color: "#6b7280", marginTop: 2 }}>{at.observacoes}</div>}
            </div>
            <div style={{ fontSize: 11, color: "#64748b", textAlign: "right" as const }}>
              <div>{at.responsavel}</div>
              <div>{at.origem}</div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

// ── Alertas globais ───────────────────────────────────────────────────────────
function AlertasGlobais({ municipio_id }: { municipio_id: number }) {
  const { data = [], isLoading } = useQuery({
    queryKey: ["investsus-alertas", municipio_id],
    queryFn: () => api.get(`/api/investsus/alertas?municipio_id=${municipio_id}&apenas_abertos=true`).then(r => r.data),
  });
  const qc = useQueryClient();
  const resolver = useMutation({
    mutationFn: (id: number) => api.post(`/api/investsus/alertas/${id}/resolver`, {}).then(r => r.data),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["investsus-alertas"] }),
  });

  if (isLoading) return <div style={{ padding: 20, textAlign: "center", color: "#9ca3af" }}>Carregando alertas...</div>;
  if (!data.length) return (
    <div style={{ ...S.card, textAlign: "center", padding: 40 }}>
      <CheckCircle2 size={32} color="#059669" style={{ marginBottom: 10 }} />
      <div style={{ color: "#059669", fontWeight: 700 }}>Nenhum alerta aberto</div>
    </div>
  );

  const ordenados = [...data].sort((a: any, b: any) => {
    const ordem = { critico: 0, urgente: 1, atencao: 2, informativo: 3 };
    return (ordem[a.nivel as keyof typeof ordem] ?? 3) - (ordem[b.nivel as keyof typeof ordem] ?? 3);
  });

  return (
    <div>
      <div style={{ fontSize: 13, color: "#6b7280", marginBottom: 12 }}>{data.length} alerta{data.length !== 1 ? "s" : ""} aberto{data.length !== 1 ? "s" : ""}</div>
      {ordenados.map((al: any) => {
        const nivel = NIVEL_ALERTA[al.nivel] ?? NIVEL_ALERTA.atencao;
        return (
          <div key={al.id} style={{ ...S.card, borderLeft: `4px solid ${nivel.cor}`, background: `${nivel.cor}08`, marginBottom: 8 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 4 }}>
                  <NivelBadge nivel={al.nivel} />
                  <span style={{ fontSize: 13, fontWeight: 700 }}>{al.titulo}</span>
                </div>
                {al.descricao && <div style={{ fontSize: 12, color: "#374151", marginBottom: 4 }}>{al.descricao}</div>}
                {al.providencia && <div style={{ fontSize: 12, color: "#6b7280" }}>Providência: {al.providencia}</div>}
                {al.prazo && <div style={{ fontSize: 11, color: "#9ca3af", marginTop: 2 }}>Prazo: {al.prazo}</div>}
              </div>
              <button style={{ ...S.btn("#059669"), fontSize: 11, padding: "5px 10px", flexShrink: 0 }} onClick={() => resolver.mutate(al.id)}>
                <Check size={11} /> Resolver
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ── Importação Assistida ──────────────────────────────────────────────────────
function ImportacaoAssistida({ municipio_id }: { municipio_id: number }) {
  const [etapa, setEtapa] = useState<"upload" | "preview" | "confirmar" | "resultado">("upload");
  const [preview, setPreview] = useState<any[]>([]);
  const [selecionados, setSelecionados] = useState<Set<number>>(new Set());
  const [resultado, setResultado] = useState<any>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const qc = useQueryClient();

  const processarArquivo = async (file: File) => {
    const texto = await file.text();
    const linhas = texto.split("\n").filter(l => l.trim());
    if (!linhas.length) return;

    const sep = linhas[0].includes(";") ? ";" : ",";
    const headers = linhas[0].split(sep).map(h => h.replace(/"/g, "").trim());
    const rows = linhas.slice(1).map(linha => {
      const valores = linha.split(sep).map(v => v.replace(/"/g, "").trim());
      return Object.fromEntries(headers.map((h, i) => [h, valores[i] ?? ""]));
    });

    const resp = await api.post("/api/investsus/importar/preview", rows).then(r => r.data);
    setPreview(resp.preview ?? []);
    setSelecionados(new Set(resp.preview.filter((r: any) => !r.ja_existe).map((_: any, i: number) => i)));
    setEtapa("preview");
  };

  const confirmarImportacao = async () => {
    const rows = preview
      .filter((_, i) => selecionados.has(i))
      .map(r => ({ ...r._row_original, sobrescrever: r.ja_existe }));

    const resp = await api.post("/api/investsus/importar/confirmar", rows).then(r => r.data);
    setResultado(resp);
    setEtapa("resultado");
    qc.invalidateQueries({ queryKey: ["investsus"] });
  };

  return (
    <div>
      {etapa === "upload" && (
        <div style={{ ...S.card, textAlign: "center", padding: 40 }}>
          <Upload size={40} color="#1e3a5f" style={{ marginBottom: 12 }} />
          <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 8 }}>Importação Assistida</div>
          <div style={{ fontSize: 13, color: "#6b7280", marginBottom: 20, maxWidth: 500, margin: "0 auto 20px" }}>
            Importe dados do InvestSUS via arquivo CSV ou XLSX. O sistema apresentará um preview com validações antes de confirmar.
          </div>
          <div style={{ fontSize: 12, color: "#9ca3af", marginBottom: 16 }}>
            Colunas aceitas: numero_proposta, objeto, valor_indicado, valor_aprovado, valor_empenhado, valor_pago, situacao_original, entidade_nome, exercicio, numero_emenda
          </div>
          <input ref={fileRef} type="file" accept=".csv,.txt" style={{ display: "none" }}
            onChange={e => e.target.files?.[0] && processarArquivo(e.target.files[0])} />
          <button style={S.btn("#1e3a5f")} onClick={() => fileRef.current?.click()}>
            <Upload size={14} /> Selecionar arquivo CSV
          </button>
        </div>
      )}

      {etapa === "preview" && (
        <div>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
            <div style={{ fontWeight: 700 }}>Preview — {preview.length} linha{preview.length !== 1 ? "s" : ""}</div>
            <div style={{ display: "flex", gap: 8 }}>
              <button style={S.btn()} onClick={() => setEtapa("upload")}><X size={12} /> Cancelar</button>
              <button style={S.btn("#059669")} onClick={confirmarImportacao} disabled={selecionados.size === 0}>
                <Check size={12} /> Importar {selecionados.size} selecionado{selecionados.size !== 1 ? "s" : ""}
              </button>
            </div>
          </div>
          <div style={{ overflowX: "auto" as const }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ background: "#f9fafb" }}>
                  <th style={{ padding: "6px 8px", width: 36 }}>
                    <input type="checkbox" checked={selecionados.size === preview.length}
                      onChange={e => setSelecionados(e.target.checked ? new Set(preview.map((_, i) => i)) : new Set())} />
                  </th>
                  {["Nº Proposta", "Objeto", "Valor", "Situação", "Status"].map(h => (
                    <th key={h} style={{ padding: "6px 8px", textAlign: "left" as const, fontSize: 11, color: "#6b7280", fontWeight: 700 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.map((r, i) => (
                  <tr key={i} style={{ background: r.ja_existe ? "#fffbeb" : "#fff" }}>
                    <td style={{ padding: "5px 8px" }}>
                      <input type="checkbox" checked={selecionados.has(i)}
                        onChange={e => setSelecionados(prev => {
                          const s = new Set(prev);
                          e.target.checked ? s.add(i) : s.delete(i);
                          return s;
                        })} />
                    </td>
                    <td style={{ padding: "5px 8px", fontFamily: "monospace", fontWeight: 700, color: "#374151" }}>{r.numero_proposta}</td>
                    <td style={{ padding: "5px 8px", color: "#6b7280", maxWidth: 200, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" as const }}>{r.objeto}</td>
                    <td style={{ padding: "5px 8px", textAlign: "right" as const }}>{fmt(r.valor_indicado)}</td>
                    <td style={{ padding: "5px 8px", color: "#6b7280" }}>{r.situacao_original}</td>
                    <td style={{ padding: "5px 8px" }}>
                      {r.ja_existe ? <span style={{ background: "#fef3c7", color: "#92400e", borderRadius: 4, padding: "1px 6px", fontSize: 10, fontWeight: 700 }}>JÁ EXISTE</span>
                        : <span style={{ background: "#d1fae5", color: "#065f46", borderRadius: 4, padding: "1px 6px", fontSize: 10, fontWeight: 700 }}>NOVO</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {etapa === "resultado" && resultado && (
        <div style={{ ...S.card, textAlign: "center", padding: 40 }}>
          <CheckCircle2 size={40} color="#059669" style={{ marginBottom: 12 }} />
          <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 12 }}>Importação Concluída</div>
          <div style={{ display: "flex", gap: 20, justifyContent: "center", marginBottom: 16 }}>
            <div>
              <div style={{ fontSize: 24, fontWeight: 800, color: "#059669" }}>{resultado.criados}</div>
              <div style={{ fontSize: 12, color: "#6b7280" }}>Criados</div>
            </div>
            <div>
              <div style={{ fontSize: 24, fontWeight: 800, color: "#0284c7" }}>{resultado.atualizados}</div>
              <div style={{ fontSize: 12, color: "#6b7280" }}>Atualizados</div>
            </div>
            <div>
              <div style={{ fontSize: 24, fontWeight: 800, color: "#dc2626" }}>{resultado.erros?.length ?? 0}</div>
              <div style={{ fontSize: 12, color: "#6b7280" }}>Erros</div>
            </div>
          </div>
          {(resultado.erros ?? []).length > 0 && (
            <div style={{ background: "#fef2f2", borderRadius: 8, padding: 10, marginBottom: 16, textAlign: "left" as const }}>
              {resultado.erros.map((e: any, i: number) => (
                <div key={i} style={{ fontSize: 12, color: "#dc2626" }}>{e.numero}: {e.erro}</div>
              ))}
            </div>
          )}
          <button style={S.btn("#1e3a5f")} onClick={() => setEtapa("upload")}>Nova Importação</button>
        </div>
      )}
    </div>
  );
}

// ── Relatório de Acompanhamento ───────────────────────────────────────────────
// Mesmo modelo do "RELATÓRIO — INVESTSUS": cards por modalidade e, por modalidade, a tabela
// Nº Proposta | Parlamentar / Autoria | Partido/UF | Objeto / Programa | Situação | Valor Global | Repassado | Ano.
// O que não tem fonte vem do backend como "Dados não disponíveis" (nunca zero inventado).
const SEM_DADO = "Dados não disponíveis";

function RelatorioAcompanhamento({ municipio_id, tipoRecurso }: { municipio_id: number; tipoRecurso: string }) {
  const [exercicio, setExercicio] = useState<string>("");
  const [situacaoFiltro, setSituacaoFiltro] = useState<string>("");
  const [baixando, setBaixando] = useState<string>("");
  const [erroExport, setErroExport] = useState<string>("");

  const filtrosQS = () => {
    const params = new URLSearchParams();
    if (exercicio) params.set("exercicio", exercicio);
    if (situacaoFiltro) params.set("situacao", situacaoFiltro);
    if (tipoRecurso) params.set("tipo_recurso", tipoRecurso);
    return params;
  };

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["investsus-relatorio", municipio_id, exercicio, situacaoFiltro, tipoRecurso],
    queryFn: () => api.get(`/api/investsus/relatorio?${filtrosQS()}`).then(r => r.data),
    enabled: false, // só busca ao clicar
  });

  const exportar = async (formato: "pdf" | "xlsx") => {
    setBaixando(formato); setErroExport("");
    try {
      const qs = filtrosQS(); qs.set("formato", formato);
      await baixar(`/api/investsus/relatorio/exportar?${qs}`,
        `investsus_acompanhamento_${exercicio || "todos"}_${new Date().toISOString().slice(0, 10)}.${formato}`);
    } catch (e: any) {
      setErroExport(e?.response?.data?.detail ?? "Não foi possível gerar o arquivo.");
    } finally { setBaixando(""); }
  };

  const exportarCSV = () => {
    if (!data?.linhas?.length) return;
    const cols = [
      "numero_proposta", "autoria", "partido_uf", "objeto_programa", "tipo", "tipo_origem", "tipo_oficial", "situacao_rotulo", "situacao_original",
      "valor_global", "valor_repassado", "perc_repassado", "exercicio",
      "modalidade", "fase", "numero_emenda", "esfera", "programa", "componente", "tipo_financiamento",
      "entidade", "cnpj", "valor_indicado", "valor_aprovado", "valor_empenhado", "valor_pago", "valor_executado",
      "saldo_bancario", "perc_fisico", "perc_financeiro", "portaria_numero", "empenho_numero", "prazo_vigencia",
      "ultima_consulta", "total_pareceres", "alertas_abertos", "responsavel_interno", "prioridade",
    ];
    const header = cols.join(";");
    const rows = data.linhas.map((r: any) =>
      cols.map(c => {
        const v = r[c];
        const t = v === null || v === undefined || v === "" ? SEM_DADO : String(v);
        return t.includes(";") || t.includes('"') ? `"${t.replace(/"/g, '""')}"` : t;
      }).join(";")
    );
    const csv = [header, ...rows].join("\n");
    const blob = new Blob(["﻿" + csv], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `investsus_relatorio_${exercicio || "todos"}_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const fmtValor = (v: number | null | undefined) => (v === null || v === undefined ? SEM_DADO : fmt(v));
  const semFonte = (t: string) => t === SEM_DADO || t === "Não se aplica";
  const linhasDe = (mod: string) => (data?.linhas ?? []).filter((l: any) => l.modalidade_chave === mod);

  return (
    <div>
      {/* Filtros */}
      <div style={{ ...S.card }}>
        <div style={S.title}>Relatório de Acompanhamento InvestSUS</div>
        <div style={{ display: "flex", gap: 10, marginBottom: 4, flexWrap: "wrap" as const }}>
          <div>
            <label style={S.label}>Exercício</label>
            <input type="number" style={{ ...S.input, width: 100 }} value={exercicio} placeholder="Todos"
              onChange={e => setExercicio(e.target.value)} />
          </div>
          <div>
            <label style={S.label}>Situação</label>
            <select style={{ ...S.input, width: 220 }} value={situacaoFiltro} onChange={e => setSituacaoFiltro(e.target.value)}>
              <option value="">Todas</option>
              {Object.entries(SITUACAO_MAP).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
            </select>
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 8, flexWrap: "wrap" as const }}>
            <button style={S.btn("#1e3a5f")} onClick={() => refetch()}>
              <Search size={12} /> Gerar Relatório
            </button>
            {data && (
              <>
                <button style={S.btn("#1e3a5f")} disabled={!!baixando} onClick={() => exportar("pdf")}>
                  <FileText size={12} /> {baixando === "pdf" ? "Gerando…" : "PDF"}
                </button>
                <button style={S.btn("#059669")} disabled={!!baixando} onClick={() => exportar("xlsx")}>
                  <Download size={12} /> {baixando === "xlsx" ? "Gerando…" : "Excel"}
                </button>
              </>
            )}
            {data?.linhas?.length > 0 && (
              <button style={S.btn("#475569")} onClick={exportarCSV}>
                <Download size={12} /> Exportar CSV
              </button>
            )}
          </div>
        </div>
        {erroExport && <div style={{ color: "#b91c1c", fontSize: 12, marginTop: 6 }}>{erroExport}</div>}
      </div>

      {isLoading && <div style={{ textAlign: "center", padding: 40, color: "#6b7280" }}>Gerando relatório...</div>}
      {isError && <div style={{ ...S.card, color: "#b91c1c" }}>{SEM_DADO}: não foi possível consultar as propostas.</div>}

      {data && (
        <>
          <div style={{ background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 8, padding: "10px 14px",
            fontSize: 12, color: "#1e3a8a", marginBottom: 12 }}>
            <strong>Escopo federal.</strong> São acompanhadas emendas parlamentares federais RP 6, RP 7 e RP 8 e
            Recursos de Programa do Ministério da Saúde (InvestSUS). Emendas estaduais não são captadas nesta etapa.
          </div>

          {/* Cards por modalidade — como no modelo */}
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))", gap: 10, marginBottom: 14 }}>
            {(data.grupos ?? []).map((g: any) => {
              const cfg = GRUPO_CONFIG[g.modalidade] ?? GRUPO_CONFIG.a_classificar;
              return (
                <div key={g.modalidade} style={{ background: cfg.bg, borderRadius: 8, padding: "12px 14px", borderLeft: `3px solid ${cfg.cor}` }}>
                  <div style={{ fontSize: 10, color: cfg.cor, fontWeight: 700, marginBottom: 4 }}>{cfg.icone} {cfg.label.toUpperCase()}</div>
                  <div style={{ fontSize: 16, fontWeight: 800, color: "#111827" }}>{g.qtd}</div>
                  <div style={{ fontSize: 11, color: "#6b7280" }}>proposta{g.qtd === 1 ? "" : "s"}</div>
                  <div style={{ fontSize: 12, fontWeight: 700, color: cfg.cor, marginTop: 4 }}>{fmt(g.valor_global)}</div>
                </div>
              );
            })}
          </div>

          {/* Uma tabela por modalidade */}
          {(data.grupos ?? []).map((g: any) => {
            const cfg = GRUPO_CONFIG[g.modalidade] ?? GRUPO_CONFIG.a_classificar;
            const linhas = linhasDe(g.modalidade);
            if (!linhas.length) {
              return (
                <div key={g.modalidade} style={{ border: `1px solid ${cfg.cor}33`, borderRadius: 8, padding: "18px 16px",
                  color: "#6b7280", fontSize: 12, textAlign: "center" as const, marginBottom: 10, background: "#fff" }}>
                  <span style={{ color: cfg.cor, fontWeight: 700 }}>{cfg.label}:</span> Nenhuma proposta encontrada nesta modalidade.
                </div>
              );
            }
            return (
              <div key={g.modalidade} style={{ border: `1px solid ${cfg.cor}55`, borderRadius: 8, overflow: "hidden", marginBottom: 12, background: "#fff" }}>
                <div style={{ background: cfg.bg, padding: "10px 14px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span style={{ fontWeight: 700, color: cfg.cor, fontSize: 13 }}>{cfg.icone} {cfg.label}
                    <span style={{ background: cfg.cor, color: "#fff", borderRadius: 10, padding: "1px 8px", fontSize: 11, marginLeft: 8 }}>
                      {g.qtd} proposta{g.qtd === 1 ? "" : "s"}
                    </span>
                  </span>
                  <span style={{ fontWeight: 700, color: cfg.cor, fontSize: 13 }}>{fmt(g.valor_global)}</span>
                </div>
                <div style={{ overflowX: "auto" as const }}>
                  <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12, color: "#111827" }}>
                    <thead>
                      <tr style={{ background: "#f1f5f9" }}>
                        {["Nº Proposta", "Parlamentar / Autoria", "Partido/UF", "Objeto / Programa", "Tipo", "Situação"].map(h =>
                          <th key={h} style={TH}>{h}</th>)}
                        <th style={{ ...TH, textAlign: "right" as const }}>Valor Global</th>
                        <th style={{ ...TH, textAlign: "right" as const }}>Repassado</th>
                        <th style={{ ...TH, textAlign: "center" as const }}>Ano</th>
                      </tr>
                    </thead>
                    <tbody>
                      {linhas.map((r: any, i: number) => (
                        <tr key={r.id ?? i} style={{ background: i % 2 === 0 ? "#fff" : "#fafafa" }}>
                          <td style={TD}>
                            <span style={{ fontFamily: "monospace", fontSize: 11, background: "#f3f4f6", borderRadius: 3,
                              padding: "1px 6px", fontWeight: 700, whiteSpace: "nowrap" as const, color: "#111827" }}>
                              {r.numero_proposta || SEM_DADO}
                            </span>
                          </td>
                          <td style={{ ...TD, color: semFonte(r.autoria) ? "#6b7280" : "#111827", fontWeight: semFonte(r.autoria) ? 400 : 600 }}>{r.autoria}</td>
                          <td style={{ ...TD, color: "#4b5563", whiteSpace: "nowrap" as const }}>{r.partido_uf}</td>
                          <td style={{ ...TD, color: semFonte(r.objeto_programa) ? "#6b7280" : "#374151", maxWidth: 300 }}>{r.objeto_programa}</td>
                          <td style={{ ...TD, whiteSpace: "nowrap" as const }} title={r.tipo_oficial ? `Tipo oficial no InvestSUS: ${r.tipo_oficial}` : undefined}>
                            {r.tipo === SEM_DADO
                              ? <span style={{ color: "#6b7280" }}>{r.tipo}</span>
                              : <span style={{ background: "#eef2ff", color: "#3730a3", borderRadius: 4, padding: "2px 7px", fontWeight: 700, fontSize: 11 }}>{r.tipo}</span>}
                            {r.tipo_origem && <div style={{ fontSize: 10, color: "#4b5563", marginTop: 2 }}>{r.tipo_origem}</div>}
                          </td>
                          <td style={TD}>
                            <SituacaoBadge situacao={r.situacao_normalizada ?? ""} />
                            {r.situacao_original && (
                              <div style={{ fontSize: 10, color: "#4b5563", marginTop: 2 }} title="Status oficial na fonte">
                                Oficial: {r.situacao_original}
                              </div>
                            )}
                          </td>
                          <td style={{ ...TD, textAlign: "right" as const, fontWeight: 700, whiteSpace: "nowrap" as const, color: "#111827" }}>
                            {fmtValor(r.valor_global)}
                          </td>
                          <td style={{ ...TD, textAlign: "right" as const, whiteSpace: "nowrap" as const, color: "#374151" }}>
                            {fmtValor(r.valor_repassado)}
                            <div style={{ fontSize: 10, color: "#6b7280" }}>
                              {r.perc_repassado === null || r.perc_repassado === undefined ? "" : `${Math.round(r.perc_repassado)}%`}
                            </div>
                          </td>
                          <td style={{ ...TD, textAlign: "center" as const, color: "#374151" }}>{r.exercicio ?? SEM_DADO}</td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot>
                      <tr style={{ background: "#f1f5f9", fontWeight: 700, color: "#111827" }}>
                        <td style={TD} colSpan={6}>Total {g.curto} — {cfg.label}</td>
                        <td style={{ ...TD, textAlign: "right" as const }}>{fmt(g.valor_global)}</td>
                        <td style={{ ...TD, textAlign: "right" as const }}>{fmtValor(g.valor_repassado)}</td>
                        <td style={TD} />
                      </tr>
                    </tfoot>
                  </table>
                </div>
              </div>
            );
          })}

          {data.linhas.length > 0 && (
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 24, background: "#1e3a5f", color: "#fff",
              borderRadius: 8, padding: "10px 14px", fontSize: 13, fontWeight: 700 }}>
              <span>{data.totais.total_propostas} proposta{data.totais.total_propostas === 1 ? "" : "s"}</span>
              <span>Valor global: {fmt(data.totais.total_global)}</span>
              <span>Repassado: {fmt(data.totais.total_repassado)}</span>
            </div>
          )}
        </>
      )}
    </div>
  );
}

// ── Painel Portal InvestSUS (dados do snapshot capturado via bookmarklet) ──────
function PainelPortalInvestSUS({ municipio_id }: { municipio_id: number }) {
  const { data: snap, isLoading, error } = useQuery({
    queryKey: ["investsus-snapshot", municipio_id],
    queryFn: () => api.get("/api/investsus/snapshot").then(r => r.data),
    retry: 1,
  });

  if (isLoading) return <div style={{ padding: 40, textAlign: "center", color: "#9ca3af" }}>Carregando...</div>;

  if (!snap || error) {
    return (
      <div style={{ ...S.card, borderLeft: "4px solid #0284c7", background: "#eff6ff" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
          <Activity size={18} color="#0284c7" />
          <span style={{ fontWeight: 700, color: "#1e40af" }}>Nenhum snapshot capturado ainda</span>
        </div>
        <p style={{ fontSize: 13, color: "#1e3a8a", lineHeight: 1.6 }}>
          Use o <strong>Bookmarklet do InvestSUS</strong>, disponível no botão <strong>Sincronizar</strong>
          no cabeçalho, para capturar os dados diretamente do portal, enquanto você está logado em
          investsus.saude.gov.br.
        </p>
      </div>
    );
  }

  const d = snap.dados ?? {};
  const capturado = snap.capturado_em ? snap.capturado_em.slice(0, 19).replace("T", " ") + " UTC" : "";

  const kpis = [
    { label: "Saldo em Conta",       valor: d.saldo_conta,      cor: "#059669", icone: <DollarSign size={18} /> },
    { label: "Total a Receber",      valor: d.total_a_receber,  cor: "#0284c7", icone: <TrendingUp size={18} /> },
    { label: "Repasses no Exercício",valor: d.repasses_exercicio,cor: "#7c3aed", icone: <BarChart3 size={18} /> },
    { label: "Execução",             valor: d.execucao_pct != null ? fmtPct(d.execucao_pct) : "—",  cor: "#d97706", icone: <Activity size={18} /> },
  ];

  const fmtV = (v: any) => (typeof v === "number" ? fmt(v) : (v ?? "—"));

  const blocos: { nome: string; transferido: number; executado: number }[] = d.blocos ?? [];
  const CORES_BLOCOS = ["#1e3a5f", "#0284c7", "#059669", "#7c3aed", "#d97706", "#dc2626"];

  const rps: { rp: string; valor: number }[] = d.repasses_por_categoria ?? [];

  const siops: { fonte: string; total: number; executado: number; pct?: number }[] = d.siops ?? [];
  const siopsCorMap: Record<string,string> = {
    "Municipal": "#059669",
    "Estadual":  "#0284c7",
    "Federal":   "#7c3aed",
    "Consolidado":"#d97706",
  };

  const execGeralPct = d.execucao_geral_pct ?? 0;
  const donutData = [
    { name: "Executado", value: execGeralPct, fill: "#059669" },
    { name: "A executar", value: Math.max(0, 100 - execGeralPct), fill: "#e5e7eb" },
  ];

  return (
    <div>
      {/* Cabeçalho de snapshot */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12, background: "#f8fafc", border: "1px solid #e2e8f0", borderRadius: 8, padding: "8px 14px" }}>
        <span style={{ fontSize: 12, color: "#64748b" }}>
          <strong>Dados do portal InvestSUS</strong> — capturado em {capturado}
        </span>
        <span style={{ fontSize: 11, color: "#94a3b8" }}>Origem: {snap.origem}</span>
      </div>

      {/* KPI cards */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10, marginBottom: 14 }}>
        {kpis.map(k => (
          <div key={k.label} style={{ background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: "14px 16px", borderTop: `3px solid ${k.cor}` }}>
            <div style={{ display: "flex", alignItems: "center", gap: 6, marginBottom: 6, color: k.cor }}>
              {k.icone}
              <span style={{ fontSize: 11, fontWeight: 600 }}>{k.label}</span>
            </div>
            <div style={{ fontSize: 20, fontWeight: 800, color: k.cor }}>{fmtV(k.valor)}</div>
          </div>
        ))}
      </div>

      {/* Execução Geral + Blocos */}
      <div style={{ display: "grid", gridTemplateColumns: "220px 1fr", gap: 12, marginBottom: 14 }}>
        {/* Donut */}
        <div style={S.card}>
          <div style={{ ...S.title, textAlign: "center" as const }}>Execução Geral</div>
          <div style={{ position: "relative", width: "100%", height: 160 }}>
            <ResponsiveContainer width="100%" height={160}>
              <PieChart>
                <Pie data={donutData} cx="50%" cy="50%" innerRadius={50} outerRadius={72} dataKey="value" startAngle={90} endAngle={-270} strokeWidth={0}>
                  {donutData.map((entry, i) => <Cell key={i} fill={entry.fill} />)}
                </Pie>
              </PieChart>
            </ResponsiveContainer>
            <div style={{ position: "absolute", top: "50%", left: "50%", transform: "translate(-50%,-50%)", textAlign: "center" as const }}>
              <div style={{ fontSize: 22, fontWeight: 800, color: "#059669" }}>{fmtPct(execGeralPct)}</div>
              <div style={{ fontSize: 10, color: "#6b7280" }}>executado</div>
            </div>
          </div>
        </div>

        {/* Blocos */}
        <div style={S.card}>
          <div style={S.title}>Transferido × Executado por Bloco de Financiamento</div>
          {blocos.length === 0 ? (
            <div style={{ fontSize: 12, color: "#9ca3af", padding: 20, textAlign: "center" as const }}>
              Nenhum dado de bloco disponível — capture via bookmarklet.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={140}>
              <BarChart data={blocos} layout="vertical" margin={{ left: 0, right: 20, top: 0, bottom: 0 }}>
                <XAxis type="number" tickFormatter={v => `R$${(v/1e6).toFixed(1)}M`} tick={{ fontSize: 10 }} />
                <YAxis type="category" dataKey="nome" width={160} tick={{ fontSize: 10 }} />
                <Tooltip formatter={(v: any) => fmt(v)} />
                <Bar dataKey="transferido" name="Transferido" fill="#0284c7" radius={[0,4,4,0]} />
                <Bar dataKey="executado"   name="Executado"   fill="#059669" radius={[0,4,4,0]} />
                <Legend iconSize={10} wrapperStyle={{ fontSize: 11 }} />
              </BarChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Repasses por Categoria + SIOPS */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12, marginBottom: 14 }}>
        {/* Repasses por RP */}
        <div style={S.card}>
          <div style={S.title}>Repasses por Categoria (RP)</div>
          {rps.length === 0 ? (
            <div style={{ fontSize: 12, color: "#9ca3af", textAlign: "center" as const, padding: 20 }}>Capture via bookmarklet</div>
          ) : (
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ background: "#f9fafb" }}>
                  <th style={{ textAlign: "left", padding: "5px 8px", color: "#374151" }}>RP</th>
                  <th style={{ textAlign: "right", padding: "5px 8px", color: "#374151" }}>Valor</th>
                  <th style={{ width: 80, padding: "5px 8px" }}></th>
                </tr>
              </thead>
              <tbody>
                {rps.map((r, i) => {
                  const total = rps.reduce((s, x) => s + (x.valor || 0), 0);
                  const pct = total > 0 ? (r.valor / total) * 100 : 0;
                  return (
                    <tr key={i} style={{ borderTop: "1px solid #f3f4f6" }} title={rpTooltip(r.rp)}>
                      <td style={{ padding: "5px 8px", fontWeight: 600, color: CORES_BLOCOS[i % CORES_BLOCOS.length], cursor: "help" }}>{r.rp}</td>
                      <td style={{ padding: "5px 8px", textAlign: "right", fontVariantNumeric: "tabular-nums", cursor: "help" }}>{fmt(r.valor)}</td>
                      <td style={{ padding: "5px 8px" }}>
                        <div style={{ background: "#e5e7eb", borderRadius: 3, height: 6 }}>
                          <div style={{ background: CORES_BLOCOS[i % CORES_BLOCOS.length], height: 6, borderRadius: 3, width: `${pct}%` }} />
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        {/* SIOPS */}
        <div style={S.card}>
          <div style={S.title}>SIOPS — Aplicação de Recursos em Saúde</div>
          {siops.length === 0 ? (
            <div style={{ fontSize: 12, color: "#9ca3af", textAlign: "center" as const, padding: 20 }}>Capture via bookmarklet</div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column" as const, gap: 10 }}>
              {siops.map((s, i) => {
                const cor = siopsCorMap[s.fonte] ?? "#6b7280";
                const pct = s.pct != null ? s.pct : (s.total > 0 ? (s.executado / s.total) * 100 : 0);
                return (
                  <div key={i} style={{ border: `1px solid ${cor}30`, borderLeft: `4px solid ${cor}`, borderRadius: 6, padding: "8px 12px" }}>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                      <span style={{ fontSize: 12, fontWeight: 700, color: cor }}>{s.fonte}</span>
                      <span style={{ fontSize: 11, color: "#6b7280" }}>{fmtPct(pct)} executado</span>
                    </div>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "#374151", marginBottom: 4 }}>
                      <span>Total: <strong>{fmt(s.total)}</strong></span>
                      <span>Exec.: <strong style={{ color: "#059669" }}>{fmt(s.executado)}</strong></span>
                    </div>
                    <div style={{ background: "#e5e7eb", borderRadius: 4, height: 7 }}>
                      <div style={{ background: cor, height: 7, borderRadius: 4, width: `${Math.min(100, pct)}%`, transition: "width .4s" }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ── Atualizar do InvestSUS pelo navegador (sessão gov.br do próprio usuário) ──
// O gov.br não permite login automático pelo servidor. Aqui o navegador do usuário,
// já logado no InvestSUS em outra aba, consulta a API oficial e envia os itens ao
// ERSUS360 (/sincronizar-relay), que aplica as regras federais do município da sessão.
const _INVESTSUS_API = INVESTSUS_API;
const _cabecalhosInvestSUS = cabecalhosInvestSUS;

// Detalhe de cada proposta (tela "Visualizar"): cadastro, pareceres, repasses, anexos e
// planos de trabalho. Proposta cancelada/rejeitada não tem cadastro (a API responde erro).
async function _capturarDetalhes(itens: any[], contexto: string, onProgresso: (m: string) => void): Promise<any[]> {
  const headers = _cabecalhosInvestSUS(contexto);
  const get = async (caminho: string) => {
    try {
      // tempo esgotado → null: o detalhe que faltar é lido na próxima sincronização (pareceres e
      // repasses só são acrescentados, e o plano só é podado com a leitura completa)
      const r = await fetchInvestSUS(`${_INVESTSUS_API}${caminho}`, { headers });
      if (!r.ok) return null;
      return await r.json();
    } catch { return null; }
  };
  const detalhes: any[] = [];
  let feitos = 0;
  const fila = itens.filter(i => i?.numero);
  const trabalhar = async () => {
    while (fila.length) {
      const it = fila.shift();
      const [cadastro, pareceres, repasses, anexos] = await Promise.all([
        it.coProposta ? get(`/indicacao-objeto/proposta/${it.coProposta}/cadastro`) : null,
        get(`/propostas/${it.numero}/pareceres`),
        get(`/propostas/${it.numero}/repasses`),
        get(`/propostas/${it.numero}/anexos`),
      ]);
      const idsPlano = Array.from(new Set(((cadastro?.indicacoes ?? []) as any[]).map(e => e?.idPlanoTrabalho).filter(Boolean)));
      const planos = (await Promise.all(idsPlano.map(id => get(`/indicacao-objeto/plano-trabalho/${id}`)))).filter(Boolean);
      detalhes.push({ numero: it.numero, cadastro, pareceres: pareceres ?? [], repasses: repasses ?? [], anexos: anexos ?? [], planos });
      feitos++;
      onProgresso(`Lendo o detalhe das propostas… ${feitos}/${itens.length}`);
    }
  };
  await Promise.all([trabalhar(), trabalhar(), trabalhar(), trabalhar()]);
  return detalhes;
}

// Exercícios acompanhados: só o ano atual e o anterior (decisão do município). Propostas
// de outros exercícios ficam fora de todo o InvestSUS, sem serem apagadas.
function _exerciciosInvestSUS(): number[] {
  const ano = new Date().getFullYear();
  return [ano, ano - 1];
}

async function _capturarInvestSUS(cnpj: string, contexto: string, onProgresso: (m: string) => void): Promise<any[]> {
  const headers = _cabecalhosInvestSUS(contexto);
  const todos: any[] = [];
  for (const ano of _exerciciosInvestSUS()) {
    for (let pagina = 1; pagina <= 20; pagina++) {
      onProgresso(`Buscando propostas de ${ano} no InvestSUS…`);
      const resp = await fetchInvestSUS(`${_INVESTSUS_API}/propostas/paginado`, {
        method: "POST", headers,
        body: JSON.stringify({ filter: { ano: String(ano), cnpj }, pageNumber: pagina, pageSize: 100 }),
      });
      if (resp.status === 401 || resp.status === 403) throw new Error("SEM_SESSAO");
      if (!resp.ok) throw new Error(`O InvestSUS respondeu com erro ${resp.status}. Tente de novo em alguns minutos.`);
      let dados: any;
      try { dados = await resp.json(); } catch { throw new Error("SEM_SESSAO"); }
      const itens: any[] = Array.isArray(dados) ? dados : (dados?.items ?? []);
      todos.push(...itens);
      const total = Array.isArray(dados) ? itens.length : Number(dados?.total ?? itens.length);
      if (!itens.length || itens.length < 100 || todos.filter(i => String(i.anoExercicio) === String(ano)).length >= total) break;
    }
  }
  return todos;
}

// Sincronização completa pelo navegador logado no gov.br: propostas, detalhe de cada uma,
// tela Limites e Monitoramento de Execução. Usada pelo botão e pelo modo automático.
async function sincronizarTudoInvestSUS(fundo: any, setProgresso: (m: string) => void): Promise<any> {
  const itens = await _capturarInvestSUS(fundo.cnpj, fundo.contexto_investsus, setProgresso);
  if (!itens.length) throw new Error("Nenhuma proposta encontrada no InvestSUS para este Fundo.");
  setProgresso(`Gravando ${itens.length} propostas no ERSUS360…`);
  // completo: a lista de todos os exercícios veio sem erro → o ERSUS360 é conferido com ela
  const lista = (await api.post("/api/investsus/sincronizar-relay", { items: itens, completo: true, anos: _exerciciosInvestSUS() })).data;

  // Detalhe de cada proposta → seções da proposta no ERSUS360
  const detalhes = await _capturarDetalhes(itens, fundo.contexto_investsus, setProgresso);
  const soma: Record<string, number> = {};
  for (let i = 0; i < detalhes.length; i += 25) {
    setProgresso(`Gravando os detalhes no ERSUS360… ${Math.min(i + 25, detalhes.length)}/${detalhes.length}`);
    const r = await api.post("/api/investsus/sincronizar-detalhes", { detalhes: detalhes.slice(i, i + 25) });
    for (const [k, v] of Object.entries(r.data || {})) if (typeof v === "number") soma[k] = (soma[k] || 0) + v;
  }
  // Tela Limites (8 tipos de limite) dos exercícios acompanhados — falha aqui não desfaz as propostas
  let limites: any = null;
  try {
    let tipos = 0;
    for (const ano of _exerciciosInvestSUS()) {
      const capt = await capturarLimites(fundo.cnpj, fundo.contexto_investsus, ano, setProgresso);
      if (capt.length) {
        await api.post("/api/investsus/limites/sincronizar", { exercicio: ano, tipos: capt });
        tipos = Math.max(tipos, capt.length);
      }
    }
    limites = { tipos };
  } catch (e: any) {
    limites = { erro: e?.message === "SEM_SESSAO" ? "sessão do InvestSUS expirou" : (e?.message || "falha") };
  }
  // Monitoramento de Execução — idem, falha aqui não desfaz o resto
  let monitoramento: any = null;
  try {
    const payload = await capturarMonitoramento(fundo.cnpj, fundo.contexto_investsus, setProgresso);
    monitoramento = (await api.post("/api/investsus/monitoramento/sincronizar", payload)).data;
  } catch (e: any) {
    monitoramento = { erro: e?.message === "SEM_SESSAO" ? "sessão do InvestSUS expirou" : (e?.response?.data?.detail || e?.message || "falha") };
  }
  return { ...lista, detalhe: soma, limites, monitoramento, alertas: (lista.alertas || 0) + (soma.alertas || 0) };
}

function _invalidarInvestSUS(qc: any) {
  for (const k of ["investsus-dashboard", "investsus-propostas", "investsus-tetos", "investsus-monitoramento",
                   "investsus-monitoramento-hist", "investsus-alertas"]) qc.invalidateQueries({ queryKey: [k] });
}

// Hora da última sincronização completa neste navegador (conveniência local; os dados ficam no servidor).
const _chaveSinc = (fundo: any) => `ersus_investsus_sinc_${fundo?.cnpj ?? ""}`;
function _marcarSincronizacao(fundo: any, modo: string) {
  try { localStorage.setItem(_chaveSinc(fundo), JSON.stringify({ em: new Date().toISOString(), modo })); } catch { /* sem storage */ }
}
function _ultimaSincronizacao(fundo: any): { em: string; modo: string } | null {
  try { const v = localStorage.getItem(_chaveSinc(fundo)); return v ? JSON.parse(v) : null; } catch { return null; }
}

const _INTERVALO_AUTO_MS = 3 * 60 * 60 * 1000;   // sincroniza sozinho se a última tem mais de 3 h
const _VERIFICA_AUTO_MS = 15 * 60 * 1000;         // confere a cada 15 min enquanto a tela está aberta

/** Sincronização automática: com a tela InvestSUS aberta e o usuário logado no InvestSUS (gov.br)
 *  neste navegador, roda sozinha a cada 3 h, sem clicar. Sem login, só avisa e tenta de novo depois. */
function SincronizacaoAutomatica({ municipio_id, onAbrirSincronizar }: { municipio_id: number; onAbrirSincronizar: () => void }) {
  const qc = useQueryClient();
  const { data: escopo } = useQuery({
    queryKey: ["investsus-escopo", municipio_id],
    queryFn: () => api.get("/api/investsus/escopo").then(r => r.data),
  });
  const fundo = escopo?.fundo;
  const pronto = !!(fundo?.cnpj && fundo?.contexto_investsus);
  const [estado, setEstado] = useState<"" | "rodando" | "sem_sessao" | "sem_permissao" | "erro">("");
  const [progresso, setProgresso] = useState("");
  const [ultima, setUltima] = useState<{ em: string; modo: string } | null>(null);
  const rodando = useRef(false);

  useEffect(() => {
    if (!pronto) return;
    setUltima(_ultimaSincronizacao(fundo));
    let ativo = true;
    const tentar = async () => {
      const u = _ultimaSincronizacao(fundo);
      if (rodando.current || !ativo) return;
      if (u && Date.now() - new Date(u.em).getTime() < _INTERVALO_AUTO_MS) { setUltima(u); return; }
      rodando.current = true; setEstado("rodando");
      try {
        await sincronizarTudoInvestSUS(fundo, setProgresso);
        _marcarSincronizacao(fundo, "automática");
        _invalidarInvestSUS(qc);
        if (ativo) { setUltima(_ultimaSincronizacao(fundo)); setEstado(""); }
      } catch (e: any) {
        const st = e?.response?.status;
        if (ativo) setEstado(e?.message === "SEM_SESSAO" ? "sem_sessao" : st === 403 ? "sem_permissao" : "erro");
      } finally {
        rodando.current = false; setProgresso("");
      }
    };
    tentar();
    const t = setInterval(tentar, _VERIFICA_AUTO_MS);
    return () => { ativo = false; clearInterval(t); };
  }, [pronto, fundo?.cnpj]);

  if (!pronto || estado === "sem_permissao") return null;
  const hora = ultima ? new Date(ultima.em).toLocaleString("pt-BR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : null;
  const cor = estado === "sem_sessao" || estado === "erro" ? "#b45309" : "#047857";
  return (
    <div title="Com esta tela aberta e o InvestSUS logado (gov.br) neste navegador, o ERSUS360 sincroniza sozinho a cada 3 horas: propostas, detalhes, Limites e Monitoramento."
      style={{ fontSize: 11, color: cor, display: "flex", alignItems: "center", gap: 5, background: cor + "12", border: `1px solid ${cor}40`, borderRadius: 999, padding: "4px 10px", maxWidth: 360 }}>
      <RefreshCw size={11} style={{ animation: estado === "rodando" ? "spin 1s linear infinite" : "none", flexShrink: 0 }} />
      {estado === "rodando" ? <span>Sincronizando automaticamente… {progresso}</span>
        : estado === "sem_sessao" ? <span>Automático aguardando login no{" "}
            <a href="https://investsus.saude.gov.br" target="_blank" rel="noreferrer" style={{ color: "#1d4ed8", fontWeight: 600 }}>InvestSUS ↗</a></span>
        : estado === "erro" ? <span>Automático falhou —{" "}
            <button onClick={onAbrirSincronizar} style={{ background: "none", border: "none", color: "#1d4ed8", fontWeight: 600, cursor: "pointer", padding: 0, fontSize: 11 }}>ver</button></span>
        : <span>Sincronização automática ativa{hora ? ` · última ${hora}` : ""}</span>}
    </div>
  );
}

function AtualizarPeloNavegador({ municipio_id }: { municipio_id: number }) {
  const qc = useQueryClient();
  const { data: escopo } = useQuery({
    queryKey: ["investsus-escopo", municipio_id],
    queryFn: () => api.get("/api/investsus/escopo").then(r => r.data),
  });
  const [estado, setEstado] = useState<"" | "rodando" | "sem_sessao">("");
  const [progresso, setProgresso] = useState("");
  const [resultado, setResultado] = useState<any>(null);
  const [erro, setErro] = useState<string | null>(null);

  const fundo = escopo?.fundo;
  const pronto = !!(fundo?.cnpj && fundo?.contexto_investsus);

  const atualizar = async () => {
    if (!pronto) return;
    setEstado("rodando"); setErro(null); setResultado(null);
    try {
      setResultado(await sincronizarTudoInvestSUS(fundo, setProgresso));
      setEstado("");
      _invalidarInvestSUS(qc);
      _marcarSincronizacao(fundo, "manual");
    } catch (e: any) {
      if (e?.message === "SEM_SESSAO") { setEstado("sem_sessao"); return; }
      const d = e?.response?.data;
      setErro(d?.detail || e?.message || "Não foi possível atualizar.");
      setEstado("");
    } finally {
      setProgresso("");
    }
  };

  const verde = "#047857";
  return (
    <div style={{ background: "#fff", color: "#111827", border: `2px solid ${verde}`, borderRadius: 10, padding: 24, marginBottom: 16 }}>
      <div style={{ fontSize: 15, fontWeight: 700, color: "#1e3a5f", marginBottom: 8 }}>
        Atualizar do InvestSUS (recomendado)
      </div>
      <div style={{ fontSize: 13, color: "#374151", lineHeight: 1.7, marginBottom: 14 }}>
        <div><strong>1.</strong> Entre no InvestSUS com o seu login gov.br, em outra aba deste navegador.{" "}
          <a href="https://investsus.saude.gov.br" target="_blank" rel="noreferrer" style={{ color: "#1d4ed8", fontWeight: 600 }}>
            Abrir o InvestSUS ↗</a></div>
        <div><strong>2.</strong> Volte aqui e clique no botão abaixo. Ele traz a lista e o detalhe de cada proposta
          (estabelecimentos/CNES, plano de trabalho, metas, naturezas de despesa, pareceres e diligências, repasses e anexos).</div>
        {fundo?.cnpj_formatado && (
          <div style={{ fontSize: 12, color: "#6b7280" }}>
            Busca as propostas de {new Date().getFullYear() - 1} e {new Date().getFullYear()} do Fundo {fundo.nome}/{fundo.uf} (CNPJ {fundo.cnpj_formatado}) e confere o ERSUS360 com a lista oficial.
          </div>
        )}
      </div>

      {!pronto && escopo && (
        <div style={{ background: "#fffbeb", color: "#78350f", border: "1px solid #fde68a", borderRadius: 8, padding: 12, fontSize: 13, marginBottom: 12 }}>
          O CNPJ do Fundo Municipal de Saúde não está cadastrado. O administrador-geral cadastra em
          Municípios → <strong>Dados / CNPJ</strong>.
        </div>
      )}

      <button
        onClick={atualizar} disabled={!pronto || estado === "rodando"}
        style={{ background: !pronto || estado === "rodando" ? "#9ca3af" : verde, color: "#fff", border: "none", borderRadius: 8,
          padding: "12px 28px", fontSize: 14, fontWeight: 700, cursor: !pronto || estado === "rodando" ? "not-allowed" : "pointer",
          display: "flex", alignItems: "center", gap: 8 }}>
        <RefreshCw size={16} style={{ animation: estado === "rodando" ? "spin 1s linear infinite" : "none" }} />
        {estado === "rodando" ? (progresso || "Atualizando…") : "Atualizar do InvestSUS"}
      </button>

      {estado === "sem_sessao" && (
        <div role="alert" style={{ background: "#fffbeb", color: "#78350f", border: "1px solid #fde68a", borderRadius: 8, padding: 14, marginTop: 14, fontSize: 13, lineHeight: 1.6 }}>
          <strong>Você não está logado no InvestSUS neste navegador.</strong><br />
          Clique em <a href="https://investsus.saude.gov.br" target="_blank" rel="noreferrer" style={{ color: "#1d4ed8", fontWeight: 600 }}>Abrir o InvestSUS ↗</a>,
          entre com o gov.br, volte para esta aba e clique de novo em <strong>Atualizar do InvestSUS</strong>.
        </div>
      )}
      {erro && (
        <div role="alert" style={{ background: "#fef2f2", color: "#991b1b", border: "1px solid #fecaca", borderRadius: 8, padding: 14, marginTop: 14, fontSize: 13 }}>
          <strong>Erro:</strong> {erro}
        </div>
      )}
      {resultado && (
        <div role="status" style={{ background: "#f0fdf4", color: "#14532d", border: "1px solid #bbf7d0", borderRadius: 8, padding: 14, marginTop: 14, fontSize: 13 }}>
          <div style={{ fontWeight: 700, color: "#166534", marginBottom: 6 }}>
            ✓ Atualizado: {resultado.propostas_encontradas} propostas lidas do InvestSUS
          </div>
          <div style={{ color: "#374151" }}>
            {resultado.criadas} novas · {resultado.atualizadas} atualizadas · {resultado.movimentacoes} mudança(s) de situação · {resultado.alertas} alerta(s)
            {resultado.fora_escopo > 0 && <> · {resultado.fora_escopo} fora do escopo federal (ignoradas)</>}
          </div>
          {resultado.limites && (
            <div style={{ color: resultado.limites.erro ? "#92400e" : "#374151", marginTop: 6 }}>
              <strong>Limites:</strong>{" "}
              {resultado.limites.erro ? `não lidos (${resultado.limites.erro}) — use "Atualizar Limites" no Painel.`
                : `${resultado.limites.tipos} tipos de limite lidos da tela Limites do InvestSUS.`}
            </div>
          )}
          {resultado.monitoramento && (
            <div style={{ color: resultado.monitoramento.erro ? "#92400e" : "#374151", marginTop: 6 }}>
              <strong>Monitoramento:</strong>{" "}
              {resultado.monitoramento.erro ? `não lido (${resultado.monitoramento.erro}).`
                : `${resultado.monitoramento.lidas} propostas pagas lidas · ${resultado.monitoramento.alteradas} com mudança.`}
            </div>
          )}
          {resultado.conferencia && (
            <div style={{ color: "#374151", marginTop: 6 }}>
              <strong>Conferência:</strong> {resultado.conferencia.investsus_visiveis ?? resultado.conferencia.investsus_total} propostas no InvestSUS
              {(resultado.conferencia.investsus_canceladas ?? 0) > 0 && <> (+ {resultado.conferencia.investsus_canceladas} canceladas, ocultas)</>}
              {resultado.conferencia.nao_encontradas > 0 && <> · <span style={{ color: "#92400e", fontWeight: 600 }}>
                {resultado.conferencia.nao_encontradas} do ERSUS360 não existem no InvestSUS e foram ocultadas</span></>}
              {resultado.conferencia.fora_periodo > 0 && <> · {resultado.conferencia.fora_periodo} de outros exercícios, fora dos totais</>}
            </div>
          )}
          {resultado.detalhe && (
            <div style={{ color: "#374151", marginTop: 6 }}>
              <strong>Detalhes:</strong> {resultado.detalhe.propostas ?? 0} propostas detalhadas ·{" "}
              {resultado.detalhe.classificadas ?? 0} classificadas em RP 6/7/8 · {resultado.detalhe.pareceres_novos ?? 0} pareceres novos ·{" "}
              {resultado.detalhe.repasses_novos ?? 0} repasses novos · {resultado.detalhe.planos ?? 0} planos de trabalho ·{" "}
              {resultado.detalhe.anexos_novos ?? 0} anexos novos
            </div>
          )}
          {resultado.erros?.length > 0 && (
            <div style={{ marginTop: 6, color: "#92400e" }}>{resultado.erros.map((x: any) => x.erro).join(" · ")}</div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Sincronizar via browser (browser busca .gov.br, envia ao backend) ─────────
const _CNPJ_FMS  = "12834320000126";   // FMS Apuí
const _CNPJ_PREF = "04105419000151";   // Prefeitura Municipal de Apuí
// IBGE do município da sessão (gravado no login / troca de município)
const _ibge = () => localStorage.getItem("ersus_municipio_ibge") ?? "";
const _API_TRANSP = "https://api.portaltransparencia.gov.br/api-de-dados";

async function _fetchRaw(url: string, h: Record<string,string>): Promise<{ ok: boolean; status: number; body: any; count: number }> {
  try {
    const r = await fetch(url, { headers: h });
    let body: any;
    try { body = await r.json(); } catch { body = await r.text(); }
    const arr = Array.isArray(body) ? body : (body?.content ?? body?.data ?? body?.registros ?? []);
    return { ok: r.ok, status: r.status, body, count: Array.isArray(arr) ? arr.length : 0 };
  } catch (e: any) {
    return { ok: false, status: 0, body: e?.message, count: 0 };
  }
}

async function _buscarTransparencia(chave: string): Promise<{ propostas: any[]; repasses: any[]; erros: any[]; debug: any[] }> {
  const h = { "chave-api-dados": chave, "Accept": "application/json" };
  const ano = new Date().getFullYear();
  const propostas: any[] = [];
  const repasses: any[] = [];
  const erros: any[] = [];
  const debug: any[] = [];

  const tentativas = [
    // Emendas por CNPJ do FMS
    `${_API_TRANSP}/emendas?cnpjBeneficiario=${_CNPJ_FMS}&ano=${ano}&pagina=1`,
    `${_API_TRANSP}/emendas?cnpjBeneficiario=${_CNPJ_FMS}&ano=${ano - 1}&pagina=1`,
    // Emendas por código IBGE do município
    `${_API_TRANSP}/emendas?codigoMunicipio=${_ibge()}&ano=${ano}&pagina=1`,
    `${_API_TRANSP}/emendas?codigoMunicipio=${_ibge()}&ano=${ano - 1}&pagina=1`,
    // Convênios FMS
    `${_API_TRANSP}/convenios?cnpjConvenente=${_CNPJ_FMS}&pagina=1&tamanhoPagina=50`,
    // Transferências municipais (vários formatos)
    `${_API_TRANSP}/transferencias/municipios?codigoMunicipio=${_ibge()}&ano=${ano}&pagina=1&tamanhoPagina=20`,
    `${_API_TRANSP}/transferencias/municipios?codigoIbge=${_ibge()}&ano=${ano}&pagina=1`,
  ];

  for (const url of tentativas) {
    const result = await _fetchRaw(url, h);
    const endpoint = url.replace(_API_TRANSP + "/", "").split("?")[0];
    const params   = url.split("?")[1] || "";
    debug.push({ endpoint, params, status: result.status, count: result.count });

    if (!result.ok) {
      erros.push({ endpoint: endpoint + "?" + params, erro: `HTTP ${result.status}: ${JSON.stringify(result.body).slice(0, 120)}` });
      continue;
    }

    const items = Array.isArray(result.body)
      ? result.body
      : (result.body?.content ?? result.body?.data ?? result.body?.registros ?? []);

    if (endpoint.includes("transferencias")) {
      repasses.push(...items);
    } else {
      propostas.push(...items);
    }
  }

  return { propostas, repasses, erros, debug };
}

function SincronizarInvestSUS({ municipio_id }: { municipio_id: number }) {
  const qc = useQueryClient();
  const [resultado, setResultado] = useState<any>(null);
  const [erroMsg, setErroMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState<"" | "investsus" | "transparencia">("");
  const [progresso, setProgresso] = useState("");

  const sincronizar = async (fonte: "investsus" | "transparencia") => {
    setLoading(fonte); setErroMsg(null); setResultado(null);
    try {
      setProgresso(fonte === "transparencia" ? "Consultando Portal da Transparência (CGU)…" : "Autenticando no InvestSUS via gov.br…");
      const resp = await api.post(`/api/investsus/sincronizar?fonte=${fonte}`, {});
      const { job_id } = resp?.data || resp;

      // Polling até concluir (máx 120s)
      for (let i = 0; i < 60; i++) {
        await new Promise(r => setTimeout(r, 2000));
        setProgresso(`Buscando propostas… (${(i + 1) * 2}s)`);
        const statusResp = await api.get(`/api/investsus/sincronizar/${job_id}`);
        const job = statusResp?.data || statusResp;
        if (job.status === "concluido") {
          setResultado(job.resultado);
          qc.invalidateQueries({ queryKey: ["investsus-dashboard", municipio_id] });
          qc.invalidateQueries({ queryKey: ["investsus-propostas"] });
          return;
        }
        if (job.status === "erro") {
          throw new Error(job.erro || "Erro na sincronização");
        }
      }
      throw new Error("Timeout: sincronização demorou mais de 2 minutos");
    } catch (e: any) {
      const d = e?.response?.data;
      setErroMsg(d?.erro || d?.detail || e?.message || "Erro desconhecido");
    } finally {
      setLoading(""); setProgresso("");
    }
  };

  const cor = {
    card:   { background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: 24, marginBottom: 16 },
    titulo: { fontSize: 15, fontWeight: 700, color: "#1e3a5f", marginBottom: 8 },
    sub:    { fontSize: 12, color: "#6b7280", marginBottom: 16, lineHeight: 1.6 },
    btn:    (l: boolean) => ({
      background: l ? "#9ca3af" : "#1e3a5f", color: "#fff",
      border: "none", borderRadius: 8, padding: "12px 28px",
      fontSize: 14, fontWeight: 600, cursor: l ? "not-allowed" : "pointer",
      display: "flex", alignItems: "center", gap: 8,
    } as React.CSSProperties),
    ok:  { background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 8, padding: 16, marginTop: 16 },
    err: { background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 8, padding: 16, marginTop: 16 },
    tag: (c: string) => ({ background: c, color: "#fff", borderRadius: 4, padding: "2px 8px", fontSize: 11, fontWeight: 600 } as React.CSSProperties),
  };

  return (
    <div>
      <AtualizarPeloNavegador municipio_id={municipio_id} />
      <details style={{ marginBottom: 16 }}>
        <summary style={{ cursor: "pointer", fontSize: 13, fontWeight: 600, color: "#475569", padding: "8px 0" }}>
          Outras formas de importar (avançado) — use só se o botão verde acima não funcionar
        </summary>
        <div style={{ marginTop: 12 }}>
      <div style={cor.card}>
        <div style={cor.titulo}>Sincronização automática pelo servidor</div>
        <div style={cor.sub}>
          Tenta entrar no InvestSUS pelo servidor, com as credenciais do município no Railway.
          O gov.br costuma exigir login no navegador; se der erro aqui, use o
          <strong> Atualizar do InvestSUS</strong> acima.
        </div>

        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" as const }}>
          <button style={cor.btn(!!loading)} onClick={() => sincronizar("investsus")} disabled={!!loading}>
            <RefreshCw size={16} style={{ animation: loading === "investsus" ? "spin 1s linear infinite" : "none" }} />
            {loading === "investsus" ? (progresso || "Sincronizando…") : "Sincronizar com InvestSUS"}
          </button>
          <button style={{ ...cor.btn(!!loading), background: loading ? "#9ca3af" : "#0284c7" }} onClick={() => sincronizar("transparencia")} disabled={!!loading}>
            <RefreshCw size={16} style={{ animation: loading === "transparencia" ? "spin 1s linear infinite" : "none" }} />
            {loading === "transparencia" ? (progresso || "Buscando…") : "Buscar no Portal da Transparência (CGU)"}
          </button>
        </div>
        <div style={{ fontSize: 11, color: "#9ca3af", marginTop: 8, lineHeight: 1.5 }}>
          O Portal da Transparência é uma alternativa que roda inteiramente no servidor (requer
          apenas a chave <code>TRANSPARENCIA_API_KEY</code> no Railway) — útil quando o login
          direto no InvestSUS não está disponível.
        </div>

        {erroMsg && <div style={cor.err}><strong>Erro:</strong> {erroMsg}</div>}

        {resultado && !erroMsg && (
          <div style={cor.ok}>
            <div style={{ fontWeight: 700, color: "#166534", marginBottom: 10 }}>
              ✓ Concluído — {resultado.sincronizado_em?.slice(0, 19).replace("T", " ")} UTC
            </div>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" as const }}>
              <span style={cor.tag("#1e3a5f")}>{resultado.propostas_encontradas} registros</span>
              <span style={cor.tag("#065f46")}>{resultado.criadas} novas</span>
              <span style={cor.tag("#92400e")}>{resultado.atualizadas} atualizadas</span>
              {resultado.movimentacoes > 0 && <span style={cor.tag("#1e40af")}>{resultado.movimentacoes} mudança(s) de situação</span>}
              {resultado.alertas > 0 && <span style={cor.tag("#b91c1c")}>{resultado.alertas} alerta(s) emitido(s)</span>}
              {resultado.fora_escopo > 0 && <span style={cor.tag("#6b7280")}>{resultado.fora_escopo} fora do escopo federal (ignoradas)</span>}
              {resultado.repasses > 0 && <span style={cor.tag("#4c1d95")}>{resultado.repasses} repasses</span>}
            </div>
            {resultado.erros?.length > 0 && (
              <div style={{ marginTop: 12, fontSize: 12, color: "#92400e" }}>
                <strong>Avisos:</strong>
                <ul style={{ margin: "4px 0 0 16px", padding: 0 }}>
                  {resultado.erros.map((e: any, i: number) => <li key={i}>{e.endpoint}: {e.erro}</li>)}
                </ul>
              </div>
            )}
            {resultado._debug?.length > 0 && (
              <div style={{ marginTop: 12, fontSize: 11, color: "#374151", background: "#f9fafb", borderRadius: 6, padding: 10 }}>
                <strong>Diagnóstico (endpoints chamados):</strong>
                <table style={{ width: "100%", borderCollapse: "collapse", marginTop: 6 }}>
                  <thead><tr style={{ background: "#e5e7eb" }}>
                    <th style={{ textAlign: "left", padding: "2px 6px" }}>Endpoint</th>
                    <th style={{ textAlign: "left", padding: "2px 6px" }}>Parâmetros</th>
                    <th style={{ padding: "2px 6px" }}>Status</th>
                    <th style={{ padding: "2px 6px" }}>Registros</th>
                  </tr></thead>
                  <tbody>
                    {resultado._debug.map((d: any, i: number) => (
                      <tr key={i} style={{ borderTop: "1px solid #e5e7eb", background: d.count > 0 ? "#f0fdf4" : d.status >= 400 ? "#fef2f2" : "transparent" }}>
                        <td style={{ padding: "2px 6px", fontFamily: "monospace" }}>{d.endpoint}</td>
                        <td style={{ padding: "2px 6px", fontFamily: "monospace", fontSize: 10 }}>{d.params}</td>
                        <td style={{ padding: "2px 6px", textAlign: "center" }}>{d.status}</td>
                        <td style={{ padding: "2px 6px", textAlign: "center", fontWeight: d.count > 0 ? 700 : 400 }}>{d.count}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      <div style={{ marginTop: 20, marginBottom: 8, fontSize: 13, fontWeight: 700, color: "#1e3a5f", borderTop: "1px solid #e5e7eb", paddingTop: 16 }}>
        Lista real de Propostas (alimenta o Painel de Propostas e a aba Propostas)
      </div>
      <BookmarkletFetchDireto />
      <ColarItensBrutosInvestSUS municipio_id={municipio_id} />

      <div style={{ marginTop: 16 }}>
        <div style={{ fontSize: 12, fontWeight: 600, color: "#6b7280", marginBottom: 8 }}>
          Alternativa (se a captura direta da API não funcionar): ler a tabela visível na tela
        </div>
        <BookmarkletCapturaPropostas />
        <ColarPropostasInvestSUS municipio_id={municipio_id} />
      </div>

      <div style={{ marginTop: 20, marginBottom: 8, fontSize: 13, fontWeight: 700, color: "#1e3a5f", borderTop: "1px solid #e5e7eb", paddingTop: 16 }}>
        Dados agregados do Painel MS (saldo, repasses e execução — tela inicial do InvestSUS)
      </div>
      <ColarDadosInvestSUS municipio_id={municipio_id} />
      <BookmarkletCaptura />
        </div>
      </details>
    </div>
  );
}

// ── Colar dados capturados pelo bookmarklet ───────────────────────────────────
function ColarDadosInvestSUS({ municipio_id }: { municipio_id: number }) {
  const qc = useQueryClient();
  const [json, setJson] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [ok, setOk] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const salvar = async () => {
    if (!json.trim()) return;
    setSalvando(true); setErro(null); setOk(false);
    try {
      const dados = JSON.parse(json.trim());
      await api.post("/api/investsus/snapshot", dados);
      setOk(true);
      setJson("");
      qc.invalidateQueries({ queryKey: ["investsus-snapshot", municipio_id] });
    } catch (e: any) {
      setErro(e?.response?.data?.detail || e?.message || "Erro ao salvar");
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div style={{ background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: 20, marginBottom: 16 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
        <Upload size={16} color="#059669" />
        <span style={{ fontSize: 14, fontWeight: 700, color: "#1e3a5f" }}>Colar dados capturados do InvestSUS</span>
      </div>
      <div style={{ fontSize: 12, color: "#6b7280", marginBottom: 10 }}>
        Após rodar o script no InvestSUS, cole o JSON copiado abaixo e clique em Salvar.
      </div>
      <textarea
        value={json}
        onChange={e => setJson(e.target.value)}
        placeholder='Cole aqui o JSON copiado do InvestSUS (começa com {"saldo_conta":...})'
        style={{ width: "100%", height: 80, borderRadius: 6, border: "1px solid #d1d5db", padding: "8px 10px", fontSize: 11, fontFamily: "monospace", boxSizing: "border-box", resize: "vertical" }}
      />
      <div style={{ display: "flex", gap: 8, marginTop: 8, alignItems: "center" }}>
        <button
          onClick={salvar}
          disabled={salvando || !json.trim()}
          style={{ background: salvando || !json.trim() ? "#9ca3af" : "#059669", color: "#fff", border: "none", borderRadius: 6, padding: "8px 20px", fontSize: 13, fontWeight: 600, cursor: salvando || !json.trim() ? "not-allowed" : "pointer" }}>
          {salvando ? "Salvando..." : "Salvar no Painel MS"}
        </button>
        {ok && <span style={{ color: "#059669", fontWeight: 600, fontSize: 13 }}>✓ Salvo! Veja a aba Painel MS.</span>}
        {erro && <span style={{ color: "#dc2626", fontSize: 12 }}>{erro}</span>}
      </div>
    </div>
  );
}

// ── Bookmarklet de captura do portal InvestSUS ────────────────────────────────
function BookmarkletCaptura() {
  const [gerado, setGerado] = useState(false);
  const [copiado, setCop] = useState(false);
  const [snapResult, setSnapResult] = useState<any>(null);
  const [erroBm, setErroBm] = useState<string | null>(null);

  const backendBase = window.location.origin;
  const token = typeof window !== "undefined" ? (localStorage.getItem("ersus_token") || "") : "";

  const bmScript = `(function(){
var TOKEN="${token}";
var BASE="${backendBase}";
if(!location.hostname.includes("investsus.saude.gov.br")){
  alert("Execute este script NA P\\u00c1GINA do portal InvestSUS (investsus.saude.gov.br)");
  return;
}

// ─ Helpers ─────────────────────────────────────────────────────────────────
function parseReais(s){
  if(!s)return null;
  var c=s.replace(/[^\\d,.]/g,"");
  if(!c)return null;
  c=c.replace(/\\./g,"").replace(",",".");
  var n=parseFloat(c);
  return isNaN(n)?null:n;
}
function parsePct(s){
  if(!s)return null;
  var c=s.replace(",",".").replace(/[^\\d.]/g,"");
  var n=parseFloat(c);
  return isNaN(n)?null:n;
}
function todos_reais(s){
  var ms=s.match(/R\\$\\s*[\\d.,]+/g);
  if(!ms)return [];
  return ms.map(function(m){return parseReais(m.replace("R$","").trim());}).filter(function(n){return n!==null;});
}

// ─ Linhas limpas do innerText ──────────────────────────────────────────────
var lines=document.body.innerText.split("\\n").map(function(l){return l.trim();}).filter(function(l){return l.length>0;});

function valorApos(label,janela){
  janela=janela||6;
  for(var i=0;i<lines.length;i++){
    if(lines[i].toLowerCase().indexOf(label.toLowerCase())>=0){
      for(var j=i;j<Math.min(i+janela,lines.length);j++){
        var m=lines[j].match(/R\\$\\s*([\\d.,]+)/);
        if(m) return parseReais(m[1]);
      }
    }
  }
  return null;
}
function pctApos(label,janela){
  janela=janela||6;
  for(var i=0;i<lines.length;i++){
    if(lines[i].toLowerCase().indexOf(label.toLowerCase())>=0){
      for(var j=i;j<Math.min(i+janela,lines.length);j++){
        var m=lines[j].match(/([\\d.,]+)\\s*%/);
        if(m) return parsePct(m[1]);
      }
    }
  }
  return null;
}

// ─ KPIs principais ─────────────────────────────────────────────────────────
var dados={
  saldo_conta:        valorApos("Saldo em Conta",5),
  total_a_receber:    valorApos("Total a Receber",5),
  repasses_exercicio: valorApos("Repasses no Exerc",7),
  execucao_pct:       pctApos("Execu\\u00e7\\u00e3o",5)||pctApos("Execucao",5),
  execucao_geral_pct: pctApos("Execu\\u00e7\\u00e3o Geral",5)||pctApos("Execucao Geral",5)||pctApos("Geral",4),
  blocos:[],
  repasses_por_categoria:[],
  siops:[],
  origem:"bookmarklet",
  capturado_em: new Date().toISOString(),
  url: location.href,
};

// ─ Repasses por Categoria (RP) ─────────────────────────────────────────────
var rpVistos={};
for(var i=0;i<lines.length;i++){
  var rpM=lines[i].match(/\\b(RP\\d+)\\b/);
  if(rpM){
    var rp=rpM[1];
    if(rpVistos[rp]) continue;
    for(var j=i;j<Math.min(i+5,lines.length);j++){
      var vm=lines[j].match(/R\\$\\s*([\\d.,]+)/);
      if(vm){
        dados.repasses_por_categoria.push({rp:rp,valor:parseReais(vm[1])});
        rpVistos[rp]=true;
        break;
      }
    }
  }
}

// ─ SIOPS — captura total + executado + percentual ─────────────────────────
["Municipal","Estadual","Federal","Consolidado"].forEach(function(fonte){
  for(var i=0;i<lines.length;i++){
    if(lines[i].toLowerCase().indexOf(fonte.toLowerCase())<0) continue;
    var total=null,exec=null,pct=null;
    for(var j=i;j<Math.min(i+10,lines.length);j++){
      var reais=todos_reais(lines[j]);
      reais.forEach(function(v){
        if(total===null) total=v;
        else if(exec===null && v!==total) exec=v;
      });
      if(pct===null){
        var pm=lines[j].match(/([\\d.,]+)\\s*%/);
        if(pm) pct=parsePct(pm[1]);
      }
      if(total!==null && exec!==null && pct!==null) break;
    }
    if(total!==null){
      dados.siops.push({fonte:fonte,total:total,executado:exec||0,pct:pct||0});
      break;
    }
  }
});

// ─ Blocos de Financiamento — estratégia 1: tabelas HTML ───────────────────
var blocoMap={};
document.querySelectorAll("table").forEach(function(tbl){
  Array.from(tbl.querySelectorAll("tr")).forEach(function(tr){
    var cells=Array.from(tr.querySelectorAll("td,th"));
    if(cells.length>=2){
      var nome=cells[0].textContent.trim();
      var t=parseReais(cells[1]&&cells[1].textContent);
      var e=cells[2]?parseReais(cells[2].textContent):null;
      if(nome&&t!==null&&nome.length>3&&nome.length<100&&!/^R\\$/.test(nome)){
        blocoMap[nome]={nome:nome,transferido:t,executado:e||0};
      }
    }
  });
});

// ─ Blocos — estratégia 2: innerText por nomes oficiais dos blocos ─────────
if(Object.keys(blocoMap).length===0){
  var BLOCOS_DEF=[
    {chave:"Aten\\u00e7\\u00e3o Prim\\u00e1ria",variantes:["aten\\u00e7\\u00e3o prim\\u00e1ria","atencao primaria","bloco i ","bloco 1 ","aps"]},
    {chave:"M\\u00e9dia e Alta Complexidade",variantes:["m\\u00e9dia e alta","media e alta","mac","bloco ii ","bloco 2 "]},
    {chave:"Vigil\\u00e2ncia em Sa\\u00fade",variantes:["vigil\\u00e2ncia","vigilancia","bloco iii","bloco 3 "]},
    {chave:"Assist\\u00eancia Farmac\\u00eautica",variantes:["farmac\\u00eautica","farmaceutica","bloco iv","bloco 4 "]},
    {chave:"Gest\\u00e3o e Investimentos",variantes:["gest\\u00e3o","gestao","bloco v ","bloco 5 "]}
  ];
  BLOCOS_DEF.forEach(function(bd){
    for(var i=0;i<lines.length;i++){
      var ll=lines[i].toLowerCase();
      var achou=bd.variantes.some(function(v){return ll.indexOf(v)>=0;});
      if(!achou) continue;
      var transf=null,exec=null;
      for(var j=i;j<Math.min(i+8,lines.length);j++){
        var reais=todos_reais(lines[j]);
        if(reais.length>=2){transf=reais[0];exec=reais[1];break;}
        if(reais.length===1&&transf===null) transf=reais[0];
      }
      if(transf!==null){
        blocoMap[bd.chave]={nome:bd.chave,transferido:transf,executado:exec||0};
        break;
      }
    }
  });
}

// ─ Blocos — estratégia 3: varredura DOM por elementos com texto de bloco ──
if(Object.keys(blocoMap).length===0){
  var elems=document.querySelectorAll("[class*='bloco'],[class*='Bloco'],[class*='block'],[class*='card'],[class*='row']");
  elems.forEach(function(el){
    var txt=el.textContent||"";
    if(txt.length>200) return;
    var reais=todos_reais(txt);
    var nome=txt.replace(/R\\$[\\d.,\\s]*/g,"").replace(/[\\n\\r]+/g," ").trim().slice(0,60);
    if(reais.length>=2&&nome.length>3){
      blocoMap[nome]={nome:nome,transferido:reais[0],executado:reais[1]};
    }
  });
}

dados.blocos=Object.values(blocoMap);

// ─ Resumo e envio ──────────────────────────────────────────────────────────
var json=JSON.stringify(dados);
var preview=
  "Saldo em Conta: R$"+(dados.saldo_conta!=null?dados.saldo_conta.toLocaleString("pt-BR",{minimumFractionDigits:2}):"?")+
  "\\nTotal a Receber: R$"+(dados.total_a_receber!=null?dados.total_a_receber.toLocaleString("pt-BR",{minimumFractionDigits:2}):"?")+
  "\\nRepasses no Exerc\\u00edcio: R$"+(dados.repasses_exercicio!=null?dados.repasses_exercicio.toLocaleString("pt-BR",{minimumFractionDigits:2}):"?")+
  "\\nExecu\\u00e7\\u00e3o: "+(dados.execucao_pct!=null?dados.execucao_pct:"?")+"%"+
  "\\nExecu\\u00e7\\u00e3o Geral: "+(dados.execucao_geral_pct!=null?dados.execucao_geral_pct:"?")+"%"+
  "\\nRPs capturados: "+dados.repasses_por_categoria.length+
  "\\nBlocos: "+dados.blocos.length+" ("+dados.blocos.map(function(b){return b.nome.split(" ")[0];}).join(", ")+(dados.blocos.length===0?" — nenhum encontrado":"")+")"+
  "\\nSIOPS: "+dados.siops.length+" fontes";

if(!confirm("ERSUS360 \\u2014 Captura InvestSUS:\\n\\n"+preview+"\\n\\nCopiar JSON para o clipboard?\\n(cole no ERSUS360 \\u2192 InvestSUS \\u2192 Sincronizar)")){return;}

navigator.clipboard.writeText(json).then(function(){
  alert("\\u2713 JSON copiado!\\n\\nAgora:\\n1. V\\u00e1 para o ERSUS360 \\u2192 InvestSUS \\u2192 Sincronizar\\n2. Role at\\u00e9 'Colar dados capturados'\\n3. Ctrl+V no campo e clique Salvar");
}).catch(function(){
  prompt("Copie o JSON abaixo (Ctrl+A, Ctrl+C):",json);
});
})();`;

  const bmUrl = "javascript:" + encodeURIComponent(bmScript);

  const copiar = () => {
    navigator.clipboard.writeText(bmScript).then(() => { setCop(true); setTimeout(() => setCop(false), 2000); });
  };

  return (
    <div style={{ background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: 24 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <Activity size={18} color="#0284c7" />
        <span style={{ fontSize: 15, fontWeight: 700, color: "#1e3a5f" }}>Capturar dados do portal InvestSUS</span>
      </div>
      <div style={{ fontSize: 13, color: "#374151", lineHeight: 1.7, marginBottom: 16 }}>
        O portal InvestSUS (investsus.saude.gov.br) mostra dados ricos de saldo, repasses e execução
        que não estão disponíveis via API pública. Para capturá-los:
      </div>

      {!gerado ? (
        <button style={{ background: "#0284c7", color: "#fff", border: "none", borderRadius: 8, padding: "10px 22px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}
          onClick={() => setGerado(true)}>
          Gerar Bookmarklet / Script de Captura
        </button>
      ) : (
        <div>
          <ol style={{ fontSize: 13, color: "#374151", lineHeight: 2, margin: "0 0 16px 16px", padding: 0 }}>
            <li>Abra o portal InvestSUS e faça login em <strong>investsus.saude.gov.br</strong></li>
            <li>Navegue até a tela principal (<code>home-gestor</code>)</li>
            <li>Copie o código abaixo e cole no <strong>Console do navegador</strong> (F12 → Console)</li>
            <li>Confirme o envio no diálogo que aparecer</li>
            <li>Volte para o ERSUS360 e vá na aba <strong>Painel MS</strong> para ver os dados</li>
          </ol>

          <div style={{ position: "relative" }}>
            <pre style={{ background: "#1e293b", color: "#e2e8f0", borderRadius: 8, padding: 16, fontSize: 11, lineHeight: 1.5, overflow: "auto", maxHeight: 200, margin: 0, whiteSpace: "pre-wrap" as const, wordBreak: "break-all" as const }}>
              {bmScript}
            </pre>
            <button
              onClick={copiar}
              style={{ position: "absolute", top: 8, right: 8, background: copiado ? "#059669" : "#334155", color: "#fff", border: "none", borderRadius: 6, padding: "5px 12px", fontSize: 11, fontWeight: 600, cursor: "pointer" }}>
              {copiado ? "✓ Copiado!" : "Copiar código"}
            </button>
          </div>

          <div style={{ marginTop: 12, display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 12, color: "#64748b" }}>Ou arraste para a barra de favoritos:</span>
            <a
              href={bmUrl}
              onClick={e => { e.preventDefault(); alert("Arraste este link para sua barra de favoritos, depois clique nele quando estiver na página do InvestSUS."); }}
              style={{ background: "#0284c7", color: "#fff", borderRadius: 6, padding: "5px 14px", fontSize: 12, fontWeight: 600, textDecoration: "none", display: "inline-block" }}>
              📊 ERSUS360 Captura InvestSUS
            </a>
            <span style={{ fontSize: 11, color: "#94a3b8" }}>(arraste para favoritos)</span>
          </div>

          {!token && (
            <div style={{ marginTop: 12, background: "#fffbeb", border: "1px solid #fcd34d", borderRadius: 6, padding: "8px 12px", fontSize: 12, color: "#92400e" }}>
              ⚠️ Token de sessão não encontrado. Certifique-se de estar logado no ERSUS360 ao gerar o script.
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Captura via fetch() direto na API real do InvestSUS (recomendado) ────────
// Chama POST .../api/propostas/paginado com os mesmos headers/corpo confirmados
// via DevTools em 14/10/2026 — reaproveita a sessão/cookie já logada no
// navegador (credentials:"include"), sem precisar copiar cookie nem ler tabela.
function BookmarkletFetchDireto() {
  const [gerado, setGerado] = useState(false);
  const [copiado, setCop] = useState(false);

  const bmScript = `(function(){
if(!location.hostname.includes("investsus.saude.gov.br")){
  alert("Execute este script NA P\\u00e1gina do InvestSUS (investsus.saude.gov.br)");
  return;
}

var CNPJ="12834320000126";
var ANO_ATUAL=new Date().getFullYear();
var BACKEND="https://investsus-backend-prd.saude.gov.br/api";
var HEADERS={
  "content-type":"application/json",
  "accept":"application/json, text/plain, */*",
  "cz-aphrodite-de-peixes":"DIREME",
  "cz-milo-de-escopiao":"ENTPUBLICAFNS",
  "cz-mu-de-aries":"13/130014/"+CNPJ,
};

function buscarPagina(ano,pageNumber){
  return fetch(BACKEND+"/propostas/paginado",{
    method:"POST", credentials:"include", headers:HEADERS,
    body:JSON.stringify({filter:{ano:String(ano),cnpj:CNPJ},pageNumber:pageNumber,pageSize:100}),
  }).then(function(resp){
    if(!resp.ok) throw new Error("HTTP "+resp.status+" (ano "+ano+", p\\u00e1gina "+pageNumber+")");
    return resp.json();
  });
}

function buscarAno(ano){
  var todos=[];
  function pagina(n){
    return buscarPagina(ano,n).then(function(data){
      var itens=data.items||[];
      todos=todos.concat(itens);
      var total=data.total||itens.length;
      if(todos.length>=total||itens.length===0||n>20) return todos;
      return pagina(n+1);
    });
  }
  return pagina(1);
}

Promise.all([buscarAno(ANO_ATUAL),buscarAno(ANO_ATUAL-1)]).then(function(res){
  var todos=res[0].concat(res[1]);
  if(todos.length===0){ alert("Nenhuma proposta encontrada via API."); return; }
  var json=JSON.stringify({items:todos});
  if(!confirm("ERSUS360 \\u2014 Captura direta da API InvestSUS:\\n\\n"+todos.length+" propostas encontradas ("+ANO_ATUAL+" e "+(ANO_ATUAL-1)+").\\n\\nCopiar JSON para o clipboard?\\n(cole no ERSUS360 \\u2192 InvestSUS \\u2192 Sincronizar \\u2192 'Colar itens brutos da API')")){return;}
  navigator.clipboard.writeText(json).then(function(){
    alert("\\u2713 JSON copiado! ("+todos.length+" propostas)\\n\\nVolte ao ERSUS360 e cole em 'Colar itens brutos da API'.");
  }).catch(function(){
    prompt("Copie o JSON abaixo (Ctrl+A, Ctrl+C):",json);
  });
}).catch(function(e){
  alert("Erro ao buscar via API: "+e.message+"\\n\\nTente o outro bookmarklet (leitura da tabela da tela) como alternativa.");
});
})();`;

  const bmUrl = "javascript:" + encodeURIComponent(bmScript);

  const copiar = () => {
    navigator.clipboard.writeText(bmScript).then(() => { setCop(true); setTimeout(() => setCop(false), 2000); });
  };

  return (
    <div style={{ background: "#fff", border: "2px solid #059669", borderRadius: 10, padding: 24 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <RefreshCw size={18} color="#059669" />
        <span style={{ fontSize: 15, fontWeight: 700, color: "#1e3a5f" }}>Captura direta da API (recomendado)</span>
      </div>
      <div style={{ fontSize: 13, color: "#374151", lineHeight: 1.7, marginBottom: 16 }}>
        Chama a mesma API que o próprio portal InvestSUS usa, direto do seu navegador —
        reaproveita a sessão em que você já está logado, sem precisar copiar cookie
        nem ler a tela. Traz os dados exatamente como a API do InvestSUS os retorna.
      </div>

      {!gerado ? (
        <button style={{ background: "#059669", color: "#fff", border: "none", borderRadius: 8, padding: "10px 22px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}
          onClick={() => setGerado(true)}>
          Gerar Bookmarklet / Script de Captura
        </button>
      ) : (
        <div>
          <ol style={{ fontSize: 13, color: "#374151", lineHeight: 2, margin: "0 0 16px 16px", padding: 0 }}>
            <li>Esteja logado em <strong>investsus.saude.gov.br</strong> (qualquer página do portal)</li>
            <li>Copie o código abaixo e cole no <strong>Console do navegador</strong> (F12 → Console)</li>
            <li>Confirme o envio no diálogo que aparecer</li>
            <li>Volte para o ERSUS360 e cole em <strong>"Colar itens brutos da API"</strong>, logo abaixo</li>
          </ol>

          <div style={{ position: "relative" }}>
            <pre style={{ background: "#1e293b", color: "#e2e8f0", borderRadius: 8, padding: 16, fontSize: 11, lineHeight: 1.5, overflow: "auto", maxHeight: 200, margin: 0, whiteSpace: "pre-wrap" as const, wordBreak: "break-all" as const }}>
              {bmScript}
            </pre>
            <button
              onClick={copiar}
              style={{ position: "absolute", top: 8, right: 8, background: copiado ? "#059669" : "#334155", color: "#fff", border: "none", borderRadius: 6, padding: "5px 12px", fontSize: 11, fontWeight: 600, cursor: "pointer" }}>
              {copiado ? "✓ Copiado!" : "Copiar código"}
            </button>
          </div>

          <div style={{ marginTop: 12, display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 12, color: "#64748b" }}>Ou arraste para a barra de favoritos:</span>
            <a
              href={bmUrl}
              onClick={e => { e.preventDefault(); alert("Arraste este link para sua barra de favoritos, depois clique nele quando estiver no portal InvestSUS."); }}
              style={{ background: "#059669", color: "#fff", borderRadius: 6, padding: "5px 14px", fontSize: 12, fontWeight: 600, textDecoration: "none", display: "inline-block" }}>
              ⚡ ERSUS360 Captura API Direta
            </a>
            <span style={{ fontSize: 11, color: "#94a3b8" }}>(arraste para favoritos)</span>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Colar itens brutos capturados direto da API do InvestSUS ─────────────────
function ColarItensBrutosInvestSUS({ municipio_id }: { municipio_id: number }) {
  const qc = useQueryClient();
  const [json, setJson] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [resultado, setResultado] = useState<any>(null);
  const [erro, setErro] = useState<string | null>(null);

  const salvar = async () => {
    if (!json.trim()) return;
    setSalvando(true); setErro(null); setResultado(null);
    try {
      const dados = JSON.parse(json.trim());
      const resp = await api.post("/api/investsus/sincronizar-relay", dados);
      setResultado(resp?.data || resp);
      setJson("");
      qc.invalidateQueries({ queryKey: ["investsus-dashboard", municipio_id] });
      qc.invalidateQueries({ queryKey: ["investsus-propostas"] });
    } catch (e: any) {
      setErro(e?.response?.data?.detail || e?.message || "JSON inválido ou erro ao salvar.");
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div style={{ background: "#fff", border: "2px solid #059669", borderRadius: 10, padding: 24, marginTop: 16 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <Upload size={18} color="#059669" />
        <span style={{ fontSize: 15, fontWeight: 700, color: "#1e3a5f" }}>Colar itens brutos da API</span>
      </div>
      <div style={{ fontSize: 13, color: "#374151", marginBottom: 12 }}>
        Após rodar o script de "Captura direta da API" no InvestSUS, cole o JSON copiado abaixo e clique em Salvar.
      </div>
      <textarea
        style={{ ...S.input, minHeight: 100, resize: "vertical" as const, fontFamily: "monospace", fontSize: 11 }}
        placeholder='Cole aqui o JSON copiado (começa com {"items":[...]})'
        value={json} onChange={e => setJson(e.target.value)}
      />
      <button style={{ ...S.btn("#059669"), marginTop: 10 }} disabled={salvando || !json.trim()} onClick={salvar}>
        {salvando ? "Salvando..." : "Salvar Propostas"}
      </button>
      {erro && <div style={{ marginTop: 10, color: "#b91c1c", fontSize: 12 }}>{erro}</div>}
      {resultado && (
        <div style={{ marginTop: 10, background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 8, padding: 10, fontSize: 12, color: "#166534" }}>
          ✓ {resultado.propostas_encontradas} propostas processadas — {resultado.criadas} novas, {resultado.atualizadas} atualizadas
          {resultado.movimentacoes ? `, ${resultado.movimentacoes} mudança(s) de situação` : ""}
          {resultado.alertas ? `, ${resultado.alertas} alerta(s)` : ""}.
        </div>
      )}
    </div>
  );
}

// ── Captura da lista REAL de Propostas (tela /proposta do InvestSUS) ─────────
// Lê a(s) tabela(s) HTML da página, mapeando colunas pelo texto do cabeçalho
// (não depende de posição fixa) — mais confiável que o KPI-scan do Painel MS.
function BookmarkletCapturaPropostas() {
  const [gerado, setGerado] = useState(false);
  const [copiado, setCop] = useState(false);

  const bmScript = `(function(){
if(!location.hostname.includes("investsus.saude.gov.br")){
  alert("Execute este script NA P\\u00e1gina de PROPOSTAS do InvestSUS (investsus.saude.gov.br/proposta)");
  return;
}

function norm(s){return (s||"").toString().trim().toLowerCase().normalize("NFD").replace(/[\\u0300-\\u036f]/g,"");}
function parseReais(s){
  if(s==null)return null;
  var c=s.toString().replace(/[^\\d,.\\-]/g,"");
  if(!c)return null;
  var neg=c.indexOf("-")>=0; c=c.replace("-","");
  c=c.replace(/\\./g,"").replace(",",".");
  var n=parseFloat(c);
  if(isNaN(n))return null;
  return neg?-n:n;
}

// Cabeçalhos confirmados na tela real de Propostas do InvestSUS:
// N. Proposta | Tipo de Recurso | Tipo | Situação | Instrumento | Valor
// "exato" tem prioridade sobre "contém", para não confundir "Tipo" com "Tipo de Recurso".
var MAPA=[
  {campo:"numero_proposta", exatos:["n proposta","no proposta","numero proposta"], chaves:["proposta","codigo"]},
  {campo:"tipo_recurso",    exatos:["tipo de recurso"], chaves:["tipo de recurso","recurso"]},
  {campo:"tipo",            exatos:["tipo"], chaves:[]},
  {campo:"situacao",        exatos:["situacao"], chaves:["situacao","status","fase"]},
  {campo:"instrumento",     exatos:["instrumento"], chaves:["instrumento"]},
  {campo:"parlamentar",     exatos:[], chaves:["parlamentar","autor","autoria"]},
  {campo:"valor",           exatos:["valor"], chaves:["valor"]},
  {campo:"exercicio",       exatos:[], chaves:["ano","exercicio"]},
];

var propostas=[];
var tabelasLidas=0;

document.querySelectorAll("table").forEach(function(tbl){
  var linhas=Array.from(tbl.querySelectorAll("tr"));
  if(linhas.length<2) return;
  var headerCells=Array.from(linhas[0].querySelectorAll("th,td")).map(function(c){return norm(c.textContent);});
  if(headerCells.length<2) return;

  var colunaPorCampo={};
  var usadas={};
  MAPA.forEach(function(m){
    var idx=-1;
    for(var i=0;i<headerCells.length;i++){
      if(usadas[i]) continue;
      if(m.exatos.indexOf(headerCells[i])>=0){ idx=i; break; }
    }
    if(idx<0){
      for(var i=0;i<headerCells.length;i++){
        if(usadas[i]) continue;
        if(m.chaves.some(function(k){return headerCells[i].indexOf(k)>=0;})){ idx=i; break; }
      }
    }
    if(idx>=0){ colunaPorCampo[m.campo]=idx; usadas[idx]=true; }
  });
  if(colunaPorCampo.numero_proposta===undefined && colunaPorCampo.situacao===undefined) return;
  tabelasLidas++;

  linhas.slice(1).forEach(function(tr){
    var cells=Array.from(tr.querySelectorAll("td"));
    if(cells.length<2) return;
    var texto=function(campo){
      var i=colunaPorCampo[campo];
      return i!==undefined && cells[i] ? cells[i].textContent.trim() : "";
    };
    var numero=texto("numero_proposta");
    if(!numero || numero==="-") return;
    propostas.push({
      numero_proposta:      numero,
      numero_instrumento:   texto("instrumento"),
      parlamentar:          texto("parlamentar"),
      tipo_recurso_raw:     texto("tipo_recurso"),
      tipo_raw:             texto("tipo"),
      situacao_raw:         texto("situacao"),
      valor_global:         parseReais(texto("valor")) || 0,
      exercicio:            parseInt(texto("exercicio"),10) || new Date().getFullYear(),
    });
  });
});

if(propostas.length===0){
  alert("Nenhuma tabela de propostas reconhecida nesta p\\u00e1gina.\\nAbra investsus.saude.gov.br/proposta (lista completa) e tente de novo.\\nTabelas encontradas na p\\u00e1gina: "+document.querySelectorAll("table").length);
  return;
}

var payload={propostas:propostas, repasses:[], sincronizado_em:new Date().toISOString()};
var json=JSON.stringify(payload,null,0);

if(!confirm("ERSUS360 \\u2014 Captura de Propostas InvestSUS:\\n\\n"+propostas.length+" propostas encontradas em "+tabelasLidas+" tabela(s).\\n\\nCopiar JSON para o clipboard?\\n(cole no ERSUS360 \\u2192 InvestSUS \\u2192 Sincronizar \\u2192 'Colar propostas capturadas')")){return;}

navigator.clipboard.writeText(json).then(function(){
  alert("\\u2713 JSON copiado! ("+propostas.length+" propostas)\\n\\nAgora:\\n1. V\\u00e1 para o ERSUS360 \\u2192 InvestSUS \\u2192 Sincronizar\\n2. Role at\\u00e9 'Colar propostas capturadas'\\n3. Ctrl+V no campo e clique Salvar");
}).catch(function(){
  prompt("Copie o JSON abaixo (Ctrl+A, Ctrl+C):",json);
});
})();`;

  const bmUrl = "javascript:" + encodeURIComponent(bmScript);

  const copiar = () => {
    navigator.clipboard.writeText(bmScript).then(() => { setCop(true); setTimeout(() => setCop(false), 2000); });
  };

  return (
    <div style={{ background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: 24 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <FileText size={18} color="#7c3aed" />
        <span style={{ fontSize: 15, fontWeight: 700, color: "#1e3a5f" }}>Capturar a lista REAL de Propostas (InvestSUS)</span>
      </div>
      <div style={{ fontSize: 13, color: "#374151", lineHeight: 1.7, marginBottom: 16 }}>
        Lê a tabela de propostas da tela <code>investsus.saude.gov.br/proposta</code> enquanto você
        está logado — captura número, situação, objeto e valores diretamente do que está na tela,
        sem depender do Railway alcançar o portal.
      </div>

      {!gerado ? (
        <button style={{ background: "#7c3aed", color: "#fff", border: "none", borderRadius: 8, padding: "10px 22px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}
          onClick={() => setGerado(true)}>
          Gerar Bookmarklet / Script de Captura
        </button>
      ) : (
        <div>
          <ol style={{ fontSize: 13, color: "#374151", lineHeight: 2, margin: "0 0 16px 16px", padding: 0 }}>
            <li>Abra <strong>investsus.saude.gov.br/proposta</strong> (lista completa de propostas)</li>
            <li>Copie o código abaixo e cole no <strong>Console do navegador</strong> (F12 → Console)</li>
            <li>Confirme o envio no diálogo que aparecer</li>
            <li>Volte para o ERSUS360 e cole em <strong>"Colar propostas capturadas"</strong>, logo abaixo</li>
          </ol>

          <div style={{ position: "relative" }}>
            <pre style={{ background: "#1e293b", color: "#e2e8f0", borderRadius: 8, padding: 16, fontSize: 11, lineHeight: 1.5, overflow: "auto", maxHeight: 200, margin: 0, whiteSpace: "pre-wrap" as const, wordBreak: "break-all" as const }}>
              {bmScript}
            </pre>
            <button
              onClick={copiar}
              style={{ position: "absolute", top: 8, right: 8, background: copiado ? "#059669" : "#334155", color: "#fff", border: "none", borderRadius: 6, padding: "5px 12px", fontSize: 11, fontWeight: 600, cursor: "pointer" }}>
              {copiado ? "✓ Copiado!" : "Copiar código"}
            </button>
          </div>

          <div style={{ marginTop: 12, display: "flex", alignItems: "center", gap: 10 }}>
            <span style={{ fontSize: 12, color: "#64748b" }}>Ou arraste para a barra de favoritos:</span>
            <a
              href={bmUrl}
              onClick={e => { e.preventDefault(); alert("Arraste este link para sua barra de favoritos, depois clique nele quando estiver na página de Propostas do InvestSUS."); }}
              style={{ background: "#7c3aed", color: "#fff", borderRadius: 6, padding: "5px 14px", fontSize: 12, fontWeight: 600, textDecoration: "none", display: "inline-block" }}>
              📋 ERSUS360 Captura Propostas
            </a>
            <span style={{ fontSize: 11, color: "#94a3b8" }}>(arraste para favoritos)</span>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Colar propostas capturadas (JSON do bookmarklet de Propostas) ────────────
function ColarPropostasInvestSUS({ municipio_id }: { municipio_id: number }) {
  const qc = useQueryClient();
  const [json, setJson] = useState("");
  const [salvando, setSalvando] = useState(false);
  const [resultado, setResultado] = useState<any>(null);
  const [erro, setErro] = useState<string | null>(null);

  const salvar = async () => {
    if (!json.trim()) return;
    setSalvando(true); setErro(null); setResultado(null);
    try {
      const dados = JSON.parse(json.trim());
      const resp = await api.post("/api/investsus/sincronizar-dados", dados);
      setResultado(resp?.data || resp);
      setJson("");
      qc.invalidateQueries({ queryKey: ["investsus-dashboard", municipio_id] });
      qc.invalidateQueries({ queryKey: ["investsus-propostas"] });
    } catch (e: any) {
      setErro(e?.response?.data?.detail || e?.message || "JSON inválido ou erro ao salvar.");
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div style={{ background: "#fff", border: "1px solid #e5e7eb", borderRadius: 10, padding: 24, marginTop: 16 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 8 }}>
        <Upload size={18} color="#7c3aed" />
        <span style={{ fontSize: 15, fontWeight: 700, color: "#1e3a5f" }}>Colar propostas capturadas</span>
      </div>
      <div style={{ fontSize: 13, color: "#374151", marginBottom: 12 }}>
        Após rodar o script de captura de Propostas no InvestSUS, cole o JSON copiado abaixo e clique em Salvar.
      </div>
      <textarea
        style={{ ...S.input, minHeight: 100, resize: "vertical" as const, fontFamily: "monospace", fontSize: 11 }}
        placeholder='Cole aqui o JSON copiado (começa com {"propostas":[...]})'
        value={json} onChange={e => setJson(e.target.value)}
      />
      <button style={{ ...S.btn("#7c3aed"), marginTop: 10 }} disabled={salvando || !json.trim()} onClick={salvar}>
        {salvando ? "Salvando..." : "Salvar Propostas"}
      </button>
      {erro && <div style={{ marginTop: 10, color: "#b91c1c", fontSize: 12 }}>{erro}</div>}
      {resultado && (
        <div style={{ marginTop: 10, background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 8, padding: 10, fontSize: 12, color: "#166534" }}>
          ✓ {resultado.propostas_encontradas} propostas processadas — {resultado.criadas} novas, {resultado.atualizadas} atualizadas
          {resultado.movimentacoes ? `, ${resultado.movimentacoes} mudança(s) de situação` : ""}
          {resultado.alertas ? `, ${resultado.alertas} alerta(s)` : ""}.
        </div>
      )}
    </div>
  );
}

export default function InvestSUS() {
  const [aba, setAba] = useState<"painel" | "repasses" | "recursos" | "limites" | "propostas" | "execucao" | "monitoramento" | "contas" | "alertas" | "relatorio">("painel");
  const [repassePropostaId, setRepassePropostaId] = useState<number | null>(null);
  const [propostaSelecionada, setPropostaSelecionada] = useState<any>(null);
  const [execPropostaId, setExecPropostaId] = useState<number | null>(null);
  const [snapMsg, setSnapMsg] = useState<string | null>(null);
  const [mostrarPortalMS, setMostrarPortalMS] = useState(false);
  const [sincAberto, setSincAberto] = useState(false);
  const [tipoRecurso, setTipoRecurso] = useState("");
  const municipio_id = 1; // TODO: pegar do contexto de autenticação
  const qc = useQueryClient();

  // Lê ?snap= da URL (dados enviados pelo bookmarklet), salva no backend
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const snap = params.get("snap");
    if (!snap) return;
    try {
      const dados = JSON.parse(decodeURIComponent(escape(atob(snap))));
      api.post("/api/investsus/snapshot", dados).then(() => {
        setSnapMsg("✓ Dados do InvestSUS capturados e salvos com sucesso!");
        qc.invalidateQueries({ queryKey: ["investsus-snapshot"] });
        // Remove o parâmetro da URL sem recarregar
        const url = new URL(window.location.href);
        url.searchParams.delete("snap");
        window.history.replaceState({}, "", url.toString());
      }).catch(() => setSnapMsg("Erro ao salvar snapshot — verifique se está logado."));
    } catch {
      // ignora snap inválido
    }
  }, []);

  const abas = [
    { key: "painel",    label: "Painel de Propostas",      icone: <BarChart3 size={13} /> },
    { key: "repasses",  label: "Repasses e Planos",        icone: <DollarSign size={13} /> },
    { key: "recursos",  label: "Recursos Disponíveis",     icone: <Users size={13} /> },
    { key: "limites",   label: "Limites",                  icone: <ArrowDownWideNarrow size={13} /> },
    { key: "propostas", label: "Propostas",                icone: <FileText size={13} /> },
    { key: "execucao",  label: "Execução das Propostas",   icone: <Wrench size={13} /> },
    { key: "monitoramento", label: "Monitoramento de Execução", icone: <History size={13} /> },
    { key: "contas",    label: "Regularização de Contas",  icone: <ShieldCheck size={13} /> },
    { key: "alertas",   label: "Pendências e Alertas",     icone: <Bell size={13} /> },
    { key: "relatorio", label: "Relatórios",               icone: <Download size={13} /> },
  ] as const;

  return (
    <div style={S.page}>
      {/* Cabeçalho */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 16, flexWrap: "wrap" as const, gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <Landmark size={20} color="#1e3a5f" />
          <div>
            <div style={{ fontSize: 18, fontWeight: 800, color: "#1e3a5f", lineHeight: 1.2 }}>InvestSUS</div>
            <div style={{ fontSize: 11, color: "#6b7280" }}>Emendas, Propostas e Execução · FMS {localStorage.getItem("ersus_municipio") ?? ""}</div>
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div style={{ fontSize: 11, color: "#64748b", textAlign: "right" as const }}>
            <div>Fonte: InvestSUS / MS</div>
            <div>Atualização: manual auditável</div>
          </div>
          <SincronizacaoAutomatica municipio_id={municipio_id} onAbrirSincronizar={() => setSincAberto(true)} />
          <button style={{ ...S.btn("#1e3a5f"), padding: "7px 14px" }} onClick={() => setSincAberto(true)}>
            <RefreshCw size={13} /> Sincronizar
          </button>
        </div>
      </div>

      {/* Notificação de snapshot recém-capturado */}
      {snapMsg && (
        <div style={{ background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 8, padding: "10px 16px", marginBottom: 12, display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ color: "#166534", fontWeight: 600, fontSize: 13 }}>{snapMsg}</span>
          <button onClick={() => setSnapMsg(null)} style={{ background: "none", border: "none", cursor: "pointer", color: "#6b7280", fontSize: 16 }}>×</button>
        </div>
      )}

      {/* Abas */}
      {!propostaSelecionada && (
        <div style={{ display: "flex", gap: 6, marginBottom: 16, flexWrap: "wrap" as const }}>
          {abas.map(({ key, label, icone }) => (
            <button key={key} style={{ ...S.tab(aba === key), display: "flex", alignItems: "center", gap: 5 }}
              onClick={() => { setAba(key as typeof aba); setExecPropostaId(null); setRepassePropostaId(null); }}>
              {icone} {label}
            </button>
          ))}
        </div>
      )}

      {/* Conteúdo */}
      {propostaSelecionada ? (
        <DetalheProposta
          id={propostaSelecionada.id}
          municipio_id={municipio_id}
          onVoltar={() => setPropostaSelecionada(null)}
        />
      ) : aba === "painel" ? (
        <div>
          <DashboardInvestSUS municipio_id={municipio_id} onSelect={setPropostaSelecionada}
            tipoRecurso={tipoRecurso} setTipoRecurso={setTipoRecurso} />
          <div style={{ marginTop: 14 }}>
            <button
              style={{ ...S.btn(), display: "flex", alignItems: "center", gap: 6, marginBottom: mostrarPortalMS ? 12 : 0 }}
              onClick={() => setMostrarPortalMS(v => !v)}>
              {mostrarPortalMS ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
              Dados do Portal InvestSUS (MS)
            </button>
            {mostrarPortalMS && <PainelPortalInvestSUS municipio_id={municipio_id} />}
          </div>
        </div>
      ) : aba === "repasses" ? (
        <RepassesPlanos propostaId={repassePropostaId} setPropostaId={setRepassePropostaId}
          onPlanilhaCompleta={(id) => { setExecPropostaId(id); setAba("execucao"); }} />
      ) : aba === "recursos" ? (
        <RecursosDisponiveis municipio_id={municipio_id} onSincronizar={() => setSincAberto(true)} />
      ) : aba === "limites" ? (
        <AbaLimites />
      ) : aba === "propostas" ? (
        <PropostasDetalhadas municipio_id={municipio_id} onSelect={setPropostaSelecionada}
          tipoRecurso={tipoRecurso} setTipoRecurso={setTipoRecurso} />
      ) : aba === "execucao" ? (
        <ExecucaoFinanceira propostaId={execPropostaId} setPropostaId={setExecPropostaId} onAbrirProposta={setPropostaSelecionada} />
      ) : aba === "monitoramento" ? (
        <MonitoramentoExecucao onAbrirProposta={setPropostaSelecionada} />
      ) : aba === "contas" ? (
        <RegularizacaoContas onAbrirProposta={setPropostaSelecionada} />
      ) : aba === "alertas" ? (
        <div>
          <AlertasGlobais municipio_id={municipio_id} />
          <div style={{ marginTop: 14 }}>
            <AlertasExecucao onAbrir={(id) => { setExecPropostaId(id); setAba("execucao"); }} />
          </div>
        </div>
      ) : (
        <div>
          <BarraTipoRecurso valor={tipoRecurso} onChange={setTipoRecurso} />
          <RelatoriosExecucao tipoRecurso={tipoRecurso} />
          <RelatorioAcompanhamento municipio_id={municipio_id} tipoRecurso={tipoRecurso} />
        </div>
      )}

      {/* Painel de Sincronização — modal acionado pelo botão do cabeçalho */}
      {sincAberto && (
        <div role="dialog" aria-modal="true" onClick={() => setSincAberto(false)} style={{
          position: "fixed", inset: 0, background: "rgba(15,23,42,.55)", zIndex: 1000,
          display: "flex", alignItems: "flex-start", justifyContent: "center", padding: "40px 16px", overflowY: "auto" as const,
        }}>
          <div onClick={e => e.stopPropagation()} style={{ background: "#f8fafc", color: "#111827", borderRadius: 12, width: "100%", maxWidth: 720, padding: 20 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <div style={{ fontSize: 15, fontWeight: 800, color: "#1e3a5f" }}>Sincronização e Importação</div>
              <button onClick={() => setSincAberto(false)} style={{ background: "none", border: "none", cursor: "pointer", color: "#6b7280" }}>
                <X size={18} />
              </button>
            </div>
            <SincronizarInvestSUS municipio_id={municipio_id} />
            <div style={{ marginTop: 16, borderTop: "1px solid #e2e8f0", paddingTop: 16 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: "#1e3a5f", marginBottom: 8 }}>Importação manual via CSV</div>
              <ImportacaoAssistida municipio_id={municipio_id} />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
