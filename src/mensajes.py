"""Textos del bot (sección 7.1 del plan)."""

BIENVENIDA = """👋 Bienvenido al Asistente de Ingeniería de Prompts

Este bot responde preguntas sobre dos libros de ingeniería de prompts.
Para acceder, necesitas un código de invitación.

Usa: /start <código>"""

AYUDA = """Comandos disponibles:

/pregunta <tu consulta> - Pregunta sobre los libros
/resumen <tema> - Resumen de un tema con citas
/glosario <tema> - Términos y definiciones
/tono <texto> - Analiza el sentimiento de un texto
/quiz <tema> - Preguntas de práctica
/temas - Lista de temas disponibles
/ayuda - Muestra esta ayuda

También puedes enviar notas de voz para transcribirlas y resumirlas.

Límite: {limite} consultas por día."""

ACCESO_OK = "✅ Acceso autorizado\n\nYa puedes usar el asistente. " + AYUDA

RESTRINGIDO = """🚫 Acceso restringido

Este bot requiere un código de invitación.
Usa: /start <código>"""

ADJUNTO = """⚠️ No puedo procesar archivos adjuntos

Escríbeme tu pregunta como texto o envíame una nota de voz."""

LIMITE = """⏸️ Límite diario alcanzado

Has usado tus {limite} consultas de hoy.
Vuelve mañana o contacta al administrador si necesitas más."""

FORMATO = """⚠️ Formato incorrecto

Usa: /{comando} <{argumento}>
Ejemplo: /{comando} {ejemplo}"""

NO_DISPONIBLE = """⚠️ Servicio no disponible

Esta función todavía no está disponible.
Esta consulta no se descontó de tu límite diario."""

CONSUMO = "Consultas usadas hoy: {usadas}/{limite}"

DEMO = """ℹ️ Modo demostración

{contenido}

Respuesta de ejemplo fija: no depende de tu consulta ni proviene de los libros."""

TEMAS = """📚 Temas de ejemplo:

• Principios de ingeniería de prompts
• Prompts zero-shot, one-shot y few-shot
• Delimitadores y estructura de prompts
• Encadenamiento de prompts
• Chain-of-thought
• Técnicas de resumen
• Extracción de información
• Análisis de sentimiento

Usa /pregunta, /resumen, /glosario o /quiz seguido del tema."""

FUERA_DE_ALCANCE = """⚠️ Pregunta fuera de alcance

Solo puedo responder sobre el contenido de los libros cargados (ingeniería de prompts).

Usa /temas para ver qué temas están disponibles."""

SIN_INFORMACION = """ℹ️ Tema no encontrado

Ese tema no aparece en los libros cargados.

Usa /temas para ver los temas disponibles."""
