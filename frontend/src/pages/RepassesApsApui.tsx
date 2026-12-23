/**
 * RepassesApsApui — Módulo Financeiro ERSUS360 — Apuí/AM
 *
 * Estrutura em 3 abas:
 *   1. Atenção Primária — e-Gestor APS  (dados de competência, parcelas, componentes, equipes)
 *   2. Repasses do FNS                  (transferências fundo a fundo, classificadas por tipo)
 *   3. Conciliação e-Gestor APS × FNS   (comparativo sem dupla contagem)
 *
 * Design: inline styles exclusivamente (sem Tailwind — não instalado no projeto).
 */
import { escHtml } from "../lib/html";
import { useState, useMemo, useEffect } from "react";
import { lazy, Suspense } from "react";
import RepassesFnsPanel from "./RepassesFnsPanel";
import ConciliacaoFnsPanel from "./ConciliacaoFnsPanel";
const MatrizFnsRaw = lazy(() => import("./MatrizFns"));
const MatrizFnsLazy = () => (
  <Suspense fallback={<div style={{ padding: 60, textAlign: "center", color: "#6b7280" }}>Carregando…</div>}>
    <MatrizFnsRaw />
  </Suspense>
);
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import { apiPost, apiPut, api } from "../lib/api";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell, ReferenceLine,
} from "recharts";
import {
  ChevronDown, ChevronRight, CheckCircle, CheckCircle2, AlertTriangle,
  XCircle, ExternalLink, RefreshCw, TrendingUp, TrendingDown,
  DollarSign, Calendar, BarChart2, FileText, Download,
  Search, Filter, X, Clock,
} from "lucide-react";
import { apiGet } from "../lib/api";

// ─── Design tokens (alinhados com App.tsx) ────────────────────────────────────
const C = {
  blue:      "#1565c0",
  blueDark:  "#0f1b2d",
  blueMid:   "#1e3a5f",
  blueLight: "#e3f0ff",
  blueBdr:   "#bfdbfe",
  green:    "#16a34a",
  greenBg:   "#f0fdf4",
  greenBdr:  "#bbf7d0",
  amber:     "#d97706",
  amberBg:   "#fffbeb",
  amberBdr:  "#fde68a",
  red:       "#dc2626",
  redBg:     "#fef2f2",
  redBdr:    "#fecaca",
  gray:      "#6b7280",
  grayLight: "#f4f6f8",
  grayBdr:   "#e4e7ec",
  grayBdr2:  "#d1d5db",
  textPri:   "#111827",
  textSec:   "#6b7280",
  textMut:   "#9ca3af",
  money:     "#059669",
  white:     "#ffffff",
  rowHover:  "#f8faff",
  rowAlt:    "#fafbfc",
};

// ─── Tipos ────────────────────────────────────────────────────────────────────
type SituacaoFns = "pago_confere" | "pago_com_diferenca" | "aguardando_pagamento_fns" | "fns_indisponivel";
interface PagamentoFnsResumo {
  situacao: SituacaoFns; total_pago_fns: number | null; diferenca: number | null;
  datas_pagamento?: string[]; mes_pagamento_previsto: string;
}
interface CompetenciaResumo {
  competencia: string; mes: string; parcela: string; nu_parcela: string;
  total_oficial: number; conciliado: boolean; fonte_situacao: string; coletado_em: string;
  listada_portal?: boolean | null; pagamento_fns?: PagamentoFnsResumo | null;
}
interface OrdemFns { ob: string; data?: string; valor: number; competencia_fns?: string; portaria?: string; descricao?: string }
interface PlanoConferencia {
  co_seq: number; descricao: string; vl_egestor: number; vl_fns: number | null;
  diferenca: number | null; situacao: "confere" | "diferenca" | "aguardando_pagamento" | "fns_indisponivel";
  ordens: OrdemFns[];
}
interface ConferenciaFns extends PagamentoFnsResumo {
  nu_parcela: string; competencia_cnes: string; total_egestor: number;
  meses_consultados: string[]; planos: PlanoConferencia[];
  outros_creditos_aps: OrdemFns[]; total_outros_creditos_aps?: number;
}
interface Componente {
  co_seq: number; descricao: string; descricao_original: string;
  gestao: string; vl_custeio: number; vl_implantacao: number; vl_total: number;
}
interface CompetenciaDetalhe {
  competencia: string; mes: string; parcela: string; nu_parcela: string;
  nu_comp_cnes: string; co_processo?: number; total_oficial: number;
  soma_componentes: number; conciliado: boolean; componentes: Componente[];
  fonte: string; fonte_situacao: string; coletado_em: string;
  data_consulta_egestor?: string;
}
interface DetalhadoData {
  competencia: string; parcela: string; populacao: number;
  faixa_equidade_esf: string; classificacao_vinculo_esf: string;
  classificacao_qualidade_esf: string; classificacao_qualidade_emulti: string;
  esf: { qt_pagas: number; qt_100pct: number; qt_75pct: number; qt_teto?: number;
    vl_fixo: number; vl_vinculo: number; vl_qualidade: number; vl_total_bruto: number; };
  eap: { qt_pagas: number; vl_total_bruto: number };
  emulti: { qt_pagas: number; qt_estrategica: number; qt_atend_remoto: number; vl_custeio: number; vl_qualidade: number; vl_atend_remoto: number; vl_total: number;
    qt_ampliada?: number; qt_complementar?: number; qt_intermunicipal?: number;
    vl_implantacao?: number; vl_qualidade_adicional?: number; vl_padi?: number;
    qt_teto_complementar?: number; qt_teto_ampliada?: number; };
  esb: { qt_40h_pagas_modal_i: number; qt_uom: number; vl_esb_40h: number;
    vl_qualidade_40h: number; vl_uom: number; vl_lrpd_municipal: number; vl_total_sb_calculado: number;
    qt_40h_pagas_modal_ii?: number; qt_ch_dif_20h_pagas?: number; qt_ch_dif_30h_pagas?: number;
    vl_ch_diferenciada?: number; vl_ch_dif_qualidade?: number; vl_qualidade_extra_40h?: number;
    vl_implantacao?: number; vl_uom_implantacao?: number; vl_ceo_municipal?: number; vl_ceo_estadual?: number;
    vl_lrpd_estadual?: number; vl_sesb?: number; vl_sesb_desempenho?: number;
    lrpd_ultimo_pago?: { nu_parcela: string; parcela?: string; valor: number } | null; };
  acs: { qt_teto: number; qt_direto_pago: number; vl_total: number };
  esfrb: { qt_pagas: number; vl_custeio: number; vl_qualidade: number; vl_vinculo: number; vl_extra: number; vl_total: number };
  microscopistas: { qt_pagos: number; vl_total: number };
  per_capita: { populacao: number; vl_pagamento: number };
  tetos: { esf: number; eap: number; emulti_estrategica: number; sb_40h: number };
  resumo_planos?: { plano: string; vl_integral: number | null; vl_ajuste: number | null; vl_desconto: number | null; vl_efetivo: number | null }[];
  fonte_situacao: string; coletado_em: string;
}
interface ListaResponse {
  meta: Record<string, unknown>; ano_ciclo: number; data_consulta_egestor: string;
  coletado_em: string; total_periodo: number; competencias: CompetenciaResumo[];
  total_pago?: number; parcelas_aguardando_fns?: string[];
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
// Detalhe da eSB: todos os recursos de saúde bucal da parcela (custeio, qualidade, UOM, CEO, LRPD,
// Sesb...), para a soma das partes fechar com o valor total. LRPD aparece mesmo zerado.
function detalheEsb(e: DetalhadoData["esb"]): string {
  const partes: [string, number | undefined, boolean?][] = [
    ["C", e.vl_esb_40h, true],
    ["Q", (e.vl_qualidade_40h || 0) + (e.vl_qualidade_extra_40h || 0), true],
    ["Impl.", e.vl_implantacao],
    ["CH dif.", (e.vl_ch_diferenciada || 0) + (e.vl_ch_dif_qualidade || 0)],
    ["UOM", (e.vl_uom || 0) + (e.vl_uom_implantacao || 0)],
    ["CEO", (e.vl_ceo_municipal || 0) + (e.vl_ceo_estadual || 0)],
    // LRPD zerado na parcela: exibe o último LRPD pago pelo e-Gestor (só no detalhe).
    ["LRPD", ((e.vl_lrpd_municipal || 0) + (e.vl_lrpd_estadual || 0)) || e.lrpd_ultimo_pago?.valor || 0, true],
    ["Sesb", (e.vl_sesb || 0) + (e.vl_sesb_desempenho || 0)],
  ];
  return partes.filter(([, v, sempre]) => sempre || v).map(([r, v]) => `${r} ${BRL(v || 0)}`).join(" · ");
}

const BRL = (v: number | null | undefined) =>
  v == null ? "—" : new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(v);
const BRLc = (v: number) =>
  new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL", maximumFractionDigits: 0 }).format(v);
const pct = (p: number, t: number) => t > 0 ? ((p / t) * 100).toFixed(1) + "%" : "—";

const COMP_COLORS: Record<number, string> = {
  8: "#1565c0", 10: "#059669", 2: "#d97706",
  11: "#ea580c", 9: "#7c3aed", 12: "#0891b2", 16: "#db2777", 7: "#65a30d",
};

// ─── Componentes base ─────────────────────────────────────────────────────────

function Badge({ cor, bg, bdr, children }: { cor: string; bg: string; bdr: string; children: React.ReactNode }) {
  return (
    <span style={{
      display: "inline-flex", alignItems: "center", gap: 4,
      background: bg, color: cor, border: `1px solid ${bdr}`,
      borderRadius: 20, padding: "2px 10px", fontSize: 11, fontWeight: 700,
      whiteSpace: "nowrap" as const,
    }}>{children}</span>
  );
}

function BadgeConciliacao({ ok }: { ok: boolean }) {
  return ok
    ? <Badge cor={C.green} bg={C.greenBg} bdr={C.greenBdr}><CheckCircle size={11} /> Conciliado</Badge>
    : <Badge cor={C.red} bg={C.redBg} bdr={C.redBdr}><XCircle size={11} /> Divergência</Badge>;
}

function BadgePagamentoFns({ p }: { p?: PagamentoFnsResumo | null }) {
  if (!p) return null;
  if (p.situacao === "pago_confere")
    return <Badge cor={C.green} bg={C.greenBg} bdr={C.greenBdr}><CheckCircle size={11} /> FNS confere</Badge>;
  if (p.situacao === "pago_com_diferenca")
    return <Badge cor={C.amber} bg={C.amberBg} bdr={C.amberBdr}><AlertTriangle size={11} /> FNS ≠ e-Gestor</Badge>;
  if (p.situacao === "aguardando_pagamento_fns")
    return <Badge cor={C.blue} bg={C.blueLight} bdr={C.blueBdr}><Clock size={11} /> Aguardando FNS</Badge>;
  return <Badge cor={C.gray} bg={C.grayLight} bdr={C.grayBdr}>FNS indisponível</Badge>;
}

function BadgeFonte() {
  return (
    <a href="https://relatorioaps.saude.gov.br" target="_blank" rel="noopener noreferrer"
      style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 11,
        color: C.blue, textDecoration: "none", fontWeight: 600 }}>
      e-Gestor APS <ExternalLink size={10} />
    </a>
  );
}

function BadgeClass({ val }: { val: string }) {
  const map: Record<string, [string, string, string]> = {
    BOM: [C.green, C.greenBg, C.greenBdr],
    REGULAR: [C.amber, C.amberBg, C.amberBdr],
  };
  const [cor, bg, bdr] = map[val?.toUpperCase()] ?? [C.gray, C.grayLight, C.grayBdr];
  return <Badge cor={cor} bg={bg} bdr={bdr}>{val}</Badge>;
}

// ─── Tooltip personalizado do gráfico ────────────────────────────────────────
// A parcela AAAAMM do e-Gestor é paga pelo FNS no mês MM/AAAA (ex.: 202610 → paga em OUT/2026);
// o rótulo "competência" (ex.: AGO/2026) é o mês de referência do CNES dessa parcela.
const MESES_PG = ["JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT", "NOV", "DEZ"];
function mesPagamento(nuParcela?: string): string {
  if (!nuParcela || !/^\d{6}$/.test(nuParcela)) return "—";
  return `${MESES_PG[Number(nuParcela.slice(4)) - 1]}/${nuParcela.slice(0, 4)}`;
}

function ChartTooltip({ active, payload, label }: { active?: boolean; payload?: {value: number; payload?: any}[]; label?: string }) {
  if (!active || !payload?.length) return null;
  const ref = payload[0].payload?.referencia;
  return (
    <div style={{
      background: C.white, border: `1px solid ${C.grayBdr}`,
      borderRadius: 8, padding: "10px 14px", boxShadow: "0 4px 12px rgba(0,0,0,.1)",
    }}>
      <div style={{ fontSize: 12, fontWeight: 700, color: C.textPri, marginBottom: 2 }}>Paga em {label}</div>
      {ref && <div style={{ fontSize: 11, color: C.textSec, marginBottom: 4 }}>Competência CNES {ref}</div>}
      <div style={{ fontSize: 14, fontWeight: 800, color: C.money }}>
        {BRLc(payload[0].value)}
      </div>
    </div>
  );
}

// ─── Card de sumário ─────────────────────────────────────────────────────────
function SummaryCard({
  titulo, valor, subtitulo, Icon, cor, corBg, variacao,
}: {
  titulo: string; valor: string; subtitulo?: string;
  Icon: React.ElementType; cor: string; corBg: string; variacao?: number | null;
}) {
  return (
    <div style={{
      background: C.white, border: `1px solid ${C.grayBdr}`,
      borderRadius: 12, padding: "18px 20px",
      boxShadow: "0 1px 4px rgba(0,0,0,.04)",
      display: "flex", flexDirection: "column" as const, gap: 8, flex: "1 1 0", minWidth: 0,
    }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <span style={{ fontSize: 12, fontWeight: 600, color: C.textSec, textTransform: "uppercase" as const, letterSpacing: "0.04em" }}>
          {titulo}
        </span>
        <div style={{ background: corBg, borderRadius: 8, padding: 8, display: "flex" }}>
          <Icon size={16} color={cor} />
        </div>
      </div>
      <div style={{ fontSize: 24, fontWeight: 800, color: C.textPri, lineHeight: 1.1, fontVariantNumeric: "tabular-nums" }}>
        {valor}
      </div>
      {(subtitulo || variacao != null) && (
        <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, color: C.textSec }}>
          {variacao != null && (
            <span style={{
              display: "inline-flex", alignItems: "center", gap: 3, fontWeight: 700,
              color: variacao >= 0 ? C.green : C.red,
            }}>
              {variacao >= 0 ? <TrendingUp size={12} /> : <TrendingDown size={12} />}
              {variacao >= 0 ? "+" : ""}{variacao.toFixed(1)}%
            </span>
          )}
          {subtitulo && <span>{subtitulo}</span>}
        </div>
      )}
    </div>
  );
}

