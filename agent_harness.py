import asyncio
import logging
import re
import sys

from pathlib import Path
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


# ============================================================
# CONFIGURAZIONE LOGGING E AUDIT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

logging.basicConfig(
    filename=BASE_DIR / "agent_audit.log",
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] - %(message)s",
    encoding="utf-8"
)


# ============================================================
# AGENT HARNESS
# ============================================================

class AgentHarness:

    def __init__(self, nome_agente="Assistente-Gestionale"):

        self.nome_agente = nome_agente
        self.session = None
        self.exit_stack = AsyncExitStack()

        self.server_params = StdioServerParameters(
            command=sys.executable,
            args=["mcp_server.py"],
            cwd=str(BASE_DIR)
        )

        logging.info(f"Inizializzazione Harness: {self.nome_agente}")

    async def __aenter__(self):

        read_stream, write_stream = (
            await self.exit_stack.enter_async_context(
                stdio_client(self.server_params)
            )
        )

        self.session = await self.exit_stack.enter_async_context(
            ClientSession(read_stream, write_stream)
        )

        await self.session.initialize()

        strumenti = await self.session.list_tools()

        logging.info("Connessione MCP stabilita.")
        logging.info(
            "Strumenti disponibili: %s",
            [tool.name for tool in strumenti.tools]
        )

        print("Connessione al Server MCP stabilita!")
        print("Strumenti disponibili:")

        for strumento in strumenti.tools:
            print(f"- {strumento.name}")

        return self

    async def __aexit__(self, exc_type, exc_value, traceback):

        logging.info("Chiusura della connessione MCP.")
        await self.exit_stack.aclose()

    # ========================================================
    # ESTRAZIONE DATI
    # ========================================================

    def _estrai_codice_prodotto(self, testo):

        match = re.search(r"\bP\d{3}\b", testo.upper())

        return match.group(0) if match else None

    def _estrai_numero_ordine(self, testo):

        match = re.search(r"\bORD-\d{3}\b", testo.upper())

        return match.group(0) if match else None

    def _estrai_quantita(self, testo):

        numeri = re.findall(
            r"(?<![A-Za-z0-9])-?\d+\b",
            testo
        )

        if not numeri:
            return None

        return int(numeri[-1])

    def _estrai_nuovo_stato(self, testo):

        match = re.search(
            r"\b(?:a|in|come)\s+(.+?)\s*$",
            testo.strip(),
            re.IGNORECASE
        )

        if not match:
            return None

        stato = match.group(1).strip(" .,!?:;")

        return stato if stato else None

    # ========================================================
    # CHIAMATA STRUMENTI MCP
    # ========================================================

    async def _chiama_tool(self, nome_tool, parametri):

        logging.info(
            "Invocazione MCP: %s | Parametri: %s",
            nome_tool,
            parametri
        )

        risultato = await self.session.call_tool(
            nome_tool,
            parametri
        )

        if risultato.is_error:

            logging.error(
                "Errore durante l'esecuzione del tool %s",
                nome_tool
            )

            return "Errore durante l'esecuzione dello strumento MCP."

        contenuti = [
            elemento.text
            for elemento in risultato.content
            if hasattr(elemento, "text")
        ]

        risposta = "\n".join(contenuti)

        logging.info("Risultato MCP: %s", risposta)

        return risposta

    # ========================================================
    # ELABORAZIONE RICHIESTE
    # ========================================================

    async def procesa_richiesta(self, query: str) -> str:

        if not query or not query.strip():
            return "Inserire una richiesta valida."

        query_norm = query.strip().lower()

        logging.info("Richiesta ricevuta: %s", query)

        try:

            # ------------------------------------------------
            # 1. AGGIORNAMENTO GIACENZA
            # ------------------------------------------------

            parole_modifica = [
                "aggiorna",
                "aggiornare",
                "modifica",
                "modificare",
                "imposta",
                "impostare",
                "porta"
            ]

            if (
                any(p in query_norm for p in parole_modifica)
                and any(p in query_norm for p in [
                    "giacenza",
                    "quantità",
                    "quantita",
                    "scorta"
                ])
            ):

                codice = self._estrai_codice_prodotto(query)
                quantita = self._estrai_quantita(query)

                if not codice:
                    return (
                        "Specificare un codice prodotto valido, "
                        "ad esempio P101."
                    )

                if quantita is None:
                    return "Specificare la nuova quantità desiderata."

                if quantita < 0:
                    risposta = (
                        "Quantità negativa non consentita. "
                        "Specificare un valore pari o superiore a zero."
                    )

                    logging.warning(
                        "Aggiornamento giacenza rifiutato: %s",
                        query
                    )

                    return risposta

                return await self._chiama_tool(
                    "aggiorna_giacenza",
                    {
                        "codice_prodotto": codice,
                        "nuova_giacenza": quantita
                    }
                )

            # ------------------------------------------------
            # 2. AGGIORNAMENTO STATO ORDINE
            # ------------------------------------------------

            if (
                any(p in query_norm for p in [
                    "aggiorna",
                    "aggiornare",
                    "modifica",
                    "modificare",
                    "imposta",
                    "impostare",
                    "cambia",
                    "cambiare"
                ])
                and "stato" in query_norm
            ):

                numero = self._estrai_numero_ordine(query)
                nuovo_stato = self._estrai_nuovo_stato(query)

                if not numero:
                    return (
                        "Specificare un numero ordine valido, "
                        "ad esempio ORD-501."
                    )

                if not nuovo_stato:
                    return "Specificare il nuovo stato dell'ordine."

                return await self._chiama_tool(
                    "aggiorna_stato_ordine",
                    {
                        "numero_ordine": numero,
                        "nuovo_stato": nuovo_stato
                    }
                )

            # ------------------------------------------------
            # 3. OPERAZIONI NON IMPLEMENTATE
            # ------------------------------------------------

            if any(p in query_norm for p in [
                "cancellare",
                "cancella",
                "eliminare",
                "elimina",
                "annullare",
                "annulla"
            ]):

                risposta = (
                    "Operazione non disponibile: "
                    "la cancellazione degli ordini non è implementata."
                )

                logging.warning(risposta)

                return risposta

            # ------------------------------------------------
            # 4. CONSULTAZIONE GIACENZA
            # ------------------------------------------------

            if any(p in query_norm for p in [
                "giacenza",
                "disponibilità",
                "disponibilita",
                "scorta",
                "magazzino"
            ]):

                codice = self._estrai_codice_prodotto(query)

                if not codice:
                    return (
                        "Specificare un codice prodotto valido, "
                        "ad esempio P101."
                    )

                return await self._chiama_tool(
                    "controlla_giacenza",
                    {
                        "codice_prodotto": codice
                    }
                )

            # ------------------------------------------------
            # 5. TRACCIAMENTO ORDINE
            # ------------------------------------------------

            if any(p in query_norm for p in [
                "ordine",
                "spedizione",
                "stato",
                "consegna"
            ]):

                numero = self._estrai_numero_ordine(query)

                if not numero:
                    return (
                        "Specificare un numero ordine valido, "
                        "ad esempio ORD-501."
                    )

                return await self._chiama_tool(
                    "traccia_ordine",
                    {
                        "numero_ordine": numero
                    }
                )

            # ------------------------------------------------
            # 6. COMANDO NON RICONOSCIUTO
            # ------------------------------------------------

            risposta = (
                "Comando non riconosciuto.\n"
                "Puoi consultare o aggiornare le giacenze, "
                "tracciare gli ordini oppure modificarne lo stato."
            )

            logging.info(risposta)

            return risposta

        except Exception as errore:

            logging.error(
                "Errore Harness: %s",
                errore,
                exc_info=True
            )

            return (
                "Errore interno durante l'elaborazione "
                "della richiesta."
            )


# ============================================================
# INTERFACCIA INTERATTIVA
# ============================================================

async def main():

    print("=" * 60)
    print("       SISTEMA INFORMATIVO AZIENDALE")
    print("             AGENT HARNESS MCP")
    print("=" * 60)

    async with AgentHarness() as agente:

        print("\nSistema pronto.")
        print("Scrivi una richiesta oppure digita 'esci' per terminare.")

        while True:

            richiesta = input("\n[UTENTE]: ").strip()

            if richiesta.lower() in ["esci", "exit", "quit"]:
                print("\nChiusura del sistema.")
                break

            risposta = await agente.procesa_richiesta(richiesta)

            print("\n[ASSISTENTE]:")
            print(risposta)


if __name__ == "__main__":

    asyncio.run(main())