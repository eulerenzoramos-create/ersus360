import React from "react";
import ReactDOM from "react-dom/client";
import "./styles/tokens.css";
import "./styles/tailwind.css";
import { instalarFetchAutenticado } from "./lib/sessao";

// Token em todas as chamadas fetch() diretas à API (além do cliente axios)
instalarFetchAutenticado();

// A página aberta não carrega o sistema: sem sessão, sem alertas e sem mandar o visitante para o login
const aberta = window.location.pathname.replace(/\/+$/, "") === "/publico/radar-aps";
const Tela = React.lazy(() => aberta ? import("./pages/RadarApsPublico") : import("./App"));

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <React.Suspense fallback={null}><Tela /></React.Suspense>
  </React.StrictMode>
);
