// src/components/RadarApsVinculo.tsx — Radar APS: cálculo do vínculo por equipe, causas e simulação (/api/radar-aps/vinculo)
// O cálculo é feito no backend, pela Nota Técnica 30/2025. A nota que vale é a do SIAPS; simulação é sempre identificada.
import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";
import { Classe, mes, n2 } from "./RadarApsMunicipio";
import { Aviso, C, CLASSES, Cartao, Filtro, Numero, erroDe, inteiro, linkBtn, n1, td, tdD, th, thD } from "./radarApsUi";

type Dim = { parcelas: { codigo: string; rotulo: string; pessoas: number; fator: number; pontos: number }[]; soma: number; resultado: number;
  classificacao: string; escore: number };
type Calc = { parametro: number; cadastro: Dim; acompanhamento: Dim; satisfacao: string; bonus: number; nota: number; classificacao: string;
  cadastradas: number; acompanhadas: number; limite_maximo: number; acima_do_limite: boolean };
type Eq = { ine: string; nome: string; tipo: string; ubs: string; calculo: Calc | null; nota_siaps: number | null; classificacao_siaps?: string | null; vinculadas: number | null;
  atendimentos: number | null; avaliacoes: number | null; confere: boolean | null; abaixo_de_mil: boolean;
  proxima: { alvo: string; cadastrar: number; acompanhar: number; nota: number; peso_medio: number; satisfacao_basta: boolean } | null;
  cenarios: { id: string; nome: string; observacao: string; nota: number; classificacao: string; cadastro: number; acompanhamento: number }[];
  causas: { id: string; nome: string; situacao: string; confianca: string | null; evidencia: string }[] };
type Painel = { situacao_dado: string; competencia: string; competencias: string[]; norma: string; preliminar: boolean; equipes: Eq[];
  fora_do_relatorio: { ine: string; nome: string; tipo: string }[]; conferem: number; com_nota: number;
  municipio: { populacao: number | null; populacao_ano: number | null; soma_parametros: number; cadastradas: number; acompanhadas: number; vinculadas: number } };

const ROTULO: Record<string, string> = Object.fromEntries(CLASSES);
const SITUACAO: Record<string, string> = { contribui: "Contribui", nao_explica: "Não explica", verificar: "Verificar", sem_dado: "Sem dado para testar" };
const CONFIANCA: Record<string, string> = { alta: "alta", media: "média", baixa: "baixa" };
const tabela = { width: "100%", borderCollapse: "collapse", fontSize: 13.5, fontVariantNumeric: "tabular-nums" } as const;
const borda = { borderTop: `1px solid ${C.borda}`, verticalAlign: "top" } as const;
const pequeno = { fontSize: 12.5, color: C.muted } as const;
const rolar = { overflowX: "auto" } as const;
const pct = (v: number) => `${n1(v)}%`;

