"""Reproduce los casos de la prueba contra la API en ejecución."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import httpx

DEMO_DOCUMENTS = {
    "acceso-remoto.md": """# Acceso remoto

El equipo de Soporte TI gestiona las solicitudes de acceso a la VPN corporativa. Cada solicitud debe incluir \
el nombre del empleado y la aprobación de su responsable directo.

El uso de la VPN requiere autenticación multifactor y un equipo corporativo actualizado. Las incidencias se \
reportan en el portal interno de Soporte TI.
""",
    "reembolsos.md": """# Política de reembolsos

El equipo de Finanzas tramita solicitudes de reembolso por gastos de trabajo previamente autorizados. \
El plazo para presentar una solicitud es de 15 días calendario contados desde la fecha del gasto.

Para solicitar un reembolso se debe adjuntar la factura y el comprobante de pago. La solicitud se presenta \
por el portal interno, en la sección Gastos.

El medio de pago de los reembolsos aprobados es la transferencia bancaria a la cuenta registrada por el empleado.
""",
}

CASES = [
    (
        "Completa",
        "¿Cuántos días tengo para pedir un reembolso y qué documentos debo adjuntar?",
        "completa",
        ["15 días", "factura", "comprobante"],
    ),
    (
        "Parcial",
        "¿Quién gestiona el acceso a la VPN? ¿Cuál es el presupuesto anual de Soporte TI?",
        "parcial",
        ["gestiona", "soporte ti", "información insuficiente", "presupuesto"],
    ),
    (
        "Sin evidencia",
        "¿Cuántos días de vacaciones anuales tiene un empleado?",
        "insuficiente",
        ["no encontré información suficiente"],
    ),
]

INTERVIEW_DOCUMENTS = ("AI Engineering Andres Mora.pdf", "CV_Andres_Mora_AI_Engineer_1Col-v2.pdf")
INTERVIEW_CASES = [
    ("Completa", "¿Qué certificación de AWS figura en el CV?", "completa", ["aws certified cloud practitioner"]),
    (
        "Parcial",
        "¿Qué base vectorial usó en el proyecto RAG local? ¿Cuál es el presupuesto anual del proyecto RAG local?",
        "parcial",
        ["chromadb", "información insuficiente", "presupuesto"],
    ),
    ("Sin evidencia", "¿Cuál es la aspiración salarial del candidato?", "insuficiente", [
        "no encontré información suficiente"
    ]),
]


def matches_expectation(actual: dict, expected_status: str, terms: list[str]) -> bool:
    return (
        actual["status"] == expected_status
        and all(term in actual["answer"].casefold() for term in terms)
        and bool(actual["sources"]) == (expected_status != "insuficiente")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--pdf-dir", type=Path, help="Carpeta de los dos PDF para evaluar los casos de entrevista.")
    args = parser.parse_args()
    if args.pdf_dir:
        paths = [args.pdf_dir / name for name in INTERVIEW_DOCUMENTS]
        for path in paths:
            if not path.is_file():
                parser.error(f"No se encontró {path}")
        files = [("files", (path.name, path.read_bytes(), "application/pdf")) for path in paths]
        cases, top_k = INTERVIEW_CASES, 1
    else:
        files = [
            ("files", (name, content.encode("utf-8"), "text/markdown"))
            for name, content in DEMO_DOCUMENTS.items()
        ]
        cases, top_k = CASES, 4

    with httpx.Client(base_url=args.url, timeout=300) as client:
        expected_files = {entry[1][0] for entry in files}
        before = client.get("/api/documents").raise_for_status().json()["documents"]
        if {document["filename"] for document in before} - expected_files:
            raise SystemExit("Usa una instancia con un índice separado para evaluar estos documentos.")
        uploads = client.post("/api/documents", files=files).raise_for_status().json()["results"]
        if len(uploads) != 2 or any(item["status"] not in ("indexed", "duplicate") for item in uploads):
            raise SystemExit(f"Falló la indexación de los ejemplos: {uploads}")
        after = client.get("/api/documents").raise_for_status().json()["documents"]
        if len(after) != 2 or {document["filename"] for document in after} != expected_files:
            raise SystemExit("El índice de evaluación debe contener exactamente los dos documentos esperados.")
        results = []
        for name, question, expected_status, terms in cases:
            start = perf_counter()
            actual = client.post("/api/ask", json={"question": question, "top_k": top_k}).raise_for_status().json()
            seconds = round(perf_counter() - start, 2)
            report = {
                "case": name,
                "question": question,
                "expected_status": expected_status,
                "automatic_check": matches_expectation(actual, expected_status, terms),
                "seconds": seconds,
                "response": actual,
            }
            results.append(report)
            print(f"{name}: {actual['status']} ({seconds:.2f} s) · {actual['answer']}", flush=True)

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not all(item["automatic_check"] for item in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
