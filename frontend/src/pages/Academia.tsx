// src/pages/Academia.tsx — Academia ERSUS360 (módulo em construção)
// Página de entrada do módulo Academia. Não exibe números nem cursos fictícios:
// lista apenas o que já existe no sistema e o que está planejado no roteiro do ERSUS360 2.0.
import type { CSSProperties } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { School, FlaskConical, BookOpen, Ship } from "lucide-react";
import PageHeader from "../components/PageHeader";
import { api } from "../lib/api";
import { useMunicipioAtivo } from "../lib/municipio";

const TRILHAS_PLANEJADAS = [
  "Financiamento da APS e repasses do FNS",
  "Cadastro, CNES e composição das equipes",
  "Registro no e-SUS APS, transmissão e conferência da validação",
  "Indicadores: leitura, metas e erros frequentes",
  "Equipes ribeirinhas e fluviais (eSFR, eSFF e UBSF)",
];

const card: CSSProperties = {
  background: "#fff", border: "1px solid #e2e8f0", borderRadius: 10, padding: 18,
};

type Necessidade = { tema: string; acoes: number; equipes: string[]; categorias: string[] };

// Temas pedidos nas ações em aberto do Radar APS. Se o município não tiver o módulo, o quadro não aparece.
function NecessidadesDoRadar() {
  const { ibge } = useMunicipioAtivo();
  const q = useQuery<{ temas: Necessidade[] }>({ queryKey: ["radar-aps-capacitacao", ibge], retry: false,
    queryFn: () => api.get("/api/radar-aps/capacitacao").then(r => r.data) });
  if (!q.data) return null;
  return (
    <div style={card}>
      <h3 style={{ margin: "0 0 8px", fontSize: 15, color: "#0f172a" }}>Capacitações que o plano de ação pede</h3>
      {!q.data.temas.length ? <p style={{ margin: 0, fontSize: 13.5, color: "#5b6b80" }}>Nenhuma ação em aberto pede capacitação.</p> : (
        <ul style={{ margin: 0, padding: 0, listStyle: "none" }}>
          {q.data.temas.map(t => (
            <li key={t.tema} style={{ padding: "10px 0", borderTop: "1px solid #e2e8f0", fontSize: 13.5, color: "#334155" }}>
              <b>{t.tema}</b>
              <div>{t.acoes} {t.acoes === 1 ? "ação" : "ações"} em aberto. Equipes: {t.equipes.join(", ")}.</div>
              {t.categorias.length > 0 && <div style={{ color: "#5b6b80" }}>Para: {t.categorias.join("; ")}.</div>}
            </li>
          ))}
        </ul>
      )}
      <p style={{ margin: "10px 0 0", fontSize: 13.5 }}><Link to="/radar-aps?aba=plano">Abrir o plano de ação do Radar APS</Link></p>
    </div>
  );
}

export default function Academia() {
  return (
    <div>
      <PageHeader
        title="Academia ERSUS360"
        subtitle="Capacitação em gestão do SUS — módulo em construção"
        Icon={School}
        badges={[{ label: "Em construção", color: "yellow" }]}
      />
      <div style={{ padding: 24, display: "grid", gap: 16, maxWidth: 900 }}>
        <div style={card}>
          <h3 style={{ margin: "0 0 8px", fontSize: 15, color: "#0f172a" }}>Já disponível para treinamento</h3>
          <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9, fontSize: 13.5, color: "#334155" }}>
            <li>
              <FlaskConical size={13} style={{ verticalAlign: -2, marginRight: 6 }} />
              <Link to="/esus-pec-teste">e-SUS PEC de treinamento</Link> — versão de treinamento do Ministério da Saúde, só com dados fictícios.
            </li>
            <li>
              <BookOpen size={13} style={{ verticalAlign: -2, marginRight: 6 }} />
              <Link to="/matriz-normativa-aps">Matriz Normativa APS</Link> — composição e financiamento por tipo de equipe, com a norma de origem.
            </li>
          </ul>
        </div>

        <NecessidadesDoRadar />

        <div style={card}>
          <h3 style={{ margin: "0 0 8px", fontSize: 15, color: "#0f172a" }}>Trilhas planejadas</h3>
          <p style={{ margin: "0 0 8px", fontSize: 13, color: "#64748b" }}>
            Os cursos serão publicados aqui quando o conteúdo estiver pronto e conferido com as fontes oficiais.
          </p>
          <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.9, fontSize: 13.5, color: "#334155" }}>
            {TRILHAS_PLANEJADAS.map(t => (
              <li key={t}>
                {t.startsWith("Equipes ribeirinhas") && <Ship size={13} style={{ verticalAlign: -2, marginRight: 6 }} />}
                {t}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
