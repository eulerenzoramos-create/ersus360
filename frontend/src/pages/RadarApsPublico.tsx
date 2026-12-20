// src/pages/RadarApsPublico.tsx — Radar APS aberto, sem login (/publico/radar-aps)
// Só dado agregado que o SIAPS e o IBGE já publicam. Não usa sessão, não pede nem guarda dado de quem visita.
import { useEffect } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Comparacao } from "../components/RadarApsComparacao";

const qc = new QueryClient({ defaultOptions: { queries: { staleTime: 10 * 60_000, refetchOnWindowFocus: false, retry: 1 } } });

export default function RadarApsPublico() {
  useEffect(() => { document.title = "Radar APS | ERSUS 360"; }, []);
  return (
    <div style={{ minHeight: "100vh", background: "#f1f5f9", color: "#191919" }}>
      <header style={{ background: "#0f2a4a", color: "#fff" }}>
        <div style={{ maxWidth: 1320, margin: "0 auto", padding: "20px 24px", display: "flex", gap: 16, flexWrap: "wrap", alignItems: "center", justifyContent: "space-between" }}>
          <div><div style={{ fontSize: 13 }}>ERSUS 360</div>
            <h1 style={{ margin: "2px 0 0", fontSize: 24 }}>Radar APS</h1>
            <p style={{ margin: "4px 0 0", fontSize: 14, color: "#d6e2f0" }}>Resultados da Atenção Primária por município</p></div>
          <a href="/" style={{ color: "#fff", fontSize: 14 }}>Entrar no sistema</a>
        </div>
      </header>
      <main style={{ maxWidth: 1320, margin: "0 auto", padding: 24 }}>
        <QueryClientProvider client={qc}><Comparacao /></QueryClientProvider>
        <p style={{ fontSize: 12.5, color: "#5b6b80", marginTop: 20 }}>
          Página com dados agregados por município, sem informação de paciente ou profissional. Não é um serviço do Ministério da Saúde.</p>
      </main>
    </div>
  );
}
