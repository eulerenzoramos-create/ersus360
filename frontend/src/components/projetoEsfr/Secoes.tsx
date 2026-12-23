// Abas de preenchimento do projeto da equipe ribeirinha (todas menos o mapa)
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { Aviso, C, Cartao, erroDe } from "../radarApsUi";
import { Bloco, Comunidades, Escolha, Texto, campo, grade, perigo, rot, secundario, tira, troca } from "./Campos";
import { CATEGORIAS, novaComunidade, novoId, type Dados, type Item, type Profissional, type Projeto } from "./tipos";

export type P = { d: Dados; setD: (f: (d: Dados) => Dados) => void; projeto: Projeto; editar: boolean };
const num = (v: string) => v === "" ? null : Math.max(0, Math.trunc(Number(v)) || 0);
const dig = (v: string, n: number) => v.replace(/\D/g, "").slice(0, n);
const pilha = { display: "grid", gap: 14, gridTemplateColumns: "minmax(0,1fr)" } as const;

export function EquipeGestao({ d, setD }: P) {
  const e = d.equipe, set = (v: Partial<Dados["equipe"]>) => setD(x => ({ ...x, equipe: { ...x.equipe, ...v } }));
  const id = (k: string, r: string, dica?: string) => <Texto key={k} rotulo={r} dica={dica} valor={d.identificacao[k] ?? ""} onChange={v => setD(x => ({ ...x, identificacao: { ...x.identificacao, [k]: v } }))} />;
  return <div style={pilha}>
    <Cartao titulo="Equipe"><div style={grade()}>
      <Escolha rotulo="Tipo de solicitação" valor={e.solicitacao} onChange={v => set({ solicitacao: v as any })} opcoes={[["nova", "Nova equipe"], ["mudanca", "Mudança de tipo de eSF para eSFR"], ["ampliacao", "Ampliação e componentes extras"]]} />
      <Escolha rotulo="Tipo de território" valor={e.territorio ?? ""} onChange={v => set({ territorio: v })} opcoes={[["", "Automático, pelo estado"], ["rio_al", "Rios, na Amazônia Legal ou Pantanal"], ["costa_al", "Costeiro ou marítimo, na Amazônia Legal ou Pantanal"], ["rio_fora", "Rios, fora da Amazônia Legal e do Pantanal"], ["costa_fora", "Costeiro ou marítimo, fora da Amazônia Legal e do Pantanal"]]} />
      <Texto rotulo="Nome da equipe" valor={e.nome} onChange={v => set({ nome: v })} /><Texto rotulo="UBS" valor={e.unidade} onChange={v => set({ unidade: v })} />
      <Texto rotulo="CNES da UBS (7 números)" valor={e.cnes} onChange={v => set({ cnes: dig(v, 7) })} />
      <Texto rotulo="INE da Saúde da Família (10 números)" valor={e.ine_esf} onChange={v => set({ ine_esf: dig(v, 10) })} />
      <Escolha rotulo="Saúde Bucal" valor={e.saude_bucal} onChange={v => set({ saude_bucal: v as any })} opcoes={[["nao", "Sem Saúde Bucal"], ["I", "Modalidade I"], ["II", "Modalidade II"]]} />
      {e.saude_bucal !== "nao" && <Texto rotulo="INE da Saúde Bucal (10 números)" valor={e.ine_esb} onChange={v => set({ ine_esb: dig(v, 10) })} />}</div></Cartao>
    <Cartao titulo="Gestão municipal"><div style={grade()}>
      {id("prefeito", "Prefeito(a)")}{id("prefeitura_endereco", "Endereço da prefeitura")}{id("prefeitura_cep", "CEP da prefeitura")}{id("prefeitura_contato", "Telefone e e-mail da prefeitura")}
      {id("secretario", "Secretário(a) de Saúde")}{id("secretaria_endereco", "Endereço da secretaria")}{id("secretaria_cep", "CEP da secretaria")}{id("secretaria_contato", "Telefone e e-mail da secretaria")}
      {id("cnpj_fms", "CNPJ do Fundo Municipal de Saúde")}{id("responsavel", "Responsável pelo projeto")}{id("responsavel_cargo", "Cargo do responsável")}{id("responsavel_contato", "Telefone e e-mail do responsável")}{id("mes_ano", "Mês e ano do projeto", "Ex.: janeiro de 2027")}</div></Cartao>
  </div>;
}

