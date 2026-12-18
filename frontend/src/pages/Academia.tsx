// src/pages/Academia.tsx — Academia ERSUS360 (módulo em construção)
// Página de entrada do módulo Academia. Não exibe números nem cursos fictícios:
// lista apenas o que já existe no sistema e o que está planejado no roteiro do ERSUS360 2.0.
import type { CSSProperties } from "react";
import { Link } from "react-router-dom";
import { School, FlaskConical, BookOpen, Ship } from "lucide-react";
import PageHeader from "../components/PageHeader";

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