export function Vinculo({ ine, escolher }: { ine: string | null; escolher: (ine: string) => void }) {
  const { ibge } = useMunicipioAtivo();
  const [comp, setComp] = useState("");
  const q = useQuery<Painel>({ queryKey: ["radar-aps-vinculo", ibge, comp], placeholderData: keepPreviousData,
    queryFn: () => api.get("/api/radar-aps/vinculo", { params: comp ? { competencia: comp } : {} }).then(r => r.data) });
  if (q.isLoading) return <p style={{ color: C.muted }}>Carregando o vínculo…</p>;
  if (q.isError) return <Aviso>{erroDe(q.error)}</Aviso>;
  const d = q.data!;
  if (d.situacao_dado !== "oficial") return <Cartao><b>Falta o relatório de vínculo do SIAPS.</b>
    <p style={{ margin: "6px 0 0", color: C.muted }}>No SIAPS, abra o Relatório CVAT, Visão por Competência, e use "Baixar dados". Depois importe o arquivo em Relatórios SIAPS.</p></Cartao>;
  const m = d.municipio;
  const e = d.equipes.find(x => x.ine === ine) ?? d.equipes.find(x => x.calculo) ?? null;
  const mil = d.equipes.filter(x => x.calculo && x.abaixo_de_mil);
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex" }}><Filtro rotulo="Mês do relatório" valor={d.competencia} onChange={setComp}
        opcoes={d.competencias.map(c => ({ id: c, nome: mes(c) }))} /></div>
      <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(200px,1fr))" }}>
        <Numero rotulo="Pessoas vinculadas" valor={inteiro(m.vinculadas)} nota={m.populacao ? `população de ${inteiro(m.populacao)} (IBGE ${m.populacao_ano})` : "população do IBGE não coletada"} />
        <Numero rotulo="Soma dos parâmetros das equipes" valor={inteiro(m.soma_parametros)} nota={m.populacao && m.soma_parametros > m.populacao ? "maior que a população do município" : "pessoas esperadas pela norma"} />
        <Numero rotulo="Cadastradas que estão acompanhadas" valor={m.cadastradas ? pct(100 * m.acompanhadas / m.cadastradas) : "—"} nota={`${inteiro(m.acompanhadas)} de ${inteiro(m.cadastradas)}`} />
        <Numero rotulo="Notas reproduzidas pelo cálculo" valor={`${d.conferem} de ${d.com_nota}`} nota={d.conferem === d.com_nota ? "igual ao SIAPS em todas" : "veja as divergências na tabela"} />
      </div>

      <Cartao titulo={`Vínculo por equipe, ${mes(d.competencia)}${d.preliminar ? " (preliminar)" : ""}`}>
        <div style={rolar}><table style={tabela}>
          <thead><tr><th style={th}>Equipe</th><th style={thD}>Vinculadas</th><th style={thD}>Parâmetro</th><th style={thD}>Cadastro</th><th style={thD}>Acompanhamento</th>
            <th style={th}>Nota do SIAPS</th><th style={th}>Para subir de classificação</th></tr></thead>
          <tbody>{d.equipes.map(x => <tr key={x.ine} style={{ ...borda, background: x.ine === e?.ine ? C.linha : undefined }}>
            <td style={{ ...td, minWidth: 110 }}><button style={{ ...linkBtn, fontWeight: 600, textAlign: "left" }} onClick={() => escolher(x.ine)}>{x.nome}</button><div style={pequeno}>{x.tipo}</div></td>
            {!x.calculo ? <td style={td} colSpan={6}>O relatório não traz parâmetro para esta equipe.</td> : <>
              <td style={tdD}>{inteiro(x.vinculadas)}</td><td style={tdD}>{inteiro(x.calculo.parametro)}</td>
              <td style={tdD}>{pct(x.calculo.cadastro.resultado)}</td><td style={tdD}>{pct(x.calculo.acompanhamento.resultado)}</td>
              <td style={td}><b>{n2(x.nota_siaps)}</b> <Classe c={x.classificacao_siaps} />{x.confere === false && <div style={pequeno}>cálculo dá {n2(x.calculo.nota)}</div>}</td>
              <td style={td}>{x.proxima ? `${inteiro(x.proxima.cadastrar)} pessoas novas para ${ROTULO[x.proxima.alvo]}` : "Já está em Ótimo"}</td></>}
          </tr>)}</tbody>
        </table></div>
        {mil.length > 0 && <p style={{ fontSize: 13.5, margin: "10px 0 0" }}><b>Para investigar:</b> {mil.map(x => x.nome).join(", ")} {mil.length > 1 ? "têm" : "tem"} menos
          de 1.000 pessoas vinculadas. É um alerta, não uma irregularidade.</p>}
        {d.fora_do_relatorio.length > 0 && <p style={{ ...pequeno, margin: "10px 0 0" }}>Fora do relatório: {d.fora_do_relatorio.map(x => `${x.tipo} ${x.nome}`).join(", ")}.
          O SIAPS não traz vínculo para {d.fora_do_relatorio.length > 1 ? "elas" : "ela"} neste mês.</p>}
      </Cartao>
      {e?.calculo && <Equipe key={e.ine + d.competencia} e={e} c={e.calculo} comp={d.competencia} norma={d.norma} />}
    </div>
  );
}

