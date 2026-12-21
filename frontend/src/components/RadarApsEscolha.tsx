// src/components/RadarApsEscolha.tsx — Radar APS: "Município analisado", escolhido livremente pela pessoa.
// Nenhum município vem marcado por padrão (nem o da sessão); a escolha fica no endereço (?mun=IBGE7) para poder ser compartilhada.
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { X } from "lucide-react";
import { api } from "../lib/api";
import { C, cartao, inteiro, linkBtn, n1 } from "./radarApsUi";

export type Foco = { ibge: string; nome: string; uf: string } | null;
type Achado = { ibge: string; nome: string; uf: string; indice: number | null; posicao: number | null };

/** Nome e estado do município escolhido (vem do próprio Radar: só dado público). */
export function useFoco(mun: string | null): Foco {
  const q = useQuery<{ ibge: string; nome: string; uf: string }>({ queryKey: ["radar-aps-foco", mun], enabled: !!mun, retry: false,
    staleTime: Infinity, queryFn: () => api.get(`/api/radar-aps/municipio/${mun}`).then(r => r.data) });
  return mun && q.data ? { ibge: q.data.ibge, nome: q.data.nome, uf: q.data.uf } : null;
}

export function EscolhaMunicipio({ foco, carregando, escolher }: { foco: Foco; carregando: boolean; escolher: (ibge: string | null) => void }) {
  const [termo, setTermo] = useState("");
  const [trocando, setTrocando] = useState(false);
  const t = termo.trim();
  const achados = useQuery<{ municipios: Achado[] }>({ queryKey: ["radar-aps-busca", t], enabled: t.length >= 3,
    queryFn: () => api.get("/api/radar-aps/nacional", { params: { busca: t } }).then(r => r.data) });
  const pegar = (i: string | null) => { escolher(i); setTermo(""); setTrocando(false); };
  const busca = !foco || trocando;

  return (
    <section aria-label="Município analisado" style={{ ...cartao, marginBottom: 16, display: "grid", gap: 8 }}>
      <div style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap" }}>
        <span style={{ fontSize: 13, color: C.muted }}>Município analisado</span>
        {foco && <>
          <b style={{ fontSize: 16, color: C.navy }}>{foco.nome}/{foco.uf}</b>
          {!trocando && <button style={linkBtn} onClick={() => setTrocando(true)}>Trocar</button>}
          <button style={{ ...linkBtn, display: "inline-flex", alignItems: "center", gap: 2 }} onClick={() => pegar(null)}>
            <X size={14} /> Limpar</button>
        </>}
        {!foco && carregando && <span style={{ color: C.muted }}>Carregando…</span>}
        {!foco && !carregando && <span style={{ fontSize: 13.5 }}>Nenhum escolhido: o ranking mostra todos os municípios sem destaque.</span>}
      </div>
      {busca && <>
        <input value={termo} onChange={e => setTermo(e.target.value)} aria-label="Buscar município pelo nome" autoFocus={trocando}
          placeholder="Digite o nome de qualquer município (ao menos 3 letras)"
          style={{ padding: "9px 10px", border: `1px solid ${C.borda}`, borderRadius: 8, fontSize: 14, maxWidth: 460 }} />
        {t.length >= 3 && <div style={{ fontSize: 13.5 }}>
          {achados.isLoading ? <span style={{ color: C.muted }}>Buscando…</span>
            : achados.data?.municipios.length ? <ul style={{ margin: 0, paddingLeft: 18, lineHeight: 1.8 }}>
              {achados.data.municipios.slice(0, 12).map(m => <li key={m.ibge}>
                <button style={linkBtn} onClick={() => pegar(m.ibge)}>{m.nome}/{m.uf}</button>
                <span style={{ color: C.muted }}> · índice {n1(m.indice)}{m.posicao ? ` · ${inteiro(m.posicao)}º` : ""}</span></li>)}</ul>
            : <span style={{ color: C.muted }}>Nenhum município encontrado entre os estados já coletados pelo Radar.</span>}
        </div>}
      </>}
    </section>
  );
}
