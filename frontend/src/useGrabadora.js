import { useEffect, useRef, useState } from "react";

/** Graba el micrófono solo entre `alternar()` y la siguiente llamada. */
export function useGrabadora(alTerminar, alFallar) {
  const [grabando, setGrabando] = useState(false);
  const grabadora = useRef(null);
  const pidiendo = useRef(false);

  // Al cerrar el componente se libera el micrófono sin enviar nada.
  useEffect(
    () => () => {
      const activa = grabadora.current;
      if (activa) {
        activa.onstop = null;
        activa.stream.getTracks().forEach((pista) => pista.stop());
      }
    },
    [],
  );

  async function alternar() {
    if (grabadora.current) {
      grabadora.current.stop();
      return;
    }
    if (pidiendo.current) return;
    pidiendo.current = true;
    try {
      const flujo = await navigator.mediaDevices.getUserMedia({ audio: true });
      const nueva = new MediaRecorder(flujo);
      const partes = [];
      nueva.ondataavailable = (evento) => partes.push(evento.data);
      nueva.onstop = () => {
        flujo.getTracks().forEach((pista) => pista.stop());
        grabadora.current = null;
        setGrabando(false);
        alTerminar(new Blob(partes, { type: nueva.mimeType }));
      };
      nueva.start();
      grabadora.current = nueva;
      setGrabando(true);
    } catch {
      alFallar();
    } finally {
      pidiendo.current = false;
    }
  }

  return { grabando, alternar };
}
