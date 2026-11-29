export const MAXIMO_BYTES = 10 * 1024 * 1024

const CITA = /\[[^[\]]+,\s*(?:cap|p)\.\s*\d+(?:\s*[-–]\s*\d+)?\]/g

/** Envía una consulta a la web de Python, que la pasa a n8n. */
export async function consultar(datos) {
  const respuesta = await fetch('/api/consulta', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(datos),
  })
  const cuerpo = await respuesta.json()
  if (!respuesta.ok) {
    throw new Error(typeof cuerpo.detail === 'string' ? cuerpo.detail : 'Entrada no válida')
  }
  return cuerpo
}

/** Citas distintas que aparecen en una respuesta, sin los corchetes. */
export function extraerCitas(texto) {
  return [...new Set(texto.match(CITA) ?? [])].map((cita) => cita.slice(1, -1))
}

/** Convierte un audio a base64 (sin el prefijo "data:"). */
export function aBase64(blob) {
  return new Promise((resolver, rechazar) => {
    const lector = new FileReader()
    lector.onload = () => resolver(lector.result.split(',')[1])
    lector.onerror = () => rechazar(new Error('No pude leer el audio'))
    lector.readAsDataURL(blob)
  })
}
