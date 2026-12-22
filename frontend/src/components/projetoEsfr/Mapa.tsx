// Mapa do projeto: marcar UBS e comunidades, desenhar percurso e área, importar do Google Earth ou GPS (KML, KMZ, GPX).
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import { Aviso, C, Cartao, botao, erroDe } from "../radarApsUi";
import { campo, rot, secundario } from "./Campos";
import { chaveNome, lerCoordenada, novaComunidade, pontoDe, semPonto, temPonto, type Dados, type Importado, type Par, type Ponto, type Projeto } from "./tipos";

type Modo = "ver" | "ponto" | "percurso" | "area";
const NOVA = "__nova", IGNORAR = "";
const COR = { ubs: "#b91c1c", apoio: "#c2410c", com: "#1d4ed8", rota: "#7c3aed", area: "#0f766e", mun: "#475569" };

export function Mapa({ d, setD, projeto, editar }: { d: Dados; setD: (f: (d: Dados) => Dados) => void; projeto: Projeto; editar: boolean }) {
  const caixa = useRef<HTMLDivElement>(null);
  const mapa = useRef<any>(null), camada = useRef<any>(null);
  const [modo, setModo] = useState<Modo>("ver");
  const [alvo, setAlvo] = useState("ubs");
  const [traco, setTraco] = useState<Par[]>([]);
  const [imp, setImp] = useState<{ nome: string; r: Importado; dest: string[]; linhas: boolean[]; area: number } | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const L = (window as any).L;

  const porPonto = (id: string, p: Ponto) => setD(x => id === "ubs" ? { ...x, equipe: { ...x.equipe, ponto: p } }
    : { ...x, comunidades: x.comunidades.map(c => c.id === id ? { ...c, ponto: p } : c) });
  const enquadrar = () => {
    const pts: Par[] = [d.equipe.ponto, ...d.comunidades.map(c => c.ponto)].filter(temPonto).map(p => [p.lat, p.lon]);
    const alvoPts = pts.length ? [...pts, ...d.percursos.flat(), ...d.area] : (projeto.contorno ?? []).flat();
    if (alvoPts.length > 1) mapa.current?.fitBounds(alvoPts, { padding: [40, 40], maxZoom: 14 });
    else if (alvoPts.length) mapa.current?.setView(alvoPts[0], 13);
  };
  const clique = useRef<(e: any) => void>(() => {});
  clique.current = e => {
    const { lat, lng } = e.latlng;
    if (modo === "ponto") { porPonto(alvo, pontoDe(lat, lng, "Marcado no mapa")); setModo("ver"); }
    else if (modo !== "ver") setTraco(t => [...t, [Number(lat.toFixed(6)), Number(lng.toFixed(6))]]);
  };

  useEffect(() => {
    if (!caixa.current || mapa.current || !L) return;
    const m = L.map(caixa.current, { center: [-7.2, -59.9], zoom: 7 });
    const rua = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', maxZoom: 19 }).addTo(m);
    const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { attribution: "Imagem © Esri, Maxar, Earthstar Geographics", maxZoom: 18 });
    L.control.layers({ "Mapa": rua, "Satélite": sat }, undefined, { collapsed: false }).addTo(m);
    L.control.scale({ imperial: false }).addTo(m);
    m.on("click", (e: any) => clique.current(e));
    camada.current = L.layerGroup().addTo(m);
    mapa.current = m;
    enquadrar();
    return () => { m.remove(); mapa.current = null; };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const g = camada.current;
    if (!g) return;
    g.clearLayers();
    const linha = { interactive: false };
    (projeto.contorno ?? []).forEach(p => L.polyline(p, { ...linha, color: COR.mun, weight: 2, dashArray: "6 5" }).addTo(g));
    const area = d.area.length > 2 ? d.area : projeto.cobertura.informada ? [] : projeto.cobertura.contorno;
    if (area.length > 2) L.polygon(area, { ...linha, color: COR.area, weight: 2, fillOpacity: .12 }).addTo(g);
    d.percursos.forEach(p => L.polyline(p, { ...linha, color: COR.rota, weight: 4 }).addTo(g));
    if (traco.length) {
      L.polyline(traco, { ...linha, color: modo === "area" ? COR.area : COR.rota, weight: 3, dashArray: "4 6" }).addTo(g);
      traco.forEach(p => L.circleMarker(p, { ...linha, radius: 4, color: "#111" }).addTo(g));
    }
    const sedes = new Set(d.apoios.map(a => a.sede));
    const marca = (id: string, p: Ponto, rotulo: string, nome: string, cor: string) => {
      if (!temPonto(p)) return;
      const icon = L.divIcon({ className: "", iconSize: [28, 28], iconAnchor: [14, 14], html: `<div style="background:${cor};color:#fff;border:2px solid #fff;border-radius:${id === "ubs" ? 6 : 14}px;width:28px;height:28px;box-sizing:border-box;display:flex;align-items:center;justify-content:center;font:700 ${id === "ubs" ? 10 : 12}px sans-serif;box-shadow:0 1px 4px rgba(0,0,0,.45)">${rotulo}</div>` });
      const dica = document.createElement("span");       // textContent: nome digitado nunca vira HTML
      dica.textContent = nome + (p.conferido ? "" : " (a conferir)");
      const m = L.marker([p.lat, p.lon], { icon, draggable: editar && modo === "ver", zIndexOffset: id === "ubs" ? 500 : 0 }).bindTooltip(dica).addTo(g);
      m.on("dragend", () => { const q = m.getLatLng(); porPonto(id, pontoDe(q.lat, q.lng, "Ajustado no mapa")); });
    };
    d.comunidades.forEach((c, i) => marca(c.id, c.ponto, String(i + 1), c.nome || "Sem nome", sedes.has(c.id) ? COR.apoio : COR.com));
    marca("ubs", d.equipe.ponto, "UBS", d.equipe.unidade || "UBS", COR.ubs);
    if (caixa.current) caixa.current.style.cursor = modo === "ver" ? "" : "crosshair";
  }, [d, traco, modo, projeto, editar]); // eslint-disable-line react-hooks/exhaustive-deps

  async function importar(f: File) {
    setMsg(null);
    try {
      const fd = new FormData();
      fd.append("arquivo", f);
      const r: Importado = (await api.post("/api/projeto-esfr/importar-mapa", fd, { headers: { "Content-Type": "multipart/form-data" } })).data;
      const usados = new Set<string>();
      const dest = r.pontos.map(p => {
        const k = chaveNome(p.nome);
        const achados = d.comunidades.filter(c => k && chaveNome(c.nome) === k);
        const id = /\bubs\b/i.test(p.nome) && !usados.has("ubs") ? "ubs" : achados.length === 1 && !usados.has(achados[0].id) ? achados[0].id : IGNORAR;
        if (id) usados.add(id);
        return id;
      });
      setImp({ nome: f.name, r, dest, linhas: r.linhas.map(() => true), area: r.areas.length ? 0 : -1 });
    } catch (e) { setMsg({ ok: false, t: erroDe(e) }); }
  }
  const repetidos = imp ? imp.dest.filter((x, i) => x && x !== NOVA && imp.dest.indexOf(x) !== i) : [];
  function aplicar() {
    if (!imp) return;
    const { r, dest, linhas, area, nome } = imp, origem = `Arquivo ${nome}`.slice(0, 200);
    setD(x => {
      let com = [...x.comunidades], ubs = x.equipe.ponto;
      r.pontos.forEach((p, i) => {
        const q = pontoDe(p.lat, p.lon, origem);
        if (dest[i] === "ubs") ubs = q;
        else if (dest[i] === NOVA) com.push({ ...novaComunidade(p.nome), ponto: q });
        else if (dest[i]) com = com.map(c => c.id === dest[i] ? { ...c, ponto: q } : c);
      });
      return { ...x, comunidades: com, equipe: { ...x.equipe, ponto: ubs }, percursos: [...x.percursos, ...r.linhas.filter((_, i) => linhas[i]).map(l => l.pontos)].slice(0, 30), area: area >= 0 ? r.areas[area].pontos : x.area };
    });
    const n = dest.filter(Boolean).length;
    setMsg({ ok: true, t: `${n} ${n === 1 ? "ponto aplicado" : "pontos aplicados"}. Confira cada um e salve o projeto.` });
    setImp(null);
  }
  const concluir = () => {
    if (modo === "percurso" && traco.length > 1) setD(x => ({ ...x, percursos: [...x.percursos, traco] }));
    if (modo === "area" && traco.length > 2) setD(x => ({ ...x, area: traco }));
    setTraco([]); setModo("ver");
  };
  const lugares: [string, string, Ponto][] = [["ubs", `UBS ${d.equipe.unidade.replace(/^UBS\s+/i, "")}`.trim(), d.equipe.ponto], ...d.comunidades.map((c, i) => [c.id, `${i + 1}. ${c.nome || "Sem nome"}`, c.ponto] as [string, string, Ponto])];

  return <div style={{ display: "grid", gap: 16, gridTemplateColumns: "minmax(0,1fr)" }}>
    {msg && <Aviso ok={msg.ok}>{msg.t}</Aviso>}
    {!L && <Aviso>O mapa não carregou. Verifique a internet e recarregue a página.</Aviso>}
    {editar && <Cartao><div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>
      {modo === "ver" ? <>
        <label style={{ ...rot, minWidth: 200 }}>Lugar<select style={campo} value={alvo} onChange={e => setAlvo(e.target.value)}>{lugares.map(([id, n, p]) => <option key={id} value={id}>{n}{temPonto(p) ? " ✓" : ""}</option>)}</select></label>
        <button type="button" style={botao} onClick={() => setModo("ponto")}>Marcar no mapa</button>
        <button type="button" style={secundario} onClick={() => setModo("percurso")}>Desenhar percurso</button>
        <button type="button" style={secundario} onClick={() => setModo("area")}>Desenhar área coberta</button>
        <label style={secundario}>Importar do Google Earth ou GPS<input type="file" accept=".kml,.kmz,.gpx" style={{ position: "absolute", width: 1, height: 1, opacity: 0 }} onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) importar(f); }} /></label>
        {d.percursos.length > 0 && <button type="button" style={secundario} onClick={() => setD(x => ({ ...x, percursos: x.percursos.slice(0, -1) }))}>Apagar último percurso</button>}
        {d.area.length > 0 && <button type="button" style={secundario} onClick={() => setD(x => ({ ...x, area: [] }))}>Voltar à área calculada</button>}
      </> : <>
        <span style={{ fontSize: 14, alignSelf: "center" }}>{modo === "ponto" ? `Clique no mapa onde fica: ${lugares.find(l => l[0] === alvo)?.[1]}` : `Clique no mapa para traçar ${modo === "area" ? "o contorno da área" : "o percurso"} (${traco.length} pontos)`}</span>
        {modo !== "ponto" && <><button type="button" style={botao} disabled={traco.length < (modo === "area" ? 3 : 2)} onClick={concluir}>Concluir</button>
          <button type="button" style={secundario} disabled={!traco.length} onClick={() => setTraco(t => t.slice(0, -1))}>Desfazer ponto</button></>}
        <button type="button" style={secundario} onClick={() => { setTraco([]); setModo("ver"); }}>Cancelar</button></>}
    </div></Cartao>}
    {imp && <Cartao titulo={`Associar o arquivo ${imp.nome}`}>
      <p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Diga a que lugar corresponde cada ponto do arquivo.</p>
      <div style={{ display: "grid", gap: 8, maxHeight: 320, overflowY: "auto" }}>{imp.r.pontos.map((p, i) => <label key={i} style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(0,1fr)", gap: 10, alignItems: "center", fontSize: 13.5 }}>
        <span>{p.nome || "Sem nome"} <span style={{ color: C.muted }}>({p.lat}, {p.lon})</span></span>
        <select style={campo} value={imp.dest[i]} onChange={e => setImp({ ...imp, dest: imp.dest.map((x, j) => j === i ? e.target.value : x) })}>
          <option value={IGNORAR}>Não usar</option><option value={NOVA}>Criar comunidade com este nome</option>{lugares.map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select></label>)}
        {imp.r.linhas.map((l, i) => <label key={`l${i}`} style={{ fontSize: 13.5 }}><input type="checkbox" checked={imp.linhas[i]} onChange={e => setImp({ ...imp, linhas: imp.linhas.map((x, j) => j === i ? e.target.checked : x) })} /> Percurso: {l.nome || "sem nome"}</label>)}
        {imp.r.areas.length > 0 && <label style={rot}>Área coberta<select style={campo} value={imp.area} onChange={e => setImp({ ...imp, area: Number(e.target.value) })}><option value={-1}>Não usar</option>{imp.r.areas.map((a, i) => <option key={i} value={i}>{a.nome || `Área ${i + 1}`}</option>)}</select></label>}</div>
      {repetidos.length > 0 && <Aviso>O mesmo lugar foi escolhido para mais de um ponto.</Aviso>}
      <div style={{ display: "flex", gap: 10, marginTop: 12 }}><button type="button" style={botao} disabled={repetidos.length > 0} onClick={aplicar}>Aplicar ao projeto</button><button type="button" style={secundario} onClick={() => setImp(null)}>Cancelar</button></div>
    </Cartao>}
    <div ref={caixa} style={{ height: "min(70vh, 620px)", borderRadius: 10, border: `1px solid ${C.borda}`, position: "relative", zIndex: 0 }} />
    <div style={{ display: "flex", gap: "6px 16px", flexWrap: "wrap", fontSize: 12.5, color: C.muted, alignItems: "center" }}>
      {[["UBS", COR.ubs], ["Com unidade de apoio", COR.apoio], ["Comunidade", COR.com], ["Percurso", COR.rota], [d.area.length > 2 ? "Área informada" : "Área calculada pelos pontos (ao salvar)", COR.area], ["Limite municipal, IBGE simplificado", COR.mun]].map(([n, c]) =>
        <span key={n} style={{ display: "inline-flex", gap: 6, alignItems: "center" }}><i style={{ width: 12, height: 12, borderRadius: 3, background: c }} />{n}</span>)}
      <button type="button" style={{ ...secundario, padding: "5px 10px" }} onClick={enquadrar}>Ver tudo</button></div>
    <Cartao titulo="Coordenadas">
      <p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Cole a posição do GPS, por exemplo: -7.123456, -60.123456 ou 7°07'24"S 60°07'24"O. Marque “conferido” depois que a equipe confirmar o local.</p>
      <div style={{ display: "grid", gap: 8 }}>{lugares.map(([id, n, p]) => <LinhaCoord key={id} nome={n} p={p} editar={editar} salvar={q => porPonto(id, q)} km={projeto.cobertura.distancias[id]} />)}</div>
    </Cartao>
  </div>;
}