// ─── Painel de equipes ────────────────────────────────────────────────────────
function PainelEquipes({ nuParcela }: { nuParcela: string }) {
  const { data, isLoading, error } = useQuery<DetalhadoData>({
    queryKey: ["repasse-detalhado", nuParcela],
    queryFn: () => apiGet(`/api/repasses-aps/detalhado/${nuParcela}`),
    staleTime: 300_000,
  });

  if (isLoading) return (
    <div style={{ padding: "20px 0", color: C.textSec, fontSize: 13, display: "flex", alignItems: "center", gap: 8 }}>
      <RefreshCw size={14} style={{ animation: "spin 1s linear infinite" }} /> Consultando e-Gestor APS…
    </div>
  );
  if (error || !data) return (
    <p style={{ color: C.red, fontSize: 13 }}>Não foi possível obter detalhamento de equipes.</p>
  );

  const { esf, eap, emulti, esb, acs, esfrb, microscopistas, per_capita, tetos } = data;
  // Desconto oficial do plano eSF/eAP publicado pelo e-Gestor (resumo por plano orçamentário)
  const descontoEsf = (data.resumo_planos ?? []).find(r =>
    /sa[uú]de da fam[ií]lia/i.test(r.plano) && (r.vl_desconto ?? 0) !== 0);

  const indicadores = [
    { label: "Equidade eSF",     val: data.faixa_equidade_esf },
    { label: "Vínculo eSF/eAP",  val: data.classificacao_vinculo_esf },
    { label: "Qualidade eSF",    val: data.classificacao_qualidade_esf },
    { label: "Qualidade eMulti", val: data.classificacao_qualidade_emulti },
  ];

  const equipes = [
    { cor: "#1565c0", nome: "eSF — Saúde da Família",   qtd: `${esf.qt_pagas}`, teto: tetos.esf,   vl: esf.vl_total_bruto,      det: `F ${BRL(esf.vl_fixo)} · V ${BRL(esf.vl_vinculo)} · Q ${BRL(esf.vl_qualidade)}` },
    { cor: "#93c5fd", nome: "eAP — Atenção Primária",   qtd: `${eap.qt_pagas}`, teto: tetos.eap,   vl: eap.vl_total_bruto,     det: eap.qt_pagas === 0 ? "Sem equipes pagas" : "", dim: true },
    { cor: "#7c3aed", nome: "eMulti — Multiprofissional", qtd: `${emulti.qt_pagas} (${[
        emulti.qt_estrategica ? `${emulti.qt_estrategica} estratégica` : "",
        emulti.qt_ampliada ? `${emulti.qt_ampliada} ampliada` : "",
        emulti.qt_complementar ? `${emulti.qt_complementar} complementar` : "",
        emulti.qt_intermunicipal ? `${emulti.qt_intermunicipal} intermunicipal` : "",
      ].filter(Boolean).join(", ") || "—"}${emulti.qt_atend_remoto ? ` · ${emulti.qt_atend_remoto} c/ atend. remoto` : ""})`,
      teto: `${tetos.emulti_estrategica} estr.${emulti.qt_teto_complementar ? ` + ${emulti.qt_teto_complementar} compl.` : ""}${emulti.qt_teto_ampliada ? ` + ${emulti.qt_teto_ampliada} ampl.` : ""}`,
      vl: emulti.vl_total, det: [
        `C ${BRL(emulti.vl_custeio)}`,
        `Q ${BRL(emulti.vl_qualidade)}`,
        ...(emulti.vl_qualidade_adicional ? [`Q adic. ${BRL(emulti.vl_qualidade_adicional)}`] : []),
        ...(emulti.vl_atend_remoto > 0 ? [`AR ${BRL(emulti.vl_atend_remoto)}`] : []),
        ...(emulti.vl_implantacao ? [`Impl. ${BRL(emulti.vl_implantacao)}`] : []),
        ...(emulti.vl_padi ? [`PADI ${BRL(emulti.vl_padi)}`] : []),
      ].join(" · ") },
    { cor: "#059669", nome: "eSB — Saúde Bucal",         qtd: [
        `${(esb.qt_40h_pagas_modal_i || 0) + (esb.qt_40h_pagas_modal_ii || 0)}`,
        (esb.qt_ch_dif_20h_pagas || 0) + (esb.qt_ch_dif_30h_pagas || 0) ? `${(esb.qt_ch_dif_20h_pagas || 0) + (esb.qt_ch_dif_30h_pagas || 0)} CH dif.` : "",
        esb.qt_uom ? `${esb.qt_uom} UOM` : "",
      ].filter(Boolean).join(" + "), teto: tetos.sb_40h, vl: esb.vl_total_sb_calculado, det: detalheEsb(esb) },
    { cor: "#d97706", nome: "ACS — Agentes Comunitários",qtd: `${acs.qt_direto_pago}`, teto: acs.qt_teto, vl: acs.vl_total, det: acs.qt_direto_pago > 0 ? `${BRL(acs.vl_total / acs.qt_direto_pago)}/ACS` : "—" },
    ...(esfrb.qt_pagas > 0 ? [{ cor: "#ea580c", nome: "eSFRB — Ribeirinha", qtd: `${esfrb.qt_pagas}`, teto: null as number | null, vl: esfrb.vl_total, det: `C ${BRL(esfrb.vl_custeio)} · Q ${BRL(esfrb.vl_qualidade)} · V ${BRL(esfrb.vl_vinculo)} · Ext ${BRL(esfrb.vl_extra)}` }] : []),
    ...(microscopistas.qt_pagos > 0 ? [{ cor: "#f97316", nome: "Microscopistas", qtd: `${microscopistas.qt_pagos}`, teto: null as number | null, vl: microscopistas.vl_total, det: microscopistas.qt_pagos > 0 ? `${BRL(microscopistas.vl_total / microscopistas.qt_pagos)}/mic` : "—" }] : []),
    { cor: "#0891b2", nome: "Per capita populacional", qtd: `${per_capita.populacao.toLocaleString("pt-BR")} hab`, teto: null as number | null, vl: per_capita.vl_pagamento, det: `${BRL(per_capita.vl_pagamento / Math.max(per_capita.populacao, 1))}/hab` },
  ];

  return (
    <div style={{ display: "flex", flexDirection: "column" as const, gap: 14 }}>
      {/* Indicadores de qualidade */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(150px,1fr))", gap: 10 }}>
        {indicadores.map(it => (
          <div key={it.label} style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 10, padding: "12px 16px", boxShadow: "0 1px 3px rgba(0,0,0,.04)" }}>
            <div style={{ fontSize: 10, color: "#64748b", marginBottom: 8, fontWeight: 700, textTransform: "uppercase" as const, letterSpacing: "0.07em" }}>{it.label}</div>
            <BadgeClass val={it.val} />
          </div>
        ))}
      </div>

      {/* Tabela de equipes */}
      <div style={{ overflowX: "auto" as const, borderRadius: 10, border: `1px solid ${C.grayBdr}`, boxShadow: "0 1px 4px rgba(0,0,0,.04)" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 13 }}>
          <thead>
            <tr style={{ background: "linear-gradient(90deg,#1351b4 0%,#0c3d8a 100%)" }}>
              {[
                { label: "Componente",  align: "left"   },
                { label: "Qtd Pagas",   align: "center" },
                { label: "Teto",        align: "center" },
                { label: "Valor Total", align: "right"  },
                { label: "Detalhes",    align: "right"  },
              ].map(h => (
                <th key={h.label} style={{
                  padding: "11px 14px",
                  textAlign: h.align as "left" | "center" | "right",
                  fontWeight: 700, color: "#ffffff",
                  borderBottom: "none",
                  whiteSpace: "nowrap" as const,
                  fontSize: 11, letterSpacing: "0.05em", textTransform: "uppercase" as const,
                }}>{h.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {equipes.map((eq, i) => (
              <tr key={i} style={{ opacity: (eq as { dim?: boolean }).dim ? 0.45 : 1, borderTop: `1px solid ${C.grayBdr}`, background: i % 2 === 0 ? "#fff" : "#fafbfc" }}>
                <td style={{ padding: "11px 14px", color: "#1351b4", fontWeight: 700 }}>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 9 }}>
                    <span style={{ width: 11, height: 11, borderRadius: "50%", background: eq.cor, flexShrink: 0, boxShadow: `0 0 0 2px ${eq.cor}30` }} />
                    {eq.nome}
                  </span>
                </td>
                <td style={{ padding: "11px 14px", textAlign: "center", fontVariantNumeric: "tabular-nums", fontWeight: 600, color: "#334155" }}>{eq.qtd}</td>
                <td style={{ padding: "11px 14px", textAlign: "center", color: "#64748b", fontVariantNumeric: "tabular-nums" }}>{eq.teto ?? "—"}</td>
                <td style={{ padding: "11px 14px", textAlign: "right", fontWeight: 800, color: "#16a34a", fontVariantNumeric: "tabular-nums", fontSize: 14 }}>{eq.vl > 0 ? BRL(eq.vl) : "—"}</td>
                <td style={{ padding: "11px 14px", textAlign: "right", color: "#64748b", fontSize: 11.5 }}>{eq.det}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {/* Diagnóstico de inconsistências */}
      <DiagnosticoInconsistencias data={data} />

      <p style={{ fontSize: 11, color: C.textMut }}>
        Valores da tabela = cálculo integral do e-Gestor por equipe (antes de ajustes e descontos).
        {descontoEsf ? ` eSF/eAP nesta parcela: integral ${BRL(descontoEsf.vl_integral)}, desconto ${BRL(descontoEsf.vl_desconto)}, efetivo ${BRL(descontoEsf.vl_efetivo)}.` : ""}
        {" "}O valor efetivo e o creditado pelo FNS estão na Conferência acima.
        {" "}Fonte: e-Gestor APS (tipoRelatorio=COMPLETO) · {data.coletado_em ? new Date(data.coletado_em).toLocaleString("pt-BR") : ""}
      </p>
    </div>
  );
}

// ─── Diagnóstico de inconsistências financeiras ──────────────────────────────
function DiagnosticoInconsistencias({ data }: { data: DetalhadoData }) {
  const { emulti, esf, eap, tetos } = data;

  type Issue = {
    codigo: string;
    titulo: string;
    descricao: string;
    impacto: string;
    requisitos: string[];
  };

  const issues: Issue[] = [];

  // 1. eMulti: AR ausente
  if (emulti.qt_pagas > 0 && emulti.vl_atend_remoto === 0) {
    issues.push({
      codigo: "EMULTI_AR_AUSENTE",
      titulo: "eMulti: Atendimento Remoto (AR) não recebido",
      descricao:
        "A equipe eMulti recebe Custeio (C) e Qualidade (Q), mas o componente AR — Atendimento Remoto / Telessaúde — não está sendo pago pelo e-Gestor. " +
        "Isso indica ausência de produção de teleconsultas registrada na RNDS ou modalidade não habilitada no e-Gestor.",
      impacto: "Perda de R$ 5.000,00/mês por modalidade habilitada.",
      requisitos: [
        "A equipe eMulti deve estar cadastrada com modalidade habilitada para teleassistência no e-Gestor",
        'Registrar atividades de teleconsulta ou telediagnóstico no e-SUS PEC (ficha de atendimento com tipo "Telessaúde")',
        "Produção mínima de 20 teleconsultas/mês deve constar na RNDS",
        "Verificar habilitação da modalidade junto ao DAB/MS — pode ser necessário enviar ofício ao COSEMS",
      ],
    });
  }

  // 2. eMulti: capacidade ociosa
  const mTeto = tetos.emulti_estrategica ?? 0;
  const mPagas = emulti.qt_pagas ?? 0;
  if (mTeto > 0 && mPagas > 0 && mTeto - mPagas >= 2) {
    const ociosas = mTeto - mPagas;
    issues.push({
      codigo: "EMULTI_CAPACIDADE_OCIOSA",
      titulo: `eMulti: ${mPagas} equipe(s) paga(s) de ${mTeto} no teto — ${ociosas} vaga(s) ociosa(s)`,
      descricao: `O município tem teto para ${mTeto} equipes eMulti mas somente ${mPagas} está(ão) credenciada(s) e recebendo custeio.`,
      impacto: `Capacidade ociosa de ${ociosas} equipe(s) — potencial adicional de ${BRL(ociosas * 14250)}/mês.`,
      requisitos: [
        "Avaliar ampliação das equipes eMulti junto à Secretaria Municipal de Saúde",
        "Verificar disponibilidade orçamentária para contratação de novos profissionais",
        "Solicitar credenciamento das equipes adicionais ao DAB/MS via COSEMS/AM",
        "Profissionais elegíveis: psicólogo, fisioterapeuta, fonoaudiólogo, assistente social, entre outros",
      ],
    });
  }

  // 3. eAP: nenhuma equipe paga com teto disponível
  const eapTeto = tetos.eap ?? 0;
  const eapPagas = eap.qt_pagas ?? 0;
  if (eapTeto >= 5 && eapPagas === 0) {
    issues.push({
      codigo: "EAP_AUSENTE",
      titulo: `eAP: 0 equipes pagas — teto de ${eapTeto} vagas completamente ocioso`,
      descricao:
        `O município possui teto de ${eapTeto} equipes de Atenção Primária Especializada (eAP), ` +
        "mas nenhuma está credenciada ou recebendo custeio federal. " +
        "eAP é composta por médicos especialistas (ex.: ginecologista, pediatra, clínico) vinculados às UBS.",
      impacto: `Teto de ${eapTeto} equipes sem aproveitamento — potencial de ${BRL(eapTeto * 30000)}/mês não recebido.`,
      requisitos: [
        "Verificar com a Secretaria Municipal de Saúde a viabilidade de implantar equipes eAP nas UBS",
        "Avaliar quais especialidades são mais demandadas (ginecologia, pediatria, saúde mental) para priorização",
        "Cadastrar as equipes no SCNES com os profissionais vinculados antes de solicitar credenciamento",
        "Solicitar credenciamento das equipes eAP ao DAB/MS via COSEMS/AM com documentação da implantação",
        "O credenciamento exige comprovação de vínculo com eSF e produção regular no e-SUS PEC",
      ],
    });
  }

  // 4. eSF: capacidade ociosa
  const sfTeto = tetos.esf ?? 0;
  const sfPagas = esf.qt_pagas ?? 0;
  if (sfTeto > 0 && sfPagas > 0 && sfTeto - sfPagas >= 2) {
    const ociosas = sfTeto - sfPagas;
    issues.push({
      codigo: "ESF_CAPACIDADE_OCIOSA",
      titulo: `eSF: ${sfPagas} de ${sfTeto} equipes pagas — ${ociosas} vaga(s) ociosa(s)`,
      descricao: `O município tem teto para ${sfTeto} equipes eSF mas somente ${sfPagas} estão sendo financiadas.`,
      impacto: `Perda de ${BRL(ociosas * 30000)}/mês por equipe não credenciada.`,
      requisitos: [
        "Verificar cadastro das equipes eSF no SCNES com composição mínima obrigatória",
        "Confirmar implantação das equipes nas UBS correspondentes",
        "Avaliar contratação de médico/enfermeiro para equipes incompletas",
      ],
    });
  }

  if (issues.length === 0) {
    return (
      <div style={{
        marginTop: 14, display: "flex", alignItems: "center", gap: 8,
        background: C.greenBg, border: `1px solid ${C.greenBdr}`,
        borderRadius: 8, padding: "10px 14px",
      }}>
        <CheckCircle2 size={14} color={C.green} style={{ flexShrink: 0 }} />
        <span style={{ fontSize: 12, color: C.green, fontWeight: 600 }}>
          Nenhuma inconsistência financeira identificada nesta competência.
        </span>
      </div>
    );
  }

  return (
    <div style={{ marginTop: 14, display: "flex", flexDirection: "column" as const, gap: 10 }}>
      {/* Cabeçalho do bloco */}
      <div style={{
        display: "flex", alignItems: "center", gap: 8,
        background: "linear-gradient(90deg,#1351b4 0%,#0c3d8a 100%)",
        borderRadius: 8, padding: "10px 16px",
      }}>
        <AlertTriangle size={15} color="#fbbf24" style={{ flexShrink: 0 }} />
        <span style={{ fontSize: 13, fontWeight: 700, color: "#ffffff", letterSpacing: "0.01em" }}>
          {issues.length} inconsistência{issues.length > 1 ? "s" : ""} identificada{issues.length > 1 ? "s" : ""}
        </span>
      </div>

      {issues.map(issue => (
        <div key={issue.codigo} style={{
          borderLeft: "4px solid #d97706",
          background: "#fffbeb",
          border: "1px solid #fde68a",
          borderLeftColor: "#d97706",
          borderRadius: "0 10px 10px 0",
          padding: "14px 18px",
        }}>
          <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 6, color: "#92400e", display: "flex", alignItems: "center", gap: 6 }}>
            <AlertTriangle size={14} color="#d97706" style={{ flexShrink: 0 }} />
            {issue.titulo}
          </div>
          <p style={{ fontSize: 12, margin: "0 0 6px", color: "#78350f", lineHeight: 1.6 }}>{issue.descricao}</p>
          <p style={{ fontSize: 11.5, color: "#92400e", margin: "0 0 8px", fontWeight: 600 }}>
            Impacto financeiro: <span style={{ color: "#dc2626" }}>{issue.impacto}</span>
          </p>
          <ol style={{ fontSize: 12, margin: "0 0 10px", paddingLeft: 18, lineHeight: 1.9, color: "#78350f" }}>
            {issue.requisitos.map((r, i) => <li key={i}>{r}</li>)}
          </ol>
          <a
            href="https://egestorab.saude.gov.br"
            target="_blank"
            rel="noopener noreferrer"
            style={{
              fontSize: 11.5, color: "#1351b4", textDecoration: "none", fontWeight: 600,
              display: "inline-flex", alignItems: "center", gap: 4,
            }}
          >
            <ExternalLink size={11} /> Verificar no e-Gestor APS
          </a>
        </div>
      ))}
    </div>
  );
}

// ─── Conferência e-Gestor × FNS da parcela ───────────────────────────────────
const SIT_PLANO: Record<PlanoConferencia["situacao"], [string, string]> = {
  confere: ["Confere", C.green],
  diferenca: ["Diferença", C.amber],
  aguardando_pagamento: ["Aguardando FNS", C.blue],
  fns_indisponivel: ["FNS indisponível", C.gray],
};

function ConferenciaFnsPanel({ nuParcela }: { nuParcela: string }) {
  const { data, isLoading, error } = useQuery<ConferenciaFns>({
    queryKey: ["repasse-conferencia-fns", nuParcela],
    queryFn: () => apiGet(`/api/repasses-aps/conferencia-fns/${nuParcela}`),
    staleTime: 600_000,
  });

  const caixa = { background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 10, padding: "14px 16px", marginBottom: 16 };
  if (isLoading) return (
    <div style={{ ...caixa, fontSize: 12, color: C.textSec, display: "flex", gap: 8, alignItems: "center" }}>
      <RefreshCw size={13} style={{ animation: "spin 1s linear infinite" }} /> Conferindo com o crédito do FNS…
    </div>
  );
  if (error || !data) return (
    <div style={{ ...caixa, fontSize: 12, color: C.textSec }}>Conferência com o FNS indisponível no momento.</div>
  );

  const datas = data.datas_pagamento?.length ? ` (OBs de ${data.datas_pagamento.join(", ")})` : "";
  const titulo = {
    pago_confere: `Paga pelo FNS em ${data.mes_pagamento_previsto}${datas} — confere com o e-Gestor`,
    pago_com_diferenca: `Paga pelo FNS em ${data.mes_pagamento_previsto}${datas} — valor creditado diferente do e-Gestor`,
    aguardando_pagamento_fns: `Aguardando pagamento do FNS (previsto para ${data.mes_pagamento_previsto}) — valores do e-Gestor ainda não creditados`,
    fns_indisponivel: "Consulta ao FNS indisponível — não foi possível conferir o crédito",
  }[data.situacao];
  const corTitulo = { pago_confere: C.green, pago_com_diferenca: C.amber, aguardando_pagamento_fns: C.blue, fns_indisponivel: C.gray }[data.situacao];
  const th = { padding: "8px 10px", fontSize: 10.5, fontWeight: 700, color: C.textSec, borderBottom: `1px solid ${C.grayBdr}`, textTransform: "uppercase" as const, letterSpacing: "0.04em" };
  const td = { padding: "8px 10px", fontVariantNumeric: "tabular-nums" as const, borderTop: `1px solid ${C.grayBdr}` };
  const outros = data.outros_creditos_aps ?? [];

  return (
    <div style={caixa}>
      <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10, flexWrap: "wrap" as const }}>
        <span style={{ fontSize: 13, fontWeight: 700, color: corTitulo }}>{titulo}</span>
      </div>
      <div style={{ overflowX: "auto" as const }}>
        <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 12 }}>
          <thead>
            <tr style={{ background: "#f8fafc" }}>
              <th style={{ ...th, textAlign: "left" }}>Componente</th>
              <th style={{ ...th, textAlign: "right" }}>e-Gestor (efetivo)</th>
              <th style={{ ...th, textAlign: "right" }}>Creditado FNS</th>
              <th style={{ ...th, textAlign: "right" }}>Diferença</th>
              <th style={{ ...th, textAlign: "center" }}>Situação</th>
            </tr>
          </thead>
          <tbody>
            {data.planos.map(p => {
              const [rot, cor] = SIT_PLANO[p.situacao];
              return (
                <tr key={p.co_seq}>
                  <td style={{ ...td, color: C.textPri }}>
                    <span style={{ display: "inline-flex", alignItems: "center", gap: 7 }}>
                      <span style={{ width: 9, height: 9, borderRadius: "50%", background: COMP_COLORS[p.co_seq] ?? C.gray, flexShrink: 0 }} />
                      {p.descricao}
                    </span>
                    {p.ordens.length > 0 && (
                      <div style={{ fontSize: 10.5, color: C.textMut, marginLeft: 16 }}>
                        {p.ordens.map(o => `OB ${o.ob} · ${o.data ?? ""} · ${BRL(o.valor)}`).join(" | ")}
                      </div>
                    )}
                  </td>
                  <td style={{ ...td, textAlign: "right" }}>{BRL(p.vl_egestor)}</td>
                  <td style={{ ...td, textAlign: "right", fontWeight: 700 }}>{p.vl_fns ? BRL(p.vl_fns) : "—"}</td>
                  <td style={{ ...td, textAlign: "right", color: p.situacao === "diferenca" ? C.amber : C.textMut, fontWeight: p.situacao === "diferenca" ? 700 : 400 }}>
                    {p.situacao === "diferenca" && p.diferenca != null ? `${p.diferenca > 0 ? "+" : ""}${BRL(p.diferenca)}` : "—"}
                  </td>
                  <td style={{ ...td, textAlign: "center", color: cor, fontWeight: 700, fontSize: 11 }}>{rot}</td>
                </tr>
              );
            })}
          </tbody>
          <tfoot>
            <tr style={{ background: "#f1f5f9", fontWeight: 800 }}>
              <td style={{ ...td, color: C.textPri }}>Total da parcela</td>
              <td style={{ ...td, textAlign: "right" }}>{BRL(data.total_egestor)}</td>
              <td style={{ ...td, textAlign: "right", color: C.money }}>{data.total_pago_fns ? BRL(data.total_pago_fns) : "—"}</td>
              <td style={{ ...td, textAlign: "right", color: data.diferenca ? C.amber : C.textMut }}>
                {data.diferenca ? `${data.diferenca > 0 ? "+" : ""}${BRL(data.diferenca)}` : "—"}
              </td>
              <td style={td} />
            </tr>
          </tfoot>
        </table>
      </div>
      {outros.length > 0 && (
        <p style={{ fontSize: 11.5, color: C.textSec, margin: "10px 0 0" }}>
          Também entraram no bloco Atenção Primária em {data.mes_pagamento_previsto} créditos de outra parcela/portaria
          (não fazem parte desta parcela do e-Gestor): {outros.map(o => `${o.descricao ?? ""} — ${BRL(o.valor)} (${o.competencia_fns ?? "—"}, Portaria ${o.portaria ?? "—"})`).join("; ")}.
          {" "}Recebido de APS no mês = {BRL((data.total_pago_fns ?? 0) + (data.total_outros_creditos_aps ?? 0))}.
        </p>
      )}
      {data.situacao === "pago_com_diferenca" && (
        <p style={{ fontSize: 11.5, color: C.textSec, margin: "8px 0 0" }}>
          O FNS creditou esta parcela com valor diferente do que o e-Gestor APS mostra hoje para a mesma parcela
          (o relatório do e-Gestor pode ter sido recalculado depois do pagamento). Acompanhe se a diferença aparece
          como ajuste ou desconto nas próximas parcelas e confira em "Detalhar pagamento" no consultafns.
        </p>
      )}
      <p style={{ fontSize: 10.5, color: C.textMut, margin: "8px 0 0" }}>
        Fontes: e-Gestor APS (/financiamento/pagamento) × consultafns.saude.gov.br (Comp./Parcela {Number(nuParcela.slice(4))} em {nuParcela.slice(0, 4)}) · meses consultados: {data.meses_consultados?.join(", ") || "—"}
      </p>
    </div>
  );
}

