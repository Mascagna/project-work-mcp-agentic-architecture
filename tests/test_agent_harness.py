import asyncio
import shutil

from pathlib import Path

import pytest
import agent_harness


BASE_DIR_ORIGINALE = Path(__file__).resolve().parent.parent


@pytest.fixture
def ambiente_test(tmp_path, monkeypatch):
    shutil.copy2(BASE_DIR_ORIGINALE / "database.py", tmp_path)
    shutil.copy2(BASE_DIR_ORIGINALE / "mcp_server.py", tmp_path)

    monkeypatch.setattr(agent_harness, "BASE_DIR", tmp_path)

    return tmp_path


def esegui_richieste(*richieste):
    async def esegui():
        async with agent_harness.AgentHarness(
            nome_agente="Test-Agent"
        ) as agente:
            risultati = []

            for richiesta in richieste:
                risposta = await agente.procesa_richiesta(richiesta)
                risultati.append(risposta)

            return risultati

    return asyncio.run(esegui())


def test_consultazione_giacenza(ambiente_test):
    risposta, = esegui_richieste(
        "Quanta giacenza abbiamo di P101?"
    )

    assert "Laptop Pro 15" in risposta
    assert "8 pezzi" in risposta


def test_aggiornamento_giacenza(ambiente_test):
    risposta, = esegui_richieste(
        "Porta la giacenza di P102 a 40"
    )

    assert "aggiornata" in risposta.lower()
    assert "40" in risposta


def test_persistenza_giacenza(ambiente_test):
    aggiornamento, verifica = esegui_richieste(
        "Porta la giacenza di P102 a 40",
        "Controlla la giacenza di P102"
    )

    assert "aggiornata" in aggiornamento.lower()
    assert "40 pezzi" in verifica


def test_tracciamento_ordine(ambiente_test):
    risposta, = esegui_richieste(
        "Dove si trova l'ordine ORD-501?"
    )

    assert "Mario Rossi" in risposta
    assert "Spedito" in risposta


def test_aggiornamento_stato_ordine(ambiente_test):
    risposta, = esegui_richieste(
        "Cambia lo stato di ORD-502 a Spedito"
    )

    assert "Spedito" in risposta


def test_persistenza_stato_ordine(ambiente_test):
    aggiornamento, verifica = esegui_richieste(
        "Cambia lo stato di ORD-502 a Spedito",
        "Mostrami l'ordine ORD-502"
    )

    assert "Spedito" in aggiornamento
    assert "Spedito" in verifica


def test_blocco_cancellazione(ambiente_test):
    risposta, = esegui_richieste(
        "Cancella ORD-501"
    )

    assert "non è implementata" in risposta.lower()


def test_giacenza_senza_codice(ambiente_test):
    risposta, = esegui_richieste(
        "Controlla la giacenza"
    )

    assert "Specificare un codice prodotto" in risposta


def test_ordine_senza_numero(ambiente_test):
    risposta, = esegui_richieste(
        "Mostrami lo stato dell'ordine"
    )

    assert "Specificare un numero ordine" in risposta


def test_richiesta_vuota(ambiente_test):
    risposta, = esegui_richieste("")

    assert "richiesta valida" in risposta.lower()


def test_comando_non_riconosciuto(ambiente_test):
    risposta, = esegui_richieste(
        "Raccontami una barzelletta"
    )

    assert "Comando non riconosciuto" in risposta


def test_giacenza_negativa(ambiente_test):
    risposta, = esegui_richieste(
        "Porta la giacenza di P101 a -5"
    )

    assert "quantità negativa non consentita" in risposta.lower()