export function ListaComunidades({ d, setD }: P) {
  const set = (i: number, v: object) => setD(x => ({ ...x, comunidades: troca(x.comunidades, i, v) }));
  const remover = (id: string) => setD(x => { const sem = <T extends { comunidades: string[] }>(l: T[]) => l.map(a => ({ ...a, comunidades: a.comunidades.filter(c => c !== id) }));
    return { ...x, comunidades: x.comunidades.filter(c => c.id !== id), viagens: sem(x.viagens), transportes: sem(x.transportes), apoios: sem(x.apoios).map(a => a.sede === id ? { ...a, sede: null } : a),
      profissionais: x.profissionais.map(p => p.comunidades ? { ...p, comunidades: p.comunidades.filter(c => c !== id) } : p) }; });
  return <Cartao titulo="Rios e comunidades atendidas"><div style={pilha}>
    <p style={{ margin: 0, fontSize: 13.5, color: C.muted }}>Pessoas e famílias são digitadas só aqui. As outras tabelas do projeto somam sozinhas. Não escreva nome de moradores.</p>
    {d.comunidades.map((c, i) => <Bloco key={c.id} titulo={`${i + 1}. ${c.nome || "Nova comunidade"}`} remover={() => remover(c.id)}><div style={grade(150)}>
      <Texto rotulo="Nome" valor={c.nome} onChange={v => set(i, { nome: v })} /><Texto rotulo="Rio" valor={c.rio} onChange={v => set(i, { rio: v })} />
      <Texto rotulo="Pessoas" tipo="number" valor={c.pessoas} onChange={v => set(i, { pessoas: num(v) })} /><Texto rotulo="Famílias" tipo="number" valor={c.familias} onChange={v => set(i, { familias: num(v) })} /></div>
      <Texto rotulo="Localização detalhada" linhas={2} max={1500} dica="Margem direita ou esquerda, subindo ou descendo o rio, braço, km da rodovia" valor={c.localizacao} onChange={v => set(i, { localizacao: v })} /></Bloco>)}
    <div><button type="button" style={secundario} onClick={() => setD(x => ({ ...x, comunidades: [...x.comunidades, novaComunidade()] }))}>Adicionar comunidade</button></div>
  </div></Cartao>;
}

export function Profissionais({ d, setD, projeto }: P) {
  const set = (i: number, v: Partial<Profissional>) => setD(x => ({ ...x, profissionais: troca(x.profissionais, i, v) }));
  const novo = (grupo: Profissional["grupo"]) => setD(x => ({ ...x, profissionais: [...x.profissionais, { grupo, categoria: grupo === "minima" ? "medico" : "acs", descricao: "", quantidade: 1, carga: "40 horas", atividades: "", selecao: "", contratacao: "", regime: "", comunidades: null }] }));
  return <div style={pilha}>{([["minima", "Equipe mínima"], ["ampliada", "Equipe ampliada"]] as const).map(([g, t]) => <Cartao key={g} titulo={t}><div style={pilha}>
    {d.profissionais.map((p, i) => p.grupo === g && <Bloco key={i} titulo={CATEGORIAS[p.categoria]} remover={() => setD(x => ({ ...x, profissionais: tira(x.profissionais, i) }))}><div style={grade(180)}>
      <Escolha rotulo="Categoria" valor={p.categoria} onChange={v => set(i, { categoria: v })} opcoes={Object.entries(CATEGORIAS)} />
      <Texto rotulo={`Quantidade${g === "ampliada" && projeto.limites[p.categoria] ? ` (até ${projeto.limites[p.categoria]})` : ""}`} tipo="number" valor={p.quantidade} onChange={v => set(i, { quantidade: Math.min(99, num(v) ?? 0) })} />
      <Texto rotulo="Especificar profissão" valor={p.descricao} onChange={v => set(i, { descricao: v })} /><Texto rotulo="Carga horária" valor={p.carga} onChange={v => set(i, { carga: v })} />
      <Texto rotulo="Forma de seleção" valor={p.selecao} onChange={v => set(i, { selecao: v })} /><Texto rotulo="Forma de contratação" valor={p.contratacao} onChange={v => set(i, { contratacao: v })} /><Texto rotulo="Regime de trabalho" valor={p.regime} onChange={v => set(i, { regime: v })} /></div>
      {g === "ampliada" && <Texto rotulo="Atividades desenvolvidas" linhas={2} max={1500} valor={p.atividades} onChange={v => set(i, { atividades: v })} />}
      <label style={{ fontSize: 13.5 }}><input type="checkbox" checked={p.comunidades === null} onChange={e => set(i, { comunidades: e.target.checked ? null : d.comunidades.map(c => c.id) })} /> Atende todas as comunidades</label>
      {p.comunidades && <Comunidades d={d} valor={p.comunidades} onChange={v => set(i, { comunidades: v })} />}</Bloco>)}
    <div><button type="button" style={secundario} onClick={() => novo(g)}>Adicionar profissional</button></div></div></Cartao>)}</div>;
}

