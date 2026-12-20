// src/components/RadarApsFinanceiro.tsx — Radar APS: pago, previsto, máximo e recursos em risco (/api/radar-aps/financeiro)
// Área restrita: sempre o município da sessão. Pago vem do e-Gestor; todo o resto é projeção e está escrito assim.
import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Aviso, C, CLASSES, Cartao, Filtro, Numero, erroDe, linkBtn, lista, td, tdD, th, thD } from "./radarApsUi";

type Equipe = { ine: string; nome: string | null; tipo: string; pagamento_ok: boolean | null; pendencias: string[]; pago: number | null; previsto: number | null;
  pela_classificacao: number | null; maximo: number | null; base: number | null; base_estimada: boolean; tabela: Record<string, Record<string, number>>;
  classificacoes: Record<string, string | null>; observacoes: string[] };
type Painel = { situacao_dado: string; parcela: string; parcela_rotulo: string; parcelas: { nu_parcela: string; rotulo: string }[]; avaliacao: string | null;
  municipio: { pago: number; desconto: number; implantacao: number; recorrente: number; equipes_pago: number; outros_pago: number };
  cenarios: { nome: string; mensal: number; quadrimestre: number; ano: number; diferenca: number; explica: string }[];
  fora_do_maximo: string[]; sem_detalhe: string[]; sem_classificacao: string[]; equipes: Equipe[];
  riscos: { motivo: string; equipe: string; ine: string | null; valor: number | null; natureza: string; detalhe: string; fonte: string }[];
  historico: { parcela: string; rotulo: string; integral: number; ajuste: number; desconto: number; implantacao: number; pago: number }[];
  conferencia: { componente: string; equipes: number; pago: number; pela_norma: number | null; regra: string; situacao: string; norma: string | null }[]; lacunas: string[] };

const COMPONENTE: Record<string, string> = { vinculo: "Vínculo e acompanhamento", qualidade: "Qualidade" };
export const brl = (v: number | null | undefined) => v == null ? "—" : v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const sinal = (v: number | null) => v == null ? "—" : v === 0 ? "sem mudança" : `${v > 0 ? "+" : "−"}${brl(Math.abs(v))}`;

