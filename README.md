# Architettura agentica per il sistema informativo aziendale

## Descrizione
Prototipo software sviluppato nell'ambito del Project Work Pegaso per la gestione di alcune attività di un sistema informativo aziendale.

Il sistema integra un Agent Harness, un server MCP (Model Context Protocol) e un database SQLite.

## Funzionalità
- Consultazione delle giacenze.
- Aggiornamento delle giacenze.
- Consultazione degli ordini.
- Aggiornamento dello stato degli ordini.
- Registrazione delle operazioni tramite audit log.

## Architettura

### Agent Harness
Il componente `agent_harness.py` riceve le richieste in linguaggio naturale, le interpreta attraverso regole e parole chiave e seleziona lo strumento MCP appropriato.

L'orchestrazione è deterministica e non utilizza attualmente un modello linguistico. La comunicazione avviene tramite STDIO.

### Server MCP
Il componente `mcp_server.py` espone cinque strumenti:
- `controlla_giacenza`
- `aggiorna_giacenza`
- `traccia_ordine`
- `aggiorna_stato_ordine`
- `consulta_audit`

### Database
Il componente `database.py` gestisce la persistenza attraverso SQLite.

Le tabelle sono:
- `prodotti`
- `ordini`
- `dettagli_ordine`
- `audit_log`

Sono implementati controlli sulle quantità, sugli stati degli ordini e sull'integrità referenziale.

## Tecnologie
- Python 3.12
- FastMCP
- Model Context Protocol
- SQLite
- Pytest
- asyncio

## Installazione
Creare un ambiente virtuale e installare le dipendenze:

    python -m venv .venv
    .venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt

## Avvio

Inizializzare il database:

    python database.py

Avviare il sistema:

    python agent_harness.py

## Test

Eseguire:

    python -m pytest tests -v

La suite comprende 29 test automatici:
- 16 test del database.
- 1 test di integrazione MCP.
- 12 test dell'Agent Harness.

## Limiti
Il progetto è un prototipo dimostrativo, non un sistema ERP pronto per la produzione.

L'interpretazione delle richieste è basata su regole e parole chiave. Il database contiene dati dimostrativi. Non sono implementate autenticazione multiutente, integrazioni con gestionali esterni o cancellazione degli ordini.

## Sviluppi futuri
- Integrazione di un modello linguistico.
- Migrazione a PostgreSQL o MySQL.
- Integrazione con API aziendali.
- Autenticazione e autorizzazione.
- Interfaccia grafica.

## Contesto accademico
Corso di laurea in Informatica per le Aziende Digitali (L-31), Università Telematica Pegaso.

Titolo: Architettura agentica per il sistema informativo aziendale: sviluppo di un Server MCP e Harness di orchestrazione per la gestione di inventario e ordini.