export function Viagens({ d, setD }: P) {
  const set = (i: number, v: object) => setD(x => ({ ...x, viagens: troca(x.viagens, i, v) }));
  return <Cartao titulo="Cronograma mensal de viagens"><div style={pilha}>
    {d.viagens.map((v, i) => <Bloco key={i} titulo={`Viagem ${i + 1}`} remover={() => setD(x => ({ ...x, viagens: tira(x.viagens, i) }))}><div style={grade(180)}>
      <Texto rotulo="Dias" valor={v.dias} onChange={t => set(i, { dias: t })} /><Texto rotulo="Percurso" valor={v.percurso} onChange={t => set(i, { percurso: t })} /><Texto rotulo="Distância e tempo de deslocamento" valor={v.deslocamento} onChange={t => set(i, { deslocamento: t })} />
      <Texto rotulo="Permanência" valor={v.permanencia} onChange={t => set(i, { permanencia: t })} /><Texto rotulo="Planejamento ou outra atividade" valor={v.atividade} onChange={t => set(i, { atividade: t })} /></div>
      <Comunidades d={d} valor={v.comunidades} onChange={t => set(i, { comunidades: t })} /></Bloco>)}
    <div><button type="button" style={secundario} onClick={() => setD(x => ({ ...x, viagens: [...x.viagens, { dias: "", percurso: "", deslocamento: "", permanencia: "", atividade: "", comunidades: [] }] }))}>Adicionar viagem</button></div></div></Cartao>;
}