function Tabela({ cab, children }: { cab: [string, boolean?][]; children: ReactNode }) {
  return <div style={{ overflowX: "auto" }}><table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13.5 }}>
    <thead><tr>{cab.map(([t, d]) => <th key={t} style={d ? thD : th}>{t}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
}
const linha = { borderTop: `1px solid ${C.borda}`, verticalAlign: "top" } as const;

export function Financeiro() {
  const { ibge } = useMunicipioAtivo();
  const [parcela, setParcela] = useState("");
  const [ine, setIne] = useState("");
  const q = useQuery<Painel>({ queryKey: ["radar-aps-financeiro", ibge, parcela],
    queryFn: () => api.get("/api/radar-aps/financeiro", { params: parcela ? { parcela } : {} }).then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Calculando os valores do município…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data!;
  if (d.situacao_dado !== "oficial_validado") return <Cartao><b>Ainda não há pagamento do e-Gestor para este município.</b>
    <ul style={lista}>{d.lacunas.filter(Boolean).map(l => <li key={l}>{l}</li>)}</ul></Cartao>;
  const m = d.municipio, [, prev, , max] = d.cenarios;
  const simulaveis = d.equipes.filter(e => Object.keys(e.tabela).length);
  const eq = simulaveis.find(e => e.ine === ine) ?? simulaveis[0];
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div><Filtro rotulo="Parcela do e-Gestor" valor={d.parcela} onChange={setParcela} opcoes={d.parcelas.map(p => ({ id: p.nu_parcela, nome: p.rotulo }))} /></div>
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(220px,1fr))" }}>
        <Numero rotulo={`Pago na ${d.parcela_rotulo}`} valor={brl(m.pago)} nota="efetivo repasse calculado no e-Gestor" />
        <Numero rotulo="Desconto já aplicado" valor={brl(Math.abs(m.desconto))} nota="o valor pago já está sem ele" />
        <Numero rotulo="Previsto por mês" valor={brl(prev.mensal)} nota={`${sinal(prev.diferenca)}, pela avaliação mais recente`} />
        <Numero rotulo="Máximo das equipes pagas" valor={brl(max.mensal)} nota={`${sinal(max.diferenca)} por mês, todas em Ótimo`} />
      </div>
      <Cartao titulo="Pago e projeções do município">
        <Tabela cab={[["Cenário"], ["Por mês", true], ["Por quadrimestre", true], ["Por ano", true], ["Diferença mensal", true]]}>
          {d.cenarios.map((c, i) => <tr key={c.nome} style={linha}><td style={{ ...td, minWidth: 220 }}><b>{c.nome}</b>
            <div style={{ fontSize: 12.5, color: C.muted }}>{c.explica}</div></td><td style={tdD}>{brl(c.mensal)}</td><td style={tdD}>{brl(c.quadrimestre)}</td>
            <td style={tdD}>{brl(c.ano)}</td><td style={tdD}>{i ? sinal(c.diferenca) : "—"}</td></tr>)}
        </Tabela>
        <p style={{ margin: "12px 0 0", fontSize: 13.5, color: C.muted }}>
          Só a primeira linha tem base em pagamento. As outras são projeções, e não valores garantidos.
          {m.implantacao > 0 && ` A parcela teve ${brl(m.implantacao)} de implantação, que não se repete e ficou fora das projeções.`}
          {d.sem_classificacao.length > 0 && ` Sem classificação na avaliação mais recente, com o valor atual mantido: ${d.sem_classificacao.join(", ")}.`}
          {d.fora_do_maximo.length > 0 && ` Fora do máximo, por falta de tabela: ${d.fora_do_maximo.join(", ")}.`}</p>
        <p style={{ margin: "8px 0 0", fontSize: 13.5 }}>Equipe nova e credenciamento estão em <Link to="/siaps" style={{ color: "#1757ac" }}>eGestor, Simulador e Oportunidades</Link>.
          O crédito em conta se confere em Repasses, com o FNS.</p>
      </Cartao>
      <Cartao titulo="Recursos em risco">
        {!d.riscos.length ? <p style={{ margin: 0, color: C.muted }}>Nenhum desconto, pendência ou queda de classificação com os dados disponíveis.</p> : <>
          <Tabela cab={[["Motivo"], ["Equipe ou plano"], ["Valor mensal", true], ["Natureza"]]}>
            {d.riscos.map((r, i) => <tr key={i} style={linha}><td style={{ ...td, minWidth: 240 }}>{r.motivo}<div style={{ fontSize: 12.5, color: C.muted }}>{r.detalhe} Fonte: {r.fonte}.</div></td>
              <td style={td}>{r.equipe}</td><td style={tdD}>{brl(r.valor)}</td><td style={td}>{r.natureza === "oficial" ? "Oficial" : "Estimado"}</td></tr>)}
          </Tabela>
          <p style={{ margin: "12px 0 0", fontSize: 13.5, color: C.muted }}>Os valores não se somam: a mesma equipe pode aparecer em mais de um motivo.</p></>}
      </Cartao>
      <Cartao titulo="Valores mensais por equipe">
        <Tabela cab={[["Equipe"], ["Pago", true], ["Previsto", true], ["Pela própria classificação", true], ["Máximo", true]]}>
          {d.equipes.map(e => <tr key={e.ine} style={{ ...linha, background: e.ine === eq?.ine ? C.linha : undefined }}>
            <td style={{ ...td, minWidth: 180 }}>{Object.keys(e.tabela).length ? <button style={linkBtn} onClick={() => { setIne(e.ine); document.getElementById("simular-equipe")?.scrollIntoView({ behavior: "smooth" }); }}>{e.nome ?? e.ine}</button> : e.nome ?? e.ine} ({e.tipo})
              {e.pagamento_ok !== true && <div style={{ fontSize: 12.5, color: "#92400e" }}>{e.pagamento_ok === false ? e.pendencias.join("; ") : "Fora do pagamento do e-Gestor"}</div>}</td>
            <td style={tdD}>{brl(e.pago)}</td><td style={tdD}>{brl(e.previsto)}</td><td style={tdD}>{brl(e.pela_classificacao)}</td><td style={tdD}>{brl(e.maximo)}</td></tr>)}
        </Tabela>
        <p style={{ margin: "12px 0 0", fontSize: 13.5, color: C.muted }}>Pago antes de descontos. O e-Gestor publica o total por componente; o valor da equipe segue a regra de pagamento identificada abaixo.
          ACS, per capita e demais programas somam {brl(m.outros_pago)}{d.sem_detalhe.length ? `. Esse valor inclui ${d.sem_detalhe.join(", ")}: o sistema ainda não separa o pagamento dessas equipes, e elas ficam fora das projeções.` : " e não dependem destas classificações."}</p>
      </Cartao>
      {eq && <div id="simular-equipe"><Simulacao key={eq.ine} e={eq} equipes={simulaveis} escolher={setIne} /></div>}
      <Cartao titulo="Conferência com as portarias">
        <Tabela cab={[["Componente"], ["Pago", true], ["Pela norma", true], ["Regra que o pagamento segue"]]}>
          {d.conferencia.map(c => <tr key={c.componente} style={linha}><td style={{ ...td, minWidth: 180 }}>{c.componente}<div style={{ fontSize: 12.5, color: C.muted }}>{c.norma ?? "Norma não cadastrada"}</div></td>
            <td style={tdD}>{brl(c.pago)}</td><td style={tdD}>{brl(c.pela_norma)}</td><td style={{ ...td, minWidth: 220 }}>{c.situacao === "divergente" ? <b>Não confere</b> : c.regra}</td></tr>)}
        </Tabela>
      </Cartao>
      {d.historico.length > 0 && <Cartao titulo="Parcelas guardadas">
        <Tabela cab={[["Parcela"], ["Integral", true], ["Ajuste", true], ["Desconto", true], ["Implantação", true], ["Pago", true]]}>
          {d.historico.map(h => <tr key={h.parcela} style={linha}><td style={td}>{h.rotulo}</td>{[h.integral, h.ajuste, h.desconto, h.implantacao, h.pago].map((v, i) => <td key={i} style={tdD}>{brl(v)}</td>)}</tr>)}
        </Tabela>
      </Cartao>}
      {d.lacunas.length > 0 && <Cartao titulo="O que falta para completar"><ul style={lista}>{d.lacunas.map(l => <li key={l}>{l}</li>)}</ul></Cartao>}
    </div>
  );
}

function Simulacao({ e, equipes, escolher }: { e: Equipe; equipes: Equipe[]; escolher: (ine: string) => void }) {
  const comps = Object.keys(e.tabela);
  const inicio = Object.fromEntries(comps.map(c => [c, e.classificacoes[c] ?? "bom"]));
  const [nova, setNova] = useState<Record<string, string>>(inicio);
  const soma = (c: Record<string, string>) => (e.base ?? 0) + comps.reduce((s, k) => s + e.tabela[k][c[k]], 0);
  const semAvaliacao = comps.filter(c => !e.classificacoes[c]);
  const dif = soma(nova) - soma(inicio);
  return <Cartao titulo="Simular melhoria da classificação">
    <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginBottom: 14 }}>
      <Filtro rotulo="Equipe" valor={e.ine} onChange={escolher} opcoes={equipes.map(x => ({ id: x.ine, nome: `${x.nome ?? x.ine} (${x.tipo})` }))} />
      {comps.map(c => <Filtro key={c} rotulo={COMPONENTE[c] ?? c} valor={nova[c]} onChange={v => setNova({ ...nova, [c]: v })}
        opcoes={CLASSES.map(([id, n]) => ({ id, nome: `${n}${id === e.classificacoes[c] ? " (atual)" : ""}` }))} />)}
    </div>
    <p role="status" style={{ margin: 0, fontSize: 15 }}><b>{brl(soma(nova))}</b> por mês. {dif === 0 ? "É o valor da classificação atual." :
      `Diferença de ${sinal(dif)} por mês, ${sinal(dif * 4)} por quadrimestre e ${sinal(dif * 12)} por ano.`}</p>
    <p style={{ margin: "8px 0 0", fontSize: 13.5, color: C.muted }}>Compara com o valor pela própria classificação, pelas portarias vigentes.
      {semAvaliacao.length > 0 && ` Sem avaliação de ${semAvaliacao.map(c => (COMPONENTE[c] ?? c).toLowerCase()).join(" e ")}: a comparação parte de Bom.`}
      {e.base_estimada && " A parte fixa usa o valor pago às outras equipes do mesmo tipo."} Enquanto o Ministério pagar Bom para todas, a mudança não aparece no repasse.</p>
  </Cartao>;
}
