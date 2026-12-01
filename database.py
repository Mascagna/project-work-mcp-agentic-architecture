import sqlite3
import json

from pathlib import Path
from datetime import datetime, timezone


DB_PATH = Path(__file__).resolve().parent / "azienda.db"

STATI_ORDINE_VALIDI = [
    "In lavorazione",
    "Spedito",
    "Consegnato"
]


# ============================================================
# CONNESSIONE
# ============================================================

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# ============================================================
# AUDIT
# ============================================================

def registra_audit(azione, entita, identificativo,
                   parametri, esito, dettaglio):

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO audit_log (
                timestamp,
                attore,
                azione,
                entita,
                identificativo,
                parametri,
                esito,
                dettaglio
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            "AgentHarness",
            azione,
            entita,
            identificativo,
            json.dumps(parametri, ensure_ascii=False),
            int(esito),
            dettaglio
        ))


def get_audit_logs(limite=20):

    if not isinstance(limite, int) or isinstance(limite, bool):
        limite = 20

    limite = max(1, min(limite, 100))

    with get_connection() as conn:
        righe = conn.execute("""
            SELECT *
            FROM audit_log
            ORDER BY id DESC
            LIMIT ?
        """, (limite,)).fetchall()

        return [dict(riga) for riga in righe]


# ============================================================
# INIZIALIZZAZIONE DATABASE
# ============================================================

def init_db():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS prodotti (
                codice TEXT PRIMARY KEY,
                nome TEXT NOT NULL,
                giacenza INTEGER NOT NULL CHECK (giacenza >= 0),
                prezzo REAL NOT NULL CHECK (prezzo >= 0)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS ordini (
                numero_ordine TEXT PRIMARY KEY,
                cliente TEXT NOT NULL,
                stato TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS dettagli_ordine (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero_ordine TEXT NOT NULL,
                codice_prodotto TEXT NOT NULL,
                FOREIGN KEY (numero_ordine)
                    REFERENCES ordini(numero_ordine),
                FOREIGN KEY (codice_prodotto)
                    REFERENCES prodotti(codice),
                UNIQUE(numero_ordine, codice_prodotto)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                attore TEXT NOT NULL,
                azione TEXT NOT NULL,
                entita TEXT NOT NULL,
                identificativo TEXT,
                parametri TEXT,
                esito INTEGER NOT NULL,
                dettaglio TEXT
            )
        """)

        prodotti = [
            ("P101", "Laptop Pro 15", 8, 1200.0),
            ("P102", "Mouse Wireless", 25, 35.0),
            ("P103", "Tastiera Meccanica", 0, 89.0)
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO prodotti
            (codice, nome, giacenza, prezzo)
            VALUES (?, ?, ?, ?)
        """, prodotti)

        ordini = [
            ("ORD-501", "Mario Rossi", "Spedito"),
            ("ORD-502", "Luigi Bianchi", "In lavorazione")
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO ordini
            (numero_ordine, cliente, stato)
            VALUES (?, ?, ?)
        """, ordini)

        dettagli = [
            ("ORD-501", "P101"),
            ("ORD-502", "P102")
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO dettagli_ordine
            (numero_ordine, codice_prodotto)
            VALUES (?, ?)
        """, dettagli)


# ============================================================
# PRODOTTI
# ============================================================

def get_product(codice_prodotto):

    with get_connection() as conn:

        prodotto = conn.execute("""
            SELECT codice, nome, giacenza, prezzo
            FROM prodotti
            WHERE codice = ?
        """, (codice_prodotto.upper(),)).fetchone()

        return dict(prodotto) if prodotto else None


def search_products(nome_prodotto):

    if not isinstance(nome_prodotto, str) or not nome_prodotto.strip():
        return []

    termine = f"%{nome_prodotto.strip()}%"

    with get_connection() as conn:

        prodotti = conn.execute("""
            SELECT codice, nome, giacenza, prezzo
            FROM prodotti
            WHERE nome LIKE ? COLLATE NOCASE
            ORDER BY nome
        """, (termine,)).fetchall()

        return [dict(prodotto) for prodotto in prodotti]


# ============================================================
# AGGIORNAMENTO GIACENZE
# ============================================================

def update_stock(codice_prodotto, nuova_giacenza):

    codice = codice_prodotto.upper()

    if not isinstance(nuova_giacenza, int) or isinstance(nuova_giacenza, bool):
        registra_audit(
            "aggiorna_giacenza", "prodotto", codice,
            {"nuova_giacenza": str(nuova_giacenza)},
            False, "Quantità non intera."
        )
        return False

    if nuova_giacenza < 0:
        registra_audit(
            "aggiorna_giacenza", "prodotto", codice,
            {"nuova_giacenza": nuova_giacenza},
            False, "Quantità negativa non consentita."
        )
        return False

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE prodotti
            SET giacenza = ?
            WHERE codice = ?
        """, (nuova_giacenza, codice))

        aggiornato = cursor.rowcount > 0

    registra_audit(
        "aggiorna_giacenza",
        "prodotto",
        codice,
        {"nuova_giacenza": nuova_giacenza},
        aggiornato,
        "Giacenza aggiornata." if aggiornato
        else "Prodotto inesistente."
    )

    return aggiornato


# ============================================================
# ORDINI
# ============================================================

def get_order(numero_ordine):

    with get_connection() as conn:

        ordine = conn.execute("""
            SELECT
                o.numero_ordine,
                o.cliente,
                o.stato,
                GROUP_CONCAT(d.codice_prodotto) AS articoli
            FROM ordini o
            LEFT JOIN dettagli_ordine d
                ON o.numero_ordine = d.numero_ordine
            WHERE o.numero_ordine = ?
            GROUP BY
                o.numero_ordine,
                o.cliente,
                o.stato
        """, (numero_ordine.upper(),)).fetchone()

        if not ordine:
            return None

        risultato = dict(ordine)

        risultato["articoli"] = (
            risultato["articoli"].split(",")
            if risultato["articoli"]
            else []
        )

        return risultato


# ============================================================
# AGGIORNAMENTO STATO ORDINE
# ============================================================

def update_order_status(numero_ordine, nuovo_stato):

    numero = numero_ordine.upper()

    stati = {
        stato.lower(): stato
        for stato in STATI_ORDINE_VALIDI
    }

    stato_canonico = stati.get(nuovo_stato.strip().lower())

    if not stato_canonico:

        registra_audit(
            "aggiorna_stato_ordine",
            "ordine",
            numero,
            {"nuovo_stato": nuovo_stato},
            False,
            "Stato non ammesso."
        )

        return False

    with get_connection() as conn:

        cursor = conn.execute("""
            UPDATE ordini
            SET stato = ?
            WHERE numero_ordine = ?
        """, (stato_canonico, numero))

        aggiornato = cursor.rowcount > 0

    registra_audit(
        "aggiorna_stato_ordine",
        "ordine",
        numero,
        {"nuovo_stato": stato_canonico},
        aggiornato,
        "Stato aggiornato." if aggiornato
        else "Ordine inesistente."
    )

    return aggiornato


# ============================================================
# TEST
# ============================================================

if __name__ == "__main__":

    init_db()

    print("Database aziendale inizializzato.")
    print("Database:", DB_PATH)

    print("\nProdotto P101:")
    print(get_product("P101"))

    print("\nRicerca Laptop:")
    print(search_products("Laptop"))

    print("\nOrdine ORD-502:")
    print(get_order("ORD-502"))

    print("\nUltime operazioni:")
    for operazione in get_audit_logs(5):
        print(operazione)