function Fotos({ alvo, projeto, editar, recarregar }: { alvo: string; projeto: Projeto; editar: boolean; recarregar: () => void }) {
  const [legenda, setLegenda] = useState("");
  const [erro, setErro] = useState("");
  const [enviando, setEnviando] = useState(false);
  async function enviar(f: File) {
    setErro(""); setEnviando(true);
    try {
      const fd = new FormData();
      fd.append("alvo", alvo); fd.append("legenda", legenda.trim()); fd.append("arquivo", f);
      await api.post(`/api/projeto-esfr/${projeto.id}/fotos`, fd, { headers: { "Content-Type": "multipart/form-data" }, timeout: 120_000 });
      setLegenda(""); recarregar();
    } catch (e) { setErro(erroDe(e)); } finally { setEnviando(false); }
  }
  const pronta = legenda.trim().length > 2 && !enviando;
  return <div style={{ display: "grid", gap: 10 }}>
    <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>{projeto.fotos.filter(f => f.alvo === alvo).map(f => <Foto key={f.id} pid={projeto.id} f={f} remover={editar ? async () => { if (window.confirm("Excluir esta foto?")) { try { await api.delete(`/api/projeto-esfr/${projeto.id}/fotos/${f.id}`); recarregar(); } catch (e) { setErro(erroDe(e)); } } } : undefined} />)}</div>
    {editar && <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}><label style={{ ...rot, flex: "1 1 240px" }}>Legenda da foto (com nome e CNES ou INEP)<input style={campo} maxLength={300} value={legenda} onChange={e => setLegenda(e.target.value)} /></label>
      <label style={{ ...secundario, opacity: pronta ? 1 : .5 }}>{enviando ? "Enviando…" : "Enviar foto"}<input type="file" accept="image/jpeg,image/png,image/webp" disabled={!pronta} style={{ position: "absolute", width: 1, height: 1, opacity: 0 }} onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) enviar(f); }} /></label></div>}
    {erro && <Aviso>{erro}</Aviso>}</div>;
}
function Foto({ pid, f, remover }: { pid: number; f: { id: number; legenda: string }; remover?: () => void }) {
  const [src, setSrc] = useState("");
  useEffect(() => { let url = "", vivo = true;
    api.get(`/api/projeto-esfr/${pid}/fotos/${f.id}`, { responseType: "blob" }).then(r => { if (vivo) setSrc(url = URL.createObjectURL(r.data)); }).catch(() => {});
    return () => { vivo = false; if (url) URL.revokeObjectURL(url); }; }, [pid, f.id]);
  return <figure style={{ margin: 0, width: 180 }}>{src ? <img src={src} alt={f.legenda} style={{ width: "100%", borderRadius: 8, display: "block" }} /> : <div style={{ height: 110, background: C.linha, borderRadius: 8 }} />}
    <figcaption style={{ fontSize: 12.5, color: C.muted, margin: "4px 0" }}>{f.legenda}</figcaption>{remover && <button type="button" style={{ ...perigo, padding: "4px 8px" }} onClick={remover}>Excluir</button>}</figure>;
}

export function ApoioTransporte({ d, setD, projeto, editar, recarregar }: P & { recarregar: () => void }) {
  const ap = (i: number, v: object) => setD(x => ({ ...x, apoios: troca(x.apoios, i, v) })), tr = (i: number, v: object) => setD(x => ({ ...x, transportes: troca(x.transportes, i, v) }));
  const dica = "Margem, subindo ou descendo o rio, braço, km da rodovia";
  return <div style={pilha}>
    <Cartao titulo={`Unidades de apoio (até ${projeto.limites.apoio})`}><div style={pilha}>{d.apoios.map((a, i) => <Bloco key={a.id} titulo={a.nome || `Unidade ${i + 1}`} remover={() => setD(x => ({ ...x, apoios: tira(x.apoios, i) }))}><div style={grade(180)}>
      <Texto rotulo="Nome" valor={a.nome} onChange={v => ap(i, { nome: v })} /><Escolha rotulo="Tipo de código" valor={a.codigo_tipo} onChange={v => ap(i, { codigo_tipo: v })} opcoes={[["CNES", "CNES (unidade de saúde)"], ["INEP", "INEP (escola)"]]} /><Texto rotulo="Código" valor={a.codigo} onChange={v => ap(i, { codigo: dig(v, 8) })} />
      <Escolha rotulo="Fica na comunidade" valor={a.sede ?? ""} onChange={v => ap(i, { sede: v || null })} opcoes={[["", "Escolha"], ...d.comunidades.map(c => [c.id, c.nome || "Sem nome"] as [string, string])]} /><Texto rotulo="Rio" valor={a.rio} onChange={v => ap(i, { rio: v })} /></div>
      <Texto rotulo="Localização detalhada" linhas={2} max={1500} dica={dica} valor={a.localizacao} onChange={v => ap(i, { localizacao: v })} /><Comunidades d={d} valor={a.comunidades} onChange={v => ap(i, { comunidades: v })} /><Fotos alvo={a.id} {...{ projeto, editar, recarregar }} /></Bloco>)}
      <div><button type="button" style={secundario} onClick={() => setD(x => ({ ...x, apoios: [...x.apoios, { id: novoId(), nome: "", codigo_tipo: "CNES", codigo: "", sede: null, localizacao: "", rio: "", comunidades: [] }] }))}>Adicionar unidade de apoio</button></div></div></Cartao>
    <Cartao titulo={`Embarcações (até ${projeto.limites.embarcacao}) e pick-ups 4x4 (até ${projeto.limites.pickup})`}><div style={pilha}>{d.transportes.map((t, i) => <Bloco key={t.id} titulo={t.nome || `Transporte ${i + 1}`} remover={() => setD(x => ({ ...x, transportes: tira(x.transportes, i) }))}><div style={grade(180)}>
      <Escolha rotulo="Tipo" valor={t.tipo} onChange={v => tr(i, { tipo: v })} opcoes={[["embarcacao", "Embarcação de pequeno porte"], ["pickup", "Pick-up cabine dupla 4x4"]]} /><Texto rotulo="Nome ou número" valor={t.nome} onChange={v => tr(i, { nome: v })} /><Texto rotulo="Rio" valor={t.rio} onChange={v => tr(i, { rio: v })} /></div>
      <Texto rotulo="Localização detalhada" linhas={2} max={1500} dica={dica} valor={t.localizacao} onChange={v => tr(i, { localizacao: v })} /><Comunidades d={d} valor={t.comunidades} onChange={v => tr(i, { comunidades: v })} /><Fotos alvo={t.id} {...{ projeto, editar, recarregar }} /></Bloco>)}
      <div><button type="button" style={secundario} onClick={() => setD(x => ({ ...x, transportes: [...x.transportes, { id: novoId(), tipo: "embarcacao", nome: "", localizacao: "", rio: "", comunidades: [] }] }))}>Adicionar transporte</button></div></div></Cartao>
  </div>;
}

