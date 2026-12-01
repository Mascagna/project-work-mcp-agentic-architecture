import asyncio
import inspect
import json
import logging
import re
import sys
import uuid

from datetime import datetime, timezone
from pathlib import Path
from contextlib import AsyncExitStack
from typing import Any, Callable

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from llm_provider import LLMProvider
from ollama_provider import OllamaProvider


# ============================================================
# CONFIGURAZIONE
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

MAX_ITERAZIONI = 5

TOOL_DI_SCRITTURA = {
    "aggiorna_giacenza",
    "aggiorna_stato_ordine"
}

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

    def __init__(
        self,
        nome_agente="Assistente-Gestionale",
        provider: LLMProvider | None = None,
        confirmation_callback: Callable | None = None,
        max_iterazioni: int = MAX_ITERAZIONI
    ):

        self.nome_agente = nome_agente
        self.provider = provider
        self.confirmation_callback = confirmation_callback

        self.max_iterazioni = max(1, max_iterazioni)

        self.session = None
        self.exit_stack = AsyncExitStack()

        self.strumenti_mcp = {}
        self.tool_schemas = []

        self.server_params = StdioServerParameters(
            command=sys.executable,
            args=["mcp_server.py"],
            cwd=str(BASE_DIR)
        )

        self.audit_path = BASE_DIR / "agent_audit.jsonl"

        logging.info(
            "Inizializzazione Harness: %s",
            self.nome_agente
        )

    # ========================================================
    # CONNESSIONE MCP
    # ========================================================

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

        risposta = await self.session.list_tools()

        self.strumenti_mcp = {
            tool.name: tool
            for tool in risposta.tools
        }

        self.tool_schemas = [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": tool.input_schema
                }
            }
            for tool in risposta.tools
        ]

        logging.info("Connessione MCP stabilita.")

        print("Connessione al Server MCP stabilita!")
        print("Strumenti disponibili:")

        for nome in self.strumenti_mcp:
            print(f"- {nome}")

        if self.provider:
            print(
                f"\nProvider AI: {self.provider.get_provider_name()}"
            )

        return self

    async def __aexit__(self, exc_type, exc_value, traceback):

        logging.info("Chiusura della connessione MCP.")

        await self.exit_stack.aclose()

    # ========================================================
    # LOG JSON STRUTTURATO
    # ========================================================

    def _registra_evento(self, evento: str, dati: dict):

        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "evento": evento,
            "agente": self.nome_agente,
            "provider": (
                self.provider.get_provider_name()
                if self.provider else "Nessuno"
            ),
            **dati
        }

        try:
            with self.audit_path.open(
                "a",
                encoding="utf-8"
            ) as file:

                file.write(
                    json.dumps(
                        record,
                        ensure_ascii=False,
                        default=str
                    ) + "\n"
                )

        except OSError as errore:
            logging.error(
                "Impossibile scrivere il log JSON: %s",
                errore
            )

    # ========================================================
    # VALIDAZIONE PARAMETRI
    # ========================================================

    def _valida_parametri(
        self,
        nome_tool: str,
        parametri: Any
    ) -> tuple[bool, str]:

        if nome_tool not in self.strumenti_mcp:
            return False, "Strumento MCP non disponibile."

        if not isinstance(parametri, dict):
            return False, "I parametri devono essere un oggetto JSON."

        schema = self.strumenti_mcp[
            nome_tool
        ].input_schema

        proprieta = schema.get("properties", {})
        obbligatori = schema.get("required", [])

        for campo in obbligatori:

            if campo not in parametri:
                return False, (
                    f"Parametro obbligatorio mancante: {campo}"
                )

        if schema.get("additionalProperties") is False:

            for campo in parametri:

                if campo not in proprieta:
                    return False, (
                        f"Parametro non previsto: {campo}"
                    )

        for campo, valore in parametri.items():

            if campo not in proprieta:
                continue

            regola = proprieta[campo]
            tipo = regola.get("type")

            if tipo == "string" and not isinstance(valore, str):
                return False, f"{campo} deve essere una stringa."

            if tipo == "integer":

                if not isinstance(valore, int) or isinstance(valore, bool):
                    return False, f"{campo} deve essere un intero."

            if tipo == "number":

                if (
                    not isinstance(valore, (int, float))
                    or isinstance(valore, bool)
                ):
                    return False, f"{campo} deve essere numerico."

            if tipo == "boolean" and not isinstance(valore, bool):
                return False, f"{campo} deve essere booleano."

            if tipo == "array" and not isinstance(valore, list):
                return False, f"{campo} deve essere un array."

            if tipo == "object" and not isinstance(valore, dict):
                return False, f"{campo} deve essere un oggetto."

            if "enum" in regola and valore not in regola["enum"]:
                return False, (
                    f"Valore non ammesso per il parametro {campo}."
                )

        return True, "Parametri validi."

    # ========================================================
    # CONFERMA OPERAZIONI DI SCRITTURA
    # ========================================================

    async def _richiedi_conferma(
        self,
        nome_tool: str,
        parametri: dict
    ) -> bool:

        if nome_tool not in TOOL_DI_SCRITTURA:
            return True

        callback = (
            self.confirmation_callback
            or self._conferma_interattiva
        )

        risultato = callback(nome_tool, parametri)

        if inspect.isawaitable(risultato):
            risultato = await risultato

        confermato = risultato is True

        self._registra_evento(
            "conferma_operazione",
            {
                "strumento": nome_tool,
                "parametri": parametri,
                "confermato": confermato
            }
        )

        return confermato

    @staticmethod
    def _conferma_interattiva(
        nome_tool: str,
        parametri: dict
    ) -> bool:

        print("\n" + "=" * 55)
        print("CONFERMA OPERAZIONE")
        print("=" * 55)

        print(f"Operazione: {nome_tool}")
        print(
            json.dumps(
                parametri,
                indent=2,
                ensure_ascii=False
            )
        )

        risposta = input(
            "\nConfermi l'esecuzione? (s/n): "
        ).strip().lower()

        return risposta in {"s", "si", "sì"}

    # ========================================================
    # CHIAMATA STRUMENTI MCP
    # ========================================================

    async def _chiama_tool(self, nome_tool, parametri):

        self._registra_evento(
            "chiamata_mcp",
            {
                "strumento": nome_tool,
                "parametri": parametri
            }
        )

        try:

            risultato = await self.session.call_tool(
                nome_tool,
                parametri
            )

            contenuti = [
                elemento.text
                for elemento in risultato.content
                if hasattr(elemento, "text")
            ]

            risposta = "\n".join(contenuti)

            if risultato.is_error:

                self._registra_evento(
                    "errore_mcp",
                    {
                        "strumento": nome_tool,
                        "parametri": parametri,
                        "risultato": risposta
                    }
                )

                return {
                    "success": False,
                    "content": risposta or "Errore MCP."
                }

            self._registra_evento(
                "risultato_mcp",
                {
                    "strumento": nome_tool,
                    "parametri": parametri,
                    "risultato": risposta,
                    "success": True
                }
            )

            return {
                "success": True,
                "content": risposta
            }

        except Exception as errore:

            logging.exception(
                "Errore chiamata MCP: %s",
                nome_tool
            )

            self._registra_evento(
                "errore_mcp",
                {
                    "strumento": nome_tool,
                    "errore": str(errore)
                }
            )

            return {
                "success": False,
                "content": (
                    "Errore durante l'esecuzione dello strumento MCP."
                )
            }

    # ========================================================
    # CONVERSIONE ARGOMENTI TOOL
    # ========================================================

    @staticmethod
    def _estrai_argomenti(tool_call):

        funzione = tool_call.get("function", {})
        argomenti = funzione.get("arguments", {})

        if isinstance(argomenti, str):

            try:
                argomenti = json.loads(argomenti)

            except json.JSONDecodeError:
                raise ValueError(
                    "Gli argomenti dello strumento non sono JSON validi."
                )

        if not isinstance(argomenti, dict):
            raise ValueError(
                "Gli argomenti dello strumento devono essere un oggetto."
            )

        return (
            funzione.get("name"),
            argomenti
        )

    # ========================================================
    # CICLO AGENTICO AI
    # ========================================================

    async def _procesa_richiesta_ai(self, query: str) -> str:

        richiesta_id = str(uuid.uuid4())

        messaggi = [
            {
                "role": "system",
                "content": (
                    "Sei un assistente gestionale aziendale "
                    "che utilizza strumenti MCP per consultare "
                    "e aggiornare un sistema informativo.\n\n"

                    "Rispondi sempre in italiano.\n"
                    "Utilizza gli strumenti MCP quando necessario.\n"
                    "Non inventare informazioni aziendali.\n"
                    "Non dichiarare di aver eseguito operazioni "
                    "che non sono state completate.\n"
                    "Se mancano informazioni necessarie, "
                    "chiedile all'utente.\n"
                    "Se una richiesta non è supportata dagli "
                    "strumenti disponibili, spiegalo chiaramente.\n"
                    "Prima di modificare dati, attendi la conferma "
                    "dell'Agent Harness.\n"
                    "Non tentare di aggirare i controlli di sicurezza.\n"
                    "Non richiamare strumenti senza una necessità."
                )
            },
            {
                "role": "user",
                "content": query
            }
        ]

        token_totali = {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }

        self._registra_evento(
            "richiesta_utente",
            {
                "request_id": richiesta_id,
                "richiesta": query,
                "max_iterazioni": self.max_iterazioni
            }
        )

        for iterazione in range(1, self.max_iterazioni + 1):

            try:

                self._registra_evento(
                    "richiesta_modello",
                    {
                        "request_id": richiesta_id,
                        "iterazione": iterazione,
                        "messaggi": messaggi,
                        "strumenti_disponibili": [
                            tool["function"]["name"]
                            for tool in self.tool_schemas
                        ]
                    }
                )

                risposta_llm = await self.provider.chat(
                    messages=messaggi,
                    tools=self.tool_schemas
                )

                usage = risposta_llm.get("usage", {})

                for chiave in token_totali:
                    token_totali[chiave] += usage.get(chiave, 0)

                messaggio = risposta_llm.get("message", {})

                if not isinstance(messaggio, dict):
                    raise RuntimeError(
                        "Risposta del modello non valida."
                    )

                tool_calls = messaggio.get("tool_calls") or []

                self._registra_evento(
                    "risposta_modello",
                    {
                        "request_id": richiesta_id,
                        "iterazione": iterazione,
                        "modello": risposta_llm.get("model"),
                        "tool_calls": tool_calls,
                        "utilizzo_token": usage
                    }
                )

                # Nessuna chiamata a strumenti:
                # il modello ha terminato la risposta.

                if not tool_calls:

                    risposta = messaggio.get("content") or ""

                    if not risposta.strip():
                        risposta = (
                            "Non sono riuscito a elaborare "
                            "una risposta."
                        )

                    self._registra_evento(
                        "richiesta_completata",
                        {
                            "request_id": richiesta_id,
                            "iterazioni": iterazione,
                            "utilizzo_token_totale": token_totali
                        }
                    )

                    return risposta

                # Conserviamo il messaggio dell'assistente
                # senza eventuali campi di ragionamento interno.

                messaggio_assistente = {
                    "role": "assistant",
                    "content": messaggio.get("content") or "",
                    "tool_calls": tool_calls
                }

                messaggi.append(messaggio_assistente)

                # Esecuzione degli strumenti richiesti dal modello.

                for tool_call in tool_calls:

                    try:

                        nome_tool, parametri = (
                            self._estrai_argomenti(tool_call)
                        )

                    except ValueError as errore:

                        messaggi.append({
                            "role": "tool",
                            "tool_name": "strumento_non_valido",
                            "content": str(errore)
                        })

                        continue

                    if nome_tool not in self.strumenti_mcp:

                        messaggi.append({
                            "role": "tool",
                            "tool_name": nome_tool or "sconosciuto",
                            "content": (
                                "Errore: strumento MCP non disponibile."
                            )
                        })

                        continue

                    validi, errore_validazione = (
                        self._valida_parametri(
                            nome_tool,
                            parametri
                        )
                    )

                    if not validi:

                        messaggi.append({
                            "role": "tool",
                            "tool_name": nome_tool,
                            "content": (
                                f"Parametri non validi: "
                                f"{errore_validazione}"
                            )
                        })

                        self._registra_evento(
                            "parametri_non_validi",
                            {
                                "request_id": richiesta_id,
                                "strumento": nome_tool,
                                "parametri": parametri,
                                "errore": errore_validazione
                            }
                        )

                        continue

                    # Controllo umano prima delle scritture.

                    confermato = await self._richiedi_conferma(
                        nome_tool,
                        parametri
                    )

                    if not confermato:

                        risultato_tool = {
                            "success": False,
                            "content": (
                                "Operazione rifiutata dall'utente. "
                                "Nessuna modifica è stata eseguita."
                            )
                        }

                    else:

                        risultato_tool = await self._chiama_tool(
                            nome_tool,
                            parametri
                        )

                    messaggi.append({
                        "role": "tool",
                        "tool_name": nome_tool,
                        "content": json.dumps(
                            risultato_tool,
                            ensure_ascii=False
                        )
                    })

            except Exception as errore:

                logging.exception(
                    "Errore durante il ciclo agentico."
                )

                self._registra_evento(
                    "errore_agentico",
                    {
                        "request_id": richiesta_id,
                        "iterazione": iterazione,
                        "errore": str(errore)
                    }
                )

                return (
                    "Si è verificato un errore durante "
                    "l'elaborazione della richiesta."
                )

        self._registra_evento(
            "limite_iterazioni_raggiunto",
            {
                "request_id": richiesta_id,
                "max_iterazioni": self.max_iterazioni,
                "utilizzo_token_totale": token_totali
            }
        )

        return (
            "Ho raggiunto il limite massimo di elaborazione. "
            "La richiesta potrebbe richiedere ulteriori passaggi."
        )

    # ========================================================
    # ESTRAZIONE DATI - MODALITÀ COMPATIBILITÀ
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
    # CHIAMATA MCP - MODALITÀ COMPATIBILITÀ
    # ========================================================

    async def _chiama_tool_compatibilita(
        self,
        nome_tool,
        parametri
    ):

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
    # MODALITÀ COMPATIBILITÀ
    # ========================================================

    async def _procesa_richiesta_compatibilita(
        self,
        query: str
    ) -> str:

        if not query or not query.strip():
            return "Inserire una richiesta valida."

        query_norm = query.strip().lower()

        logging.info("Richiesta ricevuta: %s", query)

        try:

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

                return await self._chiama_tool_compatibilita(
                    "aggiorna_giacenza",
                    {
                        "codice_prodotto": codice,
                        "nuova_giacenza": quantita
                    }
                )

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

                return await self._chiama_tool_compatibilita(
                    "aggiorna_stato_ordine",
                    {
                        "numero_ordine": numero,
                        "nuovo_stato": nuovo_stato
                    }
                )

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

                return await self._chiama_tool_compatibilita(
                    "controlla_giacenza",
                    {
                        "codice_prodotto": codice
                    }
                )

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

                return await self._chiama_tool_compatibilita(
                    "traccia_ordine",
                    {
                        "numero_ordine": numero
                    }
                )

            return (
                "Comando non riconosciuto.\n"
                "Puoi consultare o aggiornare le giacenze, "
                "tracciare gli ordini oppure modificarne lo stato."
            )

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

    # ========================================================
    # API PUBBLICA
    # ========================================================

    async def procesa_richiesta(self, query: str) -> str:

        if not query or not query.strip():
            return "Inserire una richiesta valida."

        if self.provider:
            return await self._procesa_richiesta_ai(query)

        return await self._procesa_richiesta_compatibilita(query)

    async def processa_richiesta(self, query: str) -> str:
        """Alias con ortografia corretta del metodo pubblico."""
        return await self.procesa_richiesta(query)


# ============================================================
# INTERFACCIA INTERATTIVA
# ============================================================

async def main():

    print("=" * 60)
    print("       SISTEMA INFORMATIVO AZIENDALE")
    print("             AGENT HARNESS MCP")
    print("=" * 60)

    provider = OllamaProvider(
        model="qwen3:4b"
    )

    async with AgentHarness(
        provider=provider,
        max_iterazioni=MAX_ITERAZIONI
    ) as agente:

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