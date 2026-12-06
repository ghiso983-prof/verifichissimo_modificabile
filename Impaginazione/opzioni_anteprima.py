"""Opzioni di resa per anteprima e stampa, senza toccare i motori di calcolo.

Il modulo si limita a post-processare l'HTML già prodotto da
``Impaginazione.layout_anteprima``, ``Impaginazione.generatore_pdf`` e
``core.motore_esercizi``: nessuna funzione di generazione viene modificata.

Tipi di impaginazione supportati dalla finestra modale di anteprima:

- ``normale``: impaginazione storica del motore;
- ``centrata``: contenuto A4 centrato nella pagina;
- ``ottimizzata``: due colonne affiancate quando lo spazio lo consente.
"""

from __future__ import annotations

TIPI_IMPAGINAZIONE = ("normale", "centrata", "ottimizzata")

# Etichette usate dalla finestra modale.
ETICHETTE_IMPAGINAZIONE = {
    "normale": "Normale",
    "centrata": "Centrata",
    "ottimizzata": "Ottimizzata (2 colonne affiancate)",
}


def normalizza_tipo(tipo: str | None) -> str:
    """Restituisce uno dei tipi supportati, con fallback su ``normale``."""
    valore = str(tipo or "").strip().lower()
    return valore if valore in TIPI_IMPAGINAZIONE else "normale"


def _css_impaginazione(tipo: str) -> str:
    if tipo == "centrata":
        return (
            "<style id='opzioni-impaginazione'>"
            ".pagi{margin-left:auto;margin-right:auto;max-width:180mm;}"
            "</style>"
        )
    if tipo == "ottimizzata":
        # Due colonne orizzontali: gli esercizi restano blocchi indivisibili
        # e le intestazioni di sezione occupano sempre l'intera larghezza.
        return (
            "<style id='opzioni-impaginazione'>"
            ".pagi{column-count:2;column-gap:8mm;}"
            ".pagi>*{break-inside:avoid;page-break-inside:avoid;}"
            ".esercizi-anteprima{column-count:2;column-gap:8mm;}"
            ".esercizi-anteprima>*{break-inside:avoid;page-break-inside:avoid;}"
            "main.elenco-esercizi{column-count:2;column-gap:8mm;}"
            "main.elenco-esercizi>*{break-inside:avoid;page-break-inside:avoid;}"
            "h1,h2{column-span:all;}"
            "</style>"
        )
    return ""


def _inserisci_stile(codice: str, stile: str) -> str:
    if not stile:
        return codice
    if "</head>" in codice:
        return codice.replace("</head>", stile + "</head>", 1)
    if "</style>" in codice:
        return codice.replace("</style>", "</style>" + stile, 1)
    return stile + codice


def _css_font(font_family: str | None) -> str:
    nome = " ".join(str(font_family or "").split())
    if not nome:
        return ""
    sicuro = nome.replace("'", "").replace('"', "")
    return (
        "<style id='opzioni-font'>"
        f"body{{font-family:'{sicuro}',sans-serif;}}"
        "</style>"
    )


def _normalizza_intestazioni(codice: str) -> str:
    """Porta «SVOLGIMENTI E SOLUZIONI» su una riga dedicata e sempre in blocco."""
    codice = codice.replace(
        "<h1>Svolgimenti</h1>",
        "<h1 class='titolo-svolgimenti'>SVOLGIMENTI E SOLUZIONI</h1>",
    )
    stile = (
        "<style id='opzioni-intestazioni'>"
        ".titolo-svolgimenti{display:block;margin:1.5em 0 .5em;}"
        ".soluzione-titolo{display:block;}"
        "</style>"
    )
    return _inserisci_stile(codice, stile)


def applica_opzioni_output(
    codice_html: str,
    tipo_impaginazione: str = "normale",
    *,
    normalizza_intestazioni: bool = True,
    font_family: str | None = None,
) -> str:
    """Applica le opzioni scelte nella modale a un HTML già generato.

    La funzione è pura: restituisce una nuova stringa e non modifica i dati
    di input. È usata sia dall'anteprima sia dalla stampa finale.
    """
    if not codice_html:
        return codice_html
    tipo = normalizza_tipo(tipo_impaginazione)
    codice = _inserisci_stile(codice_html, _css_impaginazione(tipo))
    codice = _inserisci_stile(codice, _css_font(font_family))
    if normalizza_intestazioni:
        codice = _normalizza_intestazioni(codice)
    return codice


__all__ = [
    "ETICHETTE_IMPAGINAZIONE",
    "TIPI_IMPAGINAZIONE",
    "applica_opzioni_output",
    "normalizza_tipo",
]
