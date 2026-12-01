import asyncio
import shutil
import sys

from pathlib import Path

import pytest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


BASE_DIR = Path(__file__).resolve().parent.parent

STRUMENTI_ATTESI = {
    "controlla_giacenza",
    "aggiorna_giacenza",
    "traccia_ordine",
    "aggiorna_stato_ordine",
    "consulta_audit"
}


@pytest.fixture
def progetto_temporaneo(tmp_path):
    """
    Copia database.py e mcp_server.py in una directory temporanea.
    Il server MCP utilizzerÃ  un database separato.
    """

    shutil.copy2(BASE_DIR / "database.py", tmp_path)
    shutil.copy2(BASE_DIR / "mcp_server.py", tmp_path)

    return tmp_path


def estrai_testo_risultato(risultato):
    return "\n".join(
        elemento.text
        for elemento in risultato.content
        if hasattr(elemento, "text")
    )


def test_integrazione_completa_mcp(progetto_temporaneo):

    async def esegui_test():

        parametri = StdioServerParameters(
            command=sys.executable,
            args=["mcp_server.py"],
            cwd=str(progetto_temporaneo)
        )

        async with stdio_client(parametri) as streams:

            read_stream, write_stream = streams

            async with ClientSession(
                read_stream,
                write_stream
            ) as session:

                await session.initialize()

                # ==========================================
                # 1. VERIFICA CONNESSIONE E STRUMENTI
                # ==========================================

                risposta = await session.list_tools()

                strumenti = {
                    tool.name
                    for tool in risposta.tools
                }

                assert strumenti == STRUMENTI_ATTESI

                # ==========================================
                # 2. CONSULTAZIONE GIACENZA
                # ==========================================

                risultato = await session.call_tool(
                    "controlla_giacenza",
                    {"codice_prodotto": "P101"}
                )

                testo = estrai_testo_risultato(risultato)

                assert not risultato.is_error
                assert "Laptop Pro 15" in testo
                assert "8 pezzi" in testo

                # ==========================================
                # 3. PRODOTTO INESISTENTE
                # ==========================================

                risultato = await session.call_tool(
                    "controlla_giacenza",
                    {"codice_prodotto": "P999"}
                )

                testo = estrai_testo_risultato(risultato)

                assert "non trovato" in testo.lower()

                # ==========================================
                # 4. AGGIORNAMENTO GIACENZA
                # ==========================================

                risultato = await session.call_tool(
                    "aggiorna_giacenza",
                    {
                        "codice_prodotto": "P101",
                        "nuova_giacenza": 20
                    }
                )

                testo = estrai_testo_risultato(risultato)

                assert not risultato.is_error
                assert "20" in testo

                # Verifica persistenza attraverso MCP.

                risultato = await session.call_tool(
                    "controlla_giacenza",
                    {"codice_prodotto": "P101"}
                )

                assert "20 pezzi" in estrai_testo_risultato(risultato)

                # ==========================================
                # 5. RIFIUTO GIACENZA NEGATIVA
                # ==========================================

                risultato = await session.call_tool(
                    "aggiorna_giacenza",
                    {
                        "codice_prodotto": "P101",
                        "nuova_giacenza": -5
                    }
                )

                assert "non riuscito" in estrai_testo_risultato(
                    risultato
                ).lower()

                # ==========================================
                # 6. CONSULTAZIONE ORDINE
                # ==========================================

                risultato = await session.call_tool(
                    "traccia_ordine",
                    {"numero_ordine": "ORD-501"}
                )

                testo = estrai_testo_risultato(risultato)

                assert "Mario Rossi" in testo
                assert "Spedito" in testo

                # ==========================================
                # 7. AGGIORNAMENTO STATO ORDINE
                # ==========================================

                risultato = await session.call_tool(
                    "aggiorna_stato_ordine",
                    {
                        "numero_ordine": "ORD-502",
                        "nuovo_stato": "Consegnato"
                    }
                )

                assert "Consegnato" in estrai_testo_risultato(
                    risultato
                )

                # ==========================================
                # 8. RIFIUTO STATO NON VALIDO
                # ==========================================

                risultato = await session.call_tool(
                    "aggiorna_stato_ordine",
                    {
                        "numero_ordine": "ORD-502",
                        "nuovo_stato": "Annullato"
                    }
                )

                assert "non riuscito" in estrai_testo_risultato(
                    risultato
                ).lower()

                # ==========================================
                # 9. ORDINE INESISTENTE
                # ==========================================

                risultato = await session.call_tool(
                    "traccia_ordine",
                    {"numero_ordine": "ORD-999"}
                )

                assert "non trovato" in estrai_testo_risultato(
                    risultato
                ).lower()

                # ==========================================
                # 10. CONSULTAZIONE AUDIT
                # ==========================================

                risultato = await session.call_tool(
                    "consulta_audit",
                    {"limite": 20}
                )

                testo = estrai_testo_risultato(risultato)

                assert "aggiorna_giacenza" in testo
                assert "aggiorna_stato_ordine" in testo
                assert "SUCCESSO" in testo
                assert "ERRORE" in testo

    asyncio.run(esegui_test())
