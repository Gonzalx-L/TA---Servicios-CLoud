import { useEffect, useRef, useState } from "react";
import { MAXIMO_BYTES, aBase64, consultar } from "./api.js";
import { useGrabadora } from "./useGrabadora.js";

const COMANDOS = {
  pregunta: "Escribe tu pregunta…",
  resumen: "Tema a resumir…",
  glosario: "Tema del glosario…",
  quiz: "Tema del quiz…",
  tono: "Texto a analizar…",
  temas: "Pulsa Enviar para ver los temas",
};

const SALUDO = { id: 0, texto: "Hola. Elige un comando, escribe o graba tu consulta." };

export default function App() {
  const [mensajes, setMensajes] = useState([SALUDO]);
  const [comando, setComando] = useState("pregunta");
  const [texto, setTexto] = useState("");
  const [ocupado, setOcupado] = useState(false);
  const siguienteId = useRef(1);
  const final = useRef(null);
  // La grabadora termina más tarde: la referencia le da el comando elegido en ese momento.
  const comandoActual = useRef(comando);
  comandoActual.current = comando;

  // Con llaves: si el efecto devolviera algo, React intentaría ejecutarlo como limpieza.
  useEffect(() => {
    final.current?.scrollIntoView({ block: "end" });
  }, [mensajes]);

  function agregar(contenido, clase = "") {
    const id = siguienteId.current++;
    setMensajes((previos) => [...previos, { id, texto: contenido, clase }]);
    return id;
  }

  async function procesar(datos, etiqueta) {
    setOcupado(true);
    const mio = agregar(etiqueta, "yo");
    try {
      const respuesta = await consultar(datos);
      if (respuesta.transcripcion) {
        setMensajes((previos) =>
          previos.map((m) => (m.id === mio ? { ...m, texto: `🎤 ${respuesta.transcripcion}` } : m)),
        );
      }
      agregar(respuesta.mensaje);
    } catch (error) {
      agregar(`No se pudo completar la consulta: ${error.message}`, "error");
    } finally {
      setOcupado(false);
    }
  }

  function enviar(evento) {
    evento?.preventDefault();
    const limpio = texto.trim();
    if (ocupado || (!limpio && comando !== "temas")) return;
    procesar(
      { comando, texto: limpio },
      comando === "pregunta" ? limpio : `/${comando} ${limpio}`,
    );
    setTexto("");
  }

  async function enviarAudio(blob) {
    if (!blob.size || blob.size > MAXIMO_BYTES) {
      agregar("El audio está vacío o supera los 10 MB.", "error");
      return;
    }
    const elegido = comandoActual.current;
    try {
      const audio = await aBase64(blob);
      await procesar(
        { comando: elegido === "temas" ? "pregunta" : elegido, audio_base64: audio },
        "🎤 Audio enviado",
      );
    } catch (error) {
      agregar(error.message, "error");
    }
  }

  const { grabando, alternar } = useGrabadora(enviarAudio, () =>
    agregar("No pude usar el micrófono. Revisa el permiso del navegador.", "error"),
  );

  let estado = "Listo. Respondo sobre dos libros de prompts y lenguaje natural.";
  if (grabando) estado = "Grabando… pulsa Detener para enviar.";
  if (ocupado) estado = "Procesando…";
  const bloqueado = ocupado || grabando;

  return (
    <div className={`app ${ocupado ? "pensando" : ""} ${grabando ? "grabando" : ""}`}>
      <header>
        <div className="nucleo" aria-hidden="true" />
        <div>
          <h1>JARVIS</h1>
          <p role="status">{estado}</p>
        </div>
      </header>

      <main aria-live="polite">
        {/* React muestra las respuestas como texto, nunca como HTML. */}
        {mensajes.map((m) => (
          <div key={m.id} className={`msg ${m.clase ?? ""}`}>
            {m.texto}
          </div>
        ))}
        <div ref={final} />
      </main>

      <footer>
        <div className="comandos" role="group" aria-label="Comando">
          {Object.keys(COMANDOS).map((nombre) => (
            <button
              key={nombre}
              type="button"
              aria-pressed={nombre === comando}
              onClick={() => setComando(nombre)}
            >
              {nombre[0].toUpperCase() + nombre.slice(1)}
            </button>
          ))}
        </div>
        <form className="entrada" onSubmit={enviar}>
          <textarea
            rows={2}
            maxLength={4096}
            aria-label="Consulta, tema o texto"
            placeholder={COMANDOS[comando]}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) enviar(e);
            }}
          />
          <button type="button" aria-pressed={grabando} disabled={ocupado} onClick={alternar}>
            {grabando ? "⏹ Detener" : "🎤 Grabar"}
          </button>
          <label className={`archivo ${bloqueado ? "bloqueado" : ""}`}>
            📎 Audio
            <input
              type="file"
              accept="audio/*"
              disabled={bloqueado}
              onChange={(e) => {
                const archivo = e.target.files[0];
                e.target.value = "";
                if (archivo) enviarAudio(archivo);
              }}
            />
          </label>
          <button type="submit" disabled={bloqueado}>
            Enviar
          </button>
        </form>
      </footer>
    </div>
  );
}
