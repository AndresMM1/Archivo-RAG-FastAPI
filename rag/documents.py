from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024
CHUNK_SIZE = 900
OVERLAP = 150


@dataclass(frozen=True)
class Chunk:
    page: int | None
    position: int
    text: str


def read_chunks(filename: str, content: bytes) -> list[Chunk]:
    extension = Path(filename).suffix.lower()
    if extension == ".pdf":
        try:
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise ValueError("El PDF está cifrado.")
            if len(reader.pages) > 100:
                raise ValueError("El PDF supera el límite de 100 páginas.")
            pages = [(number, page.extract_text() or "") for number, page in enumerate(reader.pages, 1)]
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("No se pudo leer el PDF.") from exc
    elif extension in {".md", ".txt"}:
        try:
            pages = [(None, content.decode("utf-8-sig"))]
        except UnicodeDecodeError as exc:
            raise ValueError("Guarda el archivo en formato UTF-8.") from exc
    else:
        raise ValueError("Formatos admitidos: PDF, Markdown y TXT.")

    chunks = []
    for page, raw_text in pages:
        body = " ".join(raw_text.split())
        start = 0
        while start < len(body):
            end = min(start + CHUNK_SIZE, len(body))
            if end < len(body):
                boundary = body.rfind(" ", start + CHUNK_SIZE // 2, end)
                if boundary != -1:
                    end = boundary
            chunks.append(Chunk(page, len(chunks) + 1, body[start:end].strip()))
            if end == len(body):
                break
            start = end - OVERLAP
            boundary = body.find(" ", start, min(start + 50, end))
            if boundary != -1:
                start = boundary + 1
    if not chunks:
        raise ValueError("El archivo no tiene texto extraíble. Los PDF escaneados requieren OCR.")
    if len(chunks) > 1_000:
        raise ValueError("El archivo supera el límite de 1.000 fragmentos.")
    return chunks