function LinhaCoord({ nome, p, editar, salvar, km }: { nome: string; p: Ponto; editar: boolean; salvar: (p: Ponto) => void; km?: number }) {
  const atual = temPonto(p) ? `${p.lat}, ${p.lon}` : "";
  const [t, setT] = useState(atual);
  const [ruim, setRuim] = useState(false);
  useEffect(() => { setT(atual); setRuim(false); }, [atual]);
  function sair() {
    if (t.trim() === atual) return;
    if (!t.trim()) return salvar(semPonto());
    const c = lerCoordenada(t);
    setRuim(!c);
    if (c) salvar(pontoDe(c[0], c[1], "Informado pela equipe"));
  }
  return <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,190px),1fr))", gap: 10, alignItems: "center", borderTop: `1px solid ${C.borda}`, paddingTop: 8 }}>
    <strong style={{ fontSize: 13.5 }}>{nome}</strong>
    <div><input aria-label={`Coordenada de ${nome}`} style={{ ...campo, borderColor: ruim ? "#b91c1c" : "#c5d0dc" }} disabled={!editar} value={t} placeholder="latitude, longitude" onChange={e => setT(e.target.value)} onBlur={sair} />
      {ruim && <span role="alert" style={{ fontSize: 12.5, color: "#b91c1c" }}>Não entendi. Escreva a latitude e depois a longitude.</span>}</div>
    <span style={{ fontSize: 12.5, color: C.muted }}>{p.origem || "Sem coordenada"}{km != null ? ` · ${km.toLocaleString("pt-BR")} km da UBS em linha reta` : ""}</span>
    <label style={{ fontSize: 13.5 }}><input type="checkbox" disabled={!editar || !temPonto(p)} checked={p.conferido} onChange={e => salvar({ ...p, conferido: e.target.checked })} /> Conferido</label>
  </div>;
}
