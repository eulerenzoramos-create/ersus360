import React from "react";
import ReactDOM from "react-dom/client";
import "./styles/tokens.css";
import "./styles/tailwind.css";
import "./styles/cabecalho.css";
import App from "./App";
import { instalarFetchAutenticado } from "./lib/sessao";

// Token em todas as chamadas fetch() diretas à API (além do cliente axios)
instalarFetchAutenticado();

// A página aberta não monta o sistema: sem sessão, sem alertas e sem mandar o visitante para o login
const aberta = window.location.pathname.replace(/\/+$/, "") === "/publico/radar-aps";
const Publica = React.lazy(() => import("./pages/RadarApsPublico"));

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {aberta ? <React.Suspense fallback={null}><Publica /></React.Suspense> : <App />}
  </React.StrictMode>
);
