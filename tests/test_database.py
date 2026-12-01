import sqlite3
import pytest
import database


@pytest.fixture
def db_test(tmp_path, monkeypatch):
    """
    Crea un database SQLite temporaneo per ogni test.
    Non modifica mai il database aziendale.
    """
    percorso_db = tmp_path / "test_azienda.db"
    monkeypatch.setattr(database, "DB_PATH", percorso_db)
    database.init_db()
    return database


# ============================================================
# 1. INIZIALIZZAZIONE DATABASE
# ============================================================

def test_inizializzazione_database(db_test):
    prodotto = db_test.get_product("P101")

    assert prodotto is not None
    assert prodotto["nome"] == "Laptop Pro 15"
    assert prodotto["giacenza"] == 8


# ============================================================
# 2. GESTIONE PRODOTTI
# ============================================================

def test_prodotto_inesistente(db_test):
    assert db_test.get_product("P999") is None


def test_aggiornamento_giacenza(db_test):
    risultato = db_test.update_stock("P101", 20)

    assert risultato is True
    assert db_test.get_product("P101")["giacenza"] == 20


def test_rifiuto_giacenza_negativa(db_test):
    risultato = db_test.update_stock("P101", -5)

    assert risultato is False
    assert db_test.get_product("P101")["giacenza"] == 8


def test_rifiuto_quantita_non_intera(db_test):
    risultato = db_test.update_stock("P101", 5.5)

    assert risultato is False
    assert db_test.get_product("P101")["giacenza"] == 8


def test_aggiornamento_prodotto_inesistente(db_test):
    risultato = db_test.update_stock("P999", 20)

    assert risultato is False

    audit = db_test.get_audit_logs(1)

    assert audit[0]["esito"] == 0
    assert audit[0]["dettaglio"] == "Prodotto inesistente."


# ============================================================
# 3. GESTIONE ORDINI
# ============================================================

def test_consultazione_ordine(db_test):
    ordine = db_test.get_order("ORD-501")

    assert ordine is not None
    assert ordine["cliente"] == "Mario Rossi"
    assert ordine["stato"] == "Spedito"


def test_ordine_inesistente(db_test):
    assert db_test.get_order("ORD-999") is None


def test_aggiornamento_stato_ordine(db_test):
    risultato = db_test.update_order_status(
        "ORD-502",
        "Consegnato"
    )

    assert risultato is True
    assert db_test.get_order("ORD-502")["stato"] == "Consegnato"


def test_rifiuto_stato_non_valido(db_test):
    risultato = db_test.update_order_status(
        "ORD-502",
        "Annullato"
    )

    assert risultato is False
    assert db_test.get_order("ORD-502")["stato"] == "In lavorazione"


def test_aggiornamento_ordine_inesistente(db_test):
    risultato = db_test.update_order_status(
        "ORD-999",
        "Spedito"
    )

    assert risultato is False

    audit = db_test.get_audit_logs(1)

    assert audit[0]["esito"] == 0
    assert audit[0]["dettaglio"] == "Ordine inesistente."


# ============================================================
# 4. PERSISTENZA DATI
# ============================================================

def test_persistenza_giacenza_dopo_riapertura_connessione(db_test):
    db_test.update_stock("P101", 35)

    # La funzione get_product apre una nuova connessione SQLite.
    prodotto = db_test.get_product("P101")

    assert prodotto["giacenza"] == 35


def test_persistenza_stato_ordine_dopo_riapertura_connessione(db_test):
    db_test.update_order_status("ORD-501", "Consegnato")

    ordine = db_test.get_order("ORD-501")

    assert ordine["stato"] == "Consegnato"


# ============================================================
# 5. AUDIT LOG
# ============================================================

def test_registrazione_audit(db_test):
    db_test.update_stock("P101", 20)

    operazioni = db_test.get_audit_logs(10)

    assert len(operazioni) == 1
    assert operazioni[0]["azione"] == "aggiorna_giacenza"
    assert operazioni[0]["esito"] == 1
    assert operazioni[0]["identificativo"] == "P101"


def test_limite_consultazione_audit(db_test):
    db_test.update_stock("P101", 10)
    db_test.update_stock("P101", 15)
    db_test.update_stock("P101", 20)

    operazioni = db_test.get_audit_logs(2)

    assert len(operazioni) == 2

    # Gli eventi devono essere restituiti dal più recente.
    assert operazioni[0]["parametri"] == '{"nuova_giacenza": 20}'
    assert operazioni[1]["parametri"] == '{"nuova_giacenza": 15}'


# ============================================================
# 6. INTEGRITA' REFERENZIALE
# ============================================================

def test_integrita_referenziale_dettagli_ordine(db_test):
    with pytest.raises(sqlite3.IntegrityError):
        with db_test.get_connection() as conn:
            conn.execute("""
                INSERT INTO dettagli_ordine (
                    numero_ordine,
                    codice_prodotto
                )
                VALUES (?, ?)
            """, ("ORD-501", "P999"))