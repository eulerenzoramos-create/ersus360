// Passo a passo do mapa: como construir do zero, trazer do Google Maps, corrigir e conferir
import type { ReactNode } from "react";
import { C } from "../radarApsUi";

const Parte = ({ titulo, children }: { titulo: string; children: ReactNode }) => <section style={{ minWidth: 0 }}>
  <h3 style={{ margin: "0 0 6px", fontSize: 14.5, color: C.navy }}>{titulo}</h3>
  <ol style={{ margin: 0, paddingLeft: 20, display: "grid", gap: 5, fontSize: 13.5, lineHeight: 1.5 }}>{children}</ol></section>;

export function MapaAjuda({ aberto }: { aberto: boolean }) {
  return <details open={aberto} style={{ background: "#fff", border: `1px solid ${C.borda}`, borderRadius: 10, padding: "12px 16px" }}>
    <summary style={{ cursor: "pointer", fontWeight: 700, color: "#1757ac", fontSize: 14.5 }}>Como montar o mapa</summary>
    <div style={{ display: "grid", gap: "18px 28px", gridTemplateColumns: "repeat(auto-fit,minmax(min(100%,290px),1fr))", marginTop: 14 }}>
      <Parte titulo="Marcar direto na tela">
        <li>Clique em <b>Marcar vários lugares</b> e troque para <b>Satélite</b>, no canto do mapa, para enxergar casas e rio.</li>
        <li>Aproxime e clique onde fica a UBS. Escolha <b>UBS</b> e adicione.</li>
        <li>Clique em cada comunidade, escreva o nome e adicione. No fim, clique em <b>Terminar</b>.</li>
      </Parte>
      <Parte titulo="Trazer pontos do Google Maps">
        <li>No celular, toque e segure no lugar até aparecer o pino, depois <b>Compartilhar</b> e copie o link. No computador, clique com o botão direito no lugar e depois nos números para copiar.</li>
        <li>Aqui, clique em <b>Colar do Google Maps</b> e cole um lugar por linha, com o nome antes. Exemplo: <i>Comunidade Exemplo: -7.123456, -60.123456</i>.</li>
        <li>Diga a que comunidade corresponde cada ponto e aplique.</li>
      </Parte>
      <Parte titulo="Trazer um mapa pronto">
        <li>No Google My Maps, abra o menu do mapa e escolha <b>Exportar para KML/KMZ</b>. No Google Earth, exporte o projeto como KML. No GPS, salve em GPX.</li>
        <li>Aqui, clique em <b>Importar arquivo de mapa</b> e escolha o arquivo.</li>
      </Parte>
      <Parte titulo="Percurso e área coberta">
        <li><b>Desenhar percurso</b>: clique seguindo o rio ou a estrada, na ordem da viagem, e conclua.</li>
        <li><b>Desenhar área coberta</b>: contorne todas as comunidades. Sem desenho, o sistema calcula a área pelos pontos.</li>
      </Parte>
      <Parte titulo="Corrigir e apagar">
        <li>Ponto no lugar errado: arraste no mapa. Para tirar, clique nele e em <b>Apagar ponto</b>.</li>
        <li>Percurso ou área: em <b>Percursos e área</b>, clique em <b>Corrigir</b>. Arraste os pontos, clique em um deles para tirar ou no sinal <b>+</b> para criar outro no meio.</li>
        <li>Errou? <b>Desfazer</b> volta uma ação por vez. <b>Limpar o mapa</b> recomeça sem apagar o cadastro das comunidades.</li>
      </Parte>
      <Parte titulo="Conferir e salvar">
        <li>Marque <b>Conferido</b> em cada lugar só depois que a equipe confirmar a posição.</li>
        <li>Clique em <b>Salvar projeto</b>. Antes disso, nada fica gravado, e depois de trocar de aba não dá mais para desfazer.</li>
        <li>Não marque casa de paciente nem escreva nome de morador.</li>
      </Parte>
    </div></details>;
}