function Equipe({ e, c, comp, norma }: { e: Eq; c: Calc; comp: string; norma: string }) {
  return <>
    <Cartao titulo={`${e.nome}: como a nota é formada`}>
      <div style={rolar}><table style={tabela}>
        <thead><tr><th style={th}>Grupo</th><th style={thD}>Pessoas</th><th style={thD}>Fator</th><th style={thD}>Pontos</th></tr></thead>
        {([["Cadastro", c.cadastro, 3], ["Acompanhamento", c.acompanhamento, 7]] as const).map(([nome, dim, max]) => <tbody key={nome}>
          {dim.parcelas.map(p => <tr key={p.codigo} style={borda}><td style={td}>{p.rotulo}</td><td style={tdD}>{inteiro(p.pessoas)}</td><td style={tdD}>{n2(p.fator)}</td><td style={tdD}>{n2(p.pontos)}</td></tr>)}
          <tr style={{ ...borda, background: C.linha }}><td style={td} colSpan={4}><b>{nome}:</b> {n2(dim.soma)} ÷ {inteiro(c.parametro)} = <b>{pct(dim.resultado)}</b>,{" "}
            <Classe c={dim.classificacao} />, escore <b>{n2(dim.escore)}</b> de {max}</td></tr></tbody>)}
      </table></div>
      <p style={{ margin: "12px 0 0", fontSize: 14 }}>Nota: {n2(c.cadastro.escore)} + {n2(c.acompanhamento.escore)}{c.bonus > 0 && ` + ${n2(c.bonus)} da avaliação dos usuários`} = <b>{n2(c.nota)}</b>{" "}
        <Classe c={c.classificacao} />. {e.confere === null ? "O SIAPS não informou a nota." : e.confere ? "Igual à nota do SIAPS." : `O SIAPS publicou ${n2(e.nota_siaps)}, que é a que vale.`}</p>
      {c.acima_do_limite && <Aviso>A equipe passou do limite de {inteiro(c.limite_maximo)} pessoas. Para o pagamento, a classificação pode chegar no máximo a Bom.</Aviso>}
      <p style={{ ...pequeno, margin: "8px 0 0" }}>Resultado acima de 85% é Ótimo, de 65% a 85% Bom, de 45% a menos de 65% Suficiente e abaixo de 45% Regular. Regra da {norma}.</p>
    </Cartao>

    {e.causas.length > 0 && <Cartao titulo="O que explica o resultado">
      <div style={rolar}><table style={tabela}>
        <thead><tr><th style={th}>Hipótese</th><th style={th}>Resultado do teste</th><th style={th}>Evidência</th></tr></thead>
        <tbody>{e.causas.map(x => <tr key={x.id} style={borda}><td style={{ ...td, minWidth: 170 }}>{x.nome}</td>
          <td style={{ ...td, whiteSpace: "nowrap", fontWeight: x.situacao === "contribui" || x.situacao === "verificar" ? 700 : 400 }}>{SITUACAO[x.situacao]}
            {x.confianca && <div style={{ ...pequeno, fontWeight: 400 }}>confiança {CONFIANCA[x.confianca]}</div>}</td>
          <td style={{ ...td, minWidth: 280 }}>{x.evidencia}</td></tr>)}</tbody></table></div>
      <p style={{ ...pequeno, margin: "10px 0 0" }}>"Contribui" quer dizer que corrigir só esse ponto já mudaria a classificação. "Não explica" quer dizer que não mudaria.</p>
    </Cartao>}

    <Cartao titulo="Simulação: e se…">
      {e.proxima && <p style={{ margin: "0 0 12px", fontSize: 14 }}>Para chegar a <b>{ROTULO[e.proxima.alvo]}</b> (nota {n2(e.proxima.nota)}), o caminho com menos gente é ter mais <b>{inteiro(e.proxima.cadastrar)}</b> pessoas
        com cadastro completo e mais <b>{inteiro(e.proxima.acompanhar)}</b> acompanhadas, se tiverem o perfil médio das atuais.
        {e.proxima.satisfacao_basta && " A avaliação de 5% dos atendimentos pelos próprios usuários também bastaria."}</p>}
      <div style={rolar}><table style={tabela}>
        <thead><tr><th style={th}>Cenário</th><th style={thD}>Cadastro</th><th style={thD}>Acompanhamento</th><th style={th}>Nota simulada</th></tr></thead>
        <tbody><tr style={{ ...borda, background: C.linha }}><td style={td}><b>Situação atual</b></td><td style={tdD}>{pct(c.cadastro.resultado)}</td><td style={tdD}>{pct(c.acompanhamento.resultado)}</td>
          <td style={td}><b>{n2(c.nota)}</b> <Classe c={c.classificacao} /></td></tr>
          {e.cenarios.map(x => <tr key={x.id} style={borda}><td style={{ ...td, minWidth: 240 }}>{x.nome}<div style={pequeno}>{x.observacao}</div></td>
            <td style={tdD}>{pct(x.cadastro)}</td><td style={tdD}>{pct(x.acompanhamento)}</td><td style={td}><b>{n2(x.nota)}</b> <Classe c={x.classificacao} /></td></tr>)}</tbody></table></div>
      <Simulador e={e} c={c} comp={comp} />
    </Cartao>
  </>;
}

