import asyncio
import json
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from llm_provider import LLMProvider


class OllamaProvider(LLMProvider):
    """Provider LLM basato sulle API locali di Ollama."""

    def __init__(
        self,
        model: str = "qwen3:4b",
        base_url: str = "http://localhost:11434",
        timeout: int = 120
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get_provider_name(self) -> str:
        return "Ollama"

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]]
    ) -> dict[str, Any]:

        return await asyncio.to_thread(
            self._chat_sync,
            messages,
            tools
        )

    def _chat_sync(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]]
    ) -> dict[str, Any]:

        payload = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "stream": False,
            "think": False,
            "options": {
                "temperature": 0.2
            }
        }

        request = Request(
            url=f"{self.base_url}/api/chat",
            data=json.dumps(
                payload,
                ensure_ascii=False
            ).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        try:
            with urlopen(
                request,
                timeout=self.timeout
            ) as response:

                result = json.loads(
                    response.read().decode("utf-8")
                )

        except HTTPError as errore:

            dettaglio = errore.read().decode(
                "utf-8",
                errors="replace"
            )

            raise RuntimeError(
                f"Errore API Ollama ({errore.code}): {dettaglio}"
            ) from errore

        except URLError as errore:

            raise RuntimeError(
                f"Impossibile raggiungere Ollama: {errore.reason}"
            ) from errore

        except TimeoutError as errore:

            raise RuntimeError(
                "Timeout durante la comunicazione con Ollama."
            ) from errore

        message = result.get("message")

        if not isinstance(message, dict):
            raise RuntimeError(
                "Risposta Ollama non valida: messaggio assente."
            )

        message = dict(message)

        # Non esporre il ragionamento interno del modello.
        content = message.get("content", "")

        if isinstance(content, str):

            content = re.sub(
                r"<think>.*?</think>",
                "",
                content,
                flags=re.DOTALL | re.IGNORECASE
            )

            # Alcune risposte Qwen possono contenere
            # il ragionamento senza il tag iniziale.
            if "</think>" in content.lower():

                posizione = content.lower().rfind("</think>")
                content = content[posizione + len("</think>"):]

            message["content"] = content.strip()

        # Non inoltrare eventuali campi di ragionamento.
        message.pop("thinking", None)

        prompt_tokens = result.get(
            "prompt_eval_count", 0
        )

        completion_tokens = result.get(
            "eval_count", 0
        )

        return {
            "message": message,
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": (
                    prompt_tokens + completion_tokens
                )
            },
            "model": result.get(
                "model",
                self.model
            ),
            "done_reason": result.get("done_reason"),
            "total_duration": result.get("total_duration")
        }