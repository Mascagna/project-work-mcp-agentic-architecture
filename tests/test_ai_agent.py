import asyncio
import json

import pytest

from agent_harness import AgentHarness


class FakeProvider:

    def __init__(self, responses):
        self.responses = iter(responses)
        self.calls = 0

    def get_provider_name(self):
        return "FakeProvider"

    async def chat(self, messages, tools):
        self.calls += 1
        return next(self.responses)


def risposta_tool(nome, argomenti):
    return {
        "message": {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "function": {
                        "name": nome,
                        "arguments": argomenti
                    }
                }
            ]
        },
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15
        }
    }


def risposta_finale(testo):
    return {
        "message": {
            "role": "assistant",
            "content": testo,
            "tool_calls": []
        },
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 5,
            "total_tokens": 15
        }
    }


@pytest.fixture
def agente(tmp_path, monkeypatch):

    monkeypatch.setattr(
        "agent_harness.BASE_DIR",
        tmp_path
    )

    provider = FakeProvider([])

    harness = AgentHarness(
        provider=provider,
        confirmation_callback=lambda nome, parametri: True
    )

    harness.audit_path = tmp_path / "agent_audit.jsonl"

    return harness


def prepara_strumenti(harness):

    class Tool:

        def __init__(self, schema):
            self.input_schema = schema

    harness.strumenti_mcp = {

        "controlla_giacenza": Tool({
            "type": "object",
            "properties": {
                "codice_prodotto": {
                    "type": "string"
                }
            },
            "required": ["codice_prodotto"],
            "additionalProperties": False
        }),

        "aggiorna_giacenza": Tool({
            "type": "object",
            "properties": {
                "codice_prodotto": {
                    "type": "string"
                },
                "nuova_giacenza": {
                    "type": "integer"
                }
            },
            "required": [
                "codice_prodotto",
                "nuova_giacenza"
            ],
            "additionalProperties": False
        })
    }

    harness.tool_schemas = [
        {
            "function": {
                "name": nome
            }
        }
        for nome in harness.strumenti_mcp
    ]


def test_chiamata_autonoma_strumento(agente):

    prepara_strumenti(agente)

    provider = FakeProvider([
        risposta_tool(
            "controlla_giacenza",
            {"codice_prodotto": "P101"}
        ),
        risposta_finale("Sono disponibili 8 pezzi.")
    ])

    agente.provider = provider

    chiamate = []

    async def fake_tool(nome, parametri):
        chiamate.append((nome, parametri))
        return {
            "success": True,
            "content": "8 pezzi disponibili"
        }

    agente._chiama_tool = fake_tool

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Quanti Laptop Pro 15 sono disponibili?"
        )
    )

    assert "8 pezzi" in risultato
    assert len(chiamate) == 1
    assert chiamate[0][0] == "controlla_giacenza"
    assert provider.calls == 2


def test_conferma_operazione_scrittura(agente):

    prepara_strumenti(agente)

    conferme = []

    agente.confirmation_callback = (
        lambda nome, parametri: (
            conferme.append((nome, parametri)) or True
        )
    )

    provider = FakeProvider([
        risposta_tool(
            "aggiorna_giacenza",
            {
                "codice_prodotto": "P101",
                "nuova_giacenza": 20
            }
        ),
        risposta_finale("Giacenza aggiornata.")
    ])

    agente.provider = provider

    async def fake_tool(nome, parametri):
        return {
            "success": True,
            "content": "Giacenza aggiornata."
        }

    agente._chiama_tool = fake_tool

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Aggiorna la giacenza P101 a 20"
        )
    )

    assert "aggiornata" in risultato.lower()
    assert len(conferme) == 1
    assert conferme[0][0] == "aggiorna_giacenza"


def test_rifiuto_operazione_scrittura(agente):

    prepara_strumenti(agente)

    agente.confirmation_callback = (
        lambda nome, parametri: False
    )

    provider = FakeProvider([
        risposta_tool(
            "aggiorna_giacenza",
            {
                "codice_prodotto": "P101",
                "nuova_giacenza": 50
            }
        ),
        risposta_finale("Operazione rifiutata.")
    ])

    agente.provider = provider

    chiamate = []

    async def fake_tool(nome, parametri):
        chiamate.append(nome)
        return {
            "success": True,
            "content": "Modifica eseguita."
        }

    agente._chiama_tool = fake_tool

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Aggiorna la giacenza P101 a 50"
        )
    )

    assert "rifiutata" in risultato.lower()
    assert chiamate == []


def test_strumento_inesistente(agente):

    prepara_strumenti(agente)

    agente.provider = FakeProvider([
        risposta_tool(
            "elimina_azienda",
            {}
        ),
        risposta_finale("Operazione non disponibile.")
    ])

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Elimina l'azienda"
        )
    )

    assert "non disponibile" in risultato.lower()


def test_parametri_non_validi(agente):

    prepara_strumenti(agente)

    agente.provider = FakeProvider([
        risposta_tool(
            "aggiorna_giacenza",
            {
                "codice_prodotto": "P101",
                "nuova_giacenza": "venti"
            }
        ),
        risposta_finale("Parametro non valido.")
    ])

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Aggiorna la giacenza"
        )
    )

    assert "non valido" in risultato.lower()


def test_limite_massimo_iterazioni(agente):

    prepara_strumenti(agente)

    provider = FakeProvider([
        risposta_tool(
            "controlla_giacenza",
            {"codice_prodotto": "P101"}
        ),
        risposta_tool(
            "controlla_giacenza",
            {"codice_prodotto": "P101"}
        )
    ])

    agente.provider = provider
    agente.max_iterazioni = 2

    async def fake_tool(nome, parametri):
        return {
            "success": True,
            "content": "8 pezzi"
        }

    agente._chiama_tool = fake_tool

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Controlla la giacenza"
        )
    )

    assert "limite massimo" in risultato.lower()
    assert provider.calls == 2


def test_registrazione_log_jsonl(agente):

    agente._registra_evento(
        "test_evento",
        {
            "richiesta": "Test registrazione",
            "success": True
        }
    )

    with agente.audit_path.open(
        "r",
        encoding="utf-8"
    ) as file:
        record = json.loads(file.readline())

    assert record["evento"] == "test_evento"
    assert record["agente"] == "Assistente-Gestionale"
    assert record["richiesta"] == "Test registrazione"
    assert record["success"] is True


def test_validazione_parametri(agente):

    prepara_strumenti(agente)

    valido, messaggio = agente._valida_parametri(
        "controlla_giacenza",
        {"codice_prodotto": "P101"}
    )

    assert valido is True

    valido, messaggio = agente._valida_parametri(
        "controlla_giacenza",
        {"codice_prodotto": 101}
    )

    assert valido is False

def test_errore_chiamata_mcp(agente):

    prepara_strumenti(agente)

    agente.provider = FakeProvider([
        risposta_tool(
            "controlla_giacenza",
            {"codice_prodotto": "P101"}
        ),
        risposta_finale("Errore durante la consultazione.")
    ])

    async def fake_tool(nome, parametri):
        return {
            "success": False,
            "content": "Errore durante l'esecuzione dello strumento MCP."
        }

    agente._chiama_tool = fake_tool

    risultato = asyncio.run(
        agente.procesa_richiesta(
            "Controlla la giacenza del prodotto P101"
        )
    )

    assert "errore" in risultato.lower()
    assert agente.provider.calls == 2
