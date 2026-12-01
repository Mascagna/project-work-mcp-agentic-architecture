from fastmcp import FastMCP

from database import (
    init_db,
    get_product,
    search_products,
    get_order,
    update_stock,
    update_order_status,
    get_audit_logs
)


mcp = FastMCP("Azienda-System-MCP")

init_db()


# ============================================================
# RICERCA PRODOTTI
# ============================================================

@mcp.tool()
def cerca_prodotto(nome_prodotto: str) -> str:
    """
    Cerca un prodotto attraverso il suo nome o una parte del nome.
    Restituisce codice, nome, giacenza e prezzo.
    """

    prodotti = search_products(nome_prodotto)

    if not prodotti:
        return f"Nessun prodotto trovato per: {nome_prodotto}"

    risultati = []

    for prodotto in prodotti:
        risultati.append(
            f"Codice: {prodotto['codice']} | "
            f"Nome: {prodotto['nome']} | "
            f"Giacenza: {prodotto['giacenza']} pezzi | "
            f"Prezzo: {prodotto['prezzo']:.2f} euro"
        )

    return "\n".join(risultati)


# ============================================================
# CONTROLLO GIACENZA
# ============================================================

@mcp.tool()
def controlla_giacenza(codice_prodotto: str) -> str:
    """Consulta la disponibilità di un prodotto tramite codice."""

    prodotto = get_product(codice_prodotto)

    if not prodotto:
        return f"Prodotto {codice_prodotto} non trovato."

    return (
        f"Prodotto: {prodotto['nome']}\n"
        f"Codice: {prodotto['codice']}\n"
        f"Giacenza disponibile: {prodotto['giacenza']} pezzi\n"
        f"Prezzo: {prodotto['prezzo']:.2f} euro"
    )


# ============================================================
# AGGIORNAMENTO GIACENZA
# ============================================================

@mcp.tool()
def aggiorna_giacenza(
    codice_prodotto: str,
    nuova_giacenza: int
) -> str:
    """Aggiorna la quantità disponibile di un prodotto."""

    successo = update_stock(
        codice_prodotto,
        nuova_giacenza
    )

    if successo:
        return (
            f"Giacenza del prodotto {codice_prodotto} "
            f"aggiornata a {nuova_giacenza} pezzi."
        )

    return (
        f"Aggiornamento della giacenza di "
        f"{codice_prodotto} non riuscito."
    )


# ============================================================
# TRACCIAMENTO ORDINE
# ============================================================

@mcp.tool()
def traccia_ordine(numero_ordine: str) -> str:
    """Consulta lo stato e i dettagli di un ordine."""

    ordine = get_order(numero_ordine)

    if not ordine:
        return f"Ordine {numero_ordine} non trovato."

    articoli = ", ".join(ordine["articoli"])

    return (
        f"Ordine: {ordine['numero_ordine']}\n"
        f"Cliente: {ordine['cliente']}\n"
        f"Stato: {ordine['stato']}\n"
        f"Articoli: {articoli}"
    )


# ============================================================
# AGGIORNAMENTO STATO ORDINE
# ============================================================

@mcp.tool()
def aggiorna_stato_ordine(
    numero_ordine: str,
    nuovo_stato: str
) -> str:
    """Aggiorna lo stato di un ordine."""

    successo = update_order_status(
        numero_ordine,
        nuovo_stato
    )

    if successo:
        return (
            f"Stato dell'ordine {numero_ordine} "
            f"aggiornato a: {nuovo_stato}."
        )

    return (
        f"Aggiornamento dello stato dell'ordine "
        f"{numero_ordine} non riuscito. "
        f"Verificare ordine e stato richiesto."
    )


# ============================================================
# CONSULTAZIONE AUDIT
# ============================================================

@mcp.tool()
def consulta_audit(limite: int = 20) -> str:
    """Consulta lo storico delle operazioni aziendali."""

    operazioni = get_audit_logs(limite)

    if not operazioni:
        return "Nessuna operazione registrata."

    risultati = []

    for operazione in operazioni:
        esito = (
            "SUCCESSO"
            if operazione["esito"]
            else "ERRORE"
        )

        risultati.append(
            f"ID: {operazione['id']} | "
            f"Data: {operazione['timestamp']} | "
            f"Azione: {operazione['azione']} | "
            f"Entità: {operazione['entita']} | "
            f"Identificativo: {operazione['identificativo']} | "
            f"Esito: {esito} | "
            f"Dettaglio: {operazione['dettaglio']}"
        )

    return "\n".join(risultati)


# ============================================================
# AVVIO SERVER MCP
# ============================================================

if __name__ == "__main__":
    mcp.run()