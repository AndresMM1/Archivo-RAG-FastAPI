import httpx

from .answer import ModelAnswer, build_messages


class AzureGenerator:
    def __init__(self, responses_url: str, deployment: str, api_key: str):
        self.responses_url = responses_url
        self.deployment = deployment
        self._api_key = api_key.strip()
        if not self._api_key:
            raise ValueError("Falta la clave de Azure OpenAI.")
        if httpx.URL(responses_url).scheme != "https":
            raise ValueError("El endpoint de Azure debe usar HTTPS.")

    def generate(self, question: str, candidates: list[dict]) -> str:
        schema = ModelAnswer.model_json_schema()
        schema["additionalProperties"] = False
        request = {
            "model": self.deployment,
            "input": build_messages(question, candidates),
            "store": False,
            "temperature": 0,
            "max_output_tokens": 220,
            "text": {
                "format": {"type": "json_schema", "name": "respuesta_rag", "strict": True, "schema": schema}
            },
        }
        response = httpx.post(
            self.responses_url,
            headers={"api-key": self._api_key},
            json=request,
            timeout=30,
        )
        if response.is_error:
            raise RuntimeError(f"Azure OpenAI devolvió HTTP {response.status_code}.")
        payload = response.json()
        text = "".join(
            part["text"]
            for item in payload.get("output", [])
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        )
        if payload.get("status") != "completed" or not text.strip():
            raise RuntimeError("Azure OpenAI no devolvió una respuesta de texto completa.")
        return text