const CAMPOS = [["cadastro_completo", "Com cadastro completo"], ["sem_criterio", "Acompanhadas sem critério"], ["idoso_crianca", "Acompanhadas idosas ou crianças"],
  ["bpc_pbf", "Acompanhadas do BPC ou PBF"], ["ambos", "Acompanhadas nos dois grupos"]] as const;

function Simulador({ e, c, comp }: { e: Eq; c: Calc; comp: string }) {
  const [v, setV] = useState<Record<string, number>>({});
  const [sat, setSat] = useState(c.satisfacao);
  const tem = Object.values(v).some(n => n > 0) || sat !== c.satisfacao;
  const q = useQuery<{ atual: Calc; simulado: Calc }>({ queryKey: ["radar-aps-simular", e.ine, comp, v, sat], enabled: tem, retry: false, placeholderData: keepPreviousData,
    queryFn: () => api.get(`/api/radar-aps/vinculo/${e.ine}/simular`, { params: { competencia: comp, ...v, satisfacao: sat } }).then(r => r.data) });
  const s = q.data?.simulado;
  return <div style={{ ...borda, marginTop: 16, paddingTop: 14 }}>
    <h3 style={{ margin: "0 0 4px", fontSize: 14, color: C.navy }}>Monte o seu cenário</h3>
    <p style={{ ...pequeno, margin: "0 0 12px" }}>Informe quantas pessoas a mais. Nada é gravado.</p>
    <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fit,minmax(190px,1fr))", alignItems: "end" }}>
      {CAMPOS.map(([k, r]) => <label key={k} style={{ ...pequeno, display: "grid", gap: 4 }}>{r}
        <input type="number" min={0} max={10000} value={v[k] ?? ""} placeholder="0"
          onChange={ev => setV({ ...v, [k]: Math.min(10000, Math.max(0, Math.trunc(Number(ev.target.value)) || 0)) })}
          style={{ padding: "8px 10px", border: "1px solid #c5d0dc", borderRadius: 8, fontSize: 14, width: "100%", boxSizing: "border-box", color: "#191919", background: "#fff" }} /></label>)}
      <Filtro rotulo="Atendimentos avaliados pelos usuários" valor={sat} onChange={setSat}
        opcoes={[{ id: "nenhuma", nome: "Nenhum" }, { id: "abaixo5", nome: "Menos de 5%" }, { id: "acima5", nome: "5% ou mais" }]} />
    </div>
    <div aria-live="polite" style={{ marginTop: 14 }}>
      {tem && q.isError && <Aviso>{erroDe(q.error)}</Aviso>}
      {tem && !q.isError && s && <p style={{ margin: 0, fontSize: 14 }}><b>Simulação:</b> nota <b>{n2(s.nota)}</b> <Classe c={s.classificacao} />, com cadastro em {pct(s.cadastro.resultado)} e
        acompanhamento em {pct(s.acompanhamento.resultado)}. Hoje a nota é {n2(c.nota)}.</p>}
    </div>
  </div>;
}
