from fastmcp import FastMCP

from database import (
    init_db,
    get_product,
    get_order,
    update_stock,
    update_order_status,
    get_audit_logs
)


mcp = FastMCP("Azienda-System-MCP")

init_db()


# ============================================================
# CONTROLLO GIACENZA
# ============================================================

@mcp.tool()
def controlla_giacenza(codice_prodotto: str) -> str:

    prodotto = get_product(codice_prodotto)

    if not prodotto:
        return f"Prodotto {codice_prodotto.upper()} non trovato."

    return (
        f"Prodotto: {prodotto['nome']} | "
        f"Giacenza: {prodotto['giacenza']} pezzi | "
        f"Prezzo: EUR {prodotto['prezzo']:.2f}"
    )


# ============================================================
# AGGIORNAMENTO GIACENZA
# ============================================================

@mcp.tool()
def aggiorna_giacenza(
    codice_prodotto: str,
    nuova_giacenza: int
) -> str:

    aggiornato = update_stock(
        codice_prodotto,
        nuova_giacenza
    )

    if not aggiornato:
        return "Aggiornamento non riuscito. Controllare codice e quantità."

    prodotto = get_product(codice_prodotto)

    return (
        f"Giacenza aggiornata: {prodotto['nome']} | "
        f"Nuova quantità: {prodotto['giacenza']}"
    )


# ============================================================
# TRACCIAMENTO ORDINE
# ============================================================

@mcp.tool()
def traccia_ordine(numero_ordine: str) -> str:

    ordine = get_order(numero_ordine)

    if not ordine:
        return f"Ordine {numero_ordine.upper()} non trovato."

    articoli = ", ".join(ordine["articoli"])

    return (
        f"Ordine {ordine['numero_ordine']} | "
        f"Cliente: {ordine['cliente']} | "
        f"Stato: {ordine['stato']} | "
        f"Articoli: {articoli}"
    )


# ============================================================
# AGGIORNAMENTO ORDINE
# ============================================================

@mcp.tool()
def aggiorna_stato_ordine(
    numero_ordine: str,
    nuovo_stato: str
) -> str:

    aggiornato = update_order_status(
        numero_ordine,
        nuovo_stato
    )

    if not aggiornato:
        return (
            "Aggiornamento non riuscito. "
            "Controllare numero ordine e stato."
        )

    ordine = get_order(numero_ordine)

    return (
        f"Ordine aggiornato: {ordine['numero_ordine']} | "
        f"Nuovo stato: {ordine['stato']}"
    )


# ============================================================
# CONSULTAZIONE AUDIT
# ============================================================

@mcp.tool()
def consulta_audit(limite: int = 20) -> str:

    operazioni = get_audit_logs(limite)

    if not operazioni:
        return "Nessuna operazione registrata."

    righe = []

    for op in operazioni:

        esito = "SUCCESSO" if op["esito"] else "ERRORE"

        righe.append(
            f"ID: {op['id']} | "
            f"Data: {op['timestamp']} | "
            f"Azione: {op['azione']} | "
            f"Entità: {op['entita']} | "
            f"ID oggetto: {op['identificativo']} | "
            f"Esito: {esito} | "
            f"Dettaglio: {op['dettaglio']}"
        )

    return "\n".join(righe)


# ============================================================
# AVVIO
# ============================================================

if __name__ == "__main__":
    mcp.run()