// ─── Painel de detalhe de competência ─────────────────────────────────────────
function DetalhePanel({ nuParcela, competencia }: { nuParcela: string; competencia: string }) {
  const [aba, setAba] = useState<"componentes" | "equipes">("componentes");

  const { data, isLoading, error } = useQuery<CompetenciaDetalhe>({
    queryKey: ["repasse-detalhe-v2", nuParcela],
    queryFn: () => apiGet(`/api/repasses-aps/competencias/${nuParcela}`),
    staleTime: 300_000,
  });

  if (isLoading) return (
    <div style={{ background: "#f8fafc", padding: "20px 28px", borderTop: `1px solid ${C.grayBdr}`, fontSize: 13, color: C.textSec, display: "flex", gap: 8, alignItems: "center" }}>
      <RefreshCw size={13} style={{ animation: "spin 1s linear infinite" }} />
      Consultando e-Gestor APS para {competencia}…
    </div>
  );

  if (error || !data) return (
    <div style={{ background: C.redBg, padding: "16px 28px", borderTop: `1px solid ${C.redBdr}` }}>
      <p style={{ color: C.red, fontSize: 13, margin: 0 }}>Não foi possível obter dados da API do e-Gestor APS.</p>
      <a href="https://relatorioaps.saude.gov.br/gerenciaaps/pagamento" target="_blank" rel="noopener noreferrer"
        style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 11, color: C.blue, marginTop: 6 }}>
        <ExternalLink size={11} /> Consultar diretamente no e-Gestor APS
      </a>
    </div>
  );

  const componentes = data.componentes ?? [];
  const total = data.total_oficial;
  const ABAS = [
    { id: "componentes", label: "Componentes" },
    { id: "equipes", label: "Equipes e Indicadores" },
  ] as const;

  return (
    <div style={{ background: "#f8fafc", borderTop: `1px solid ${C.grayBdr}`, padding: "20px 28px" }}>
      {/* Cabeçalho do detalhe */}
      <div style={{ display: "flex", flexWrap: "wrap" as const, alignItems: "center", gap: 10, marginBottom: 14 }}>
        <span style={{ fontWeight: 700, fontSize: 14, color: C.textPri }}>
          Paga em {mesPagamento(nuParcela)} (competência CNES {data.competencia}) — {BRL(total)}
        </span>
        <BadgeConciliacao ok={data.conciliado} />
        {data.nu_comp_cnes && (
          <span style={{ fontSize: 11, color: C.textSec }}>
            Comp. CNES: {data.nu_comp_cnes.replace(/(\d{4})(\d{2})/, "$1/$2")}
          </span>
        )}
      </div>

      {/* Barra de composição */}
      {componentes.filter(c => c.vl_total > 0).length > 0 && (
        <div style={{ display: "flex", height: 8, borderRadius: 4, overflow: "hidden", gap: 2, marginBottom: 16 }}>
          {componentes.filter(c => c.vl_total > 0).map(c => (
            <div key={c.co_seq}
              style={{ background: COMP_COLORS[c.co_seq] ?? C.gray, width: pct(c.vl_total, total) }}
              title={`${c.descricao}: ${BRL(c.vl_total)}`}
            />
          ))}
        </div>
      )}

      {/* Legenda da barra */}
      {componentes.filter(c => c.vl_total > 0).length > 0 && (
        <div style={{ display: "flex", flexWrap: "wrap" as const, gap: 10, marginBottom: 16 }}>
          {componentes.filter(c => c.vl_total > 0).map(c => (
            <div key={c.co_seq} style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 10, color: C.textSec }}>
              <span style={{ width: 8, height: 8, borderRadius: "50%", background: COMP_COLORS[c.co_seq] ?? C.gray, flexShrink: 0 }} />
              {c.descricao}: {BRL(c.vl_total)} ({pct(c.vl_total, total)})
            </div>
          ))}
        </div>
      )}

      {/* Conferência com o crédito do FNS da mesma parcela */}
      <ConferenciaFnsPanel nuParcela={nuParcela} />

      {/* Abas */}
      <div style={{ display: "flex", gap: 0, borderBottom: `1px solid ${C.grayBdr}`, marginBottom: 16 }}>
        {ABAS.map(a => {
          const ativo = aba === a.id;
          return (
            <button key={a.id} onClick={() => setAba(a.id)}
              style={{
                padding: "8px 16px", fontSize: 13, fontWeight: ativo ? 700 : 400,
                color: ativo ? C.blue : C.textSec,
                background: "none", border: "none",
                borderBottom: ativo ? `2px solid ${C.blue}` : "2px solid transparent",
                cursor: "pointer",
              }}>
              {a.label}
            </button>
          );
        })}
      </div>

      {/* Aba Componentes */}
      {aba === "componentes" && (
        <>
          {componentes.length > 0 ? (
            <div style={{ overflowX: "auto" as const, borderRadius: 8, border: `1px solid ${C.grayBdr}` }}>
              <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 12 }}>
                <thead>
                  <tr style={{ background: "#f8fafc" }}>
                    {["Componente", "Custeio", "Implantação", "Total", "%"].map((h, i) => (
                      <th key={h} style={{
                        padding: "9px 12px",
                        textAlign: (i === 0 ? "left" : "right") as "left" | "right",
                        fontWeight: 700, color: C.textSec, borderBottom: `1px solid ${C.grayBdr}`,
                        fontSize: 11,
                      }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {componentes.map((c, i) => (
                    <tr key={c.co_seq} style={{
                      borderTop: `1px solid ${C.grayBdr}`,
                      background: i % 2 === 1 ? C.rowAlt : C.white,
                      opacity: c.vl_total === 0 ? 0.4 : 1,
                    }}>
                      <td style={{ padding: "9px 12px", color: C.textPri }}>
                        <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                          <span style={{ width: 10, height: 10, borderRadius: "50%", background: COMP_COLORS[c.co_seq] ?? C.gray, flexShrink: 0 }} />
                          {c.descricao}
                        </span>
                      </td>
                      <td style={{ padding: "9px 12px", textAlign: "right", color: C.textSec, fontVariantNumeric: "tabular-nums" }}>{c.vl_custeio > 0 ? BRL(c.vl_custeio) : "—"}</td>
                      <td style={{ padding: "9px 12px", textAlign: "right", color: C.textSec, fontVariantNumeric: "tabular-nums" }}>{c.vl_implantacao > 0 ? BRL(c.vl_implantacao) : "—"}</td>
                      <td style={{ padding: "9px 12px", textAlign: "right", fontWeight: 700, color: C.textPri, fontVariantNumeric: "tabular-nums" }}>{BRL(c.vl_total)}</td>
                      <td style={{ padding: "9px 12px", textAlign: "right", color: C.textMut, fontSize: 11 }}>{pct(c.vl_total, total)}</td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr style={{ borderTop: `2px solid ${C.grayBdr2}`, background: "#f1f5f9" }}>
                    <td style={{ padding: "10px 12px", fontWeight: 700, color: C.textPri }}>Total</td>
                    <td colSpan={2} />
                    <td style={{ padding: "10px 12px", textAlign: "right", fontWeight: 800, color: C.money, fontVariantNumeric: "tabular-nums" }}>{BRL(total)}</td>
                    <td style={{ padding: "10px 12px", textAlign: "right", color: C.textSec, fontSize: 11 }}>100%</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          ) : (
            <p style={{ color: C.textSec, fontSize: 13 }}>Dado ainda não disponibilizado pela fonte oficial para esta competência.</p>
          )}

          {!data.conciliado && (
            <div style={{ marginTop: 12, display: "flex", alignItems: "flex-start", gap: 8,
              background: C.redBg, border: `1px solid ${C.redBdr}`, borderRadius: 8, padding: "10px 14px" }}>
              <AlertTriangle size={14} color={C.red} style={{ marginTop: 1, flexShrink: 0 }} />
              <span style={{ fontSize: 12, color: C.red }}>
                Divergência: soma dos componentes ({BRL(data.soma_componentes)}) ≠ total oficial ({BRL(total)}).
              </span>
            </div>
          )}
        </>
      )}

      {/* Aba Equipes */}
      {aba === "equipes" && <PainelEquipes nuParcela={nuParcela} />}

      {/* Rodapé do detalhe */}
      <div style={{ marginTop: 14, display: "flex", flexWrap: "wrap" as const, gap: 12, fontSize: 11, color: C.textMut }}>
        <span>Coletado em: {data.coletado_em ? new Date(data.coletado_em).toLocaleString("pt-BR") : "—"}</span>
        <a href="https://relatorioaps.saude.gov.br/gerenciaaps/pagamento" target="_blank" rel="noopener noreferrer"
          style={{ display: "inline-flex", alignItems: "center", gap: 4, color: C.blue }}>
          <ExternalLink size={10} /> Ver no e-Gestor APS
        </a>
      </div>
    </div>
  );
}

// ─── Linha da tabela principal ────────────────────────────────────────────────
function LinhaCompetencia({
  c, anterior, isOpen, onToggle, idx,
}: {
  c: CompetenciaResumo; anterior?: CompetenciaResumo;
  isOpen: boolean; onToggle: () => void; idx: number;
}) {
  const [hover, setHover] = useState(false);
  const variacao = anterior
    ? ((c.total_oficial - anterior.total_oficial) / anterior.total_oficial) * 100
    : null;

  return (
    <>
      <tr
        onClick={onToggle}
        onMouseEnter={() => setHover(true)}
        onMouseLeave={() => setHover(false)}
        style={{
          cursor: "pointer",
          background: isOpen ? C.blueLight : hover ? C.rowHover : idx % 2 === 1 ? C.rowAlt : C.white,
          transition: "background .12s",
          borderTop: `1px solid ${C.grayBdr}`,
        }}
      >
        <td style={{ padding: "12px 16px", fontWeight: 600, color: C.textPri }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            <span style={{ color: C.blue, flexShrink: 0 }}>
              {isOpen ? <ChevronDown size={15} /> : <ChevronRight size={15} />}
            </span>
            {mesPagamento(c.nu_parcela)}
          </span>
        </td>
        <td style={{ padding: "12px 16px", textAlign: "center", color: C.textSec, fontSize: 12 }}>
          {c.parcela}
          <div style={{ fontSize: 11, color: C.textSec }}>competência CNES {c.competencia}</div>
        </td>
        <td style={{ padding: "12px 16px", textAlign: "right", fontWeight: 700, color: C.money, fontVariantNumeric: "tabular-nums" }}>
          {BRL(c.total_oficial)}
        </td>
        <td style={{ padding: "12px 16px", textAlign: "center", fontSize: 12 }}>
          {variacao != null ? (
            <span style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 11,
              color: variacao >= 0 ? C.green : C.red, fontWeight: 700 }}>
              {variacao >= 0 ? <TrendingUp size={11} /> : <TrendingDown size={11} />}
              {variacao >= 0 ? "+" : ""}{variacao.toFixed(1)}%
            </span>
          ) : <span style={{ color: C.textMut }}>—</span>}
        </td>
        <td style={{ padding: "12px 16px", textAlign: "center" }}>
          <BadgeConciliacao ok={c.conciliado} />
        </td>
        <td style={{ padding: "12px 16px", textAlign: "center" }}>
          <div style={{ display: "flex", flexDirection: "column" as const, alignItems: "center", gap: 4 }}>
            <BadgeFonte />
            <BadgePagamentoFns p={c.pagamento_fns} />
            {c.listada_portal === false && (
              <span style={{ fontSize: 10, color: C.textMut }}>ainda não listada no portal</span>
            )}
          </div>
        </td>
        <td style={{ padding: "12px 16px", textAlign: "center" }}>
          <button
            onClick={(e) => { e.stopPropagation(); onToggle(); }}
            style={{
              background: isOpen ? C.blue : "transparent",
              color: isOpen ? C.white : C.blue,
              border: `1px solid ${C.blue}`, borderRadius: 6,
              padding: "4px 12px", fontSize: 11, fontWeight: 600, cursor: "pointer",
            }}
          >
            {isOpen ? "Fechar" : "Detalhes"}
          </button>
        </td>
      </tr>
      {isOpen && (
        <tr>
          <td colSpan={7} style={{ padding: 0 }}>
            <DetalhePanel nuParcela={c.nu_parcela} competencia={c.competencia} />
          </td>
        </tr>
      )}
    </>
  );
}

// ─── Página principal ─────────────────────────────────────────────────────────
// ─── Componente APS (conteúdo original preservado integralmente) ─────────────
function ApsPanel() {
  const qc = useQueryClient();
  const [expandidos, setExpandidos] = useState<Set<string>>(new Set());
  const [filtroBusca, setFiltroBusca] = useState("");
  const [filtroConciliacao, setFiltroConciliacao] = useState<"todos" | "conciliado" | "divergente">("todos");
  const [refetchMsg, setRefetchMsg] = useState<"" | "ok" | "err">("");

  const { data, isLoading, error, refetch, isFetching, dataUpdatedAt } = useQuery<ListaResponse>({
    queryKey: ["repasses-aps-lista"],
    queryFn: () => apiGet("/api/repasses-aps/competencias"),
    staleTime: 300_000,
  });

  const toggle = (nu: string) =>
    setExpandidos(prev => {
      const s = new Set(prev);
      s.has(nu) ? s.delete(nu) : s.add(nu);
      return s;
    });

  const handleRefetch = async () => {
    try {
      await refetch();
      setRefetchMsg("ok");
      setTimeout(() => setRefetchMsg(""), 3000);
    } catch {
      setRefetchMsg("err");
      setTimeout(() => setRefetchMsg(""), 3000);
    }
  };

  const competencias = data?.competencias ?? [];
  // Parcelas já processadas no e-Gestor mas ainda não creditadas pelo FNS ficam fora dos totais
  const aguardando = competencias.filter(c => c.pagamento_fns?.situacao === "aguardando_pagamento_fns");
  const pagas = competencias.filter(c => c.pagamento_fns?.situacao !== "aguardando_pagamento_fns");
  const total = data?.total_pago ?? data?.total_periodo ?? 0;
  const media = pagas.length > 0 ? total / pagas.length : 0;
  const ultima = pagas[pagas.length - 1];
  const penultima = pagas[pagas.length - 2];

  // Abre automaticamente a parcela paga mais recente (uma vez, ao carregar)
  const [abriuUltima, setAbriuUltima] = useState(false);
  useEffect(() => {
    if (!abriuUltima && ultima) {
      setExpandidos(prev => new Set(prev).add(ultima.nu_parcela));
      setAbriuUltima(true);
    }
  }, [abriuUltima, ultima]);
  const variacaoUltima = ultima && penultima
    ? ((ultima.total_oficial - penultima.total_oficial) / penultima.total_oficial) * 100
    : null;

  // Dados do gráfico
  const dadosGrafico = useMemo(() =>
    pagas.map(c => ({
      competencia: mesPagamento(c.nu_parcela).replace("/20", "/"),
      referencia: c.competencia,
      valor: c.total_oficial,
      nu_parcela: c.nu_parcela,
    })), [pagas]);

  // Filtros
  const competenciasFiltradas = useMemo(() =>
    competencias.filter(c => {
      const matchBusca = filtroBusca === "" ||
        c.competencia.toLowerCase().includes(filtroBusca.toLowerCase()) ||
        mesPagamento(c.nu_parcela).toLowerCase().includes(filtroBusca.toLowerCase()) ||
        c.parcela.toLowerCase().includes(filtroBusca.toLowerCase());
      const matchConc = filtroConciliacao === "todos" ||
        (filtroConciliacao === "conciliado" && c.conciliado) ||
        (filtroConciliacao === "divergente" && !c.conciliado);
      return matchBusca && matchConc;
    }), [competencias, filtroBusca, filtroConciliacao]);

  const totalFiltrado = competenciasFiltradas.reduce((s, c) => s + c.total_oficial, 0);

  // Cor das barras do gráfico
  const getBarColor = (nu_parcela: string, index: number) => {
    const isLast = index === dadosGrafico.length - 1;
    return isLast ? C.blue : "#93c5fd";
  };

  return (
    <div>
      {/* CSS para animação */}
      <style>{`
        @keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
        @media (max-width: 640px) {
          .cards-grid { grid-template-columns: 1fr 1fr !important; }
          .header-actions { flex-direction: column !important; align-items: stretch !important; }
          .header-row { flex-direction: column !important; }
          .filters-row { flex-direction: column !important; }
        }
        @media (max-width: 400px) {
          .cards-grid { grid-template-columns: 1fr !important; }
        }
      `}</style>

      <div>

        {/* ── CABEÇALHO ── */}
        <div className="header-row" style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 16, marginBottom: 20, flexWrap: "wrap" as const }}>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
              <div style={{ background: C.blue, borderRadius: 8, padding: "6px 8px", display: "flex" }}>
                <DollarSign size={18} color="#fff" />
              </div>
              <h1 style={{ margin: 0, fontSize: 20, fontWeight: 800, color: "#0f172a", fontFamily: "Inter, system-ui, sans-serif", letterSpacing: "-0.02em", lineHeight: 1.2 }}>
                Repasses Federais da Atenção Primária à Saúde
              </h1>
            </div>
            <p style={{ margin: 0, fontSize: 13, color: C.textSec }}>
              Apuí/AM · IBGE 130014 · Ciclo financeiro 2026 · Fonte: API e-Gestor APS
            </p>
          </div>

          <div className="header-actions" style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" as const }}>
            {refetchMsg === "ok" && (
              <span style={{ fontSize: 11, color: C.green, fontWeight: 600 }}>
                <CheckCircle size={11} style={{ verticalAlign: "middle", marginRight: 4 }} />
                Atualizado!
              </span>
            )}
            {refetchMsg === "err" && (
              <span style={{ fontSize: 11, color: C.red, fontWeight: 600 }}>
                <XCircle size={11} style={{ verticalAlign: "middle", marginRight: 4 }} />
                Falha ao atualizar
              </span>
            )}
            <button
              onClick={handleRefetch}
              disabled={isFetching}
              aria-label="Atualizar dados do e-Gestor APS"
              style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                padding: "8px 16px", fontSize: 13, fontWeight: 600, color: C.textPri,
                cursor: isFetching ? "not-allowed" : "pointer",
                opacity: isFetching ? 0.6 : 1,
              }}
            >
              <RefreshCw size={13} style={isFetching ? { animation: "spin 1s linear infinite" } : {}} />
              {isFetching ? "Atualizando…" : "Atualizar dados"}
            </button>
            <a
              href="https://relatorioaps.saude.gov.br/gerenciaaps/pagamento"
              target="_blank" rel="noopener noreferrer"
              aria-label="Exportar — ver no e-Gestor APS"
              style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                background: C.blue, color: C.white, border: "none", borderRadius: 8,
                padding: "8px 16px", fontSize: 13, fontWeight: 600, cursor: "pointer",
                textDecoration: "none",
              }}
            >
              <Download size={13} /> Ver fonte oficial
            </a>
          </div>
        </div>

        {/* ── BANNER DE FONTE OFICIAL ── */}
        <div style={{
          background: C.greenBg, border: `1px solid ${C.greenBdr}`,
          borderRadius: 10, padding: "10px 16px", marginBottom: 20,
          display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" as const,
        }}>
          <CheckCircle size={15} color={C.green} style={{ flexShrink: 0 }} />
          <div style={{ fontSize: 12, color: "#166534", flex: 1 }}>
            <strong>Fonte oficial verificada:</strong>{" "}
            <a href="https://relatorioaps.saude.gov.br" target="_blank" rel="noopener noreferrer"
              style={{ color: "#166534", fontWeight: 700 }}>
              e-Gestor APS — Ministério da Saúde/SAPS
            </a>
            {" "}(relatorioaps-prd.saude.gov.br) · Nenhum valor é simulado ou estimado.
          </div>
          {data?.data_consulta_egestor && (
            <span style={{ fontSize: 11, color: "#166534", whiteSpace: "nowrap" as const }}>
              <Calendar size={10} style={{ verticalAlign: "middle", marginRight: 4 }} />
              Consulta: {data.data_consulta_egestor}
            </span>
          )}
        </div>

        {/* ── ESTADO DE CARREGAMENTO ── */}
        {isLoading && (
          <div style={{ textAlign: "center", padding: "60px 0", color: C.textSec }}>
            <RefreshCw size={32} color={C.blue} style={{ animation: "spin 1s linear infinite", marginBottom: 12 }} />
            <p style={{ margin: 0, fontSize: 14 }}>Consultando API do e-Gestor APS…</p>
          </div>
        )}

        {/* ── ESTADO DE ERRO ── */}
        {error && (
          <div style={{ background: C.redBg, border: `1px solid ${C.redBdr}`, borderRadius: 12, padding: "20px 24px", marginBottom: 20 }}>
            <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
              <XCircle size={18} color={C.red} style={{ flexShrink: 0, marginTop: 1 }} />
              <div>
                <p style={{ margin: "0 0 4px", fontWeight: 700, color: C.red, fontSize: 14 }}>
                  Não foi possível conectar ao e-Gestor APS
                </p>
                <p style={{ margin: "0 0 8px", fontSize: 12, color: "#991b1b" }}>
                  A integração com a fonte oficial está temporariamente indisponível.
                </p>
                <a href="https://relatorioaps.saude.gov.br/gerenciaaps/pagamento" target="_blank" rel="noopener noreferrer"
                  style={{ display: "inline-flex", alignItems: "center", gap: 4, fontSize: 12, color: C.blue }}>
                  <ExternalLink size={11} /> Consultar diretamente no e-Gestor APS
                </a>
              </div>
            </div>
          </div>
        )}

        {/* ── CARDS DE INDICADORES ── */}
        {!isLoading && competencias.length > 0 && (
          <div className="cards-grid" style={{ display: "grid", gridTemplateColumns: "repeat(4,1fr)", gap: 14, marginBottom: 20 }}>
            <SummaryCard
              titulo="Total acumulado"
              valor={BRL(total)}
              subtitulo={aguardando.length ? "Ciclo 2026 — parcelas pagas (valores e-Gestor)" : "Ciclo 2026 — dados oficiais"}
              Icon={DollarSign}
              cor={C.money}
              corBg="#dcfce7"
            />
            <SummaryCard
              titulo="Parcelas pagas"
              valor={`${pagas.length} de 12`}
              subtitulo={aguardando.length
                ? `${aguardando.length} processada(s) aguardando FNS · ${12 - competencias.length} não publicada(s)`
                : `${12 - competencias.length} ainda não publicadas`}
              Icon={Calendar}
              cor={C.blue}
              corBg={C.blueLight}
            />
            <SummaryCard
              titulo="Média mensal"
              valor={BRL(media)}
              subtitulo="Por parcela paga"
              Icon={BarChart2}
              cor="#7c3aed"
              corBg="#f3e8ff"
            />
            <SummaryCard
              titulo={`Última: paga em ${mesPagamento(ultima?.nu_parcela)}`}
              valor={ultima ? BRL(ultima.total_oficial) : "—"}
              subtitulo={ultima?.pagamento_fns?.situacao === "pago_com_diferenca" && ultima.pagamento_fns.total_pago_fns != null
                ? `e-Gestor · FNS creditou ${BRL(ultima.pagamento_fns.total_pago_fns)}`
                : `CNES ${ultima?.competencia ?? "—"} · vs. parcela anterior`}
              variacao={variacaoUltima}
              Icon={TrendingUp}
              cor={C.money}
              corBg="#dcfce7"
            />
          </div>
        )}

        {/* ── PARCELAS PROCESSADAS NO e-GESTOR, AINDA NÃO CREDITADAS PELO FNS ── */}
        {!isLoading && aguardando.length > 0 && (
          <div style={{ display: "flex", alignItems: "flex-start", gap: 10, background: C.blueLight,
            border: `1px solid ${C.blueBdr}`, borderRadius: 10, padding: "12px 16px", marginBottom: 20 }}>
            <Clock size={16} color={C.blue} style={{ marginTop: 1, flexShrink: 0 }} />
            <span style={{ fontSize: 12.5, color: C.textPri }}>
              {aguardando.map(c => (
                <span key={c.nu_parcela} style={{ display: "block" }}>
                  <b>Parcela {c.parcela}</b> (competência CNES {c.competencia}) já calculada no e-Gestor APS: {BRL(c.total_oficial)} —
                  {" "}<b>aguardando pagamento do FNS</b> (previsto para {c.pagamento_fns?.mes_pagamento_previsto ?? mesPagamento(c.nu_parcela)}).
                  {" "}Não entra nos totais até o crédito.
                </span>
              ))}
            </span>
          </div>
        )}

        {/* ── GRÁFICO DE EVOLUÇÃO ── */}
        {!isLoading && dadosGrafico.length > 0 && (
          <div style={{
            background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12,
            padding: "20px 24px", marginBottom: 20, boxShadow: "0 1px 4px rgba(0,0,0,.04)",
          }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: 14, fontWeight: 700, color: C.textPri }}>
                  Evolução mensal dos repasses
                </h2>
                <p style={{ margin: "2px 0 0", fontSize: 11, color: C.textSec }}>
                  Ciclo 2026 · parcelas pagas de {mesPagamento(competencias[0]?.nu_parcela)} a {mesPagamento(ultima?.nu_parcela)}
                  {" "}(competência CNES {competencias[0]?.competencia ?? "—"} a {ultima?.competencia ?? "—"}) · valores em R$
                </p>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ width: 10, height: 10, borderRadius: "50%", background: C.blue }} />
                <span style={{ fontSize: 11, color: C.textSec }}>Última competência</span>
                <span style={{ width: 10, height: 10, borderRadius: "50%", background: "#93c5fd" }} />
                <span style={{ fontSize: 11, color: C.textSec }}>Anteriores</span>
              </div>
            </div>

            <div aria-label="Gráfico de barras com evolução dos repasses APS por competência">
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={dadosGrafico} margin={{ top: 4, right: 16, left: 60, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" vertical={false} />
                  <XAxis
                    dataKey="competencia"
                    tick={{ fontSize: 11, fill: C.textSec }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(v: number) => `R$${(v / 1000).toFixed(0)}k`}
                    tick={{ fontSize: 11, fill: C.textSec }}
                    axisLine={false}
                    tickLine={false}
                    width={56}
                  />
                  <Tooltip content={<ChartTooltip />} cursor={{ fill: "#f0f4ff" }} />
                  <ReferenceLine y={media} stroke={C.amber} strokeDasharray="4 4" strokeWidth={1.5}
                    label={{ value: "Média", position: "insideTopRight", fill: C.amber, fontSize: 10 }} />
                  <Bar dataKey="valor" radius={[4, 4, 0, 0]} maxBarSize={48}>
                    {dadosGrafico.map((entry, index) => (
                      <Cell key={entry.nu_parcela} fill={getBarColor(entry.nu_parcela, index)} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            <p style={{ margin: "8px 0 0", fontSize: 10, color: C.textMut, textAlign: "center" }}>
              Linha tracejada = média mensal ({BRL(media)}). Dados obtidos em tempo real do e-Gestor APS.
            </p>
          </div>
        )}

        {/* ── FILTROS ── */}
        {!isLoading && competencias.length > 0 && (
          <div style={{
            background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12,
            padding: "14px 20px", marginBottom: 0,
            borderBottomLeftRadius: 0, borderBottomRightRadius: 0,
            borderBottom: "none",
          }}>
            <div className="filters-row" style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" as const }}>
              <Filter size={13} color={C.textSec} />
              <span style={{ fontSize: 12, fontWeight: 600, color: C.textSec, marginRight: 4 }}>Filtros:</span>

              {/* Busca */}
              <div style={{ position: "relative" as const, flex: "1 1 180px", maxWidth: 260 }}>
                <Search size={12} color={C.textMut} style={{ position: "absolute", left: 10, top: "50%", transform: "translateY(-50%)" }} />
                <input
                  type="text"
                  aria-label="Buscar competência"
                  placeholder="Buscar competência…"
                  value={filtroBusca}
                  onChange={e => setFiltroBusca(e.target.value)}
                  style={{
                    width: "100%", paddingLeft: 30, paddingRight: 10, paddingTop: 6, paddingBottom: 6,
                    border: `1px solid ${C.grayBdr}`, borderRadius: 6, fontSize: 12,
                    color: C.textPri, background: C.grayLight, outline: "none",
                    boxSizing: "border-box" as const,
                  }}
                />
              </div>

              {/* Conciliação */}
              <select
                aria-label="Filtrar por situação de conciliação"
                value={filtroConciliacao}
                onChange={e => setFiltroConciliacao(e.target.value as typeof filtroConciliacao)}
                style={{
                  padding: "6px 10px", border: `1px solid ${C.grayBdr}`, borderRadius: 6,
                  fontSize: 12, color: C.textPri, background: C.grayLight, cursor: "pointer",
                }}
              >
                <option value="todos">Todas as conciliações</option>
                <option value="conciliado">Conciliado ✓</option>
                <option value="divergente">Com divergência ✗</option>
              </select>

              {/* Limpar */}
              {(filtroBusca || filtroConciliacao !== "todos") && (
                <button
                  onClick={() => { setFiltroBusca(""); setFiltroConciliacao("todos"); }}
                  aria-label="Limpar filtros"
                  style={{
                    display: "inline-flex", alignItems: "center", gap: 4,
                    background: "none", border: `1px solid ${C.grayBdr}`, borderRadius: 6,
                    padding: "6px 10px", fontSize: 11, color: C.textSec, cursor: "pointer",
                  }}
                >
                  <X size={11} /> Limpar
                </button>
              )}

              <span style={{ marginLeft: "auto", fontSize: 11, color: C.textSec }}>
                {competenciasFiltradas.length} de {competencias.length} competências
              </span>
            </div>
          </div>
        )}

        {/* ── TABELA DE COMPETÊNCIAS ── */}
        {!isLoading && competenciasFiltradas.length > 0 && (
          <div style={{
            background: C.white, border: `1px solid ${C.grayBdr}`,
            borderRadius: 12, borderTopLeftRadius: 0, borderTopRightRadius: 0,
            overflow: "hidden",
            boxShadow: "0 1px 4px rgba(0,0,0,.04)",
          }}>
            <div style={{ overflowX: "auto" as const }}>
              <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 13 }}>
                <thead>
                  <tr style={{ background: "#f1f5f9", borderBottom: `2px solid ${C.grayBdr}` }}>
                    {[
                      { label: "Mês do pagamento", align: "left" },
                      { label: "Parcela",     align: "center" },
                      { label: "Total Oficial", align: "right" },
                      { label: "Variação", align: "center" },
                      { label: "Conciliação", align: "center" },
                      { label: "Fonte", align: "center" },
                      { label: "Ações", align: "center" },
                    ].map(h => (
                      <th key={h.label} style={{
                        padding: "11px 16px", textAlign: h.align as "left" | "center" | "right",
                        fontWeight: 700, color: C.textSec, fontSize: 11,
                        textTransform: "uppercase" as const, letterSpacing: "0.04em",
                        whiteSpace: "nowrap" as const,
                      }}>
                        {h.label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {competenciasFiltradas.map((c, idx) => {
                    const idxOriginal = competencias.indexOf(c);
                    return (
                      <LinhaCompetencia
                        key={c.nu_parcela}
                        c={c}
                        anterior={idxOriginal > 0 ? competencias[idxOriginal - 1] : undefined}
                        isOpen={expandidos.has(c.nu_parcela)}
                        onToggle={() => toggle(c.nu_parcela)}
                        idx={idx}
                      />
                    );
                  })}
                </tbody>
                <tfoot>
                  <tr style={{ borderTop: `2px solid ${C.grayBdr2}`, background: "#f1f5f9" }}>
                    <td colSpan={2} style={{ padding: "12px 16px", fontWeight: 700, color: C.textPri, fontSize: 13 }}>
                      <FileText size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
                      Total acumulado do ciclo
                    </td>
                    <td style={{ padding: "12px 16px", textAlign: "right", fontWeight: 800, color: C.money, fontSize: 15, fontVariantNumeric: "tabular-nums" }}>
                      {BRL(filtroConciliacao !== "todos" || filtroBusca ? totalFiltrado : total)}
                    </td>
                    <td colSpan={4} />
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        )}

        {/* Mensagem sem resultados */}
        {!isLoading && competencias.length > 0 && competenciasFiltradas.length === 0 && (
          <div style={{
            background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12,
            padding: "40px 24px", textAlign: "center", color: C.textSec,
          }}>
            <Search size={28} color={C.textMut} style={{ marginBottom: 10 }} />
            <p style={{ margin: 0, fontSize: 14 }}>Nenhuma competência encontrada com os filtros aplicados.</p>
            <button onClick={() => { setFiltroBusca(""); setFiltroConciliacao("todos"); }}
              style={{ marginTop: 12, background: "none", border: `1px solid ${C.blue}`, color: C.blue,
                borderRadius: 6, padding: "6px 16px", fontSize: 12, cursor: "pointer" }}>
              Limpar filtros
            </button>
          </div>
        )}

        {/* ── RODAPÉ ── */}
        {!isLoading && (
          <div style={{
            marginTop: 24, padding: "16px 20px",
            background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12,
            display: "flex", flexWrap: "wrap" as const, justifyContent: "space-between",
            alignItems: "center", gap: 12, fontSize: 11, color: C.textSec,
          }}>
            <div style={{ display: "flex", flexWrap: "wrap" as const, gap: 16, alignItems: "center" }}>
              <span>
                <strong style={{ color: C.textPri }}>{competencias.length}</strong> competências disponíveis
              </span>
              <span>
                <strong style={{ color: C.textPri }}>{competencias.filter(c => c.conciliado).length}</strong> conciliadas
              </span>
              <span style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
                <CheckCircle size={11} color={C.green} />
                Sincronizado com e-Gestor APS
              </span>
              {dataUpdatedAt > 0 && (
                <span>
                  Última atualização: {new Date(dataUpdatedAt).toLocaleString("pt-BR")}
                </span>
              )}
            </div>
            <a href="https://relatorioaps.saude.gov.br" target="_blank" rel="noopener noreferrer"
              style={{ display: "inline-flex", alignItems: "center", gap: 4, color: C.blue, fontSize: 11 }}>
              <ExternalLink size={10} /> relatorioaps.saude.gov.br
            </a>
          </div>
        )}
      </div>
    </div>
  );
}

// ─── Execução Financeira ──────────────────────────────────────────────────────
const SITUACAO_COR: Record<string, [string, string, string]> = {
  "Pago":       ["#059669", "#f0fdf4", "#bbf7d0"],
  "Liquidado":  ["#1565c0", "#e3f0ff", "#bfdbfe"],
  "Empenhado":  ["#d97706", "#fffbeb", "#fde68a"],
  "Pendente":   ["#dc2626", "#fef2f2", "#fecaca"],
};

function BadgeSit({ sit }: { sit: string }) {
  const [cor, bg, bdr] = SITUACAO_COR[sit] ?? ["#6b7280", "#f4f6f8", "#e4e7ec"];
  return <Badge cor={cor} bg={bg} bdr={bdr}>{sit}</Badge>;
}

type ExecucaoItem = {
  id: number; recurso: string; bloco: string; dotacao: number;
  empenhado: number; liquidado: number; pago: number;
  fornecedor: string; contrato: string; conta_pagadora: string;
  situacao: string; percentual: number;
};

type ModalTipo = "empenho" | "editar" | "liquidacao" | "pagamento" | "portaria" | "documento" | null;

function ExecucaoFinanceiraPanel() {
  const qc = useQueryClient();
  const [filtroBloco, setFiltroBloco] = useState("Todos");
  const [filtroSit, setFiltroSit] = useState("Todos");
  const [filtroFornecedor, setFiltroFornecedor] = useState("Todos");
  const [filtroPeriodo, setFiltroPeriodo] = useState("Todos");
  const [filtroPendencia, setFiltroPendencia] = useState("Todos");
  const [busca, setBusca] = useState("");
  const [expandido, setExpandido] = useState<number | null>(null);
  const [modal, setModal] = useState<ModalTipo>(null);
  const [alvoId, setAlvoId] = useState<number | null>(null);

  // Formulários
  const [fEmpenho, setFEmpenho] = useState({
    recurso: "", bloco: "", dotacao: "", numero_empenho: "", data_empenho: "",
    empenhado: "", fornecedor: "", cnpj_fornecedor: "", contrato: "", conta_pagadora: "", portaria: "", observacao: "",
  });
  const [fLiq, setFLiq] = useState({ data_liquidacao: "", liquidado: "", nota_fiscal: "", observacao: "" });
  const [fPag, setFPag] = useState({
    data_pagamento: "", pago: "", numero_ob: "",
    banco_pagamento: "", agencia_pagamento: "", numero_conta_pag: "", observacao: "",
  });
  const [fPort, setFPort] = useState({ portaria: "" });
  const [erroForm, setErroForm] = useState("");
  const [buscaBloco, setBuscaBloco] = useState("");
  const [blocoAberto, setBlocoAberto] = useState(false);
  const [buscaRecurso, setBuscaRecurso] = useState("");
  const [recursoAberto, setRecursoAberto] = useState(false);
  const [confirmExcluir, setConfirmExcluir] = useState<number | null>(null);
  const [buscaPort, setBuscaPort] = useState("");
  const [portAberto, setPortAberto] = useState(false);
  const [catPortSelecionada, setCatPortSelecionada] = useState<string | null>(null);
  const [docArquivo, setDocArquivo] = useState<File | null>(null);
  const [docsReg, setDocsReg] = useState<{id:number;nome:string;tipo_mime:string;tamanho_kb:number;criado_em:string}[]>([]);
  const [modalEmail, setModalEmail] = useState(false);
  const [emailDest, setEmailDest] = useState("");
  const [emailMsg, setEmailMsg] = useState<"" | "ok" | "err">("");

  const { data: itens = [], isLoading } = useQuery<ExecucaoItem[]>({
    queryKey: ["execucao-financeira-fns"],
    queryFn: () => apiGet("/api/execucao-fns"),
    select: (d: any) => (Array.isArray(d) ? d : []),
    staleTime: 300_000,
    retry: false,
  });

  const mutEmpenho = useMutation({
    mutationFn: (body: object) => apiPost("/api/execucao-fns/empenho", body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["execucao-financeira-fns"] }); setModal(null); setErroForm(""); },
    onError: (err: any) => {
      const detail = err?.response?.data?.detail || err?.message || "Erro desconhecido";
      setErroForm(`Erro: ${typeof detail === "object" ? JSON.stringify(detail) : detail}`);
    },
  });
  const mutLiq = useMutation({
    mutationFn: ({ id, body }: { id: number; body: object }) => apiPut(`/api/execucao-fns/${id}/liquidacao`, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["execucao-financeira-fns"] }); setModal(null); setErroForm(""); },
    onError: () => setErroForm("Erro ao registrar liquidação."),
  });
  const mutPag = useMutation({
    mutationFn: ({ id, body }: { id: number; body: object }) => apiPut(`/api/execucao-fns/${id}/pagamento`, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["execucao-financeira-fns"] }); setModal(null); setErroForm(""); },
    onError: () => setErroForm("Erro ao registrar pagamento."),
  });
  const mutPort = useMutation({
    mutationFn: ({ id, body }: { id: number; body: object }) => apiPut(`/api/execucao-fns/${id}/portaria`, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["execucao-financeira-fns"] }); setModal(null); setErroForm(""); },
    onError: () => setErroForm("Erro ao vincular portaria."),
  });
  const mutEdit = useMutation({
    mutationFn: ({ id, body }: { id: number; body: object }) => apiPut(`/api/execucao-fns/${id}`, body),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["execucao-financeira-fns"] }); setModal(null); setErroForm(""); },
    onError: (err: any) => setErroForm(`Erro: ${err?.response?.data?.detail || err?.message}`),
  });
  const mutExcluir = useMutation({
    mutationFn: (id: number) => api.delete(`/api/execucao-fns/${id}`).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["execucao-financeira-fns"] }); setConfirmExcluir(null); },
    onError: (err: any) => alert(`Erro ao excluir: ${err?.response?.data?.detail || err?.message}`),
  });
  const mutDoc = useMutation({
    mutationFn: ({ id, body }: { id: number; body: object }) =>
      api.post(`/api/execucao-fns/${id}/documentos`, body, { timeout: 120_000 }).then(r => r.data),
    onSuccess: (data) => {
      setDocsReg(prev => [data as any, ...prev]);
      setDocArquivo(null);
      setErroForm("");
    },
    onError: (err: any) => {
      const det = err?.response?.data?.detail || err?.message || "Erro desconhecido";
      setErroForm(`Erro ao anexar: ${typeof det === "object" ? JSON.stringify(det) : det}`);
    },
  });

  const { data: portariasDisp = [] } = useQuery<string[]>({
    queryKey: ["portarias-fns"],
    queryFn: () => apiGet("/api/execucao-fns/portarias"),
    staleTime: 600_000,
  });

  const { data: contasBancarias = [] } = useQuery<{
    id: number; banco: string; agencia: string; conta: string;
    digito: string | null; tipo: string; fonte_recurso: string | null;
  }[]>({
    queryKey: ["contas-bancarias-municipio"],
    queryFn: () => apiGet("/api/municipio/1/contas"),
    staleTime: 600_000,
  });

  const abrirModal = (tipo: ModalTipo, id?: number) => {
    setErroForm("");
    setAlvoId(id ?? null);
    setModal(tipo);
  };

  const submeterEmpenho = () => {
    if (!fEmpenho.recurso.trim()) return setErroForm("Informe o recurso.");
    if (!fEmpenho.dotacao) return setErroForm("Informe o valor da dotação.");
    const payload: Record<string, unknown> = {
      recurso:          fEmpenho.recurso,
      bloco:            fEmpenho.bloco,
      dotacao:          parseFloat(fEmpenho.dotacao) || 0,
      empenhado:        parseFloat(fEmpenho.empenhado || "0") || 0,
      fornecedor:       fEmpenho.fornecedor,
      numero_empenho:   fEmpenho.numero_empenho  || null,
      data_empenho:     fEmpenho.data_empenho    || null,
      cnpj_fornecedor:  fEmpenho.cnpj_fornecedor || null,
      contrato:         fEmpenho.contrato         || null,
      conta_pagadora:   fEmpenho.conta_pagadora   || null,
      portaria:         fEmpenho.portaria          || null,
      observacao:       fEmpenho.observacao        || null,
    };
    mutEmpenho.mutate(payload);
  };
  const submeterLiq = () => {
    if (!alvoId) return;
    if (!fLiq.data_liquidacao || !fLiq.liquidado) return setErroForm("Informe data e valor.");
    mutLiq.mutate({ id: alvoId, body: { ...fLiq, liquidado: parseFloat(fLiq.liquidado) } });
  };
  const submeterPag = () => {
    if (!alvoId) return;
    if (!fPag.data_pagamento || !fPag.pago) return setErroForm("Informe data e valor.");
    mutPag.mutate({
      id: alvoId,
      body: {
        data_pagamento:    fPag.data_pagamento,
        pago:              parseFloat(fPag.pago),
        numero_ob:         fPag.numero_ob         || null,
        banco_pagamento:   fPag.banco_pagamento   || null,
        agencia_pagamento: fPag.agencia_pagamento || null,
        numero_conta_pag:  fPag.numero_conta_pag  || null,
        observacao:        fPag.observacao         || null,
      },
    });
  };
  const submeterPort = () => {
    if (!alvoId) return;
    if (!fPort.portaria.trim()) return setErroForm("Informe a portaria.");
    mutPort.mutate({ id: alvoId, body: fPort });
  };

  const submeterDoc = async () => {
    if (!alvoId || !docArquivo) return setErroForm("Selecione um arquivo.");
    const reader = new FileReader();
    reader.onload = async (ev) => {
      const b64 = (ev.target?.result as string).split(",")[1] ?? "";
      mutDoc.mutate({
        id: alvoId,
        body: {
          nome:         docArquivo.name,
          tipo_mime:    docArquivo.type || "application/octet-stream",
          tamanho_kb:   Math.round(docArquivo.size / 1024),
          conteudo_b64: b64,
        },
      });
    };
    reader.readAsDataURL(docArquivo);
  };

  const abrirEditar = async (id: number) => {
    setErroForm("");
    setAlvoId(id);
    try {
      const rec = await apiGet<any>(`/api/execucao-fns/${id}`);
      setFEmpenho({
        recurso:          rec.recurso        ?? "",
        bloco:            rec.bloco          ?? "",
        dotacao:          String(rec.dotacao  ?? ""),
        numero_empenho:   rec.numero_empenho ?? "",
        data_empenho:     rec.data_empenho   ?? "",
        empenhado:        String(rec.empenhado ?? ""),
        fornecedor:       rec.fornecedor     ?? "",
        cnpj_fornecedor:  rec.cnpj_fornecedor ?? "",
        contrato:         rec.contrato       ?? "",
        conta_pagadora:   rec.conta_pagadora ?? "",
        portaria:         rec.portaria       ?? "",
        observacao:       rec.observacao     ?? "",
      });
    } catch { setErroForm("Erro ao carregar registro."); }
    setModal("editar");
  };

  const submeterEditar = () => {
    if (!alvoId) return;
    if (!fEmpenho.recurso.trim()) return setErroForm("Informe o recurso.");
    const payload: Record<string, unknown> = {
      recurso:          fEmpenho.recurso,
      bloco:            fEmpenho.bloco,
      dotacao:          parseFloat(fEmpenho.dotacao) || 0,
      empenhado:        parseFloat(fEmpenho.empenhado || "0") || 0,
      fornecedor:       fEmpenho.fornecedor,
      numero_empenho:   fEmpenho.numero_empenho  || null,
      data_empenho:     fEmpenho.data_empenho    || null,
      cnpj_fornecedor:  fEmpenho.cnpj_fornecedor || null,
      contrato:         fEmpenho.contrato         || null,
      conta_pagadora:   fEmpenho.conta_pagadora   || null,
      portaria:         fEmpenho.portaria          || null,
      observacao:       fEmpenho.observacao        || null,
    };
    mutEdit.mutate({ id: alvoId, body: payload });
  };

  const abrirDocumentos = async (id: number) => {
    setAlvoId(id);
    setModal("documento");
    setErroForm("");
    setDocArquivo(null);
    try {
      const res = await apiGet(`/api/execucao-fns/${id}/documentos`);
      setDocsReg(res as any);
    } catch { setDocsReg([]); }
  };

  const gerarPDF = () => {
    const janela = window.open("", "_blank", "width=1100,height=800");
    if (!janela) return;
    const linhas = filtrados.map(it => `
      <tr>
        <td>${it.recurso}</td><td>${it.bloco || "—"}</td>
        <td class="num">${BRL(it.dotacao)}</td>
        <td class="num am">${BRL(it.empenhado)}</td>
        <td class="num bl">${BRL(it.liquidado)}</td>
        <td class="num vl">${BRL(it.pago)}</td>
        <td class="num gn">${BRL(it.dotacao - it.pago)}</td>
        <td class="num">${it.percentual.toFixed(1)}%</td>
        <td>${it.fornecedor || "—"}</td>
        <td>${it.situacao}</td>
      </tr>`).join("");
    janela.document.write(`<!DOCTYPE html><html lang="pt-BR"><head><meta charset="UTF-8"/>
      <title>Execução Financeira FNS — Apuí/AM</title>
      <style>
        @page { size: A4 landscape; margin: 1.2cm; }
        * { margin:0; padding:0; box-sizing:border-box; }
        body { font-family: Arial, sans-serif; font-size: 10px; color: #111; }
        .cabecalho { border-bottom: 3px solid #1565c0; padding-bottom: 10px; margin-bottom: 14px; display:flex; justify-content:space-between; }
        .titulo { font-size:16px; font-weight:800; color:#0f172a; }
        .sub { font-size:9px; color:#6b7280; margin-top:3px; }
        .cards { display:flex; gap:10px; margin-bottom:14px; }
        .card { border:1px solid #e4e7ec; border-radius:8px; padding:8px 12px; flex:1; }
        .card-label { font-size:8px; color:#6b7280; text-transform:uppercase; font-weight:700; }
        .card-val { font-size:13px; font-weight:800; margin-top:2px; }
        table { width:100%; border-collapse:collapse; }
        thead { background:#f4f6f8; }
        th { padding:6px 8px; text-align:left; font-size:9px; text-transform:uppercase; color:#6b7280; border-bottom:2px solid #e4e7ec; }
        td { padding:6px 8px; border-bottom:1px solid #f0f0f0; font-size:9px; }
        tr:nth-child(even) { background:#fafbfc; }
        .num { text-align:right; font-variant-numeric:tabular-nums; }
        .am { color:#d97706; } .bl { color:#1565c0; } .vl { color:#7c3aed; } .gn { color:#059669; }
        .rodape { margin-top:14px; font-size:8px; color:#9ca3af; border-top:1px solid #e4e7ec; padding-top:8px; display:flex; justify-content:space-between; }
        @media print { body{-webkit-print-color-adjust:exact;print-color-adjust:exact;} }
      </style></head><body>
      <div class="cabecalho">
        <div>
          <div class="titulo">CONTROLE FINANCEIRO FNS — APUÍ · Execução Financeira</div>
          <div class="sub">Município Apuí/AM · FMS CNPJ 12.834.320/0001-26 · IBGE 130014 · Exercício ${new Date().getFullYear()}</div>
        </div>
        <div style="text-align:right;font-size:9px;color:#6b7280">
          Gerado em: ${new Date().toLocaleString("pt-BR")}<br/>
          ERSUS 360 — Sistema de Gestão em Saúde
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="card-label">Dotação / Recebido</div><div class="card-val" style="color:#059669">${BRL(totalDot)}</div></div>
        <div class="card"><div class="card-label">Total empenhado</div><div class="card-val" style="color:#d97706">${BRL(totalEmp)}</div></div>
        <div class="card"><div class="card-label">Total liquidado</div><div class="card-val" style="color:#1565c0">${BRL(totalLiq)}</div></div>
        <div class="card"><div class="card-label">Total pago</div><div class="card-val" style="color:#7c3aed">${BRL(totalPago)}</div></div>
        <div class="card"><div class="card-label">Saldo livre</div><div class="card-val">${BRL(saldo)}</div></div>
        <div class="card"><div class="card-label">% Executado</div><div class="card-val">${pctExec}${pctExec !== "—" ? "%" : ""}</div></div>
      </div>
      <table>
        <thead><tr>
          <th>Recurso</th><th>Bloco</th><th>Dotação</th><th>Empenhado</th>
          <th>Liquidado</th><th>Pago</th><th>Saldo</th><th>% Exec.</th>
          <th>Fornecedor</th><th>Situação</th>
        </tr></thead>
        <tbody>${linhas || '<tr><td colspan="10" style="text-align:center;padding:20px;color:#6b7280">Nenhum registro cadastrado</td></tr>'}</tbody>
      </table>
      <div class="rodape">
        <span>Fonte: ERSUS 360 / FMS Apuí/AM · Dados registrados pela equipe de gestão.</span>
        <span>Página 1</span>
      </div>
    </body></html>`);
    janela.document.close();
    setTimeout(() => { janela.focus(); janela.print(); }, 400);
  };

  const enviarEmail = async () => {
    if (!emailDest.trim() || !emailDest.includes("@")) {
      setEmailMsg("err"); return;
    }
    try {
      await apiPost("/api/execucao-fns/email", {
        destinatario: emailDest,
        exercicio: 2026,
        total_dot: totalDot, total_emp: totalEmp,
        total_liq: totalLiq, total_pago: totalPago,
        saldo, pct_exec: parseFloat(pctExec as string) || 0,
        registros: filtrados.length,
      });
      setEmailMsg("ok");
      setTimeout(() => { setModalEmail(false); setEmailMsg(""); setEmailDest(""); }, 2000);
    } catch {
      setEmailMsg("err");
    }
  };

  const totalDot  = itens.reduce((s, i) => s + i.dotacao, 0);
  const totalEmp  = itens.reduce((s, i) => s + i.empenhado, 0);
  const totalLiq  = itens.reduce((s, i) => s + i.liquidado, 0);
  const totalPago = itens.reduce((s, i) => s + i.pago, 0);
  const saldo     = totalDot - totalPago;
  const pctExec   = totalDot > 0 ? ((totalPago / totalDot) * 100).toFixed(1) : "—";

  const blocos      = ["Todos", ...Array.from(new Set(itens.map(i => i.bloco).filter(Boolean)))];
  const sits        = ["Todos", "Empenhado", "Liquidado", "Pago", "Pendente"];
  const fornecedores = ["Todos", ...Array.from(new Set(itens.map(i => i.fornecedor).filter(Boolean))).sort()];

  // Períodos disponíveis a partir das datas de empenho
  const periodos = useMemo(() => {
    const meses = new Set<string>();
    itens.forEach(i => {
      if (i.data_empenho) {
        const d = new Date(i.data_empenho);
        if (!isNaN(d.getTime())) {
          const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
          meses.add(key);
        }
      }
    });
    return ["Todos", ...Array.from(meses).sort().reverse()];
  }, [itens]);

  const filtroPendenciaOpts = [
    { v: "Todos",           l: "Todas" },
    { v: "com_saldo",       l: "Com saldo pendente" },
    { v: "nao_liquidado",   l: "Não liquidado" },
    { v: "nao_pago",        l: "Não pago" },
    { v: "pago_completo",   l: "Totalmente pago" },
  ];

  const filtrados = itens.filter(i => {
    const mb = filtroBloco === "Todos" || i.bloco === filtroBloco;
    const ms = filtroSit   === "Todos" || i.situacao === filtroSit;
    const mf = filtroFornecedor === "Todos" || i.fornecedor === filtroFornecedor;
    const mp = filtroPeriodo === "Todos" || (() => {
      if (!i.data_empenho) return false;
      const d = new Date(i.data_empenho);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      return key === filtroPeriodo;
    })();
    const mpend = filtroPendencia === "Todos" || (() => {
      const saldo = (i.dotacao ?? 0) - (i.pago ?? 0);
      if (filtroPendencia === "com_saldo")     return saldo > 0;
      if (filtroPendencia === "nao_liquidado") return (i.liquidado ?? 0) === 0;
      if (filtroPendencia === "nao_pago")      return (i.pago ?? 0) === 0;
      if (filtroPendencia === "pago_completo") return (i.pago ?? 0) > 0 && (i.pago ?? 0) >= (i.empenhado ?? 0);
      return true;
    })();
    const mq = busca === "" || i.recurso.toLowerCase().includes(busca.toLowerCase()) ||
               i.fornecedor.toLowerCase().includes(busca.toLowerCase());
    return mb && ms && mf && mp && mpend && mq;
  });

  // Totais de pendência para badge
  const qtdPendentes = itens.filter(i => (i.pago ?? 0) === 0 && (i.empenhado ?? 0) > 0).length;
  const vlPendente   = itens.filter(i => (i.pago ?? 0) < (i.empenhado ?? 0))
                            .reduce((s, i) => s + ((i.empenhado ?? 0) - (i.pago ?? 0)), 0);

  const KD = { background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12,
    padding: "16px 18px", flex: "1 1 0", minWidth: 140 };
  const KL = { fontSize: 11, fontWeight: 600 as const, color: C.textSec, textTransform: "uppercase" as const, letterSpacing: "0.04em", marginBottom: 6 };
  const KV = { fontSize: 20, fontWeight: 800 as const, color: C.textPri, fontVariantNumeric: "tabular-nums" as const };

  return (
    <div style={{ display: "flex", flexDirection: "column" as const, gap: 20 }}>

      {/* ── Aviso de não duplicar ── */}
      <div style={{ background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 10,
        padding: "10px 16px", display: "flex", gap: 10, alignItems: "flex-start", fontSize: 12, color: "#1e40af" }}>
        <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: 1 }} />
        <span>
          Os valores registrados aqui referem-se à <strong>execução dos recursos FNS já recebidos</strong>.
          Não somam automaticamente com os valores do e-Gestor APS ou do FNS. Somente valores conciliados participam do consolidado.
        </span>
      </div>

      {/* ── Fluxo de execução ── */}
      <div style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12, padding: "16px 20px" }}>
        <div style={{ fontSize: 12, fontWeight: 700, color: C.textSec, marginBottom: 12, textTransform: "uppercase" as const, letterSpacing: "0.05em" }}>
          Fluxo de execução financeira
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 0, flexWrap: "wrap" as const }}>
          {[
            { label: "Repasse recebido", valor: BRL(totalDot), cor: "#059669", bg: "#f0fdf4" },
            { label: "Empenho", valor: BRL(totalEmp), cor: "#d97706", bg: "#fffbeb" },
            { label: "Liquidação", valor: BRL(totalLiq), cor: "#1565c0", bg: "#e3f0ff" },
            { label: "Pagamento", valor: BRL(totalPago), cor: "#7c3aed", bg: "#f3e8ff" },
            { label: "Saldo livre", valor: BRL(saldo), cor: "#059669", bg: "#f0fdf4" },
          ].map((f, i, arr) => (
            <div key={f.label} style={{ display: "flex", alignItems: "center" }}>
              <div style={{ background: f.bg, border: `1px solid ${f.cor}22`, borderRadius: 10,
                padding: "10px 16px", textAlign: "center" as const, minWidth: 110 }}>
                <div style={{ fontSize: 10, color: f.cor, fontWeight: 700, textTransform: "uppercase" as const, marginBottom: 4 }}>{f.label}</div>
                <div style={{ fontSize: 14, fontWeight: 800, color: f.cor, fontVariantNumeric: "tabular-nums" as const }}>{f.valor}</div>
              </div>
              {i < arr.length - 1 && (
                <ChevronRight size={18} color={C.grayBdr2} style={{ margin: "0 4px" }} />
              )}
            </div>
          ))}
          <div style={{ marginLeft: 16, background: C.grayLight, borderRadius: 10, padding: "10px 16px", textAlign: "center" as const }}>
            <div style={{ fontSize: 10, color: C.textSec, fontWeight: 700, textTransform: "uppercase" as const, marginBottom: 4 }}>% Executado</div>
            <div style={{ fontSize: 18, fontWeight: 800, color: C.textPri }}>{pctExec}{pctExec !== "—" ? "%" : ""}</div>
          </div>
        </div>
      </div>

      {/* ── Cards de resumo ── */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(140px,1fr))", gap: 12 }}>
        {[
          { label: "Dotação / Recebido", valor: BRL(totalDot), cor: "#059669" },
          { label: "Total empenhado",    valor: BRL(totalEmp), cor: "#d97706" },
          { label: "Total liquidado",    valor: BRL(totalLiq), cor: "#1565c0" },
          { label: "Total pago",         valor: BRL(totalPago), cor: "#7c3aed" },
          { label: "Saldo a pagar",      valor: BRL(saldo), cor: C.textPri },
        ].map(k => (
          <div key={k.label} style={KD}>
            <div style={KL}>{k.label}</div>
            <div style={{ ...KV, color: k.cor }}>{k.valor}</div>
          </div>
        ))}
      </div>

      {/* ── Barra de ações ── */}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" as const, alignItems: "center" }}>
        <button onClick={() => abrirModal("empenho")}
          style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8,
            padding: "8px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
          + Cadastrar empenho
        </button>
        <button onClick={() => abrirModal("liquidacao", itens.length > 0 ? itens[0].id : undefined)}
          style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8,
            padding: "8px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
          Registrar liquidação
        </button>
        <button onClick={() => abrirModal("pagamento", itens.length > 0 ? itens[0].id : undefined)}
          style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8,
            padding: "8px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
          Registrar pagamento
        </button>
        <button onClick={() => abrirModal("portaria", itens.length > 0 ? itens[0].id : undefined)}
          style={{ background: "#6b7280", color: "#fff", border: "none", borderRadius: 8,
            padding: "8px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
          Vincular portaria
        </button>
        <button onClick={() => itens.length > 0 ? abrirDocumentos(itens[0].id) : setErroForm("Cadastre um empenho primeiro.")}
          style={{ background: "#059669", color: "#fff", border: "none", borderRadius: 8,
            padding: "8px 14px", fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
          Anexar documento
        </button>
        <button onClick={gerarPDF}
          style={{ display: "flex", alignItems: "center", gap: 6, background: "#dc2626", color: "#fff",
            border: "none", borderRadius: 8, padding: "8px 14px",
            fontSize: 12, fontWeight: 600, cursor: "pointer" }}>
          <FileText size={13} /> Gerar PDF
        </button>
        <button onClick={() => setModalEmail(true)}
          style={{ display: "flex", alignItems: "center", gap: 6, background: C.white,
            border: `1px solid ${C.grayBdr}`, borderRadius: 8, padding: "8px 14px",
            fontSize: 12, fontWeight: 600, color: C.textPri, cursor: "pointer" }}>
          <Download size={13} /> Enviar por e-mail
        </button>
        {erroForm && (
          <span style={{ fontSize: 12, color: C.red, fontWeight: 600 }}>{erroForm}</span>
        )}
      </div>

      {/* ── Filtros ── */}
      <div style={{ background: "#f8fafc", border: `1px solid ${C.grayBdr}`, borderRadius: 12, padding: "14px 16px" }}>
        {/* Badge de pendências */}
        {qtdPendentes > 0 && (
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12,
            background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 8,
            padding: "7px 12px", fontSize: 12 }}>
            <AlertTriangle size={13} color="#dc2626" />
            <span style={{ fontWeight: 700, color: "#dc2626" }}>
              {qtdPendentes} empenho{qtdPendentes > 1 ? "s" : ""} sem pagamento
            </span>
            <span style={{ color: "#991b1b" }}>·</span>
            <span style={{ color: "#991b1b", fontWeight: 600 }}>{BRL(vlPendente)} a pagar</span>
            <button onClick={() => setFiltroPendencia("nao_pago")}
              style={{ marginLeft: "auto", fontSize: 11, color: "#dc2626", background: "none",
                border: "1px solid #fecaca", borderRadius: 6, padding: "2px 8px", cursor: "pointer", fontWeight: 600 }}>
              Ver pendências
            </button>
          </div>
        )}

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr 1fr", gap: 10, marginBottom: 10 }}>
          {/* Tipo de empenho / Bloco */}
          <div>
            <div style={{ fontSize: 10, fontWeight: 700, color: C.textSec, textTransform: "uppercase" as const,
              letterSpacing: "0.06em", marginBottom: 4 }}>Tipo de empenho</div>
            <select value={filtroBloco} onChange={e => setFiltroBloco(e.target.value)}
              style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                padding: "7px 10px", fontSize: 12, background: C.white, cursor: "pointer" }}>
              {blocos.map(b => <option key={b} value={b}>{b === "Todos" ? "Todos os tipos" : b}</option>)}
            </select>
          </div>

          {/* Empresa / Fornecedor */}
          <div>
            <div style={{ fontSize: 10, fontWeight: 700, color: C.textSec, textTransform: "uppercase" as const,
              letterSpacing: "0.06em", marginBottom: 4 }}>Empresa / Fornecedor</div>
            <select value={filtroFornecedor} onChange={e => setFiltroFornecedor(e.target.value)}
              style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                padding: "7px 10px", fontSize: 12, background: C.white, cursor: "pointer" }}>
              {fornecedores.map(f => <option key={f} value={f}>{f === "Todos" ? "Todos os fornecedores" : f}</option>)}
            </select>
          </div>

          {/* Período / Data do empenho */}
          <div>
            <div style={{ fontSize: 10, fontWeight: 700, color: C.textSec, textTransform: "uppercase" as const,
              letterSpacing: "0.06em", marginBottom: 4 }}>Período (data empenho)</div>
            <select value={filtroPeriodo} onChange={e => setFiltroPeriodo(e.target.value)}
              style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                padding: "7px 10px", fontSize: 12, background: C.white, cursor: "pointer" }}>
              {periodos.map(p => {
                if (p === "Todos") return <option key="Todos" value="Todos">Todo o período</option>;
                const [ano, mes] = p.split("-");
                const nomeMes = ["Jan","Fev","Mar","Abr","Mai","Jun","Jul","Ago","Set","Out","Nov","Dez"][parseInt(mes)-1];
                return <option key={p} value={p}>{nomeMes}/{ano}</option>;
              })}
            </select>
          </div>

          {/* Pendência de pagamento */}
          <div>
            <div style={{ fontSize: 10, fontWeight: 700, color: "#dc2626", textTransform: "uppercase" as const,
              letterSpacing: "0.06em", marginBottom: 4 }}>Pendência de pagamento</div>
            <select value={filtroPendencia} onChange={e => setFiltroPendencia(e.target.value)}
              style={{ width: "100%", border: `1px solid ${filtroPendencia !== "Todos" ? "#fca5a5" : C.grayBdr}`,
                borderRadius: 8, padding: "7px 10px", fontSize: 12,
                background: filtroPendencia !== "Todos" ? "#fef2f2" : C.white, cursor: "pointer",
                color: filtroPendencia !== "Todos" ? "#dc2626" : "inherit",
                fontWeight: filtroPendencia !== "Todos" ? 700 : 400 }}>
              {filtroPendenciaOpts.map(o => <option key={o.v} value={o.v}>{o.l}</option>)}
            </select>
          </div>
        </div>

        {/* Barra de busca + situação + limpar */}
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <div style={{ position: "relative" as const, flex: 1 }}>
            <Search size={13} style={{ position: "absolute" as const, left: 10, top: "50%",
              transform: "translateY(-50%)", color: C.textSec }} />
            <input value={busca} onChange={e => setBusca(e.target.value)}
              placeholder="Buscar recurso ou fornecedor…"
              style={{ width: "100%", paddingLeft: 32, paddingRight: 12, paddingTop: 7, paddingBottom: 7,
                border: `1px solid ${C.grayBdr}`, borderRadius: 8, fontSize: 13,
                outline: "none", boxSizing: "border-box" as const }} />
          </div>
          <select value={filtroSit} onChange={e => setFiltroSit(e.target.value)}
            style={{ border: `1px solid ${C.grayBdr}`, borderRadius: 8, padding: "7px 12px", fontSize: 13, background: C.white }}>
            {sits.map(s => <option key={s}>{s === "Todos" ? "Todas as situações" : s}</option>)}
          </select>
          {(busca || filtroBloco !== "Todos" || filtroSit !== "Todos" ||
            filtroFornecedor !== "Todos" || filtroPeriodo !== "Todos" || filtroPendencia !== "Todos") && (
            <button onClick={() => {
              setBusca(""); setFiltroBloco("Todos"); setFiltroSit("Todos");
              setFiltroFornecedor("Todos"); setFiltroPeriodo("Todos"); setFiltroPendencia("Todos");
            }}
              style={{ background: "#fee2e2", border: "1px solid #fca5a5", borderRadius: 8,
                cursor: "pointer", color: "#dc2626", display: "flex", alignItems: "center",
                gap: 4, fontSize: 12, padding: "7px 12px", fontWeight: 600, whiteSpace: "nowrap" as const }}>
              <X size={13} /> Limpar filtros
            </button>
          )}
        </div>

        {/* Contador de resultados */}
        {filtrados.length !== itens.length && (
          <div style={{ marginTop: 8, fontSize: 11, color: C.textSec }}>
            Mostrando <strong>{filtrados.length}</strong> de <strong>{itens.length}</strong> registros
            {filtrados.length === 0 && <span style={{ color: "#dc2626", fontWeight: 600 }}> — nenhum resultado</span>}
          </div>
        )}
      </div>

      {/* ── Tabela ── */}
      <div style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 12, overflow: "hidden" }}>
        <div style={{ overflowX: "auto" as const }}>
          <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 12 }}>
            <thead>
              <tr style={{ background: C.grayLight, borderBottom: `2px solid ${C.grayBdr}` }}>
                {["Recurso / Bloco", "Dotação", "Empenhado", "Liquidado", "Pago", "Saldo", "% Exec.", "Fornecedor", "Conta", "Situação", ""].map(h => (
                  <th key={h} style={{ padding: "10px 14px", textAlign: "left" as const, fontWeight: 700,
                    color: C.textSec, fontSize: 11, textTransform: "uppercase" as const, whiteSpace: "nowrap" as const }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {isLoading && (
                <tr><td colSpan={11} style={{ textAlign: "center" as const, padding: 40, color: C.textSec }}>
                  <RefreshCw size={18} style={{ animation: "spin 1s linear infinite" }} />
                </td></tr>
              )}
              {!isLoading && filtrados.length === 0 && (
                <tr><td colSpan={11}>
                  <div style={{ textAlign: "center" as const, padding: "48px 24px", color: C.textSec }}>
                    <FileText size={36} color={C.grayBdr} style={{ marginBottom: 12 }} />
                    <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 6, color: C.textPri }}>
                      Nenhum registro de execução cadastrado
                    </div>
                    <div style={{ fontSize: 12, maxWidth: 400, margin: "0 auto", lineHeight: 1.6 }}>
                      Use os botões acima para cadastrar empenhos, liquidações e pagamentos
                      vinculados aos recursos do Fundo Nacional de Saúde recebidos por Apuí/AM.
                    </div>
                    <div style={{ marginTop: 16, fontSize: 11, color: C.textMut }}>
                      Colunas disponíveis: Recurso · Bloco · Dotação · Empenho · Liquidação · Pagamento · Fornecedor · Contrato · Nota Fiscal · Conta Pagadora · Saldo · % Execução · Documentos
                    </div>
                  </div>
                </td></tr>
              )}
              {!isLoading && filtrados.map((it, idx) => (
                <>
                  <tr key={it.id} style={{ background: idx % 2 === 0 ? C.white : C.rowAlt,
                    borderBottom: `1px solid ${C.grayBdr}`, cursor: "pointer" }}
                    onClick={() => setExpandido(expandido === it.id ? null : it.id)}>
                    <td style={{ padding: "10px 14px", fontWeight: 600, color: C.textPri }}>
                      <div>{it.recurso}</div>
                      <div style={{ fontSize: 10, color: C.textSec }}>{it.bloco}</div>
                    </td>
                    <td style={{ padding: "10px 14px", fontVariantNumeric: "tabular-nums" }}>{BRL(it.dotacao)}</td>
                    <td style={{ padding: "10px 14px", fontVariantNumeric: "tabular-nums", color: "#d97706" }}>{BRL(it.empenhado)}</td>
                    <td style={{ padding: "10px 14px", fontVariantNumeric: "tabular-nums", color: "#1565c0" }}>{BRL(it.liquidado)}</td>
                    <td style={{ padding: "10px 14px", fontVariantNumeric: "tabular-nums", color: "#7c3aed" }}>{BRL(it.pago)}</td>
                    <td style={{ padding: "10px 14px", fontVariantNumeric: "tabular-nums", color: "#059669" }}>{BRL(it.dotacao - it.pago)}</td>
                    <td style={{ padding: "10px 14px" }}>
                      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                        <div style={{ width: 60, height: 6, background: C.grayBdr, borderRadius: 4, overflow: "hidden" }}>
                          <div style={{ width: `${it.percentual}%`, height: "100%", background: "#059669", borderRadius: 4 }} />
                        </div>
                        <span style={{ fontSize: 11 }}>{it.percentual.toFixed(1)}%</span>
                      </div>
                    </td>
                    <td style={{ padding: "10px 14px", color: C.textSec }}>{it.fornecedor || "—"}</td>
                    <td style={{ padding: "10px 14px", color: C.textSec }}>{it.conta_pagadora || "—"}</td>
                    <td style={{ padding: "10px 14px" }}><BadgeSit sit={it.situacao} /></td>
                    <td style={{ padding: "10px 8px" }}>
                      <div style={{ display: "flex", gap: 4, flexWrap: "wrap" as const }}>
                        <button onClick={e => { e.stopPropagation(); abrirModal("liquidacao", it.id); }}
                          style={{ background: "#1565c0", color: "#fff", border: "none", borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", fontWeight: 600 }}>
                          Liquidar
                        </button>
                        <button onClick={e => { e.stopPropagation(); abrirModal("pagamento", it.id); }}
                          style={{ background: "#7c3aed", color: "#fff", border: "none", borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", fontWeight: 600 }}>
                          Pagar
                        </button>
                        <button onClick={e => { e.stopPropagation(); abrirModal("portaria", it.id); }}
                          style={{ background: "#6b7280", color: "#fff", border: "none", borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", fontWeight: 600 }}>
                          Portaria
                        </button>
                        <button onClick={e => { e.stopPropagation(); abrirDocumentos(it.id); }}
                          style={{ background: "#059669", color: "#fff", border: "none", borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", fontWeight: 600 }}>
                          Docs
                        </button>
                        <button onClick={e => { e.stopPropagation(); abrirEditar(it.id); }}
                          style={{ background: "#f59e0b", color: "#fff", border: "none", borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", fontWeight: 600 }}>
                          Editar
                        </button>
                        <button onClick={e => { e.stopPropagation(); setConfirmExcluir(it.id); }}
                          style={{ background: "#dc2626", color: "#fff", border: "none", borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", fontWeight: 600 }}>
                          Excluir
                        </button>
                        <button onClick={e => { e.stopPropagation(); setExpandido(expandido === it.id ? null : it.id); }}
                          style={{ background: "none", border: `1px solid ${C.grayBdr}`, borderRadius: 6,
                            padding: "4px 8px", fontSize: 10, cursor: "pointer", color: C.blue }}>
                          {expandido === it.id ? "Fechar" : "Fluxo"}
                        </button>
                      </div>
                    </td>
                  </tr>
                  {expandido === it.id && (
                    <tr key={`${it.id}-det`}><td colSpan={11} style={{ background: "#f8faff", padding: "16px 20px", borderBottom: `1px solid ${C.grayBdr}` }}>
                      <div style={{ fontSize: 12, fontWeight: 700, color: C.textSec, marginBottom: 10 }}>
                        FLUXO COMPLETO — {it.recurso}
                      </div>
                      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" as const }}>
                        {[
                          { label: "Repasse", valor: BRL(it.dotacao), ok: true },
                          { label: "Empenho", valor: BRL(it.empenhado), ok: it.empenhado > 0 },
                          { label: "Liquidação", valor: BRL(it.liquidado), ok: it.liquidado > 0 },
                          { label: "Pagamento", valor: BRL(it.pago), ok: it.pago > 0 },
                          { label: "Mov. Bancária", valor: "—", ok: false },
                          { label: "Documentos", valor: it.contrato || "—", ok: !!it.contrato },
                        ].map((f, fi, fa) => (
                          <div key={f.label} style={{ display: "flex", alignItems: "center" }}>
                            <div style={{ background: f.ok ? "#f0fdf4" : C.grayLight,
                              border: `1px solid ${f.ok ? "#bbf7d0" : C.grayBdr}`, borderRadius: 8, padding: "8px 12px", minWidth: 100 }}>
                              <div style={{ fontSize: 10, color: f.ok ? "#059669" : C.textSec, fontWeight: 700, marginBottom: 3 }}>{f.label}</div>
                              <div style={{ fontSize: 13, fontWeight: 700, color: f.ok ? "#059669" : C.textMut }}>{f.valor}</div>
                            </div>
                            {fi < fa.length - 1 && <ChevronRight size={14} color={C.grayBdr2} style={{ margin: "0 2px" }} />}
                          </div>
                        ))}
                      </div>
                    </td></tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
        {!isLoading && filtrados.length > 0 && (
          <div style={{ padding: "12px 16px", background: "#f8faff", borderTop: `1px solid ${C.grayBdr}`,
            display: "flex", gap: 24, fontSize: 12, color: C.textSec, flexWrap: "wrap" as const }}>
            <span><strong style={{ color: C.textPri }}>{filtrados.length}</strong> registros</span>
            <span>Dotação: <strong style={{ color: C.textPri }}>{BRL(totalDot)}</strong></span>
            <span>Empenhado: <strong style={{ color: "#d97706" }}>{BRL(totalEmp)}</strong></span>
            <span>Pago: <strong style={{ color: "#7c3aed" }}>{BRL(totalPago)}</strong></span>
            <span>Saldo: <strong style={{ color: "#059669" }}>{BRL(saldo)}</strong></span>
          </div>
        )}
      </div>

      {/* ── MODAIS ── */}
      {modal && (
        <div style={{ position: "fixed" as const, inset: 0, background: "rgba(0,0,0,.45)", zIndex: 1000,
          display: "flex", alignItems: "center", justifyContent: "center", padding: 20 }}
          onClick={e => { if (e.target === e.currentTarget) setModal(null); }}>
          <div style={{ background: C.white, borderRadius: 16, padding: "28px 28px 24px", width: "100%",
            maxWidth: 540, boxShadow: "0 20px 60px rgba(0,0,0,.2)", maxHeight: "90vh", overflowY: "auto" as const }}>

            {/* Cabeçalho do modal */}
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
              <h2 style={{ margin: 0, fontSize: 16, fontWeight: 800, color: C.textPri }}>
                {modal === "empenho"   && "Cadastrar Empenho"}
                {modal === "editar"    && "Editar Empenho"}
                {modal === "liquidacao" && "Registrar Liquidação"}
                {modal === "pagamento" && "Registrar Pagamento"}
                {modal === "portaria"  && "Vincular Portaria"}
                {modal === "documento" && "Documentos Anexados"}
              </h2>
              <button onClick={() => setModal(null)}
                style={{ background: "none", border: "none", cursor: "pointer", color: C.textSec }}>
                <X size={20} />
              </button>
            </div>

            {erroForm && (
              <div style={{ background: C.redBg, border: `1px solid ${C.redBdr}`, borderRadius: 8,
                padding: "10px 14px", marginBottom: 16, fontSize: 12, color: C.red, fontWeight: 600 }}>
                {erroForm}
              </div>
            )}

            {/* ── Modal: Empenho ── */}
            {modal === "empenho" && (() => {
              const inp = (label: string, key: keyof typeof fEmpenho, tipo = "text", placeholder = "") => (
                <div key={key} style={{ marginBottom: 14 }}>
                  <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>{label}</label>
                  <input type={tipo} value={fEmpenho[key]} placeholder={placeholder}
                    onChange={e => setFEmpenho(p => ({ ...p, [key]: e.target.value }))}
                    style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                      padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                </div>
              );
              const RECURSOS_FNS = [
                "PAP — Piso da Atenção Primária",
                "MAC — Média e Alta Complexidade",
                "Vigilância em Saúde",
                "Assistência Farmacêutica",
                "Gestão do SUS",
                "MS Programa — Ministério da Saúde",
                "Emenda Individual — Parlamentar",
                "Emenda de Comissão",
                "Emenda de Bancada",
                "Emenda de Relator",
                "Atenção Primária à Saúde",
                "Custeio",
                "Investimento",
                "Pagamento de Pessoal",
                "Saneamento",
                "Saúde Indígena",
                "Alimentação e Nutrição",
                "Saúde da Mulher",
                "Saúde do Idoso",
                "Saúde Mental",
                "Outro",
              ];
              const BLOCOS_FNS = [
                "Atenção Primária à Saúde",
                "PAP — Piso da Atenção Primária",
                "Vigilância em Saúde",
                "Média e Alta Complexidade (MAC)",
                "Assistência Farmacêutica",
                "Gestão do SUS",
                "Investimentos em Saúde",
                "MS Programa — Ministério da Saúde",
                "Emenda Individual — Parlamentar",
                "Emenda de Comissão",
                "Emenda de Bancada",
                "Emenda de Relator",
                "Custeio",
                "Investimento",
                "Pagamento de Pessoal",
                "Saneamento",
                "Saúde Indígena",
                "Alimentação e Nutrição",
                "Outro",
              ];
              const recursosFiltrados = RECURSOS_FNS.filter(r =>
                r.toLowerCase().includes(buscaRecurso.toLowerCase())
              );
              const blocosFiltrados = BLOCOS_FNS.filter(b =>
                b.toLowerCase().includes(buscaBloco.toLowerCase())
              );
              return (
                <div>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0 16px" }}>
                    {/* Recurso — select com busca */}
                    <div style={{ marginBottom: 14 }}>
                      <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Recurso / Descrição *</label>
                      <div style={{ position: "relative" as const }}>
                        <Search size={12} style={{ position: "absolute" as const, left: 10, top: "50%", transform: "translateY(-50%)", color: C.textSec, pointerEvents: "none" as const }} />
                        <input
                          value={recursoAberto ? buscaRecurso : fEmpenho.recurso}
                          placeholder="Clique ou digite para buscar…"
                          onFocus={() => { setRecursoAberto(true); setBuscaRecurso(""); }}
                          onBlur={() => setTimeout(() => setRecursoAberto(false), 150)}
                          onChange={e => { setBuscaRecurso(e.target.value); setFEmpenho(p => ({ ...p, recurso: e.target.value })); }}
                          style={{ width: "100%", paddingLeft: 30, paddingRight: 12, paddingTop: 9, paddingBottom: 9,
                            border: `1px solid ${recursoAberto ? C.blue : C.grayBdr}`, borderRadius: 8, fontSize: 13, outline: "none", boxSizing: "border-box" as const,
                            boxShadow: recursoAberto ? `0 0 0 3px ${C.blueLight}` : "none" }} />
                        {fEmpenho.recurso && !recursoAberto && (
                          <button onClick={() => { setFEmpenho(p => ({ ...p, recurso: "" })); setBuscaRecurso(""); }}
                            style={{ position: "absolute" as const, right: 8, top: "50%", transform: "translateY(-50%)",
                              background: "none", border: "none", cursor: "pointer", color: C.textSec, display: "flex" }}>
                            <X size={13} />
                          </button>
                        )}
                      </div>
                      {recursoAberto && (
                        <div style={{ border: `1px solid ${C.grayBdr}`, borderRadius: 8, marginTop: 4, background: C.white,
                          boxShadow: "0 4px 16px rgba(0,0,0,.12)", maxHeight: 200, overflowY: "auto" as const,
                          zIndex: 20, position: "relative" as const }}>
                          {recursosFiltrados.length === 0 ? (
                            <div style={{ padding: "10px 14px", fontSize: 12, color: C.textSec }}>
                              Nenhum recurso encontrado — será usado o texto digitado
                            </div>
                          ) : recursosFiltrados.map(r => (
                            <div key={r}
                              onMouseDown={() => { setFEmpenho(p => ({ ...p, recurso: r })); setBuscaRecurso(""); setRecursoAberto(false); }}
                              style={{ padding: "10px 14px", fontSize: 13, cursor: "pointer",
                                borderBottom: `1px solid ${C.grayLight}`,
                                background: fEmpenho.recurso === r ? C.blueLight : C.white,
                                color: fEmpenho.recurso === r ? C.blue : C.textPri,
                                fontWeight: fEmpenho.recurso === r ? 700 : 400 }}
                              onMouseEnter={e => { if (fEmpenho.recurso !== r) e.currentTarget.style.background = "#f8faff"; }}
                              onMouseLeave={e => { e.currentTarget.style.background = fEmpenho.recurso === r ? C.blueLight : C.white; }}>
                              {r}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    {/* Bloco — select com busca */}
                    <div style={{ marginBottom: 14 }}>
                      <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Bloco</label>
                      <div style={{ position: "relative" as const }}>
                        <Search size={12} style={{ position: "absolute" as const, left: 10, top: "50%", transform: "translateY(-50%)", color: C.textSec, pointerEvents: "none" as const }} />
                        <input
                          value={blocoAberto ? buscaBloco : fEmpenho.bloco}
                          placeholder="Clique ou digite para buscar…"
                          onFocus={() => { setBlocoAberto(true); setBuscaBloco(""); }}
                          onBlur={() => setTimeout(() => setBlocoAberto(false), 150)}
                          onChange={e => { setBuscaBloco(e.target.value); setFEmpenho(p => ({ ...p, bloco: e.target.value })); }}
                          style={{ width: "100%", paddingLeft: 30, paddingRight: 12, paddingTop: 9, paddingBottom: 9,
                            border: `1px solid ${blocoAberto ? C.blue : C.grayBdr}`, borderRadius: 8, fontSize: 13, outline: "none", boxSizing: "border-box" as const,
                            boxShadow: blocoAberto ? `0 0 0 3px ${C.blueLight}` : "none" }} />
                        {fEmpenho.bloco && !blocoAberto && (
                          <button onClick={() => { setFEmpenho(p => ({ ...p, bloco: "" })); setBuscaBloco(""); }}
                            style={{ position: "absolute" as const, right: 8, top: "50%", transform: "translateY(-50%)",
                              background: "none", border: "none", cursor: "pointer", color: C.textSec, display: "flex" }}>
                            <X size={13} />
                          </button>
                        )}
                      </div>
                      {blocoAberto && (
                        <div style={{ border: `1px solid ${C.grayBdr}`, borderRadius: 8, marginTop: 4, background: C.white,
                          boxShadow: "0 4px 16px rgba(0,0,0,.12)", maxHeight: 200, overflowY: "auto" as const,
                          zIndex: 20, position: "relative" as const }}>
                          {blocosFiltrados.length === 0 ? (
                            <div style={{ padding: "10px 14px", fontSize: 12, color: C.textSec }}>
                              Nenhum bloco encontrado
                            </div>
                          ) : blocosFiltrados.map(b => (
                            <div key={b}
                              onMouseDown={() => { setFEmpenho(p => ({ ...p, bloco: b })); setBuscaBloco(""); setBlocoAberto(false); }}
                              style={{ padding: "10px 14px", fontSize: 13, cursor: "pointer",
                                borderBottom: `1px solid ${C.grayLight}`,
                                background: fEmpenho.bloco === b ? C.blueLight : C.white,
                                color: fEmpenho.bloco === b ? C.blue : C.textPri,
                                fontWeight: fEmpenho.bloco === b ? 700 : 400 }}
                              onMouseEnter={e => { if (fEmpenho.bloco !== b) e.currentTarget.style.background = "#f8faff"; }}
                              onMouseLeave={e => { e.currentTarget.style.background = fEmpenho.bloco === b ? C.blueLight : C.white; }}>
                              {b}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                    {inp("Dotação (R$) *", "dotacao", "number", "0,00")}
                    {inp("Valor empenhado (R$)", "empenhado", "number", "0,00")}
                    {inp("Nº do empenho", "numero_empenho")}
                    {inp("Data do empenho", "data_empenho", "date")}
                    {inp("Fornecedor", "fornecedor")}
                    {inp("CNPJ do fornecedor", "cnpj_fornecedor")}
                    {inp("Contrato / Instrumento", "contrato")}
                    {inp("Conta pagadora", "conta_pagadora")}
                    {inp("Portaria vinculada", "portaria")}
                  </div>
                  <div style={{ marginBottom: 14 }}>
                    <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Observação</label>
                    <textarea value={fEmpenho.observacao} rows={2}
                      onChange={e => setFEmpenho(p => ({ ...p, observacao: e.target.value }))}
                      style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const, resize: "vertical" as const }} />
                  </div>
                  <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                    <button onClick={() => setModal(null)}
                      style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
                      Cancelar
                    </button>
                    <button onClick={submeterEmpenho} disabled={mutEmpenho.isPending}
                      style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8,
                        padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                        opacity: mutEmpenho.isPending ? 0.6 : 1 }}>
                      {mutEmpenho.isPending ? "Salvando…" : "Salvar empenho"}
                    </button>
                  </div>
                </div>
              );
            })()}

            {/* ── Modal: Editar Empenho ── */}
            {modal === "editar" && (() => {
              const inp = (label: string, key: keyof typeof fEmpenho, tipo = "text", placeholder = "") => (
                <div key={key} style={{ marginBottom: 14 }}>
                  <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>{label}</label>
                  <input type={tipo} value={fEmpenho[key]} placeholder={placeholder}
                    onChange={e => setFEmpenho(p => ({ ...p, [key]: e.target.value }))}
                    style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                      padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                </div>
              );
              return (
                <div>
                  <p style={{ fontSize: 12, color: C.textSec, marginBottom: 16 }}>
                    Editando registro ID <strong>{alvoId}</strong> — alterações registradas com seu nome.
                  </p>
                  {(() => {
                    const RECURSOS_E = [
                      "PAP — Piso da Atenção Primária","MAC — Média e Alta Complexidade","Vigilância em Saúde",
                      "Assistência Farmacêutica","Gestão do SUS","MS Programa — Ministério da Saúde",
                      "Emenda Individual — Parlamentar","Emenda de Comissão","Emenda de Bancada","Emenda de Relator",
                      "Atenção Primária à Saúde","Custeio","Investimento","Pagamento de Pessoal",
                      "Saneamento","Saúde Indígena","Alimentação e Nutrição","Saúde da Mulher","Saúde do Idoso","Saúde Mental","Outro",
                    ];
                    const BLOCOS_E = [
                      "Atenção Primária à Saúde","PAP — Piso da Atenção Primária","Vigilância em Saúde",
                      "Média e Alta Complexidade (MAC)","Assistência Farmacêutica","Gestão do SUS","Investimentos em Saúde",
                      "MS Programa — Ministério da Saúde","Emenda Individual — Parlamentar","Emenda de Comissão",
                      "Emenda de Bancada","Emenda de Relator","Custeio","Investimento","Pagamento de Pessoal","Outro",
                    ];
                    const rfilt = RECURSOS_E.filter(r => r.toLowerCase().includes(buscaRecurso.toLowerCase()));
                    const bfilt = BLOCOS_E.filter(b => b.toLowerCase().includes(buscaBloco.toLowerCase()));
                    return (
                      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0 16px" }}>
                        {/* Recurso */}
                        <div style={{ marginBottom: 14 }}>
                          <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Recurso / Descrição *</label>
                          <div style={{ position: "relative" as const }}>
                            <Search size={12} style={{ position: "absolute" as const, left: 10, top: "50%", transform: "translateY(-50%)", color: C.textSec, pointerEvents: "none" as const }} />
                            <input value={recursoAberto ? buscaRecurso : fEmpenho.recurso} placeholder="Clique ou digite…"
                              onFocus={() => { setRecursoAberto(true); setBuscaRecurso(""); }}
                              onBlur={() => setTimeout(() => setRecursoAberto(false), 150)}
                              onChange={e => { setBuscaRecurso(e.target.value); setFEmpenho(p => ({ ...p, recurso: e.target.value })); }}
                              style={{ width: "100%", paddingLeft: 30, paddingRight: 12, paddingTop: 9, paddingBottom: 9,
                                border: `1px solid ${recursoAberto ? C.blue : C.grayBdr}`, borderRadius: 8, fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                          </div>
                          {recursoAberto && (
                            <div style={{ border: `1px solid ${C.grayBdr}`, borderRadius: 8, marginTop: 4, background: C.white,
                              boxShadow: "0 4px 16px rgba(0,0,0,.12)", maxHeight: 180, overflowY: "auto" as const, zIndex: 20, position: "relative" as const }}>
                              {rfilt.map(r => (
                                <div key={r} onMouseDown={() => { setFEmpenho(p => ({ ...p, recurso: r })); setRecursoAberto(false); }}
                                  style={{ padding: "9px 14px", fontSize: 13, cursor: "pointer",
                                    background: fEmpenho.recurso === r ? C.blueLight : C.white,
                                    color: fEmpenho.recurso === r ? C.blue : C.textPri, fontWeight: fEmpenho.recurso === r ? 700 : 400 }}
                                  onMouseEnter={e => { if (fEmpenho.recurso !== r) e.currentTarget.style.background = "#f8faff"; }}
                                  onMouseLeave={e => { e.currentTarget.style.background = fEmpenho.recurso === r ? C.blueLight : C.white; }}>
                                  {r}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                        {/* Bloco */}
                        <div style={{ marginBottom: 14 }}>
                          <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Bloco</label>
                          <div style={{ position: "relative" as const }}>
                            <Search size={12} style={{ position: "absolute" as const, left: 10, top: "50%", transform: "translateY(-50%)", color: C.textSec, pointerEvents: "none" as const }} />
                            <input value={blocoAberto ? buscaBloco : fEmpenho.bloco} placeholder="Clique ou digite…"
                              onFocus={() => { setBlocoAberto(true); setBuscaBloco(""); }}
                              onBlur={() => setTimeout(() => setBlocoAberto(false), 150)}
                              onChange={e => { setBuscaBloco(e.target.value); setFEmpenho(p => ({ ...p, bloco: e.target.value })); }}
                              style={{ width: "100%", paddingLeft: 30, paddingRight: 12, paddingTop: 9, paddingBottom: 9,
                                border: `1px solid ${blocoAberto ? C.blue : C.grayBdr}`, borderRadius: 8, fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                          </div>
                          {blocoAberto && (
                            <div style={{ border: `1px solid ${C.grayBdr}`, borderRadius: 8, marginTop: 4, background: C.white,
                              boxShadow: "0 4px 16px rgba(0,0,0,.12)", maxHeight: 180, overflowY: "auto" as const, zIndex: 20, position: "relative" as const }}>
                              {bfilt.map(b => (
                                <div key={b} onMouseDown={() => { setFEmpenho(p => ({ ...p, bloco: b })); setBlocoAberto(false); }}
                                  style={{ padding: "9px 14px", fontSize: 13, cursor: "pointer",
                                    background: fEmpenho.bloco === b ? C.blueLight : C.white,
                                    color: fEmpenho.bloco === b ? C.blue : C.textPri, fontWeight: fEmpenho.bloco === b ? 700 : 400 }}
                                  onMouseEnter={e => { if (fEmpenho.bloco !== b) e.currentTarget.style.background = "#f8faff"; }}
                                  onMouseLeave={e => { e.currentTarget.style.background = fEmpenho.bloco === b ? C.blueLight : C.white; }}>
                                  {b}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                        {inp("Dotação (R$) *", "dotacao", "number")}
                        {inp("Valor Empenhado (R$)", "empenhado", "number")}
                        {inp("Nº do Empenho", "numero_empenho")}
                        {inp("Data do Empenho", "data_empenho", "date")}
                        {inp("Fornecedor", "fornecedor")}
                        {inp("CNPJ do Fornecedor", "cnpj_fornecedor")}
                        {inp("Contrato / Instrumento", "contrato")}
                        {inp("Conta Pagadora", "conta_pagadora")}
                      </div>
                    );
                  })()}
                  {inp("Observação", "observacao")}
                  {erroForm && <p style={{ fontSize: 12, color: "#dc2626", marginBottom: 10 }}>{erroForm}</p>}
                  <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                    <button onClick={() => setModal(null)}
                      style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>Cancelar</button>
                    <button onClick={submeterEditar} disabled={mutEdit.isPending}
                      style={{ background: "#f59e0b", color: "#fff", border: "none", borderRadius: 8,
                        padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                        opacity: mutEdit.isPending ? 0.6 : 1 }}>
                      {mutEdit.isPending ? "Salvando…" : "Salvar alterações"}
                    </button>
                  </div>
                </div>
              );
            })()}

            {/* ── Modal: Liquidação ── */}
            {modal === "liquidacao" && (
              <div>
                {alvoId === null ? (
                  <div style={{ marginBottom: 16 }}>
                    {itens.length === 0 ? (
                      <div style={{ background: "#fef9c3", border: "1px solid #fde047", borderRadius: 10, padding: "14px 16px" }}>
                        <p style={{ margin: "0 0 10px", fontSize: 13, color: "#92400e", fontWeight: 600 }}>Nenhum empenho cadastrado.</p>
                        <button onClick={() => setModal("empenho")}
                          style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8, padding: "8px 18px", fontSize: 13, fontWeight: 700, cursor: "pointer" }}>
                          + Cadastrar empenho agora
                        </button>
                      </div>
                    ) : (
                      <>
                        <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Empenho *</label>
                        <select onChange={e => setAlvoId(Number(e.target.value))}
                          style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8, padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }}>
                          <option value="">Selecione o registro…</option>
                          {itens.map(i => <option key={i.id} value={i.id}>#{i.id} — {i.recurso}</option>)}
                        </select>
                      </>
                    )}
                  </div>
                ) : (
                  <p style={{ fontSize: 12, color: C.textSec, marginBottom: 16 }}>
                    Registro ID: <strong>{alvoId}</strong> — {itens.find(i => i.id === alvoId)?.recurso}
                  </p>
                )}
                {[
                  { label: "Data da liquidação *", key: "data_liquidacao", tipo: "date" },
                  { label: "Valor liquidado (R$) *", key: "liquidado", tipo: "number" },
                  { label: "Nº da nota fiscal", key: "nota_fiscal", tipo: "text" },
                  { label: "Observação", key: "observacao", tipo: "text" },
                ].map(f => (
                  <div key={f.key} style={{ marginBottom: 14 }}>
                    <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>{f.label}</label>
                    <input type={f.tipo} value={(fLiq as Record<string, string>)[f.key]}
                      onChange={e => setFLiq(p => ({ ...p, [f.key]: e.target.value }))}
                      style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                  </div>
                ))}
                <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                  <button onClick={() => setModal(null)}
                    style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                      padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>Cancelar</button>
                  <button onClick={submeterLiq} disabled={mutLiq.isPending || !alvoId}
                    style={{ background: "#1565c0", color: "#fff", border: "none", borderRadius: 8,
                      padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                      opacity: (mutLiq.isPending || !alvoId) ? 0.6 : 1 }}>
                    {mutLiq.isPending ? "Salvando…" : "Registrar liquidação"}
                  </button>
                </div>
              </div>
            )}

            {/* ── Modal: Pagamento ── */}
            {modal === "pagamento" && (
              <div>
                {alvoId === null ? (
                  <div style={{ marginBottom: 16 }}>
                    {itens.length === 0 ? (
                      <div style={{ background: "#fef9c3", border: "1px solid #fde047", borderRadius: 10, padding: "14px 16px" }}>
                        <p style={{ margin: "0 0 10px", fontSize: 13, color: "#92400e", fontWeight: 600 }}>Nenhum empenho cadastrado.</p>
                        <button onClick={() => setModal("empenho")}
                          style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8, padding: "8px 18px", fontSize: 13, fontWeight: 700, cursor: "pointer" }}>
                          + Cadastrar empenho agora
                        </button>
                      </div>
                    ) : (
                      <>
                        <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>Empenho *</label>
                        <select onChange={e => setAlvoId(Number(e.target.value))}
                          style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8, padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }}>
                          <option value="">Selecione o registro…</option>
                          {itens.map(i => <option key={i.id} value={i.id}>#{i.id} — {i.recurso}</option>)}
                        </select>
                      </>
                    )}
                  </div>
                ) : (
                  <p style={{ fontSize: 12, color: C.textSec, marginBottom: 16 }}>
                    Registro ID: <strong>{alvoId}</strong> — {itens.find(i => i.id === alvoId)?.recurso}
                  </p>
                )}
                {/* ── Conta bancária ── */}
                <div style={{ marginBottom: 14 }}>
                  <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>
                    Conta bancária de pagamento
                  </label>
                  {contasBancarias.length > 0 ? (
                    <select
                      value={fPag.numero_conta_pag}
                      onChange={e => {
                        const sel = contasBancarias.find(c => c.conta === e.target.value);
                        if (sel) {
                          setFPag(p => ({
                            ...p,
                            banco_pagamento:   sel.banco,
                            agencia_pagamento: sel.agencia,
                            numero_conta_pag:  sel.conta + (sel.digito ? `-${sel.digito}` : ""),
                          }));
                        } else {
                          setFPag(p => ({ ...p, banco_pagamento: "", agencia_pagamento: "", numero_conta_pag: "" }));
                        }
                      }}
                      style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }}>
                      <option value="">Selecione a conta…</option>
                      {contasBancarias.map(c => (
                        <option key={c.id} value={c.conta}>
                          {c.banco} · Ag {c.agencia} · Cta {c.conta}{c.digito ? `-${c.digito}` : ""} — {c.tipo}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input type="text" value={fPag.numero_conta_pag} placeholder="Ex: Banco do Brasil · Ag 1234 · Cta 56789-0"
                      onChange={e => setFPag(p => ({ ...p, numero_conta_pag: e.target.value }))}
                      style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                  )}
                  {fPag.banco_pagamento && (
                    <div style={{ marginTop: 6, display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 8 }}>
                      {[
                        { label: "Banco", value: fPag.banco_pagamento },
                        { label: "Agência", value: fPag.agencia_pagamento },
                        { label: "Conta", value: fPag.numero_conta_pag },
                      ].map(f => (
                        <div key={f.label} style={{ background: C.grayLight, borderRadius: 8, padding: "6px 10px" }}>
                          <div style={{ fontSize: 10, color: C.textSec, fontWeight: 700, textTransform: "uppercase" as const }}>{f.label}</div>
                          <div style={{ fontSize: 12, fontWeight: 600, color: C.textPri }}>{f.value || "—"}</div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* ── Outros campos ── */}
                {[
                  { label: "Data do pagamento *", key: "data_pagamento", tipo: "date" },
                  { label: "Valor pago (R$) *", key: "pago", tipo: "number" },
                  { label: "Nº da Ordem Bancária (OB)", key: "numero_ob", tipo: "text" },
                  { label: "Observação", key: "observacao", tipo: "text" },
                ].map(f => (
                  <div key={f.key} style={{ marginBottom: 14 }}>
                    <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>{f.label}</label>
                    <input type={f.tipo} value={(fPag as Record<string, string>)[f.key]}
                      onChange={e => setFPag(p => ({ ...p, [f.key]: e.target.value }))}
                      style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }} />
                  </div>
                ))}
                <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                  <button onClick={() => setModal(null)}
                    style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                      padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>Cancelar</button>
                  <button onClick={submeterPag} disabled={mutPag.isPending || !alvoId}
                    style={{ background: "#7c3aed", color: "#fff", border: "none", borderRadius: 8,
                      padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                      opacity: (mutPag.isPending || !alvoId) ? 0.6 : 1 }}>
                    {mutPag.isPending ? "Salvando…" : "Registrar pagamento"}
                  </button>
                </div>
              </div>
            )}

            {/* ── Modal: Portaria ── */}
            {modal === "portaria" && (() => {
              const portariasFiltradas = portariasDisp.filter(p =>
                p.toLowerCase().includes(buscaPort.toLowerCase())
              );

              // Portarias pré-configuradas por categoria de recurso
              const CATS_PORTARIA = [
                {
                  cat: "Atenção Primária à Saúde",
                  cor: "#1351b4", bg: "#e8f0fe",
                  portarias: [
                    "Portaria GM/MS nº 3.493/2024 — Piso da Atenção Primária (PAP)",
                    "Portaria GM/MS nº 2.979/2019 — modelo anterior de financiamento da APS",
                    "Portaria GM/MS nº 635/2023 — Programa Mais Médicos",
                    "Portaria GM/MS nº 1.434/2020 — eMulti — Equipes Multiprofissionais",
                    "Portaria GM/MS nº 2.436/2017 — Política Nacional APS",
                    "Portaria GM/MS nº 825/2016 — Atenção Domiciliar (AD)",
                  ],
                },
                {
                  cat: "MAC — Média e Alta Complexidade",
                  cor: "#7c3aed", bg: "#f5f3ff",
                  portarias: [
                    "Portaria GM/MS nº 3.947/2024 — Teto MAC Apuí/AM",
                    "Portaria GM/MS nº 1.631/2015 — Critérios e parâmetros MAC",
                    "Portaria GM/MS nº 3.992/2017 — Financiamento e transferência MAC",
                    "Portaria GM/MS nº 2.551/2018 — Qualificação dos serviços MAC",
                    "Portaria GM/MS nº 664/2012 — Atenção Hospitalar",
                  ],
                },
                {
                  cat: "Vigilância em Saúde",
                  cor: "#d97706", bg: "#fffbeb",
                  portarias: [
                    "Portaria GM/MS nº 1.378/2013 — Vigilância em Saúde (PVVS)",
                    "Portaria GM/MS nº 3.479/2024 — Incentivo Vigilância Sanitária",
                    "Portaria GM/MS nº 264/2020 — Doenças compulsórias",
                    "Portaria GM/MS nº 4.229/2010 — Vigilância Ambiental",
                    "Portaria GM/MS nº 1.061/2020 — ACE — Agentes de Combate às Endemias",
                  ],
                },
                {
                  cat: "Emendas Parlamentares",
                  cor: "#7c4f1a", bg: "#fdf3e7",
                  portarias: [
                    "Portaria GM/MS nº 3.625/2024 — Emenda Impositiva MAC Apuí/AM",
                    "Portaria GM/MS nº 3.626/2024 — Emenda Impositiva APS Apuí/AM",
                    "Portaria GM/MS nº 718/2025 — Emenda Parlamentar Saúde AM",
                    "Portaria GM/MS nº 2.100/2025 — Incremento temporário Emenda MAC",
                    "Portaria GM/MS nº 2.101/2025 — Incremento temporário Emenda APS",
                  ],
                },
                {
                  cat: "Assistência Farmacêutica",
                  cor: "#059669", bg: "#f0fdf4",
                  portarias: [
                    "Portaria GM/MS nº 3.916/1998 — Política Nacional Medicamentos",
                    "Portaria GM/MS nº 1.555/2013 — CBAF — Componente Básico Assistência Farmacêutica",
                    "Portaria GM/MS nº 2.981/2009 — Componente Especializado Farmacêutica",
                  ],
                },
              ];

              const catSelecionada = catPortSelecionada;
              const setCatSelecionada = setCatPortSelecionada;

              return (
                <div>
                  {/* Seletor de empenho */}
                  {alvoId === null ? (
                    <div style={{ marginBottom: 16 }}>
                      {itens.length === 0 ? (
                        <div style={{ background: "#fef9c3", border: "1px solid #fde047", borderRadius: 10,
                          padding: "14px 16px", marginBottom: 8 }}>
                          <p style={{ margin: "0 0 10px", fontSize: 13, color: "#92400e", fontWeight: 600 }}>
                            Nenhum empenho cadastrado ainda.
                          </p>
                          <button onClick={() => setModal("empenho")}
                            style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8,
                              padding: "8px 18px", fontSize: 13, fontWeight: 700, cursor: "pointer" }}>
                            + Cadastrar empenho agora
                          </button>
                        </div>
                      ) : (
                        <>
                          <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block",
                            marginBottom: 4, textTransform: "uppercase" as const }}>Empenho *</label>
                          <select onChange={e => setAlvoId(Number(e.target.value))}
                            style={{ width: "100%", border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                              padding: "9px 12px", fontSize: 13, outline: "none", boxSizing: "border-box" as const }}>
                            <option value="">Selecione o registro…</option>
                            {itens.map(i => <option key={i.id} value={i.id}>#{i.id} — {i.recurso} {i.fornecedor ? `· ${i.fornecedor}` : ""}</option>)}
                          </select>
                        </>
                      )}
                    </div>
                  ) : (
                    <div style={{ background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 8,
                      padding: "8px 12px", marginBottom: 16, fontSize: 12, color: "#1e40af" }}>
                      <strong>Registro #{alvoId}</strong>
                      {" — "}{itens.find(i => i.id === alvoId)?.recurso}
                      {itens.find(i => i.id === alvoId)?.fornecedor
                        ? ` · ${itens.find(i => i.id === alvoId)?.fornecedor}` : ""}
                    </div>
                  )}

                  {/* Categorias de recurso */}
                  <div style={{ marginBottom: 12 }}>
                    <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block",
                      marginBottom: 8, textTransform: "uppercase" as const, letterSpacing: "0.06em" }}>
                      Selecione o tipo de recurso / portaria
                    </label>
                    <div style={{ display: "flex", gap: 6, flexWrap: "wrap" as const, marginBottom: 12 }}>
                      {CATS_PORTARIA.map(cat => (
                        <button key={cat.cat}
                          onClick={() => setCatSelecionada(catSelecionada === cat.cat ? null : cat.cat)}
                          style={{
                            padding: "5px 12px", fontSize: 11, borderRadius: 20, cursor: "pointer",
                            border: `2px solid ${catSelecionada === cat.cat ? cat.cor : C.grayBdr}`,
                            background: catSelecionada === cat.cat ? cat.bg : C.white,
                            color: catSelecionada === cat.cat ? cat.cor : C.textSec,
                            fontWeight: catSelecionada === cat.cat ? 700 : 400,
                            transition: "all .15s",
                          }}>
                          {cat.cat}
                        </button>
                      ))}
                    </div>

                    {/* Portarias da categoria selecionada */}
                    {catSelecionada && (() => {
                      const cat = CATS_PORTARIA.find(c => c.cat === catSelecionada)!;
                      return (
                        <div style={{ border: `1px solid ${cat.cor}40`, borderRadius: 10,
                          overflow: "hidden", marginBottom: 12 }}>
                          <div style={{ background: cat.bg, padding: "8px 14px", fontSize: 11,
                            fontWeight: 700, color: cat.cor, textTransform: "uppercase" as const,
                            letterSpacing: "0.06em", borderBottom: `1px solid ${cat.cor}30` }}>
                            {cat.cat} — clique para selecionar
                          </div>
                          {cat.portarias.map(p => (
                            <div key={p}
                              onMouseDown={() => { setFPort({ portaria: p }); setBuscaPort(p); }}
                              style={{
                                padding: "9px 14px", fontSize: 12, cursor: "pointer",
                                borderBottom: `1px solid ${C.grayBdr}`,
                                background: fPort.portaria === p ? cat.bg : C.white,
                                color: fPort.portaria === p ? cat.cor : C.textPri,
                                fontWeight: fPort.portaria === p ? 700 : 400,
                                display: "flex", alignItems: "center", gap: 8,
                              }}
                              onMouseEnter={e => { if (fPort.portaria !== p) e.currentTarget.style.background = "#f8fafc"; }}
                              onMouseLeave={e => { if (fPort.portaria !== p) e.currentTarget.style.background = C.white; }}>
                              <span style={{ width: 14, height: 14, borderRadius: "50%", flexShrink: 0,
                                border: `2px solid ${cat.cor}`,
                                background: fPort.portaria === p ? cat.cor : "transparent",
                                display: "inline-block" }} />
                              {p}
                            </div>
                          ))}
                        </div>
                      );
                    })()}
                  </div>

                  {/* Campo livre com autocomplete */}
                  <div style={{ marginBottom: 14, position: "relative" as const }}>
                    <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block",
                      marginBottom: 4, textTransform: "uppercase" as const }}>
                      Portaria selecionada / digitar outra *
                    </label>
                    <input
                      type="text"
                      value={fPort.portaria}
                      placeholder="Buscar nas já cadastradas ou digitar número…"
                      onFocus={() => setPortAberto(true)}
                      onBlur={() => setTimeout(() => setPortAberto(false), 150)}
                      onChange={e => { setFPort({ portaria: e.target.value }); setBuscaPort(e.target.value); setPortAberto(true); }}
                      style={{ width: "100%", border: `1px solid ${fPort.portaria ? C.blue : C.grayBdr}`,
                        borderRadius: 8, padding: "9px 12px", fontSize: 13, outline: "none",
                        boxSizing: "border-box" as const,
                        background: fPort.portaria ? "#eff6ff" : C.white }}
                    />
                    {portAberto && portariasFiltradas.length > 0 && (
                      <div style={{ position: "absolute" as const, top: "100%", left: 0, right: 0,
                        background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        boxShadow: "0 4px 16px rgba(0,0,0,.12)", zIndex: 100,
                        maxHeight: 180, overflowY: "auto" as const }}>
                        {portariasFiltradas.map(p => (
                          <div key={p}
                            onMouseDown={() => { setFPort({ portaria: p }); setBuscaPort(p); setPortAberto(false); }}
                            style={{ padding: "9px 14px", fontSize: 12, cursor: "pointer",
                              borderBottom: `1px solid ${C.grayBdr}` }}
                            onMouseEnter={e => (e.currentTarget.style.background = C.grayLight)}
                            onMouseLeave={e => (e.currentTarget.style.background = "")}>
                            {p}
                          </div>
                        ))}
                      </div>
                    )}
                    {portAberto && portariasFiltradas.length === 0 && buscaPort.length > 0 && (
                      <div style={{ position: "absolute" as const, top: "100%", left: 0, right: 0,
                        background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "10px 14px", fontSize: 12, color: C.textSec, zIndex: 100 }}>
                        Nova portaria — será registrada ao vincular.
                      </div>
                    )}
                  </div>

                  {fPort.portaria && (
                    <div style={{ background: "#f0fdf4", border: "1px solid #86efac", borderRadius: 8,
                      padding: "8px 12px", marginBottom: 14, fontSize: 12, color: "#15803d",
                      display: "flex", alignItems: "center", gap: 8 }}>
                      <span style={{ fontSize: 14 }}>✓</span>
                      <span><strong>Portaria selecionada:</strong> {fPort.portaria}</span>
                    </div>
                  )}

                  <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                    <button onClick={() => setModal(null)}
                      style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                        padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
                      Cancelar
                    </button>
                    <button onClick={submeterPort} disabled={mutPort.isPending || !alvoId || !fPort.portaria.trim()}
                      style={{ background: C.blue, color: "#fff", border: "none", borderRadius: 8,
                        padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                        opacity: (mutPort.isPending || !alvoId || !fPort.portaria.trim()) ? 0.5 : 1 }}>
                      {mutPort.isPending ? "Salvando…" : "Vincular portaria"}
                    </button>
                  </div>
                </div>
              );
            })()}

            {/* ── Modal: Documentos ── */}
            {modal === "documento" && (
              <div>
                <p style={{ fontSize: 12, color: C.textSec, marginBottom: 16 }}>
                  Registro ID: <strong>{alvoId}</strong>{" "}
                  — {itens.find(i => i.id === alvoId)?.recurso}
                </p>

                {/* Lista de documentos existentes */}
                {docsReg.length > 0 && (
                  <div style={{ marginBottom: 18 }}>
                    <p style={{ fontSize: 11, fontWeight: 700, color: C.textSec, marginBottom: 8, textTransform: "uppercase" as const }}>
                      Documentos anexados ({docsReg.length})
                    </p>
                    {docsReg.map(d => (
                      <div key={d.id} style={{ display: "flex", alignItems: "center", justifyContent: "space-between",
                        padding: "8px 12px", background: C.grayLight, borderRadius: 8, marginBottom: 6,
                        border: `1px solid ${C.grayBdr}` }}>
                        <div>
                          <span style={{ fontSize: 13, fontWeight: 600, color: C.textPri }}>{d.nome}</span>
                          <span style={{ fontSize: 11, color: C.textSec, marginLeft: 8 }}>{d.tamanho_kb} KB</span>
                        </div>
                        <a href={`${import.meta.env.VITE_API_URL ?? ""}/api/execucao-fns/documentos/${d.id}/download`} target="_blank" rel="noreferrer"
                          style={{ fontSize: 11, color: C.blue, textDecoration: "none", fontWeight: 600 }}>
                          Baixar
                        </a>
                      </div>
                    ))}
                  </div>
                )}

                {/* Upload novo documento */}
                <div style={{ marginBottom: 14 }}>
                  <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block", marginBottom: 4, textTransform: "uppercase" as const }}>
                    Anexar novo arquivo (PDF, DOC, imagem — máx. 5 MB)
                  </label>
                  <input
                    type="file"
                    accept=".pdf,.doc,.docx,.xls,.xlsx,.jpg,.jpeg,.png,.txt"
                    onChange={e => setDocArquivo(e.target.files?.[0] ?? null)}
                    style={{ fontSize: 13, width: "100%", padding: "8px 0" }}
                  />
                  {docArquivo && (
                    <p style={{ fontSize: 11, color: C.textSec, marginTop: 4 }}>
                      Selecionado: <strong>{docArquivo.name}</strong> — {Math.round(docArquivo.size / 1024)} KB
                    </p>
                  )}
                </div>

                {erroForm && <p style={{ fontSize: 12, color: "#dc2626", marginBottom: 10 }}>{erroForm}</p>}

                <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                  <button onClick={() => setModal(null)}
                    style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                      padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>Fechar</button>
                  <button onClick={submeterDoc} disabled={!docArquivo || mutDoc.isPending}
                    style={{ background: "#059669", color: "#fff", border: "none", borderRadius: 8,
                      padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                      opacity: (!docArquivo || mutDoc.isPending) ? 0.6 : 1 }}>
                    {mutDoc.isPending ? "Enviando…" : "Anexar arquivo"}
                  </button>
                </div>
              </div>
            )}

          </div>
        </div>
      )}

      {/* ── Modal: Confirmar Exclusão ── */}
      {confirmExcluir !== null && (
        <div style={{ position: "fixed" as const, inset: 0, background: "rgba(0,0,0,.55)", zIndex: 1100,
          display: "flex", alignItems: "center", justifyContent: "center", padding: 20 }}>
          <div style={{ background: C.white, borderRadius: 16, padding: 28, width: "100%", maxWidth: 420,
            boxShadow: "0 8px 32px rgba(0,0,0,.2)" }}>
            <h2 style={{ margin: "0 0 12px", fontSize: 16, fontWeight: 800, color: "#dc2626" }}>
              Confirmar exclusão
            </h2>
            <p style={{ fontSize: 14, color: C.textSec, marginBottom: 8 }}>
              Você está excluindo o registro ID <strong>{confirmExcluir}</strong>.
            </p>
            <div style={{ background: "#fef2f2", border: "1px solid #fca5a5", borderRadius: 10, padding: "12px 16px", marginBottom: 18 }}>
              <p style={{ margin: 0, fontSize: 12, color: "#991b1b" }}>
                ⚠ Esta ação é registrada no sistema com o seu nome, data e hora.
                O registro não será apagado permanentemente — ficará no histórico de auditoria.
              </p>
            </div>
            <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
              <button onClick={() => setConfirmExcluir(null)}
                style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                  padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>
                Cancelar
              </button>
              <button onClick={() => mutExcluir.mutate(confirmExcluir!)} disabled={mutExcluir.isPending}
                style={{ background: "#dc2626", color: "#fff", border: "none", borderRadius: 8,
                  padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                  opacity: mutExcluir.isPending ? 0.6 : 1 }}>
                {mutExcluir.isPending ? "Excluindo…" : "Confirmar exclusão"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ── Modal: Enviar por e-mail ── */}
      {modalEmail && (
        <div style={{ position: "fixed" as const, inset: 0, background: "rgba(0,0,0,.45)", zIndex: 1000,
          display: "flex", alignItems: "center", justifyContent: "center", padding: 20 }}>
          <div style={{ background: C.white, borderRadius: 16, padding: 28, width: "100%", maxWidth: 480,
            boxShadow: "0 8px 32px rgba(0,0,0,.18)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 20 }}>
              <h2 style={{ margin: 0, fontSize: 16, fontWeight: 800, color: C.textPri }}>Enviar Relatório por E-mail</h2>
              <button onClick={() => { setModalEmail(false); setEmailMsg(""); setEmailDest(""); }}
                style={{ background: "none", border: "none", cursor: "pointer", color: C.textSec, fontSize: 18 }}>✕</button>
            </div>

            {emailMsg === "ok" ? (
              <div style={{ background: "#dcfce7", border: "1px solid #86efac", borderRadius: 10,
                padding: "16px 20px", textAlign: "center" as const }}>
                <p style={{ margin: 0, fontSize: 14, color: "#166534", fontWeight: 700 }}>
                  ✓ E-mail enviado com sucesso!
                </p>
              </div>
            ) : (
              <>
                {/* Resumo */}
                <div style={{ background: C.grayLight, borderRadius: 10, padding: "12px 16px", marginBottom: 18 }}>
                  <p style={{ margin: "0 0 6px", fontSize: 11, fontWeight: 700, color: C.textSec, textTransform: "uppercase" as const }}>
                    Resumo que será enviado
                  </p>
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "4px 16px", fontSize: 12 }}>
                    <span style={{ color: C.textSec }}>Dotação</span>
                    <span style={{ fontWeight: 600 }}>R$ {totalDot.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</span>
                    <span style={{ color: C.textSec }}>Empenhado</span>
                    <span style={{ fontWeight: 600, color: "#d97706" }}>R$ {totalEmp.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</span>
                    <span style={{ color: C.textSec }}>Liquidado</span>
                    <span style={{ fontWeight: 600, color: "#2563eb" }}>R$ {totalLiq.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</span>
                    <span style={{ color: C.textSec }}>Pago</span>
                    <span style={{ fontWeight: 600, color: "#7c3aed" }}>R$ {totalPago.toLocaleString("pt-BR", { minimumFractionDigits: 2 })}</span>
                    <span style={{ color: C.textSec }}>% Executado</span>
                    <span style={{ fontWeight: 700 }}>{pctExec}{pctExec !== "—" ? "%" : ""}</span>
                  </div>
                </div>

                {/* Campo e-mail */}
                <div style={{ marginBottom: 14 }}>
                  <label style={{ fontSize: 11, fontWeight: 700, color: C.textSec, display: "block",
                    marginBottom: 4, textTransform: "uppercase" as const }}>Destinatário *</label>
                  <input
                    type="email"
                    value={emailDest}
                    placeholder="exemplo@email.com"
                    onChange={e => { setEmailDest(e.target.value); setEmailMsg(""); }}
                    style={{ width: "100%", border: `1px solid ${emailMsg === "err" ? "#dc2626" : C.grayBdr}`,
                      borderRadius: 8, padding: "9px 12px", fontSize: 13, outline: "none",
                      boxSizing: "border-box" as const }}
                  />
                  {emailMsg === "err" && (
                    <p style={{ fontSize: 11, color: "#dc2626", marginTop: 4 }}>
                      E-mail inválido ou falha no envio. Verifique o endereço ou a configuração SMTP.
                    </p>
                  )}
                </div>

                <p style={{ fontSize: 11, color: C.textSec, marginBottom: 18 }}>
                  Requer configuração das variáveis <strong>SMTP_HOST</strong>, <strong>SMTP_USER</strong> e <strong>SMTP_PASS</strong> no Railway.
                </p>

                <div style={{ display: "flex", gap: 10, justifyContent: "flex-end" }}>
                  <button onClick={() => { setModalEmail(false); setEmailMsg(""); setEmailDest(""); }}
                    style={{ background: C.white, border: `1px solid ${C.grayBdr}`, borderRadius: 8,
                      padding: "9px 20px", fontSize: 13, fontWeight: 600, cursor: "pointer" }}>Cancelar</button>
                  <button onClick={enviarEmail}
                    disabled={!emailDest.trim() || !emailDest.includes("@")}
                    style={{ display: "flex", alignItems: "center", gap: 6, background: C.blue, color: "#fff",
                      border: "none", borderRadius: 8, padding: "9px 24px", fontSize: 13, fontWeight: 700,
                      cursor: "pointer", opacity: (!emailDest.trim() || !emailDest.includes("@")) ? 0.5 : 1 }}>
                    Enviar relatório
                  </button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Contas Bancárias FMS ─────────────────────────────────────────────────────

interface ContaFMS {
  id: number; banco: string; codigo_banco?: string; agencia?: string;
  numero_conta?: string; digito?: string; tipo: string; descricao?: string;
  saldo_inicial: number; saldo_atual: number; total_entradas: number;
  total_saidas: number; qtd_movimentacoes: number; criado_por?: string;
}
interface MovFMS {
  id: number; conta_id: number; tipo: "entrada" | "saida"; valor: number;
  data: string; descricao?: string; origem: string; saldo_apos?: number;
}

const apiConta = {
  listar: () => fetch("/api/contas-fms").then(r => r.json()) as Promise<ContaFMS[]>,
  criar: (b: object) => fetch("/api/contas-fms", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(r => r.json()),
  excluir: (id: number) => fetch(`/api/contas-fms/${id}`, { method: "DELETE" }).then(r => r.json()),
  extrato: (id: number, de?: string, ate?: string) => {
    const p = new URLSearchParams();
    if (de) p.set("de", de); if (ate) p.set("ate", ate);
    return fetch(`/api/contas-fms/${id}/extrato?${p}`).then(r => r.json()) as Promise<{ linhas: (MovFMS & { saldo_apos: number })[]; saldo_final: number; total_entradas: number; total_saidas: number }>;
  },
  addMov: (id: number, b: object) => fetch(`/api/contas-fms/${id}/movimentacao`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) }).then(r => r.json()),
  delMov: (cid: number, mid: number) => fetch(`/api/contas-fms/${cid}/movimentacao/${mid}`, { method: "DELETE" }).then(r => r.json()),
};

const BANCOS_BR = [
  "Banco do Brasil (001)", "Bradesco (237)", "Caixa Econômica Federal (104)",
  "Itaú (341)", "Santander (033)", "Sicoob (756)", "Sicredi (748)",
  "BNB (004)", "Banco da Amazônia (003)", "Nubank (260)", "Outro",
];

function gerarRelatorioContas(
  contas: ContaFMS[],
  contaSel: ContaFMS | null,
  extratoData: { linhas: (MovFMS & { saldo_apos: number })[]; saldo_final: number; total_entradas: number; total_saidas: number } | null,
) {
  const BRL = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  const hoje = new Date().toLocaleDateString("pt-BR", { day: "2-digit", month: "long", year: "numeric" });
  const saldoTotal = contas.reduce((s, c) => s + c.saldo_atual, 0);

  const tabelaContas = contas.map(c => `
    <tr>
      <td>${escHtml(c.banco)}</td>
      <td>${escHtml(c.tipo)}</td>
      <td>${escHtml(c.agencia || "—")}</td>
      <td>${escHtml(c.numero_conta ? `${c.numero_conta}${c.digito ? `-${c.digito}` : ""}` : "—")}</td>
      <td style="color:#059669;font-weight:700">${BRL(c.total_entradas)}</td>
      <td style="color:#dc2626;font-weight:700">${BRL(c.total_saidas)}</td>
      <td style="font-weight:800;color:${c.saldo_atual >= 0 ? "#059669" : "#dc2626"}">${BRL(c.saldo_atual)}</td>
    </tr>`).join("");

  const tabelaExtrato = contaSel && extratoData ? `
    <div class="section">
      <h2>Extrato — ${escHtml(contaSel.banco)}${contaSel.agencia ? ` · Ag. ${escHtml(contaSel.agencia)}` : ""}${contaSel.numero_conta ? ` · Cc. ${escHtml(contaSel.numero_conta)}` : ""}</h2>
      <div class="resumo-row">
        <div class="kpi green"><div class="kpi-label">Entradas</div><div class="kpi-val">${BRL(extratoData.total_entradas)}</div></div>
        <div class="kpi red"><div class="kpi-label">Saídas</div><div class="kpi-val">${BRL(extratoData.total_saidas)}</div></div>
        <div class="kpi blue"><div class="kpi-label">Saldo Final</div><div class="kpi-val">${BRL(extratoData.saldo_final)}</div></div>
      </div>
      <table>
        <thead><tr><th>Data</th><th>Descrição</th><th>Origem</th><th>Entrada</th><th>Saída</th><th>Saldo</th></tr></thead>
        <tbody>
          ${extratoData.linhas.map(m => `
          <tr>
            <td style="white-space:nowrap">${m.data ? new Date(m.data + "T00:00:00").toLocaleDateString("pt-BR") : "—"}</td>
            <td>${escHtml(m.descricao || "—")}</td>
            <td><span class="badge">${escHtml(m.origem)}</span></td>
            <td style="color:#059669;font-weight:${m.tipo === "entrada" ? 700 : 400}">${m.tipo === "entrada" ? BRL(m.valor) : ""}</td>
            <td style="color:#dc2626;font-weight:${m.tipo === "saida" ? 700 : 400}">${m.tipo === "saida" ? BRL(m.valor) : ""}</td>
            <td style="font-weight:600;color:${(m.saldo_apos ?? 0) >= 0 ? "#059669" : "#dc2626"}">${BRL(m.saldo_apos ?? 0)}</td>
          </tr>`).join("")}
        </tbody>
      </table>
    </div>` : "";

  const html = `<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>Relatório Contas Bancárias — FMS Apuí/AM</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: Arial, sans-serif; font-size: 12px; color: #111827; background: #fff; padding: 28px 36px; }
  .header { background: #1565c0; color: #fff; padding: 20px 24px; border-radius: 10px; margin-bottom: 24px; }
  .header h1 { font-size: 20px; font-weight: 800; }
  .header p { font-size: 11px; opacity: .8; margin-top: 4px; }
  .header .data { font-size: 11px; opacity: .7; margin-top: 8px; }
  .kpi-row { display: flex; gap: 14px; margin-bottom: 20px; flex-wrap: wrap; }
  .kpi { flex: 1; min-width: 140px; border-radius: 8px; padding: 12px 16px; }
  .kpi.green { background: #f0fdf4; border: 1px solid #bbf7d0; }
  .kpi.red   { background: #fff5f5; border: 1px solid #fecaca; }
  .kpi.blue  { background: #eff6ff; border: 1px solid #bfdbfe; }
  .kpi-label { font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: .5px; }
  .kpi.green .kpi-label { color: #059669; }
  .kpi.red   .kpi-label { color: #dc2626; }
  .kpi.blue  .kpi-label { color: #1565c0; }
  .kpi-val { font-size: 17px; font-weight: 800; margin-top: 3px; }
  .kpi.green .kpi-val { color: #059669; }
  .kpi.red   .kpi-val { color: #dc2626; }
  .kpi.blue  .kpi-val { color: #1565c0; }
  .section { margin-bottom: 28px; }
  .section h2 { font-size: 13px; font-weight: 700; color: #1565c0; border-bottom: 2px solid #1565c0; padding-bottom: 6px; margin-bottom: 14px; }
  table { width: 100%; border-collapse: collapse; font-size: 11.5px; }
  th { background: #f1f5f9; padding: 7px 10px; text-align: left; font-weight: 600; color: #374151; border-bottom: 2px solid #e4e7ec; }
  td { padding: 7px 10px; border-bottom: 1px solid #f1f5f9; }
  tr:nth-child(even) td { background: #fafafa; }
  .badge { background: #f1f5f9; border-radius: 4px; padding: 1px 6px; font-size: 10px; color: #475569; }
  .resumo-row { display: flex; gap: 12px; margin-bottom: 14px; }
  .saldo-total { font-size: 22px; font-weight: 800; color: #059669; }
  .rodape { border-top: 1px solid #e4e7ec; padding-top: 12px; margin-top: 28px; font-size: 10px; color: #9ca3af; text-align: center; }
  @media print { body { padding: 12px 20px; } .header { border-radius: 0; } }
</style>
</head>
<body>
  <div class="header">
    <h1>💰 Relatório — Contas Bancárias do FMS</h1>
    <p>Fundo Municipal de Saúde · Apuí/AM · CNPJ 12.834.320/0001-26</p>
    <div class="data">Emitido em ${hoje} · ERSUS 360</div>
  </div>

  <div class="kpi-row">
    <div class="kpi blue"><div class="kpi-label">Contas Cadastradas</div><div class="kpi-val">${contas.length}</div></div>
    <div class="kpi green"><div class="kpi-label">Total Entradas</div><div class="kpi-val">${BRL(contas.reduce((s, c) => s + c.total_entradas, 0))}</div></div>
    <div class="kpi red"><div class="kpi-label">Total Saídas</div><div class="kpi-val">${BRL(contas.reduce((s, c) => s + c.total_saidas, 0))}</div></div>
    <div class="kpi ${saldoTotal >= 0 ? "green" : "red"}"><div class="kpi-label">Saldo Consolidado</div><div class="kpi-val">${BRL(saldoTotal)}</div></div>
  </div>

  <div class="section">
    <h2>Contas Bancárias</h2>
    <table>
      <thead>
        <tr><th>Banco</th><th>Tipo</th><th>Agência</th><th>Conta</th><th>Entradas</th><th>Saídas</th><th>Saldo Atual</th></tr>
      </thead>
      <tbody>${tabelaContas || "<tr><td colspan='7' style='text-align:center;color:#6b7280;padding:20px'>Nenhuma conta cadastrada</td></tr>"}</tbody>
    </table>
  </div>

  ${tabelaExtrato}

  <div class="rodape">
    Documento gerado automaticamente pelo ERSUS 360 · Prefeitura Municipal de Apuí/AM · Secretaria Municipal de Saúde
  </div>
</body>
</html>`;

  const w = window.open("", "_blank");
  if (!w) { alert("Permita pop-ups para gerar o relatório."); return; }
  w.document.write(html);
  w.document.close();
  setTimeout(() => w.print(), 600);
}

function ContasBancariasPanel() {
  const qc = useQueryClient();
  const [contaSel, setContaSel] = useState<ContaFMS | null>(null);
  const [modalNova, setModalNova] = useState(false);
  const [modalMov, setModalMov]     = useState(false);
  const [modalImport, setModalImport] = useState(false);
  const [importPreview, setImportPreview] = useState<{formato:string;total:number;total_entradas:number;total_saidas:number;transacoes:any[]} | null>(null);
  const [importSel, setImportSel]   = useState<Set<number>>(new Set());
  const [importLoading, setImportLoading] = useState(false);
  const [filtroDe, setFiltroDe]     = useState("");
  const [filtroAte, setFiltroAte] = useState("");
  const [extratoData, setExtratoData] = useState<{ linhas: (MovFMS & { saldo_apos: number })[]; saldo_final: number; total_entradas: number; total_saidas: number } | null>(null);

  // form nova conta
  const [fBanco, setFBanco]  = useState(BANCOS_BR[0]);
  const [fAg, setFAg]        = useState("");
  const [fNum, setFNum]      = useState("");
  const [fDig, setFDig]      = useState("");
  const [fTipo, setFTipo]    = useState("Corrente");
  const [fDesc, setFDesc]    = useState("");
  const [fSaldoIni, setFSaldoIni] = useState("");
  const [fDataIni, setFDataIni]   = useState("");

  // form nova movimentação
  const [mTipo, setMTipo]   = useState<"entrada" | "saida">("entrada");
  const [mValor, setMValor] = useState("");
  const [mData, setMData]   = useState(new Date().toISOString().slice(0, 10));
  const [mDesc, setMDesc]   = useState("");
  const [mOrig, setMOrig]   = useState("manual");
  const [saving, setSaving] = useState(false);

  const { data: contas = [], isLoading } = useQuery({
    queryKey: ["contas-fms"],
    queryFn: apiConta.listar,
  });

  const saldoTotal = contas.reduce((s, c) => s + c.saldo_atual, 0);

  async function carregarExtrato(c: ContaFMS) {
    setContaSel(c);
    const r = await apiConta.extrato(c.id, filtroDe || undefined, filtroAte || undefined);
    setExtratoData(r);
  }

  async function salvarConta() {
    setSaving(true);
    try {
      const banco = fBanco === "Outro" ? fDesc || "Banco" : fBanco;
      await apiConta.criar({
        banco, agencia: fAg, numero_conta: fNum, digito: fDig,
        tipo: fTipo, descricao: fDesc,
        saldo_inicial: parseFloat(fSaldoIni.replace(",", ".")) || 0,
        data_saldo_ini: fDataIni || undefined,
        criado_por: "FMS Apuí",
      });
      qc.invalidateQueries({ queryKey: ["contas-fms"] });
      setModalNova(false);
    } finally { setSaving(false); }
  }

  async function salvarMov() {
    if (!contaSel) return;
    setSaving(true);
    try {
      await apiConta.addMov(contaSel.id, {
        tipo: mTipo, valor: parseFloat(mValor.replace(",", ".")) || 0,
        data: mData, descricao: mDesc, origem: mOrig, criado_por: "FMS Apuí",
      });
      qc.invalidateQueries({ queryKey: ["contas-fms"] });
      const r = await apiConta.extrato(contaSel.id);
      setExtratoData(r);
      setModalMov(false);
      setMValor(""); setMDesc("");
    } finally { setSaving(false); }
  }

  async function handleImportFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file || !contaSel) return;
    setImportLoading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await fetch(`/api/contas-fms/${contaSel.id}/importar-extrato`, { method: "POST", body: fd });
      if (!res.ok) { const d = await res.json(); alert(d.detail || "Erro ao ler arquivo"); return; }
      const data = await res.json();
      setImportPreview(data);
      setImportSel(new Set(data.transacoes.map((_: any, i: number) => i)));
      setModalImport(true);
    } catch (err) {
      alert("Erro ao processar arquivo. Verifique o formato.");
    } finally {
      setImportLoading(false);
      e.target.value = "";
    }
  }

  async function confirmarImportacao() {
    if (!contaSel || !importPreview) return;
    setSaving(true);
    try {
      const transacoes = importPreview.transacoes.filter((_: any, i: number) => importSel.has(i));
      const res = await fetch(`/api/contas-fms/${contaSel.id}/confirmar-importacao`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ transacoes, criado_por: "FMS Apuí" }),
      });
      if (!res.ok) { alert("Erro ao gravar importação"); return; }
      const d = await res.json();
      qc.invalidateQueries({ queryKey: ["contas-fms"] });
      const r = await apiConta.extrato(contaSel.id);
      setExtratoData(r);
      setModalImport(false);
      setImportPreview(null);
      alert(`✓ ${d.salvos} movimentações importadas com sucesso.`);
    } finally { setSaving(false); }
  }

  async function excluirMov(mid: number) {
    if (!contaSel) return;
    await apiConta.delMov(contaSel.id, mid);
    const r = await apiConta.extrato(contaSel.id);
    setExtratoData(r);
    qc.invalidateQueries({ queryKey: ["contas-fms"] });
  }

  const BRL2 = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
  const corSaldo = (v: number) => v >= 0 ? "#059669" : "#dc2626";

  // ── render ──
  if (isLoading) return <div style={{ padding: 32, textAlign: "center", color: "#6b7280", fontSize: 13 }}>Carregando contas...</div>;

  return (
    <div style={{ padding: "0 0 40px" }}>
      {/* Resumo geral */}
      <div style={{ display: "flex", flexWrap: "wrap" as const, gap: 14, marginBottom: 22 }}>
        <div style={{ flex: "1 1 220px", background: "#fff", border: "1px solid #e4e7ec", borderRadius: 10, padding: "16px 20px" }}>
          <div style={{ fontSize: 11, color: "#6b7280", fontWeight: 600, textTransform: "uppercase" as const, letterSpacing: 0.5 }}>Saldo Consolidado</div>
          <div style={{ fontSize: 26, fontWeight: 800, color: corSaldo(saldoTotal), marginTop: 4 }}>{BRL2(saldoTotal)}</div>
          <div style={{ fontSize: 11, color: "#6b7280", marginTop: 4 }}>{contas.length} conta{contas.length !== 1 ? "s" : ""} cadastrada{contas.length !== 1 ? "s" : ""}</div>
        </div>
        <div style={{ flex: "1 1 160px", background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 10, padding: "16px 20px" }}>
          <div style={{ fontSize: 11, color: "#059669", fontWeight: 600, textTransform: "uppercase" as const }}>Total Entradas</div>
          <div style={{ fontSize: 20, fontWeight: 700, color: "#059669", marginTop: 4 }}>{BRL2(contas.reduce((s, c) => s + c.total_entradas, 0))}</div>
        </div>
        <div style={{ flex: "1 1 160px", background: "#fff5f5", border: "1px solid #fecaca", borderRadius: 10, padding: "16px 20px" }}>
          <div style={{ fontSize: 11, color: "#dc2626", fontWeight: 600, textTransform: "uppercase" as const }}>Total Saídas</div>
          <div style={{ fontSize: 20, fontWeight: 700, color: "#dc2626", marginTop: 4 }}>{BRL2(contas.reduce((s, c) => s + c.total_saidas, 0))}</div>
        </div>
        <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
          <button onClick={() => gerarRelatorioContas(contas, contaSel, extratoData)}
            style={{ background: "#fff", color: "#1565c0", border: "1.5px solid #1565c0", borderRadius: 8,
              padding: "10px 18px", fontSize: 13, fontWeight: 700, cursor: "pointer" }}>
            📄 Gerar Relatório
          </button>
          <button onClick={() => setModalNova(true)}
            style={{ background: "#1565c0", color: "#fff", border: "none", borderRadius: 8,
              padding: "12px 22px", fontSize: 13, fontWeight: 700, cursor: "pointer" }}>
            + Nova Conta
          </button>
        </div>
      </div>

      {/* Lista de contas */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 14, marginBottom: 28 }}>
        {contas.length === 0 && (
          <div style={{ gridColumn: "1/-1", padding: "32px", textAlign: "center" as const, color: "#6b7280", fontSize: 13,
            background: "#fff", border: "1px dashed #e4e7ec", borderRadius: 10 }}>
            Nenhuma conta cadastrada. Clique em "Nova Conta" para começar.
          </div>
        )}
        {contas.map(c => (
          <div key={c.id} onClick={() => carregarExtrato(c)}
            style={{ background: contaSel?.id === c.id ? "#eff6ff" : "#fff",
              border: `1.5px solid ${contaSel?.id === c.id ? "#1565c0" : "#e4e7ec"}`,
              borderRadius: 10, padding: "16px 18px", cursor: "pointer",
              transition: "all .15s",
            }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <div style={{ fontWeight: 700, fontSize: 13, color: "#111827" }}>{c.banco}</div>
                <div style={{ fontSize: 11, color: "#6b7280", marginTop: 2 }}>
                  {c.tipo}{c.agencia ? ` · Ag. ${c.agencia}` : ""}{c.numero_conta ? ` · Cc. ${c.numero_conta}${c.digito ? `-${c.digito}` : ""}` : ""}
                </div>
              </div>
              <span style={{ fontSize: 10, background: "#f1f5f9", borderRadius: 6, padding: "2px 8px", color: "#475569" }}>{c.tipo}</span>
            </div>
            <div style={{ marginTop: 12, borderTop: "1px solid #f1f5f9", paddingTop: 10, display: "flex", justifyContent: "space-between" }}>
              <div>
                <div style={{ fontSize: 10, color: "#6b7280" }}>Saldo atual</div>
                <div style={{ fontWeight: 800, fontSize: 18, color: corSaldo(c.saldo_atual) }}>{BRL2(c.saldo_atual)}</div>
              </div>
              <div style={{ textAlign: "right" as const }}>
                <div style={{ fontSize: 10, color: "#059669" }}>↑ {BRL2(c.total_entradas)}</div>
                <div style={{ fontSize: 10, color: "#dc2626" }}>↓ {BRL2(c.total_saidas)}</div>
                <div style={{ fontSize: 10, color: "#6b7280" }}>{c.qtd_movimentacoes} mov.</div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Extrato da conta selecionada */}
      {contaSel && extratoData && (
        <div style={{ background: "#fff", border: "1px solid #e4e7ec", borderRadius: 12, padding: "20px 24px" }}>
          <div style={{ display: "flex", flexWrap: "wrap" as const, justifyContent: "space-between", alignItems: "center", marginBottom: 16, gap: 12 }}>
            <div>
              <div style={{ fontWeight: 700, fontSize: 15, color: "#111827" }}>Extrato — {contaSel.banco}</div>
              <div style={{ fontSize: 11, color: "#6b7280" }}>
                {contaSel.agencia && `Ag. ${contaSel.agencia}`}{contaSel.numero_conta && ` · Cc. ${contaSel.numero_conta}${contaSel.digito ? `-${contaSel.digito}` : ""}`}
              </div>
            </div>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" as const, alignItems: "center" }}>
              <input type="date" value={filtroDe} onChange={e => setFiltroDe(e.target.value)}
                style={{ border: "1px solid #e4e7ec", borderRadius: 6, padding: "5px 10px", fontSize: 12 }} />
              <span style={{ fontSize: 12, color: "#6b7280" }}>até</span>
              <input type="date" value={filtroAte} onChange={e => setFiltroAte(e.target.value)}
                style={{ border: "1px solid #e4e7ec", borderRadius: 6, padding: "5px 10px", fontSize: 12 }} />
              <button onClick={() => carregarExtrato(contaSel)}
                style={{ background: "#f1f5f9", border: "1px solid #e4e7ec", borderRadius: 6, padding: "5px 12px", fontSize: 12, cursor: "pointer" }}>
                Filtrar
              </button>
              <button onClick={() => setModalMov(true)}
                style={{ background: "#059669", color: "#fff", border: "none", borderRadius: 6, padding: "6px 14px", fontSize: 12, fontWeight: 700, cursor: "pointer" }}>
                + Movimentação
              </button>
              <label style={{ background: "#7c3aed", color: "#fff", border: "none", borderRadius: 6, padding: "6px 14px", fontSize: 12, fontWeight: 700, cursor: "pointer", display: "inline-flex", alignItems: "center", gap: 5 }}>
                {importLoading ? "Lendo..." : "⬆ Importar OFX/CSV"}
                <input type="file" accept=".ofx,.ofc,.csv,.txt" style={{ display: "none" }} onChange={handleImportFile} disabled={importLoading} />
              </label>
            </div>
          </div>

          {/* Totais do período */}
          <div style={{ display: "flex", gap: 16, marginBottom: 16, flexWrap: "wrap" as const }}>
            <div style={{ background: "#f0fdf4", borderRadius: 8, padding: "10px 16px", flex: 1 }}>
              <div style={{ fontSize: 10, color: "#059669", fontWeight: 600 }}>ENTRADAS NO PERÍODO</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: "#059669" }}>{BRL2(extratoData.total_entradas)}</div>
            </div>
            <div style={{ background: "#fff5f5", borderRadius: 8, padding: "10px 16px", flex: 1 }}>
              <div style={{ fontSize: 10, color: "#dc2626", fontWeight: 600 }}>SAÍDAS NO PERÍODO</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: "#dc2626" }}>{BRL2(extratoData.total_saidas)}</div>
            </div>
            <div style={{ background: "#eff6ff", borderRadius: 8, padding: "10px 16px", flex: 1 }}>
              <div style={{ fontSize: 10, color: "#1565c0", fontWeight: 600 }}>SALDO FINAL</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: corSaldo(extratoData.saldo_final) }}>{BRL2(extratoData.saldo_final)}</div>
            </div>
          </div>

          {/* Tabela extrato */}
          {extratoData.linhas.length === 0 ? (
            <div style={{ textAlign: "center" as const, color: "#6b7280", padding: "24px", fontSize: 13 }}>
              Nenhuma movimentação no período.
            </div>
          ) : (
            <div style={{ overflowX: "auto" as const }}>
              <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 12 }}>
                <thead>
                  <tr style={{ background: "#f8fafc", borderBottom: "2px solid #e4e7ec" }}>
                    <th style={{ padding: "8px 12px", textAlign: "left" as const, fontWeight: 600, color: "#374151" }}>Data</th>
                    <th style={{ padding: "8px 12px", textAlign: "left" as const, fontWeight: 600, color: "#374151" }}>Descrição</th>
                    <th style={{ padding: "8px 12px", textAlign: "left" as const, fontWeight: 600, color: "#374151" }}>Origem</th>
                    <th style={{ padding: "8px 12px", textAlign: "right" as const, fontWeight: 600, color: "#374151" }}>Entrada</th>
                    <th style={{ padding: "8px 12px", textAlign: "right" as const, fontWeight: 600, color: "#374151" }}>Saída</th>
                    <th style={{ padding: "8px 12px", textAlign: "right" as const, fontWeight: 600, color: "#374151" }}>Saldo</th>
                    <th style={{ padding: "8px 4px" }}></th>
                  </tr>
                </thead>
                <tbody>
                  {extratoData.linhas.map((m, i) => (
                    <tr key={m.id} style={{ borderBottom: "1px solid #f1f5f9", background: i % 2 === 0 ? "#fff" : "#fafafa" }}>
                      <td style={{ padding: "8px 12px", color: "#374151", whiteSpace: "nowrap" as const }}>
                        {m.data ? new Date(m.data + "T00:00:00").toLocaleDateString("pt-BR") : "-"}
                      </td>
                      <td style={{ padding: "8px 12px", color: "#374151" }}>{m.descricao || "—"}</td>
                      <td style={{ padding: "8px 12px" }}>
                        <span style={{ fontSize: 10, background: "#f1f5f9", borderRadius: 5, padding: "2px 7px", color: "#475569" }}>
                          {m.origem}
                        </span>
                      </td>
                      <td style={{ padding: "8px 12px", textAlign: "right" as const, color: "#059669", fontWeight: m.tipo === "entrada" ? 700 : 400 }}>
                        {m.tipo === "entrada" ? BRL2(m.valor) : ""}
                      </td>
                      <td style={{ padding: "8px 12px", textAlign: "right" as const, color: "#dc2626", fontWeight: m.tipo === "saida" ? 700 : 400 }}>
                        {m.tipo === "saida" ? BRL2(m.valor) : ""}
                      </td>
                      <td style={{ padding: "8px 12px", textAlign: "right" as const, fontWeight: 600, color: corSaldo(m.saldo_apos ?? 0) }}>
                        {BRL2(m.saldo_apos ?? 0)}
                      </td>
                      <td style={{ padding: "8px 4px", textAlign: "center" as const }}>
                        <button onClick={() => excluirMov(m.id)}
                          style={{ background: "none", border: "none", color: "#dc2626", cursor: "pointer", fontSize: 11, padding: "2px 6px" }}
                          title="Excluir movimentação">✕</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Modal nova conta */}
      {modalNova && (
        <div style={{ position: "fixed" as const, inset: 0, background: "rgba(0,0,0,.45)", zIndex: 9000, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <div style={{ background: "#fff", borderRadius: 14, padding: "28px 32px", width: 480, maxWidth: "95vw", boxShadow: "0 8px 40px rgba(0,0,0,.18)" }}>
            <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 20, color: "#111827" }}>Nova Conta Bancária — FMS</div>
            <div style={{ display: "grid", gap: 12 }}>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Banco *</label>
                <select value={fBanco} onChange={e => setFBanco(e.target.value)}
                  style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13 }}>
                  {BANCOS_BR.map(b => <option key={b}>{b}</option>)}
                </select>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 80px", gap: 10 }}>
                <div>
                  <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Agência</label>
                  <input value={fAg} onChange={e => setFAg(e.target.value)} placeholder="0001"
                    style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
                </div>
                <div>
                  <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Nº Conta</label>
                  <input value={fNum} onChange={e => setFNum(e.target.value)} placeholder="00000-0"
                    style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
                </div>
                <div>
                  <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Dígito</label>
                  <input value={fDig} onChange={e => setFDig(e.target.value)} placeholder="0"
                    style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
                </div>
              </div>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                <div>
                  <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Tipo</label>
                  <select value={fTipo} onChange={e => setFTipo(e.target.value)}
                    style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13 }}>
                    {["Corrente", "Poupança", "Aplicação", "Especial"].map(t => <option key={t}>{t}</option>)}
                  </select>
                </div>
                <div>
                  <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Saldo inicial (R$)</label>
                  <input value={fSaldoIni} onChange={e => setFSaldoIni(e.target.value)} placeholder="0,00"
                    style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
                </div>
              </div>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Data do saldo inicial</label>
                <input type="date" value={fDataIni} onChange={e => setFDataIni(e.target.value)}
                  style={{ border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13 }} />
              </div>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Descrição / Finalidade</label>
                <input value={fDesc} onChange={e => setFDesc(e.target.value)} placeholder="ex: Conta FNS / PAP / Emendas"
                  style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
              </div>
            </div>
            <div style={{ display: "flex", gap: 10, marginTop: 22, justifyContent: "flex-end" }}>
              <button onClick={() => setModalNova(false)}
                style={{ border: "1px solid #e4e7ec", borderRadius: 8, padding: "9px 20px", fontSize: 13, cursor: "pointer", background: "#fff" }}>
                Cancelar
              </button>
              <button onClick={salvarConta} disabled={saving || !fBanco}
                style={{ background: "#1565c0", color: "#fff", border: "none", borderRadius: 8, padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer", opacity: saving ? 0.7 : 1 }}>
                {saving ? "Salvando..." : "Cadastrar Conta"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal preview importação OFX/CSV */}
      {modalImport && importPreview && contaSel && (
        <div style={{ position: "fixed" as const, inset: 0, background: "rgba(0,0,0,.55)", zIndex: 9100, display: "flex", alignItems: "center", justifyContent: "center", padding: 16 }}>
          <div style={{ background: "#fff", borderRadius: 14, padding: "24px 28px", width: 760, maxWidth: "98vw", maxHeight: "90vh", display: "flex", flexDirection: "column" as const, boxShadow: "0 12px 50px rgba(0,0,0,.22)" }}>
            <div style={{ fontWeight: 700, fontSize: 16, color: "#111827", marginBottom: 4 }}>
              Preview — Importação de Extrato ({importPreview.formato})
            </div>
            <div style={{ fontSize: 12, color: "#6b7280", marginBottom: 14 }}>{contaSel.banco}</div>

            {/* Resumo */}
            <div style={{ display: "flex", gap: 14, marginBottom: 16, flexWrap: "wrap" as const }}>
              <div style={{ background: "#f0fdf4", borderRadius: 8, padding: "8px 14px" }}>
                <div style={{ fontSize: 10, color: "#059669", fontWeight: 600 }}>ENTRADAS</div>
                <div style={{ fontSize: 15, fontWeight: 700, color: "#059669" }}>{importPreview.total_entradas.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}</div>
              </div>
              <div style={{ background: "#fff5f5", borderRadius: 8, padding: "8px 14px" }}>
                <div style={{ fontSize: 10, color: "#dc2626", fontWeight: 600 }}>SAÍDAS</div>
                <div style={{ fontSize: 15, fontWeight: 700, color: "#dc2626" }}>{importPreview.total_saidas.toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}</div>
              </div>
              <div style={{ background: "#eff6ff", borderRadius: 8, padding: "8px 14px" }}>
                <div style={{ fontSize: 10, color: "#1565c0", fontWeight: 600 }}>SELECIONADAS</div>
                <div style={{ fontSize: 15, fontWeight: 700, color: "#1565c0" }}>{importSel.size} de {importPreview.total}</div>
              </div>
              <button onClick={() => {
                if (importSel.size === importPreview.total) setImportSel(new Set());
                else setImportSel(new Set(importPreview.transacoes.map((_: any, i: number) => i)));
              }} style={{ border: "1px solid #e4e7ec", borderRadius: 7, padding: "6px 12px", fontSize: 12, cursor: "pointer", background: "#f8fafc", alignSelf: "center" }}>
                {importSel.size === importPreview.total ? "Desmarcar tudo" : "Marcar tudo"}
              </button>
            </div>

            {/* Tabela */}
            <div style={{ flex: 1, overflowY: "auto" as const, border: "1px solid #e4e7ec", borderRadius: 8 }}>
              <table style={{ width: "100%", borderCollapse: "collapse" as const, fontSize: 12 }}>
                <thead style={{ position: "sticky" as const, top: 0, background: "#f8fafc", zIndex: 1 }}>
                  <tr>
                    <th style={{ padding: "8px 10px", textAlign: "center" as const, width: 36 }}></th>
                    <th style={{ padding: "8px 10px", textAlign: "left" as const, fontWeight: 600, color: "#374151" }}>Data</th>
                    <th style={{ padding: "8px 10px", textAlign: "left" as const, fontWeight: 600, color: "#374151" }}>Descrição</th>
                    <th style={{ padding: "8px 10px", textAlign: "center" as const, fontWeight: 600, color: "#374151" }}>Tipo</th>
                    <th style={{ padding: "8px 10px", textAlign: "right" as const, fontWeight: 600, color: "#374151" }}>Valor</th>
                  </tr>
                </thead>
                <tbody>
                  {importPreview.transacoes.map((t: any, i: number) => (
                    <tr key={i} onClick={() => {
                      const s = new Set(importSel);
                      s.has(i) ? s.delete(i) : s.add(i);
                      setImportSel(s);
                    }} style={{ borderBottom: "1px solid #f1f5f9", cursor: "pointer", background: importSel.has(i) ? (i % 2 === 0 ? "#fff" : "#fafafa") : "#fef2f2", opacity: importSel.has(i) ? 1 : 0.5 }}>
                      <td style={{ padding: "7px 10px", textAlign: "center" as const }}>
                        <input type="checkbox" readOnly checked={importSel.has(i)} style={{ cursor: "pointer" }} />
                      </td>
                      <td style={{ padding: "7px 10px", whiteSpace: "nowrap" as const }}>
                        {t.data ? new Date(t.data + "T00:00:00").toLocaleDateString("pt-BR") : "—"}
                      </td>
                      <td style={{ padding: "7px 10px", color: "#374151", maxWidth: 320, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" as const }} title={t.descricao}>{t.descricao || "—"}</td>
                      <td style={{ padding: "7px 10px", textAlign: "center" as const }}>
                        <span style={{ fontSize: 10, fontWeight: 700, padding: "2px 8px", borderRadius: 5,
                          background: t.tipo === "entrada" ? "#f0fdf4" : "#fff5f5",
                          color: t.tipo === "entrada" ? "#059669" : "#dc2626" }}>
                          {t.tipo === "entrada" ? "↑ Entrada" : "↓ Saída"}
                        </span>
                      </td>
                      <td style={{ padding: "7px 10px", textAlign: "right" as const, fontWeight: 600,
                        color: t.tipo === "entrada" ? "#059669" : "#dc2626" }}>
                        {Number(t.valor).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div style={{ display: "flex", gap: 10, marginTop: 18, justifyContent: "flex-end" }}>
              <button onClick={() => { setModalImport(false); setImportPreview(null); }}
                style={{ border: "1px solid #e4e7ec", borderRadius: 8, padding: "9px 20px", fontSize: 13, cursor: "pointer", background: "#fff" }}>
                Cancelar
              </button>
              <button onClick={confirmarImportacao} disabled={saving || importSel.size === 0}
                style={{ background: "#7c3aed", color: "#fff", border: "none", borderRadius: 8, padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer", opacity: (saving || importSel.size === 0) ? 0.6 : 1 }}>
                {saving ? "Importando..." : `Importar ${importSel.size} movimentações`}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Modal nova movimentação */}
      {modalMov && contaSel && (
        <div style={{ position: "fixed" as const, inset: 0, background: "rgba(0,0,0,.45)", zIndex: 9000, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <div style={{ background: "#fff", borderRadius: 14, padding: "28px 32px", width: 420, maxWidth: "95vw", boxShadow: "0 8px 40px rgba(0,0,0,.18)" }}>
            <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 6, color: "#111827" }}>Nova Movimentação</div>
            <div style={{ fontSize: 12, color: "#6b7280", marginBottom: 20 }}>{contaSel.banco}</div>
            <div style={{ display: "grid", gap: 12 }}>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
                {(["entrada", "saida"] as const).map(t => (
                  <button key={t} onClick={() => setMTipo(t)}
                    style={{ border: `2px solid ${mTipo === t ? (t === "entrada" ? "#059669" : "#dc2626") : "#e4e7ec"}`,
                      borderRadius: 8, padding: "10px", fontSize: 13, fontWeight: 700, cursor: "pointer",
                      background: mTipo === t ? (t === "entrada" ? "#f0fdf4" : "#fff5f5") : "#fff",
                      color: mTipo === t ? (t === "entrada" ? "#059669" : "#dc2626") : "#6b7280" }}>
                    {t === "entrada" ? "↑ Entrada" : "↓ Saída"}
                  </button>
                ))}
              </div>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Valor (R$) *</label>
                <input value={mValor} onChange={e => setMValor(e.target.value)} placeholder="0,00"
                  style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
              </div>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Data *</label>
                <input type="date" value={mData} onChange={e => setMData(e.target.value)}
                  style={{ border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13 }} />
              </div>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Descrição</label>
                <input value={mDesc} onChange={e => setMDesc(e.target.value)} placeholder="ex: Repasse FNS jan/2026, Pagamento NF 123..."
                  style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13, boxSizing: "border-box" as const }} />
              </div>
              <div>
                <label style={{ fontSize: 11, fontWeight: 600, color: "#374151", display: "block", marginBottom: 4 }}>Origem</label>
                <select value={mOrig} onChange={e => setMOrig(e.target.value)}
                  style={{ width: "100%", border: "1px solid #e4e7ec", borderRadius: 7, padding: "8px 10px", fontSize: 13 }}>
                  {["manual", "repasse", "pagamento", "aplicação", "resgate", "transferência"].map(o => <option key={o}>{o}</option>)}
                </select>
              </div>
            </div>
            <div style={{ display: "flex", gap: 10, marginTop: 22, justifyContent: "flex-end" }}>
              <button onClick={() => setModalMov(false)}
                style={{ border: "1px solid #e4e7ec", borderRadius: 8, padding: "9px 20px", fontSize: 13, cursor: "pointer", background: "#fff" }}>
                Cancelar
              </button>
              <button onClick={salvarMov} disabled={saving || !mValor || !mData}
                style={{ background: mTipo === "entrada" ? "#059669" : "#dc2626", color: "#fff", border: "none",
                  borderRadius: 8, padding: "9px 24px", fontSize: 13, fontWeight: 700, cursor: "pointer", opacity: saving ? 0.7 : 1 }}>
                {saving ? "Salvando..." : "Registrar"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ─── Container principal com abas ─────────────────────────────────────────────
const ABAS = [
  { id: "aps",        label: "Atenção Primária — e-Gestor APS",  desc: "Competências, parcelas, componentes, equipes" },
  { id: "fns",        label: "Repasses do Fundo Nacional de Saúde", desc: "Transferências fundo a fundo por tipo" },
  { id: "matriz",     label: "Repasses Mensais — FNS",           desc: "Tabela matricial por grupo e mês" },
  { id: "conciliacao",label: "Conciliação e-Gestor APS × FNS",   desc: "Comparativo sem dupla contagem" },
  { id: "execucao",   label: "Execução Financeira",              desc: "Empenho · Liquidação · Pagamento · Fluxo" },
  { id: "contas",     label: "Contas Bancárias — FMS",           desc: "Saldo · Extrato · Movimentações" },
] as const;

const CB = {
  blue: "#1565c0", blueLight: "#e3f0ff", white: "#ffffff",
  grayBdr: "#e4e7ec", grayLight: "#f4f6f8", textSec: "#6b7280", textPri: "#111827",
};

export default function RepassesApsApui() {
  const [aba, setAba] = useState<"aps" | "fns" | "matriz" | "conciliacao" | "execucao" | "contas">("aps");

  return (
    <div style={{ background: CB.grayLight, minHeight: "100vh", fontFamily: "Inter, system-ui, sans-serif" }}>
      <div style={{ maxWidth: 1200, margin: "0 auto", padding: "20px 20px 60px" }}>

        {/* Cabeçalho do módulo */}
        <div style={{ background: "linear-gradient(135deg,#1351b4 0%,#0c3d8a 100%)", padding: "18px 24px 0", borderRadius: "12px 12px 0 0", marginBottom: 0 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 14 }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 5 }}>
                <div style={{ background: "rgba(255,255,255,0.15)", borderRadius: 8, padding: 6 }}>
                  <span style={{ fontSize: 16 }}>💰</span>
                </div>
                <span style={{ fontWeight: 800, fontSize: 20, color: "#fff", fontFamily: "Inter, system-ui, sans-serif" }}>
                  Controle Financeiro FNS
                </span>
              </div>
              <div style={{ fontSize: 12, color: "#bfdbfe" }}>
                Fundo Municipal de Saúde · Apuí/AM · CNPJ 12.834.320/0001-26 · Fontes: e-Gestor APS + FNS/MS
              </div>
            </div>
          </div>

          {/* Abas */}
          <div style={{ display: "flex", gap: 0, overflowX: "auto" as const }}>
            {ABAS.map(a => {
              const ativo = aba === a.id;
              return (
                <button key={a.id} onClick={() => setAba(a.id)}
                  style={{
                    padding: "10px 18px", border: "none",
                    borderBottom: ativo ? "3px solid #fff" : "3px solid transparent",
                    background: "transparent",
                    color: ativo ? "#fff" : "rgba(255,255,255,0.6)",
                    fontWeight: ativo ? 700 : 400,
                    cursor: "pointer", fontSize: 12, whiteSpace: "nowrap" as const,
                    marginBottom: -1, fontFamily: "inherit",
                    transition: "color .15s, border-color .15s",
                  }}>
                  <div>{a.label}</div>
                  <div style={{ fontSize: 9.5, fontWeight: 400, opacity: 0.7, marginTop: 1 }}>{a.desc}</div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Separador entre header e conteúdo */}
        <div style={{ marginBottom: 24 }} />

        {/* Conteúdo da aba ativa */}
        {aba === "aps"         && <ApsPanel />}
        {aba === "fns"         && <RepassesFnsPanel />}
        {aba === "matriz"      && <MatrizFnsLazy />}
        {aba === "conciliacao" && <ConciliacaoFnsPanel />}
        {aba === "execucao"    && <ExecucaoFinanceiraPanel />}
        {aba === "contas"      && <ContasBancariasPanel />}
      </div>
    </div>
  );
}