export function Textos({ d, setD, projeto, editar, recarregar }: P & { recarregar: () => void }) {
  const t = (k: string, r: string, linhas = 5) => <Texto key={k} rotulo={r} linhas={linhas} max={12000} valor={d.textos[k] ?? ""} onChange={v => setD(x => ({ ...x, textos: { ...x.textos, [k]: v } }))} />;
  const tabela = (k: "infraestrutura" | "acoes", cols: [string, string, string]) => <div style={{ display: "grid", gap: 8 }}>
    {d[k].map((x, i) => <div key={i} style={{ display: "grid", gap: 8, gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,150px),1fr))", alignItems: "end", borderTop: `1px solid ${C.borda}`, paddingTop: 8 }}>
      {(["a", "b", "c"] as (keyof Item)[]).map((c, j) => <Texto key={c} rotulo={cols[j]} linhas={k === "acoes" && j < 2 ? 3 : undefined} max={1500} valor={x[c]} onChange={v => setD(y => ({ ...y, [k]: troca(y[k], i, { [c]: v }) }))} />)}
      <button type="button" aria-label={`Remover linha ${i + 1}`} style={{ ...perigo, justifySelf: "start" }} onClick={() => setD(y => ({ ...y, [k]: tira(y[k], i) }))}>Remover</button></div>)}
    <div><button type="button" style={secundario} onClick={() => setD(y => ({ ...y, [k]: [...y[k], { a: "", b: "", c: "" }] }))}>Adicionar linha</button></div></div>;
  return <div style={pilha}>
    <Cartao titulo="Justificativas"><div style={pilha}>{t("justificativa_ampliacao", "Ampliação da equipe")}{t("justificativa_apoio", "Unidades de apoio")}{t("justificativa_embarcacao", "Embarcações")}{t("justificativa_pickup", "Pick-ups 4x4", 3)}</div></Cartao>
    <Cartao titulo="Infraestrutura da UBS"><div style={pilha}>{t("infraestrutura", "Características do prédio", 3)}{tabela("infraestrutura", ["Ambiente", "Equipamento", "Quantidade"])}<Fotos alvo="ubs" {...{ projeto, editar, recarregar }} /></div></Cartao>
    <Cartao titulo="Rede, gestão e monitoramento"><div style={pilha}>{t("rede", "Rede de atenção à saúde", 8)}{t("gestao", "Gestão do processo de trabalho", 8)}{t("monitoramento", "Monitoramento e avaliação", 8)}</div></Cartao>
    <Cartao titulo="Ações desenvolvidas"><div style={pilha}>{t("acoes", "Texto (opcional, se usar a tabela)", 3)}{tabela("acoes", ["Atividades", "Ações", "Programa"])}</div></Cartao>
  </div>;
}

