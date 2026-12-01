from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """
    Interfaccia astratta per i fornitori di modelli linguistici.

    Consente di sostituire il provider senza modificare
    la logica dell'Agent Harness.
    """

    @abstractmethod
    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Invia una conversazione al modello, rendendo disponibili
        gli strumenti MCP.

        Restituisce la risposta del modello e i metadati
        eventualmente disponibili.
        """
        raise NotImplementedError

    @abstractmethod
    def get_provider_name(self) -> str:
        """Restituisce il nome del provider."""
        raise NotImplementedError
