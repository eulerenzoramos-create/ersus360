// Mapa do projeto: construir do zero, marcar, corrigir, apagar e desfazer; pontos do Google Maps e arquivos KML, KMZ e GPX.
import { useEffect, useRef, useState } from "react";
import { api } from "../../lib/api";
import { Aviso, C, Cartao, botao, erroDe } from "../radarApsUi";
import { campo, perigo, rot, secundario } from "./Campos";
import { lerLista, lerPosicao } from "./googleMaps";
import { MapaAjuda } from "./MapaAjuda";
import { chaveNome, novaComunidade, pontoDe, semPonto, temPonto, type Dados, type Importado, type Par, type Ponto, type Projeto } from "./tipos";

type Modo = "ver" | "ponto" | "varios" | "percurso" | "area";
type Importacao = { nome: string; origens: string[]; r: Importado; dest: string[]; linhas: boolean[]; area: number };
const NOVA = "__nova", IGNORAR = "";
const MAX_VERTICES = 200;        // acima disso (trilha de GPS) não dá para corrigir ponto a ponto
const COR = { ubs: "#b91c1c", apoio: "#c2410c", com: "#1d4ed8", rota: "#7c3aed", area: "#0f766e", mun: "#475569" };

export function Mapa({ d, setD: gravar, projeto, editar }: { d: Dados; setD: (f: (d: Dados) => Dados) => void; projeto: Projeto; editar: boolean }) {
  const caixa = useRef<HTMLDivElement>(null), barra = useRef<HTMLDivElement>(null);
  const mapa = useRef<any>(null), camada = useRef<any>(null);
  const [modo, setModo] = useState<Modo>("ver");
  const [alvo, setAlvo] = useState("ubs");
  const [traco, setTracoCru] = useState<Par[]>([]);
  const [antes, setAntes] = useState<Par[][]>([]);              // versões anteriores do traço em desenho
  const [indice, setIndice] = useState<number | null>(null);    // percurso em correção; null = novo
  const [pend, setPend] = useState<Par | null>(null);           // clique à espera do nome do lugar
  const [novo, setNovo] = useState({ tipo: "com", nome: "" });
  const [colar, setColar] = useState<string | null>(null);
  const [lendo, setLendo] = useState(false);
  const [hist, setHist] = useState<{ ant: Dados[]; prox: Dados[] }>({ ant: [], prox: [] });
  const [vazio] = useState(!temPonto(d.equipe.ponto) && !d.comunidades.some(c => temPonto(c.ponto)));
  const [imp, setImp] = useState<Importacao | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [zoom, setZoom] = useState(0);
  const L = (window as any).L;

  const atual = useRef(d);
  atual.current = d;
  const setD = (f: (d: Dados) => Dados) => { const era = atual.current; setHist(h => ({ ant: [...h.ant.slice(-49), era], prox: [] })); gravar(f); };
  const desfazer = () => { const v = hist.ant[hist.ant.length - 1]; if (!v) return; setHist({ ant: hist.ant.slice(0, -1), prox: [...hist.prox, d] }); gravar(() => v); setMsg(null); };
  const refazer = () => { const v = hist.prox[hist.prox.length - 1]; if (!v) return; setHist({ ant: [...hist.ant, d], prox: hist.prox.slice(0, -1) }); gravar(() => v); };
  const setTraco = (t: Par[]) => { setAntes(a => [...a, traco]); setTracoCru(t); };
  const voltarTraco = () => { if (antes.length) { setTracoCru(antes[antes.length - 1]); setAntes(antes.slice(0, -1)); } };
  const iniciar = (m: Modo, t: Par[] = [], i: number | null = null) => { setMsg(null); setTracoCru(t); setAntes([]); setIndice(i); setPend(null); setModo(m); };
  const parar = () => { setTracoCru([]); setAntes([]); setIndice(null); setPend(null); setModo("ver"); };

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
    if (modo === "varios") { setPend([lat, lng]); return; }
    if (modo === "ponto") { porPonto(alvo, pontoDe(lat, lng, "Marcado no mapa")); setModo("ver"); }
    else if (modo !== "ver") setTraco([...traco, [Number(lat.toFixed(6)), Number(lng.toFixed(6))]]);
  };

  useEffect(() => {
    if (!caixa.current || mapa.current || !L) return;
    const m = L.map(caixa.current, { center: [-7.2, -59.9], zoom: 7 });
    const rua = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", { attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', maxZoom: 19 }).addTo(m);
    const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", { attribution: "Imagem © Esri, Maxar, Earthstar Geographics", maxZoom: 18 });
    L.control.layers({ "Mapa": rua, "Satélite": sat }, undefined, { collapsed: false }).addTo(m);
    L.control.scale({ imperial: false }).addTo(m);
    m.on("click", (e: any) => clique.current(e));
    m.on("zoomend", () => setZoom(m.getZoom()));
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
    const area = modo === "area" ? [] : d.area.length > 2 ? d.area : projeto.cobertura.informada ? [] : projeto.cobertura.contorno;
    if (area.length > 2) L.polygon(area, { ...linha, color: COR.area, weight: 2, fillOpacity: .12 }).addTo(g);
    d.percursos.forEach((p, i) => (modo !== "percurso" || i !== indice) && L.polyline(p, { ...linha, color: COR.rota, weight: 4 }).addTo(g));
    if (traco.length) {
      const fecha = modo === "area" && traco.length > 2, cor = modo === "area" ? COR.area : COR.rota;
      (fecha ? L.polygon : L.polyline)(traco, { ...linha, color: cor, weight: 3, dashArray: "4 6", fillOpacity: .1 }).addTo(g);
      const alca = (p: Par, html: string, titulo: string, opcoes = {}) => L.marker(p, { ...opcoes, title: titulo, zIndexOffset: 900, icon: L.divIcon({ className: "", iconSize: [26, 26], iconAnchor: [13, 13], html: `<div style="width:26px;height:26px;display:flex;align-items:center;justify-content:center">${html}</div>` }) }).addTo(g);
      traco.forEach((p, i) => {
        const m = alca(p, `<div style="width:14px;height:14px;border-radius:7px;background:#fff;border:3px solid ${cor};box-sizing:border-box"></div>`, "Arraste para corrigir ou clique para tirar", { draggable: true });
        m.on("dragend", () => { const q = m.getLatLng(); setTraco(traco.map((x, j) => j === i ? [Number(q.lat.toFixed(6)), Number(q.lng.toFixed(6))] as Par : x)); });
        m.on("click", () => setTraco(traco.filter((_, j) => j !== i)));
        const s = traco[i + 1] ?? (fecha ? traco[0] : null);
        // o + só aparece onde há espaço para tocar nele
        const mp = mapa.current;
        if (s && mp && mp.latLngToContainerPoint(p).distanceTo(mp.latLngToContainerPoint(s)) > 60)
          alca([(p[0] + s[0]) / 2, (p[1] + s[1]) / 2], `<div style="width:16px;height:16px;border-radius:8px;background:${cor};color:#fff;font:700 13px/15px sans-serif;text-align:center;opacity:.75">+</div>`, "Criar um ponto aqui")
            .on("click", () => setTraco([...traco.slice(0, i + 1), [Number(((p[0] + s[0]) / 2).toFixed(6)), Number(((p[1] + s[1]) / 2).toFixed(6))], ...traco.slice(i + 1)]));
      });
    }
    if (pend) L.circleMarker(pend, { ...linha, radius: 9, color: "#111", weight: 3, fillColor: "#facc15", fillOpacity: 1 }).addTo(g);
    const sedes = new Set(d.apoios.map(a => a.sede));
    const marca = (id: string, p: Ponto, rotulo: string, nome: string, cor: string) => {
      if (!temPonto(p)) return;
      const icon = L.divIcon({ className: "", iconSize: [28, 28], iconAnchor: [14, 14], html: `<div style="background:${cor};color:#fff;border:${id === alvo && modo === "ver" ? "3px solid #facc15" : "2px solid #fff"};border-radius:${id === "ubs" ? 6 : 14}px;width:28px;height:28px;box-sizing:border-box;display:flex;align-items:center;justify-content:center;font:700 ${id === "ubs" ? 10 : 12}px sans-serif;box-shadow:0 1px 4px rgba(0,0,0,.45)">${rotulo}</div>` });
      const dica = document.createElement("span");       // textContent: nome digitado nunca vira HTML
      dica.textContent = nome + (p.conferido ? "" : " (a conferir)");
      const m = L.marker([p.lat, p.lon], { icon, draggable: editar && modo === "ver", zIndexOffset: id === "ubs" ? 500 : 0 }).bindTooltip(dica).addTo(g);
      m.on("click", (e: any) => { if (modo === "ver") setAlvo(id); else if (modo !== "varios") clique.current({ latlng: L.latLng(p.lat, p.lon) }); else clique.current(e); });
      m.on("dragend", () => { const q = m.getLatLng(); setAlvo(id); porPonto(id, pontoDe(q.lat, q.lng, "Ajustado no mapa")); });
    };
    d.comunidades.forEach((c, i) => marca(c.id, c.ponto, String(i + 1), c.nome || "Sem nome", sedes.has(c.id) ? COR.apoio : COR.com));
    marca("ubs", d.equipe.ponto, "UBS", d.equipe.unidade || "UBS", COR.ubs);
    if (caixa.current) caixa.current.style.cursor = modo === "ver" ? "" : "crosshair";
  }, [d, traco, modo, projeto, editar, indice, alvo, pend, zoom]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if (!editar || /^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement)?.tagName)) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); if (modo === "percurso" || modo === "area") voltarTraco(); else if (e.shiftKey) refazer(); else desfazer(); }
    };
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  });

  function associar(nome: string, r: Importado, origens: string[]) {
    const usados = new Set<string>();
    const dest = r.pontos.map(p => {
      const k = chaveNome(p.nome);
      const achados = d.comunidades.filter(c => k && chaveNome(c.nome) === k);
      const id = /\bubs\b/i.test(p.nome) && !usados.has("ubs") ? "ubs" : achados.length === 1 && !usados.has(achados[0].id) ? achados[0].id
        : p.nome && !achados.length && !d.comunidades.length ? NOVA : IGNORAR;       // projeto sem comunidades: o arquivo cria todas
      if (id && id !== NOVA) usados.add(id);
      return id;
    });
    setImp({ nome, origens, r, dest, linhas: r.linhas.map(() => true), area: r.areas.length ? 0 : -1 });
  }
  async function lerColado() {
    if (!colar?.trim()) return;
    setMsg(null); setLendo(true);
    try {
      const l = await lerLista(colar);
      const centro = l.pontos.filter(p => p.centro).length;
      const avisos = [l.falhas.length && `Não encontrei a posição de: ${l.falhas.join("; ")}.`, centro && `${centro === 1 ? "Um link traz" : `${centro} links trazem`} só o centro da tela, não o lugar marcado. Confira no mapa.`].filter(Boolean);
      if (avisos.length) setMsg({ ok: false, t: avisos.join(" ") });
      if (l.pontos.length) { associar("Google Maps", { pontos: l.pontos.map(p => ({ nome: p.nome, lat: p.p[0], lon: p.p[1] })), linhas: [], areas: [] }, l.pontos.map(p => p.origem)); setColar(null); }
    } finally { setLendo(false); }
  }
  function adicionar() {
    if (!pend) return;
    const q = pontoDe(pend[0], pend[1], "Marcado no mapa"), nome = novo.nome.trim();
    if (novo.tipo === "ubs") setD(x => ({ ...x, equipe: { ...x.equipe, ponto: q, unidade: x.equipe.unidade || nome } }));
    else {
      const igual = d.comunidades.filter(c => c.nome.trim().toLowerCase() === nome.toLowerCase());
      if (igual.length) porPonto(igual[0].id, q);
      else setD(x => ({ ...x, comunidades: [...x.comunidades, { ...novaComunidade(nome), ponto: q }] }));
    }
    setPend(null); setNovo({ tipo: "com", nome: "" });
  }
  function limpar() {
    if (!window.confirm("Tirar do mapa todos os pontos, percursos e a área desenhada? O cadastro das comunidades continua.")) return;
    setD(x => ({ ...x, percursos: [], area: [], equipe: { ...x.equipe, ponto: semPonto() }, comunidades: x.comunidades.map(c => ({ ...c, ponto: semPonto() })) }));
    setMsg({ ok: true, t: "Mapa limpo. Para voltar atrás, clique em Desfazer." });
  }

  async function importar(f: File) {
    setMsg(null);
    try {
      const fd = new FormData();
      fd.append("arquivo", f);
      const r: Importado = (await api.post("/api/projeto-esfr/importar-mapa", fd, { headers: { "Content-Type": "multipart/form-data" } })).data;
      associar(f.name, r, r.pontos.map(() => `Arquivo ${f.name}`.slice(0, 200)));
    } catch (e) { setMsg({ ok: false, t: erroDe(e) }); }
  }
  const repetidos = imp ? imp.dest.filter((x, i) => x && x !== NOVA && imp.dest.indexOf(x) !== i) : [];
  function aplicar() {
    if (!imp) return;
    const { r, dest, linhas, area, origens } = imp;
    setD(x => {
      let com = [...x.comunidades], ubs = x.equipe.ponto;
      r.pontos.forEach((p, i) => {
        const q = pontoDe(p.lat, p.lon, origens[i]);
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
    if (modo === "percurso" && traco.length > 1) setD(x => ({ ...x, percursos: indice == null ? [...x.percursos, traco] : x.percursos.map((p, i) => i === indice ? traco : p) }));
    if (modo === "area" && traco.length > 2) setD(x => ({ ...x, area: traco }));
    parar();
  };
  const km = (t: Par[]) => t.slice(1).reduce((s, p, i) => s + (L ? L.latLng(t[i]).distanceTo(p) : 0), 0) / 1000;
  const calculada = d.area.length > 2 || projeto.cobertura.informada ? [] : projeto.cobertura.contorno;
  const noMapa = lugares().find(l => l[0] === alvo);
  const temAlgo = temPonto(d.equipe.ponto) || d.comunidades.some(c => temPonto(c.ponto)) || d.percursos.length > 0 || d.area.length > 0;
  function lugares(): [string, string, Ponto][] { return [["ubs", `UBS ${d.equipe.unidade.replace(/^UBS\s+/i, "")}`.trim(), d.equipe.ponto], ...d.comunidades.map((c, i) => [c.id, `${i + 1}. ${c.nome || "Sem nome"}`, c.ponto] as [string, string, Ponto])]; }

  return <div style={{ display: "grid", gap: 16, gridTemplateColumns: "minmax(0,1fr)" }}>
    {!L && <Aviso>O mapa não carregou. Verifique a internet e recarregue a página.</Aviso>}
    <MapaAjuda aberto={vazio} />
    {editar && <div ref={barra} style={{ scrollMarginTop: "clamp(64px, 130px - 5vw, 112px)" }}><Cartao><div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>
      {modo === "ver" ? <>
        <label style={{ ...rot, minWidth: 200 }}>Lugar<select style={campo} value={alvo} onChange={e => setAlvo(e.target.value)}>{lugares().map(([id, n, p]) => <option key={id} value={id}>{n}{temPonto(p) ? " ✓" : ""}</option>)}</select></label>
        <button type="button" style={botao} onClick={() => iniciar("ponto")}>{noMapa && temPonto(noMapa[2]) ? "Marcar em outro lugar" : "Marcar no mapa"}</button>
        {noMapa && temPonto(noMapa[2]) && <button type="button" style={perigo} onClick={() => porPonto(alvo, semPonto())}>Apagar ponto</button>}
        <button type="button" style={secundario} onClick={() => iniciar("varios")}>Marcar vários lugares</button>
        <button type="button" style={secundario} disabled={d.percursos.length >= 30} onClick={() => iniciar("percurso")}>Desenhar percurso</button>
        <button type="button" style={secundario} onClick={() => iniciar("area")}>Desenhar área coberta</button>
        <button type="button" style={secundario} onClick={() => setColar(colar ?? "")}>Colar do Google Maps</button>
        <label style={secundario}>Importar arquivo de mapa<input type="file" accept=".kml,.kmz,.gpx" style={{ position: "absolute", width: 1, height: 1, opacity: 0 }} onChange={e => { const f = e.target.files?.[0]; e.target.value = ""; if (f) importar(f); }} /></label>
        <button type="button" style={secundario} disabled={!hist.ant.length} onClick={desfazer}>Desfazer</button>
        <button type="button" style={secundario} disabled={!hist.prox.length} onClick={refazer}>Refazer</button>
        {temAlgo && <button type="button" style={perigo} onClick={limpar}>Limpar o mapa</button>}
      </> : modo === "varios" ? (pend ? <form onSubmit={e => { e.preventDefault(); adicionar(); }} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>
        <label style={rot}>O que fica aqui<select style={campo} value={novo.tipo} onChange={e => setNovo({ ...novo, tipo: e.target.value })}><option value="com">Comunidade</option><option value="ubs">UBS</option></select></label>
        <label style={{ ...rot, minWidth: 200 }}>Nome<input autoFocus list="nomes-comunidades" maxLength={200} style={campo} value={novo.nome} onChange={e => setNovo({ ...novo, nome: e.target.value })} /></label>
        <datalist id="nomes-comunidades">{novo.tipo === "com" && d.comunidades.filter(c => c.nome && !temPonto(c.ponto)).map(c => <option key={c.id} value={c.nome} />)}</datalist>
        <button style={botao} disabled={(novo.tipo === "com" || !d.equipe.unidade) && !novo.nome.trim()}>Adicionar</button>
        <button type="button" style={secundario} onClick={() => setPend(null)}>Cancelar este</button></form>
        : <><span style={{ fontSize: 14, alignSelf: "center" }}>Clique no mapa onde fica cada lugar.</span>
          <button type="button" style={botao} onClick={parar}>Terminar</button><button type="button" style={secundario} disabled={!hist.ant.length} onClick={desfazer}>Desfazer</button></>)
      : <>
        <span style={{ fontSize: 14, alignSelf: "center" }}>{modo === "ponto" ? `Clique no mapa onde fica: ${lugares().find(l => l[0] === alvo)?.[1]}` : `Clique no mapa para traçar ${modo === "area" ? "o contorno da área" : "o percurso"} (${traco.length} pontos)`}</span>
        {modo !== "ponto" && <><button type="button" style={botao} disabled={traco.length < (modo === "area" ? 3 : 2)} onClick={concluir}>Concluir</button>
          <button type="button" style={secundario} disabled={!antes.length} onClick={voltarTraco}>Desfazer</button></>}
        <button type="button" style={secundario} onClick={parar}>Cancelar</button></>}
    </div></Cartao></div>}
    {msg && <Aviso ok={msg.ok}>{msg.t}</Aviso>}
    {editar && colar != null && !imp && <Cartao titulo="Colar do Google Maps">
      <label style={rot}>Um lugar por linha, com o nome antes. Aceita link do Google Maps, localização do WhatsApp ou números.
        <textarea rows={6} maxLength={20000} style={{ ...campo, resize: "vertical", lineHeight: 1.5 }} value={colar} placeholder={"Comunidade Exemplo: -7.123456, -60.123456"} onChange={e => setColar(e.target.value)} /></label>
      <div style={{ display: "flex", gap: 10, marginTop: 12 }}><button type="button" style={botao} disabled={!colar.trim() || lendo} onClick={lerColado}>{lendo ? "Lendo…" : "Ler os lugares"}</button><button type="button" style={secundario} onClick={() => setColar(null)}>Cancelar</button></div></Cartao>}
    {imp && <Cartao titulo={imp.nome === "Google Maps" ? "Associar os pontos do Google Maps" : `Associar o arquivo ${imp.nome}`}>
      <p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Diga a que lugar corresponde cada ponto.</p>
      <div style={{ display: "grid", gap: 8, maxHeight: 320, overflowY: "auto" }}>{imp.r.pontos.map((p, i) => <label key={i} style={{ display: "grid", gridTemplateColumns: "minmax(0,1fr) minmax(0,1fr)", gap: 10, alignItems: "center", fontSize: 13.5 }}>
        <span>{p.nome || "Sem nome"} <span style={{ color: C.muted }}>({p.lat}, {p.lon})</span></span>
        <select style={campo} value={imp.dest[i]} onChange={e => setImp({ ...imp, dest: imp.dest.map((x, j) => j === i ? e.target.value : x) })}>
          <option value={IGNORAR}>Não usar</option><option value={NOVA}>Criar comunidade com este nome</option>{lugares().map(([id, n]) => <option key={id} value={id}>{n}</option>)}</select></label>)}
        {imp.r.linhas.map((l, i) => <label key={`l${i}`} style={{ fontSize: 13.5 }}><input type="checkbox" checked={imp.linhas[i]} onChange={e => setImp({ ...imp, linhas: imp.linhas.map((x, j) => j === i ? e.target.checked : x) })} /> Percurso: {l.nome || "sem nome"}</label>)}
        {imp.r.areas.length > 0 && <label style={rot}>Área coberta<select style={campo} value={imp.area} onChange={e => setImp({ ...imp, area: Number(e.target.value) })}><option value={-1}>Não usar</option>{imp.r.areas.map((a, i) => <option key={i} value={i}>{a.nome || `Área ${i + 1}`}</option>)}</select></label>}</div>
      {imp.r.pontos.length > 0 && imp.dest.includes(IGNORAR) && <p style={{ margin: "10px 0 0", fontSize: 13.5, color: "#92400e" }}>Pontos marcados como “Não usar”: {imp.dest.filter(x => !x).length} de {imp.dest.length}. Escolha o lugar ou crie a comunidade.</p>}
      {repetidos.length > 0 && <Aviso>O mesmo lugar foi escolhido para mais de um ponto.</Aviso>}
      <div style={{ display: "flex", gap: 10, marginTop: 12 }}><button type="button" style={botao} disabled={repetidos.length > 0} onClick={aplicar}>Aplicar ao projeto</button><button type="button" style={secundario} onClick={() => setImp(null)}>Cancelar</button></div>
    </Cartao>}
    <div ref={caixa} style={{ height: "min(70vh, 620px)", borderRadius: 10, border: `1px solid ${C.borda}`, position: "relative", zIndex: 0 }} />
    <div style={{ display: "flex", gap: "6px 16px", flexWrap: "wrap", fontSize: 12.5, color: C.muted, alignItems: "center" }}>
      {[["UBS", COR.ubs], ["Com unidade de apoio", COR.apoio], ["Comunidade", COR.com], ["Percurso", COR.rota], [d.area.length > 2 ? "Área informada" : "Área calculada pelos pontos (ao salvar)", COR.area], ["Limite municipal, IBGE simplificado", COR.mun]].map(([n, c]) =>
        <span key={n} style={{ display: "inline-flex", gap: 6, alignItems: "center" }}><i style={{ width: 12, height: 12, borderRadius: 3, background: c }} />{n}</span>)}
      <button type="button" style={{ ...secundario, padding: "5px 10px" }} onClick={enquadrar}>Ver tudo</button></div>
    {(d.percursos.length > 0 || d.area.length > 2 || calculada.length > 2) && <Cartao titulo="Percursos e área"><div style={{ display: "grid", gap: 8 }}>
      {[...d.percursos.map((t, i) => ({ k: `p${i}`, nome: `Percurso ${i + 1}`, nota: `${km(t).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} km`, t, corrigir: () => iniciar("percurso", t, i), apagar: () => setD(x => ({ ...x, percursos: x.percursos.filter((_, j) => j !== i) })) as void })),
        ...(d.area.length > 2 ? [{ k: "area", nome: "Área coberta", nota: "Desenhada ou importada", t: d.area, corrigir: () => iniciar("area", d.area), apagar: () => setD(x => ({ ...x, area: [] })) as void }]
          : calculada.length > 2 ? [{ k: "calc", nome: "Área coberta", nota: "Calculada pelos pontos salvos", t: calculada, corrigir: () => iniciar("area", calculada), apagar: null }] : [])].map(x =>
        <div key={x.k} style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "center", borderTop: `1px solid ${C.borda}`, paddingTop: 8, fontSize: 13.5 }}>
          <strong>{x.nome}</strong><span style={{ color: C.muted, flex: 1, minWidth: 140 }}>{x.nota}{x.t.length > MAX_VERTICES ? ` · trilha com ${x.t.length} pontos: para mudar, apague e desenhe` : ""}</span>
          {editar && x.t.length <= MAX_VERTICES && <button type="button" style={secundario} disabled={modo !== "ver"} onClick={() => { x.corrigir(); barra.current?.scrollIntoView({ block: "start" }); mapa.current?.fitBounds(x.t, { padding: [40, 40] }); }}>Corrigir</button>}
          {editar && x.apagar && <button type="button" style={perigo} disabled={modo !== "ver"} onClick={x.apagar}>Apagar</button>}</div>)}</div></Cartao>}
    <Cartao titulo="Coordenadas">
      <p style={{ margin: "0 0 10px", fontSize: 13.5, color: C.muted }}>Cole a posição do GPS ou o link do Google Maps, por exemplo: -7.123456, -60.123456 ou 7°07'24"S 60°07'24"O. Marque “conferido” depois que a equipe confirmar o local.</p>
      <div style={{ display: "grid", gap: 8 }}>{lugares().map(([id, n, p]) => <LinhaCoord key={id} nome={n} p={p} editar={editar} salvar={q => porPonto(id, q)} km={projeto.cobertura.distancias[id]} />)}</div>
    </Cartao>
  </div>;
}

function LinhaCoord({ nome, p, editar, salvar, km }: { nome: string; p: Ponto; editar: boolean; salvar: (p: Ponto) => void; km?: number }) {
  const atual = temPonto(p) ? `${p.lat}, ${p.lon}` : "";
  const [t, setT] = useState(atual);
  const [ruim, setRuim] = useState(false);
  useEffect(() => { setT(atual); setRuim(false); }, [atual]);
  async function sair() {
    if (t.trim() === atual) return;
    if (!t.trim()) return salvar(semPonto());
    const c = await lerPosicao(t).catch(() => null);
    setRuim(!c);
    if (c) salvar(pontoDe(c.p[0], c.p[1], c.origem));
  }
  return <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,190px),1fr))", gap: 10, alignItems: "center", borderTop: `1px solid ${C.borda}`, paddingTop: 8 }}>
    <strong style={{ fontSize: 13.5 }}>{nome}</strong>
    <div><input aria-label={`Coordenada de ${nome}`} style={{ ...campo, borderColor: ruim ? "#b91c1c" : "#c5d0dc" }} disabled={!editar} value={t} placeholder="latitude, longitude" onChange={e => setT(e.target.value)} onBlur={sair} />
      {ruim && <span role="alert" style={{ fontSize: 12.5, color: "#b91c1c" }}>Não encontrei a posição. Escreva a latitude e depois a longitude.</span>}</div>
    <span style={{ fontSize: 12.5, color: C.muted }}>{p.origem || "Sem coordenada"}{km != null ? ` · ${km.toLocaleString("pt-BR")} km da UBS em linha reta` : ""}</span>
    <label style={{ fontSize: 13.5 }}><input type="checkbox" disabled={!editar || !temPonto(p)} checked={p.conferido} onChange={e => salvar({ ...p, conferido: e.target.checked })} /> Conferido</label>
  </div>;
}
