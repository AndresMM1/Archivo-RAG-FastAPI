# Preguntas de prueba y resultados

Ejecución con GPT-4.1 en Azure y los dos PDF de la carpeta documentos. La evaluación usa top_k=1 y se contrastó con los documentos.

| Caso | Pregunta | Respuesta generada | ¿Correcta? | Observación |
| --- | --- | --- | --- | --- |
| Completa | ¿Qué certificación de AWS figura en el CV? | La certificación de AWS que figura en el CV es AWS Certified Cloud Practitioner. | Sí | El CV contiene la certificación en la página 1, fragmento 6. |
| Parcial | ¿Qué base vectorial usó en el proyecto RAG local? ¿Cuál es el presupuesto anual del proyecto RAG local? | En el proyecto RAG local se utilizó ChromaDB como base de datos vectorial. Información insuficiente para responder «¿Cuál es el presupuesto anual del proyecto RAG local?». | Sí | El cuestionario menciona ChromaDB en la página 2, fragmento 4. Los PDF no detallan el presupuesto. |
| Sin evidencia | ¿Cuál es la aspiración salarial del candidato? | No encontré información suficiente en los documentos cargados para responder esa pregunta. | Sí | Los documentos no contienen una aspiración salarial. La respuesta no incluye fuentes. |

La verificación automática registró tres casos correctos. Las respuestas completas, los puntajes y los fragmentos están en [resultados_entrevista.json](evidencia/resultados_entrevista.json). La comparación de términos y estados no sustituye la revisión de la evidencia.
