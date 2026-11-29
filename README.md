# Asistente RAG para ingeniería de prompts

Estado actual: control de acceso, ingesta, búsqueda híbrida, `/pregunta`, `/resumen`,
`/glosario`, `/quiz`, `/tono`, `/temas`, caché, registro de uso y modo demostración. Los comandos
con Claude aún no se han probado contra la API real. La interfaz web con audio reemplaza a
Telegram como uso principal. Telegram, la subida a S3 y el CI no se han probado de extremo a
extremo. El plan completo está en `PROYECTO.md`.

Los resúmenes se guardan en `notas/resumenes/`, el uso en `logs/metricas.jsonl`
(`python -m src.registro` muestra las estadísticas) y las respuestas se guardan 24 horas en caché.
El bucket `asistente-rag-prompts-utp-2026` es privado; el usuario `asistente-rag-app` solo puede
listar, leer y escribir en él (`informe/iam-politica-s3.json`).

## Ejecutarlo (PowerShell, Python 3.11 o superior)

1. `python -m venv .venv`
2. `.venv\Scripts\python -m pip install -r requirements-dev.txt`
3. `Copy-Item .env.example .env` y pon un valor en `CODIGO_INVITACION`.
4. `.venv\Scripts\python -m uvicorn src.api:app`
5. Abre http://127.0.0.1:8000/docs y prueba `POST /consulta`.

Con Docker (tras el paso 3): `docker compose up --build`. Desde n8n el servicio está en
`http://servicio:8000/telegram`.

## Ingesta de libros

Copia los libros en `data/libros/` (PDF, o Markdown con líneas `Capítulo N.`) y ejecuta
`.venv\Scripts\python -m src.ingesta`. El resultado queda en `data/indice/fragmentos.jsonl`.

`data/libros/libros.json` indica qué archivos usar y el título que aparece en las citas:

```json
{ "archivo.md": "Título del libro" }
```

Sin ese archivo se procesan todos los PDF. Los Markdown se citan por capítulo
(`[Título, cap. N]`) y los PDF por posición de página (`[Título, p. N]`), que puede no coincidir
con el número impreso.

## Búsqueda y preguntas

Tras la ingesta, construye el índice con `.venv\Scripts\python -m src.busqueda` (la primera vez
descarga el modelo y puede tardar más de 10 minutos). Para probar la recuperación:
`.venv\Scripts\python -m src.busqueda "¿qué es few-shot?"`.

Para respuestas reales, en `.env`: `ANTHROPIC_API_KEY`, `MODO_DEMO=false` y
`UMBRAL_RELEVANCIA=0.40`. Cada pregunta envía los fragmentos recuperados a la API de Claude y
tiene costo. Si Claude declina una petición, la API la reintenta con otro modelo (`fallbacks`).

## Interfaz web con n8n (uso principal)

Navegador → web (puerto 7860) → n8n → servicio Python.

1. En `.env` define `WEB_PASSWORD`; para respuestas reales, `ANTHROPIC_API_KEY` y
   `MODO_DEMO=false` (los libros deben estar ingeridos e indexados).
2. `docker compose up -d --build`
3. Solo la primera vez, carga y activa el flujo:
   ```powershell
   docker compose exec n8n n8n import:workflow --input=/flujos/flujo_web.json
   docker compose exec n8n n8n update:workflow --id=asistenteweb0001 --active=true
   docker compose restart n8n
   ```
4. Abre http://localhost:7860 (usuario `docente`).

Tras cambiar `.env`, ejecuta otra vez `docker compose up -d`.

Puedes escribir, grabar con el micrófono o subir un audio (máximo 10 MB y 5 minutos). Whisper
lo transcribe en tu PC; la primera vez descarga el modelo. La interfaz no aplica el límite
diario y el webhook de n8n no pide clave: ambos escuchan solo en tu PC.

La interfaz está hecha con React y Vite (`frontend/`). Docker la compila solo. Sin Docker:

```powershell
cd frontend; npm install; npm run build; cd ..
.venv\Scripts\python -m src.web   # sin N8N_WEBHOOK_URL omite n8n
```

## Enlace público para pruebas

`powershell -ExecutionPolicy Bypass -File .\publicar.ps1` arranca todo y muestra un enlace
`https://….trycloudflare.com` hacia la interfaz (usuario `docente`). Funciona mientras el PC y
Docker estén encendidos; cambia si se recrea el túnel. No expone n8n ni el servicio. La web no
limita las consultas diarias: fija un tope de gasto y cierra el enlace al terminar.

## Resúmenes en PDF

`.venv\Scripts\python -m src.exportar_pdf` crea `informe/resumenes.pdf`.

## Telegram con n8n (alternativa, sin probar)

Sin probar todavía de extremo a extremo.

1. `docker compose up -d --build servicio n8n` y abre http://localhost:5678.
2. Crea el túnel: `docker compose --profile tunel up -d tunel` y copia la URL
   `https://….trycloudflare.com` de `docker compose logs tunel`.
3. Pon `WEBHOOK_URL=<esa URL>/` en `.env` y ejecuta `docker compose up -d n8n`.
4. En n8n importa `n8n/flujo_telegram.json`, crea la credencial de Telegram con el token de
   @BotFather, asígnala a los dos nodos de Telegram y activa el flujo.
5. Al terminar: `docker compose --profile tunel down`. No uses `-v`.

El túnel expone también la pantalla de acceso de n8n: usa una contraseña fuerte.

## S3

Con las claves del usuario `asistente-rag-app` y `S3_BUCKET` en `.env`:
`.venv\Scripts\python -m src.s3` sube resúmenes e informe. Con `--indice` sube también el índice,
que contiene el texto de los libros.

## Evaluación

- `.venv\Scripts\python -m eval.evaluar` compara búsqueda híbrida, vectores y BM25 (acierto en
  1 y en 5, MRR) con preguntas básicas y difíciles (sin costo).
- Con `--api` puntúa las respuestas de 1 a 5 en respaldo, citas y pertinencia (con costo).
  Añade `--bocadillo` para comparar la variante que repite la pregunta y ordena el contexto con
  lo más relevante al final. El bot usa la variante clásica hasta que se mida la diferencia.
- `.venv\Scripts\python -m eval.comparar_shots` compara zero, one y few-shot con aciertos,
  matriz de confusión, precisión, recall y F1 (con costo).

Los capítulos esperados de `eval/preguntas.json` y las etiquetas de sentimiento deben revisarse
a mano antes de citar los resultados.

## Gráficas y CI

`.venv\Scripts\python -m eval.graficas` (después de `eval.evaluar`) guarda las imágenes en
`informe/graficas/`. Las de costo y latencia aparecen solo cuando hay consultas reales
registradas. `.github/workflows/ci.yml` (GitHub Actions) ejecuta ruff y pytest; todavía no se ha
probado en GitHub.

## Pruebas

`.venv\Scripts\python -m pytest` y `.venv\Scripts\python -m ruff check .`

## Seguridad

La API no autentica a quien la llama. No la publiques: el túnel debe exponer solo n8n.
