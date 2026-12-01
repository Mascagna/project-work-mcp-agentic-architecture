# Architettura agentica per il sistema informativo aziendale

**Project Work PW 26 – Università Telematica Pegaso**
Corso di laurea in Informatica per le Aziende Digitali (L-31)

## Descrizione

Il progetto consiste nello sviluppo di un prototipo di agente AI capace di interagire con un sistema informativo aziendale dimostrativo attraverso il protocollo Model Context Protocol (MCP).

L'applicazione consente di formulare richieste in linguaggio naturale per consultare le giacenze di magazzino, ricercare prodotti, verificare gli ordini e aggiornare alcune informazioni aziendali.

L'architettura integra:
- un database relazionale SQLite;
- un server MCP realizzato con FastMCP;
- un Agent Harness sviluppato in Python;
- un modello linguistico locale eseguito tramite Ollama;
- un sistema di conferma umana per le operazioni di scrittura;
- un sistema di logging strutturato.

## Funzionalità

Il sistema espone sei strumenti MCP:

| Strumento | Funzionalità |
|---|---|
| `cerca_prodotto` | Ricerca prodotti tramite nome o parte del nome. |
| `controlla_giacenza` | Consulta la disponibilità di un prodotto. |
| `aggiorna_giacenza` | Modifica la giacenza di un prodotto. |
| `traccia_ordine` | Consulta le informazioni di un ordine. |
| `aggiorna_stato_ordine` | Modifica lo stato di un ordine. |
| `consulta_audit` | Consulta le registrazioni delle operazioni. |

Le operazioni di scrittura richiedono una conferma esplicita dell'utente prima dell'esecuzione.

## Architettura

### Database – `database.py`

Gestisce la persistenza attraverso SQLite.

Le tabelle implementate sono:
- `prodotti`
- `ordini`
- `dettagli_ordine`
- `audit_log`

I dati utilizzati sono sintetici e destinati esclusivamente alla dimostrazione.

### Server MCP – `mcp_server.py`

Realizzato con FastMCP, espone le funzionalità applicative attraverso sei strumenti invocabili dall'Agent Harness.

### Agent Harness – `agent_harness.py`

È il componente responsabile dell'orchestrazione dell'agente.

Gestisce:
- comunicazione con il modello linguistico;
- recupero e selezione degli strumenti MCP;
- validazione dei parametri;
- esecuzione delle chiamate agli strumenti;
- conferma preventiva delle operazioni di scrittura;
- gestione degli errori;
- limite massimo di iterazioni;
- registrazione strutturata degli eventi.

Il ciclo dell'agente è implementato direttamente in Python, senza utilizzare framework agentici come LangChain, LangGraph o CrewAI.

### Provider LLM

Il progetto utilizza un'astrazione del provider definita in `llm_provider.py`.

L'integrazione con Ollama è implementata in `ollama_provider.py`, consentendo di utilizzare un modello linguistico locale senza vincolare l'Agent Harness a uno specifico servizio.

Modello utilizzato nelle prove:

`qwen3:4b`

### Logging

Gli eventi dell'agente vengono registrati attraverso:
- `agent_audit.log`
- `agent_audit.jsonl`

Il log JSON Lines registra le principali fasi dell'esecuzione, comprese richieste, risposte del modello, chiamate MCP, risultati e conferme dell'utente.

I file di log generati localmente non sono inclusi nel repository.

## Tecnologie utilizzate

- Python 3.12
- SQLite
- FastMCP
- Model Context Protocol
- Ollama
- Qwen3:4b
- asyncio
- pytest
- PlantUML
- Git e GitHub

## Struttura del progetto

```text
progetto_26/
│
├── agent_harness.py
├── database.py
├── mcp_server.py
├── llm_provider.py
├── ollama_provider.py
├── requirements.txt
│
├── tests/
│   ├── test_agent_harness.py
│   ├── test_database.py
│   ├── test_mcp_integration.py
│   └── test_ai_agent.py
│
└── docs/
    └── diagrammi/
        ├── 01_use_case.puml
        ├── 01_use_case.png
        ├── 02_classi.puml
        ├── 02_classi.png
        ├── 03_sequenza.puml
        ├── 03_sequenza.png
        ├── 04_schema_er.puml
        └── 04_schema_er.png
```

## Installazione

Clonare il repository:

```bash
git clone https://github.com/Mascagna/project-work-mcp-agentic-architecture.git
cd project-work-mcp-agentic-architecture
```

Creare e attivare un ambiente virtuale:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Installare le dipendenze:

```bash
python -m pip install -r requirements.txt
```

È necessario avere Ollama installato e avviato.

Scaricare il modello:

```bash
ollama pull qwen3:4b
```

## Avvio

Avviare l'agente:

```bash
python agent_harness.py
```

L'applicazione utilizza il modello locale configurato nel provider Ollama e avvia il server MCP tramite comunicazione STDIO.

## Test

Eseguire l'intera suite:

```bash
python -m pytest -v
```

La suite comprende **38 test automatici**:

| Suite | Test |
|---|---:|
| Database | 16 |
| Integrazione MCP | 1 |
| Agent Harness | 12 |
| Agente AI | 9 |
| **Totale** | **38** |

## Diagrammi UML

I diagrammi sono disponibili nella cartella `docs/diagrammi/`.

Sono inclusi:
1. Diagramma dei casi d'uso.
2. Diagramma delle classi/componenti.
3. Diagramma di sequenza.
4. Schema entità-relazioni del database.

Sono disponibili sia i sorgenti PlantUML (`.puml`) sia le relative immagini esportate (`.png`).

## Limiti del prototipo

Il progetto ha finalità didattiche e dimostrative e non rappresenta un sistema ERP pronto per l'utilizzo in produzione.

Non sono attualmente implementati:
- autenticazione multiutente;
- gestione avanzata delle autorizzazioni;
- integrazione con gestionali aziendali esterni;
- gestione completa del ciclo logistico e degli ordini;
- interfaccia grafica web.

## Contesto accademico

Elaborato realizzato nell'ambito del Project Work PW 26 del corso di laurea in Informatica per le Aziende Digitali (L-31), Università Telematica Pegaso.

**Titolo:** Architettura agentica per il sistema informativo aziendale: sviluppo di un Server MCP e Harness di orchestrazione per la gestione di inventario e ordini.