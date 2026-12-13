# Evidencia de ejecución

La API se ejecutó con FastAPI y Azure OpenAI. El servicio inició con un índice separado y los dos PDF de entrevista se cargaron mediante Swagger. La ejecución para el video usó el puerto 8004.

Comando de inicio:

```powershell
uvicorn rag.api:app --host 127.0.0.1 --port 8004
```

La configuración del proceso seleccionó el proveedor Azure mediante variables de entorno. La clave se suministró al proceso y no figura en este archivo.

La comprobación de estado devolvió `{"status":"ok","provider":"azure","model":"gpt-4.1"}`. La carga devolvió HTTP 200 y registró cuatro fragmentos para el cuestionario de AI Engineering y seis para el CV.

- [Carga e indexación de ambos PDF](evidencia/01-carga.png).
- [Respuesta completa con cita al CV](evidencia/02-respuesta-completa.png).
- [Respuesta parcial con cita al cuestionario](evidencia/03-respuesta-parcial.png).
- [Abstención sin evidencia](evidencia/04-sin-evidencia.png).
- [Resultado de la evaluación de los PDF](evidencia/resultados_entrevista.json).
- [Resultado de la evaluación con documentos ficticios](resultados_api.json).

Las capturas proceden de la grabación de la ejecución real de Swagger. Los resultados JSON corresponden a ejecuciones de evaluación separadas con índices aislados. Ambas evaluaciones registraron 3 de 3 comprobaciones correctas. Los documentos de entrevista y los fragmentos citados contienen información personal.
