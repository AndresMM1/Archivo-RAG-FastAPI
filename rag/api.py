import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, StringConstraints

from .answer import MAX_QUESTIONS, answer_questions, split_questions
from .azure import AzureGenerator
from .documents import MAX_BYTES
from .store import VectorStore

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".runtime"
MAX_FILES = 10
router = APIRouter(prefix="/api")


class Question(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)] = Field(
        examples=["¿Qué certificación de AWS figura en el CV?"]
    )
    top_k: int = Field(default=4, ge=1, le=4, description="Máximo de fragmentos que se recuperan por pregunta.")


class DocumentSummary(BaseModel):
    id: int
    filename: str
    chunks: int


class DocumentList(BaseModel):
    documents: list[DocumentSummary]


class UploadResult(BaseModel):
    filename: str
    status: Literal["indexed", "duplicate", "error"]
    chunks: int | None = None
    detail: str | None = None


class UploadReport(BaseModel):
    results: list[UploadResult]


class Source(BaseModel):
    id: int
    filename: str
    page: int | None
    position: int
    text: str
    score: float


class AnswerResponse(BaseModel):
    status: Literal["completa", "parcial", "insuficiente"]
    answer: str
    sources: list[Source]


class Health(BaseModel):
    status: Literal["ok"]
    provider: Literal["azure"]
    model: str


def configure_generator():
    endpoint = os.environ.get("AZURE_OPENAI_RESPONSES_URL", "").strip()
    key = os.environ.get("AZURE_OPENAI_API_KEY", "").strip()
    deployment = os.environ.get("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1").strip()
    if not endpoint or not key or not deployment:
        raise RuntimeError("Configura AZURE_OPENAI_RESPONSES_URL, AZURE_OPENAI_API_KEY y AZURE_OPENAI_DEPLOYMENT.")
    return AzureGenerator(endpoint, deployment, key), "azure", deployment


@asynccontextmanager
async def lifespan(app: FastAPI):
    generator, provider, model = configure_generator()
    data = Path(os.environ.get("RAG_DATA_DIR", ROOT / "data"))
    app.state.generator = generator
    app.state.health = Health(status="ok", provider=provider, model=model)
    app.state.store = VectorStore(data / "index.sqlite", CACHE / "embeddings")
    yield


@router.get("/health", response_model=Health, tags=["Servicio"], summary="Consultar el estado del servicio")
def health(request: Request):
    """Indica que la API arrancó y qué generador está configurado."""
    return request.app.state.health


@router.get("/documents", response_model=DocumentList, tags=["Documentos"], summary="Listar documentos indexados")
def list_documents(request: Request):
    return {"documents": request.app.state.store.documents()}


@router.post(
    "/documents",
    response_model=UploadReport,
    response_model_exclude_none=True,
    tags=["Documentos"],
    summary="Cargar e indexar documentos",
)
def upload(
    request: Request,
    files: Annotated[list[UploadFile], File(min_length=1, description="PDF con texto, Markdown o TXT.")],
):
    """Procesa hasta diez archivos de 10 MB cada uno. Devuelve el resultado por archivo."""
    if len(files) > MAX_FILES:
        raise HTTPException(400, f"Carga hasta {MAX_FILES} archivos a la vez.")
    store = request.app.state.store
    results = []
    for file in files:
        filename = Path((file.filename or "archivo").replace("\\", "/")).name
        content = file.file.read(MAX_BYTES + 1)
        try:
            if len(content) > MAX_BYTES:
                raise ValueError("El archivo supera el límite de 10 MB.")
            results.append(store.index(filename, content))
        except ValueError as exc:
            results.append({"filename": filename, "status": "error", "detail": str(exc)})
        except Exception as exc:
            logging.exception("Error al indexar un documento")
            raise HTTPException(503, "El índice no está disponible. Consulta el registro del servidor.") from exc
    return {"results": results}


@router.post("/ask", response_model=AnswerResponse, tags=["Consultas"], summary="Responder con referencias")
def ask(body: Question, request: Request):
    """Recupera evidencia y devuelve una respuesta completa, parcial o insuficiente."""
    questions = split_questions(body.question)
    if len(questions) > MAX_QUESTIONS:
        raise HTTPException(400, "Envía hasta cuatro preguntas a la vez.")
    try:
        store = request.app.state.store
        return answer_questions(
            questions, lambda question: store.search(question, limit=body.top_k), request.app.state.generator
        )
    except Exception as exc:
        logging.exception("Error al responder")
        raise HTTPException(503, "El modelo o el índice no están disponibles. Consulta el registro del servidor.") from exc


app = FastAPI(
    title="Archivo RAG",
    version="0.1.0",
    description="API para indexar documentos y consultar su contenido con referencias al archivo y la página.",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/docs")
