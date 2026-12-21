// src/pages/RadarAps.tsx — Radar APS: módulo completo, área restrita (dados reais: /api/radar-aps/*)
import { useSearchParams } from "react-router-dom";
import { Radar } from "lucide-react";
import PageHeader from "../components/PageHeader";
import { Auditoria } from "../components/RadarApsAuditoria";
import { SaudeBucal } from "../components/RadarApsBucal";
import { Comparacao } from "../components/RadarApsComparacao";
import { Documentos } from "../components/RadarApsDocumentos";
import { EscolhaMunicipio, useFoco } from "../components/RadarApsEscolha";
import { AnaliseEstado } from "../components/RadarApsEstado";
import { Financeiro } from "../components/RadarApsFinanceiro";
import { FichaEquipe, MeuMunicipio } from "../components/RadarApsMunicipio";
import { PlanoAcao } from "../components/RadarApsPlano";
import { Vinculo } from "../components/RadarApsVinculo";
import { C } from "../components/radarApsUi";
import { useMunicipioAtivo } from "../lib/municipio";

const ABAS = [["ranking", "Ranking"], ["estado", "Análise do estado"], ["municipio", "Meu município"], ["equipes", "Equipes"], ["vinculo", "Vínculo"],
  ["bucal", "Saúde bucal"], ["auditoria", "Auditoria"], ["financeiro", "Financeiro"], ["plano", "Plano de ação"], ["documentos", "Documentos"]] as const;

export default function RadarAps() {
  const { ibge } = useMunicipioAtivo();
  const [url, setUrl] = useSearchParams();
  const aba = ABAS.some(a => a[0] === url.get("aba")) ? url.get("aba")! : "ranking";
  const mun = /^\d{7}$/.test(url.get("mun") ?? "") ? url.get("mun") : null;   // município escolhido na tela (nenhum por padrão)
  const foco = useFoco(mun);
  const abrir = (nova: string, ine?: string) => { setUrl({ aba: nova, ...(ine && { equipe: ine }), ...(mun && { mun }) }); window.scrollTo(0, 0); };
  const escolher = (i: string | null) => setUrl({ aba, ...(i && { mun: i }) });
  return (
    <div>
      <PageHeader title="Radar APS" Icon={Radar}
        subtitle="Resultados da Atenção Primária: comparação entre municípios, situação do município e ficha de cada equipe" />
      <div style={{ padding: 24, maxWidth: 1320, margin: "0 auto" }}>
        <nav aria-label="Partes do Radar APS" style={{ display: "flex", gap: 4, flexWrap: "wrap", borderBottom: `1px solid ${C.borda}`, marginBottom: 18 }}>
          {ABAS.map(([id, nome]) => <button key={id} onClick={() => abrir(id)} aria-current={aba === id ? "page" : undefined}
            style={{ background: "none", border: "none", borderBottom: `3px solid ${aba === id ? C.azul : "transparent"}`, cursor: "pointer",
              padding: "10px 14px", fontSize: 14, fontWeight: aba === id ? 700 : 500, color: aba === id ? C.navy : C.muted }}>{nome}</button>)}
        </nav>
        {(aba === "ranking" || aba === "estado") && <EscolhaMunicipio foco={foco} carregando={!!mun && !foco} escolher={escolher} />}
        {aba === "ranking" ? <Comparacao ibge={ibge} foco={foco} analisar={escolher} abrirAnalise={() => { setUrl({ aba: "estado", raiox: "1", ...(mun && { mun }) }); window.scrollTo(0, 0); }} /> : aba === "estado" ? <AnaliseEstado key={foco?.ibge ?? ""} ibge={ibge} foco={foco} abrirPlano={() => abrir("plano")} raioxDireto={url.get("raiox") === "1"} /> : aba === "municipio" ? <MeuMunicipio abrirEquipe={i => abrir("equipes", i)} />
          : aba === "equipes"
          ? <FichaEquipe ine={url.get("equipe")} escolher={i => abrir("equipes", i)} verVinculo={i => abrir("vinculo", i)} />
          : aba === "bucal" ? <SaudeBucal ine={url.get("equipe")} escolher={i => setUrl({ aba: "bucal", equipe: i })} />
          : aba === "auditoria" ? <Auditoria abrirEquipe={i => abrir("equipes", i)} />
          : aba === "financeiro" ? <Financeiro /> : aba === "plano" ? <PlanoAcao /> : aba === "documentos" ? <Documentos />
          : <Vinculo ine={url.get("equipe")} escolher={i => setUrl({ aba: "vinculo", equipe: i })} />}
      </div>
    </div>
  );
}
