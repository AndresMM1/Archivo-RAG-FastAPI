# Archivo RAG · FastAPI

API local para indexar archivos PDF, Markdown y TXT, recuperar fragmentos relevantes y generar respuestas con referencias al documento y, cuando corresponde, a la página.

## Características

- Carga de hasta 10 archivos de 10 MB por solicitud.
- Extracción de texto de PDF con ubicación de página.
- Embeddings locales y persistencia del índice.
- Respuestas en tres estados: completa, parcial o insuficiente.
- Documentación interactiva Swagger.
- Generación de respuestas con GPT-4.1 en Azure OpenAI.

## Requisitos

- Windows con PowerShell.
- Python 3.11, 3.12 o 3.13.
- [uv](https://docs.astral.sh/uv/) instalado.
- Conexión a internet para descargar el modelo de embeddings y consultar Azure OpenAI.

## Instalación

Desde la raíz del proyecto:

```powershell
uv sync --locked --python 3.13
```

## Ejecución

Configura Azure OpenAI en la terminal antes de iniciar la API:

```powershell
$env:AZURE_OPENAI_RESPONSES_URL = "https://TU-RECURSO.services.ai.azure.com/openai/v1/responses"
$env:AZURE_OPENAI_DEPLOYMENT = "gpt-4.1"
$clave = Read-Host "Clave de Azure OpenAI" -AsSecureString
$env:AZURE_OPENAI_API_KEY = [Net.NetworkCredential]::new("", $clave).Password
uv run --locked uvicorn rag.api:app --host 127.0.0.1 --port 8001
```

Abre:

- Aplicación: http://127.0.0.1:8001/docs
- Estado: http://127.0.0.1:8001/api/health

La primera indexación descarga el modelo de embeddings en `.runtime/`. GPT-4.1 genera las respuestas en Azure. Los datos indexados se guardan en `data/index.sqlite`.

## Uso desde Swagger

1. Abre `/docs`.
2. Ejecuta `POST /api/documents`.
3. Selecciona uno o más PDF, Markdown o TXT.
4. Ejecuta `GET /api/documents` para confirmar el índice.
5. Ejecuta `POST /api/ask` con una pregunta.

Ejemplo:

```json
{
  "question": "¿Qué certificación de AWS figura en el CV?",
  "top_k": 1
}
```

Las preguntas, respuestas y observaciones están en [PREGUNTAS_Y_RESULTADOS.md](PREGUNTAS_Y_RESULTADOS.md). Los casos esperados también están en [preguntas_prueba.json](preguntas_prueba.json).

## Prueba reproducible

Para usar los documentos ficticios de demostración, inicia la API en un puerto e índice vacíos:

```powershell
$env:RAG_DATA_DIR = "data\evidencia-demo"
uv run --locked uvicorn rag.api:app --host 127.0.0.1 --port 8001
```

En otra terminal:

```powershell
uv run --locked python scripts/evaluate.py --url http://127.0.0.1:8001 --output resultados_api.json
```

El script carga dos documentos Markdown, ejecuta tres preguntas y comprueba el estado esperado, los términos mínimos y la presencia o ausencia de fuentes. El resultado queda en [resultados_api.json](resultados_api.json).

Para evaluar los PDF incluidos:

```powershell
$env:RAG_DATA_DIR = "data\evidencia-pdf"
uv run --locked uvicorn rag.api:app --host 127.0.0.1 --port 8002
```

En otra terminal:

```powershell
uv run --locked python scripts/evaluate.py --url http://127.0.0.1:8002 --pdf-dir documentos --output data\resultados_entrevista.json
```

Los PDF deben tener texto seleccionable. Los PDF escaneados requieren OCR. Una respuesta debe verificarse contra las fuentes devueltas por la API.

## Evidencia de ejecución

Consulta la ejecución validada en [EVIDENCIA_EJECUCION.md](EVIDENCIA_EJECUCION.md), incluyendo:

- Comando de inicio.
- Estado `/api/health`.
- Documentos indexados.
- Pregunta, respuesta, estado y fuentes.
- Resultado de `scripts/evaluate.py`.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/api/health` | Modelo y proveedor configurados |
| GET | `/api/documents` | Documentos indexados |
| POST | `/api/documents` | Cargar e indexar archivos |
| POST | `/api/ask` | Consultar el índice |

## Cómo funciona el RAG

El lector extrae el texto de cada PDF y conserva su número de página. Los documentos se dividen en fragmentos de hasta 900 caracteres con solapamiento. FastEmbed genera embeddings multilingües de 384 dimensiones. SQLite guarda los vectores, el texto y su procedencia. NumPy calcula la similitud del coseno con la pregunta para recuperar el contexto.

El generador produce una respuesta con identificadores de fragmentos. La aplicación comprueba que los identificadores pertenezcan al contexto recuperado y que las cifras escritas con dígitos aparezcan en las fuentes citadas.

## Limitaciones y mejoras

- Los PDF escaneados requieren OCR.
- La búsqueda compara los vectores en memoria. Para un corpus mayor se puede evaluar Chroma o FAISS.
- La cita y las cifras requieren revisión semántica. Se puede evaluar el respaldo de cada afirmación con más preguntas.
- El índice es compartido y la aplicación está pensada para una demostración local.

## Desarrollo asistido por IA

Se utilizó Codex para generar el esqueleto y apoyar la implementación, la documentación y las pruebas. El desarrollo se orientó por etapas, revisando los documentos, las preguntas, la configuración de Azure y la correspondencia entre respuestas y páginas citadas. El flujo permitió estudiar cómo recuperar un fragmento y evaluar si respalda la respuesta.

