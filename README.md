# Asistente RAG para ingeniería de prompts

Asistente que responde y resume sobre dos libros, con citas de capítulo. Se usa desde una
interfaz web estilo Jarvis en la que se puede escribir, hablar o subir un audio.

## Funciones

- **Pregunta:** respuestas basadas solo en los libros, con citas.
- **Resumen:** cadena de tres pasos (extraer, resumir y verificar).
- **Glosario** y **quiz** de un tema.
- **Tono:** análisis de sentimiento.
- **Temas:** capítulos disponibles.
- **Audio:** transcripción local con Whisper.
- **Memoria:** entiende preguntas de seguimiento con los últimos 3 turnos de la conversación.

## Arquitectura

```
Interfaz React → n8n → servicio Python (FastAPI) → búsqueda en los libros → Claude
```

| Parte | Tecnología |
| --- | --- |
| Interfaz | React, Vite y Framer Motion |
| Orquestación | n8n Community Edition |
| Servicio | Python, FastAPI y Pydantic |
| Búsqueda | Híbrida: vectores multilingües locales y BM25 |
| Modelo de lenguaje | API de Claude |
| Transcripción | faster-whisper |
| Almacenamiento | Amazon S3 |
| Validación | pytest, ruff y GitHub Actions |

## Cómo ejecutarlo

Requisitos: Docker Desktop.

1. Copia `.env.example` a `.env`. Para usar Claude, añade `ANTHROPIC_API_KEY` y
   `MODO_DEMO=false`. Con `MODO_DEMO=true` no se necesita clave y las respuestas son ejemplos
   fijos.
2. Arranca los servicios:
   ```powershell
   docker compose up -d --build
   ```
3. La primera vez, carga y activa el flujo de n8n:
   ```powershell
   docker compose exec n8n n8n import:workflow --input=/flujos/flujo_web.json
   docker compose exec n8n n8n update:workflow --id=asistenteweb0001 --active=true
   docker compose restart n8n
   ```
4. Abre http://localhost:7860

Para obtener un enlace público temporal, define `WEB_PASSWORD` (10 caracteres o más) en `.env`
y ejecuta `powershell -ExecutionPolicy Bypass -File .\publicar.ps1`. El enlace público pide esa
contraseña con el usuario `docente`.

## Libros

Los libros no se incluyen en el repositorio. Cópialos en `data/libros/` (PDF, o Markdown con
líneas `Capítulo N.`) e indica sus títulos en `data/libros/libros.json`:

```json
{ "archivo.md": "Título del libro" }
```

Prepara el entorno de Python (3.11 o superior), procesa los libros y construye el índice:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m src.ingesta
.venv\Scripts\python -m src.busqueda
```

## Evaluación y utilidades

| Comando (`.venv\Scripts\python -m …`) | Resultado |
| --- | --- |
| `eval.evaluar` | Compara los métodos de búsqueda; con `--api` puntúa las respuestas |
| `eval.comparar_shots` | Compara zero, one y few-shot |
| `eval.graficas` | Genera las gráficas en `informe/graficas/` |
| `src.registro` | Estadísticas de uso, costo y tiempos |
| `src.exportar_pdf` | Exporta los resúmenes a PDF |
| `src.s3` | Sube resúmenes e informe a S3 |

`eval.evaluar --api` y `eval.comparar_shots` llaman a Claude y tienen costo.

## Pruebas

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

## Seguridad

- Las claves van solo en `.env`, que no se sube al repositorio.
- En uso local la interfaz no pide contraseña: todos los servicios escuchan solo en el equipo.
- El enlace público exige contraseña.
- El texto de los libros y las consultas se tratan como datos, no como instrucciones.
