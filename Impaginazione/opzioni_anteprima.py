"""Opzioni di resa per anteprima e stampa, senza toccare i motori di calcolo.

Il modulo si limita a post-processare l'HTML già prodotto da
``Impaginazione.layout_anteprima``, ``Impaginazione.generatore_pdf`` e
``core.motore_esercizi``: nessuna funzione di generazione viene modificata.

Tipi di impaginazione supportati dalla finestra modale di anteprima:

- ``normale``: impaginazione storica del motore;
- ``centrata``: intestazione e contenuto centrati nella pagina;
- ``ottimizzata``: due esercizi affiancati quando lo spazio lo consente,
  con fallback automatico a una colonna.

Lo script ``opzioni-adattamento`` (incluso nell'HTML) esegue nell'anteprima
QWebEngineView e nella stampa headless:

1. auto-fit orizzontale del font quando un esercizio eccede la larghezza utile;
2. scelta 2 colonne / 1 colonna in base alla larghezza reale degli esercizi;
3. riduzione del font delle singole verifiche per il vincolo di pagina singola.
"""

from __future__ import annotations

import re

# Unica dimensione predefinita dell'interfaccia: nessun font-size cablato
# sparso nei moduli di anteprima.
FONT_SIZE_PREDEFINITO = 20

TIPI_IMPAGINAZIONE = ("normale", "centrata", "ottimizzata")

# Etichette usate dalla finestra modale.
ETICHETTE_IMPAGINAZIONE = {
    "normale": "Normale",
    "centrata": "Centrata",
    "ottimizzata": "Ottimizzata (2 colonne affiancate)",
}

# Dimensioni in pixel CSS (96 dpi) dei formati stampabili.
FORMATI_PAGINA_PX: dict[str, tuple[int, int]] = {
    "A4": (794, 1123),
    "A3": (1123, 1587),
    "LETTER": (816, 1056),
    "LEGAL": (816, 1344),
}
MARGINE_STAMPA_PX = 57  # 15 mm a 96 dpi


def dimensioni_pagina(formato: str | None) -> tuple[int, int]:
    """Restituisce (larghezza, altezza) in pixel del formato richiesto."""
    valore = str(formato or "A4").strip().upper()
    return FORMATI_PAGINA_PX.get(valore, FORMATI_PAGINA_PX["A4"])


def altezza_utile_pagina(formato: str | None) -> int:
    """Altezza stampabile, esclusi i margini di 15 mm."""
    _, altezza = dimensioni_pagina(formato)
    return max(200, altezza - 2 * MARGINE_STAMPA_PX)


def normalizza_tipo(tipo: str | None) -> str:
    """Restituisce uno dei tipi supportati, con fallback su ``normale``."""
    valore = str(tipo or "").strip().lower()
    return valore if valore in TIPI_IMPAGINAZIONE else "normale"


def _css_impaginazione(tipo: str) -> str:
    if tipo == "centrata":
        return (
            "<style id='opzioni-impaginazione'>"
            ".foglio-a4,.pagi{"
            "margin-left:auto !important;margin-right:auto !important;}"
            ".intestazione-anteprima,h1,h2,.pagi{"
            "text-align:center !important;"
            "margin-left:auto !important;margin-right:auto !important;}"
            # Anche le formule e il testo degli esercizi sono centrati.
            ".es-testo,.testo-esercizio,.esercizi-anteprima{"
            "text-align:center !important;}"
            "</style>"
        )
    if tipo == "ottimizzata":
        return (
            "<style id='opzioni-impaginazione'>"
            ".esercizi-anteprima,.griglia-esercizi,main.elenco-esercizi{"
            "display:grid;grid-template-columns:repeat(2,minmax(0,1fr));"
            "column-gap:8mm;row-gap:4px;}"
            ".esercizi-anteprima>*,.griglia-esercizi>*{"
            "break-inside:avoid;page-break-inside:avoid;min-width:0;}"
            "main.elenco-esercizi>h2{grid-column:1 / -1;}"
            "</style>"
        )
    return ""


_SCRIPT_ADATTAMENTO = """
<script id='opzioni-adattamento'>
(function () {
  var MIN = 10;
  function figliUtili(contenitore) {
    var figli = [];
    for (var j = 0; j < contenitore.children.length; j++) {
      var figlio = contenitore.children[j];
      if (figlio.tagName === 'H1' || figlio.tagName === 'H2') { continue; }
      figli.push(figlio);
    }
    return figli;
  }
  function larghezzaMinima(nodo) {
    // min-content = larghezza del pezzo più largo non spezzabile (formula o
    // parola): è il vero criterio per decidere se sta in mezza pagina.
    var precedente = nodo.style.width;
    nodo.style.width = 'min-content';
    var larghezza = nodo.getBoundingClientRect().width;
    nodo.style.width = precedente;
    return larghezza;
  }
  function riduciFont(nodo, disponibile) {
    var taglia = parseFloat(window.getComputedStyle(nodo).fontSize) || 16;
    while (taglia > MIN && nodo.scrollWidth > disponibile + 1) {
      taglia -= 1;
      nodo.style.fontSize = taglia + 'px';
    }
  }
  function adattaContenitore(contenitore) {
    var figli = figliUtili(contenitore);
    var due = contenitore.getAttribute('data-colonne') !== '1';
    if (due) {
      var mezza = contenitore.clientWidth / 2 - 6;
      for (var i = 0; i < figli.length; i++) {
        if (larghezzaMinima(figli[i]) > mezza) { due = false; break; }
      }
    }
    if (contenitore.classList.contains('esercizi-anteprima') ||
        contenitore.classList.contains('griglia-esercizi') ||
        contenitore.classList.contains('elenco-esercizi')) {
      contenitore.style.gridTemplateColumns =
        due ? 'repeat(2, minmax(0, 1fr))' : 'minmax(0, 1fr)';
    } else {
      contenitore.style.columnCount = due ? '2' : '1';
    }
    var disponibile =
      due ? contenitore.clientWidth / 2 - 6 : contenitore.clientWidth;
    for (var k = 0; k < figli.length; k++) {
      riduciFont(figli[k], disponibile);
    }
  }
  function adattaSchede() {
    var schede = document.querySelectorAll(
      '.scheda-verifica[data-altezza-massima], .versione[data-altezza-massima]'
    );
    for (var s = 0; s < schede.length; s++) {
      var scheda = schede[s];
      var massima = parseFloat(scheda.getAttribute('data-altezza-massima'));
      if (!massima) { continue; }
      var righe = scheda.querySelectorAll('.es-riga');
      var taglia = righe.length
        ? (parseFloat(window.getComputedStyle(righe[0]).fontSize) || 16)
        : 16;
      while (scheda.scrollHeight > massima && taglia > MIN) {
        taglia -= 1;
        for (var r = 0; r < righe.length; r++) {
          righe[r].style.fontSize = taglia + 'px';
        }
      }
    }
  }
  function adatta() {
    var contenitori = document.querySelectorAll(
      '.esercizi-anteprima, .griglia-esercizi, main.elenco-esercizi'
    );
    for (var i = 0; i < contenitori.length; i++) {
      adattaContenitore(contenitori[i]);
    }
    adattaSchede();
  }
  if (document.readyState === 'complete') { adatta(); }
  else { window.addEventListener('load', adatta); }
})();
</script>
"""


def _css_numerazione(spaziatura_minima: int | None = None) -> str:
    """Riga esercizio unica e numero mai separato dal quesito."""
    return (
        "<style id='opzioni-numerazione'>"
        ".numero-esercizio{white-space:nowrap;}"
        ".es-riga,.quesito-row{display:flex !important;"
        "justify-content:space-between !important;"
        "align-items:baseline !important;width:100% !important;gap:12px;}"
        ".es-testo{flex:1 1 auto;min-width:0;}"
        # Regola: testo inline dentro p, per evitare tag nuove righe
        ".es-testo p,.testo-esercizio p,.es-riga p{display:inline !important;"
        "margin:0 !important;padding:0 !important;}"
        ".es-testo>p{display:inline;margin:0;}"
        ".es-testo>p+p::before{content:' ';}"
        ".es-punteggio{white-space:nowrap;margin-left:10px;}"
        ".testo-esercizio>p,.testo-soluzione>p{display:inline;margin:0;}"
        ".testo-esercizio>p+p::before,.testo-soluzione>p+p::before{content:' ';}"
        # Stessa spaziatura tra esercizi nell'anteprima e nel PDF.
        ".es-riga-testo,.esercizio-anteprima{break-inside:avoid;"
        "page-break-inside:avoid;margin-bottom:12px;}"
        "</style>"
    )


def _css_compatta_esercizi() -> str:
    """Riduce lo spazio verticale tra esercizi consecutivi delle batterie."""
    return (
        "<style id='opzioni-compatta'>"
        "main.elenco-esercizi section.esercizio{margin:0.3em 0;}"
        "main.elenco-esercizi h2{margin:0.6em 0 0.3em;}"
        "section.soluzione{margin:0.3em 0;}"
        ".spazio-risposta{min-height:1em;}"
        "</style>"
    )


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
        ".sezione-soluzioni{display:block;margin-top:2em;"
        "border-top:1px solid #cbd5e1;padding-top:1em;}"
        "</style>"
    )
    return _inserisci_stile(codice, stile)


def _numeri_non_spezzabili(codice: str) -> str:
    """Tiene il numero dell'esercizio sulla stessa riga del quesito."""
    codice = re.sub(
        r"(<span class='es-testo'>)(\d+)\)\s",
        r"\1<span class='numero-esercizio'>\2)&nbsp;</span>",
        codice,
    )
    codice = re.sub(
        r"(<div class='testo-esercizio'>)(\d+)\)\s",
        r"\1<span class='numero-esercizio'>\2)&nbsp;</span>",
        codice,
    )
    return re.sub(
        r"<strong>(\d+)\)</strong>\s",
        r"<strong class='numero-esercizio'>\1)&nbsp;</strong>",
        codice,
    )


_BLOCCO_ESERCIZIO = re.compile(
    r"<div class='es-riga-testo'>.*?</br></div>\s*", re.S
)


def _raggruppa_esercizi(codice: str) -> str:
    """Racchiude le righe consecutive in una griglia per le due colonne."""
    modello = re.compile(rf"(?:{_BLOCCO_ESERCIZIO.pattern})+")

    def sostituisci(match: re.Match[str]) -> str:
        return (
            "<div class='griglia-esercizi' data-colonne='2'>"
            + match.group(0)
            + "</div>"
        )

    return modello.sub(sostituisci, codice)


def _inserisci_stile(codice: str, stile: str) -> str:
    if not stile:
        return codice
    if "</head>" in codice:
        return codice.replace("</head>", stile + "</head>", 1)
    if "</style>" in codice:
        return codice.replace("</style>", "</style>" + stile, 1)
    return stile + codice


def _inserisci_script(codice: str, script: str) -> str:
    if "</body>" in codice:
        return codice.replace("</body>", script + "</body>", 1)
    return codice + script


def applica_opzioni_output(
    codice_html: str,
    tipo_impaginazione: str = "normale",
    *,
    normalizza_intestazioni: bool = True,
    font_family: str | None = None,
    altezza_massima_scheda: float | None = None,
    compatta_esercizi: bool = False,
) -> str:
    """Applica le opzioni scelte nella modale a un HTML già generato.

    La funzione è pura: restituisce una nuova stringa e non modifica i dati
    di input. È usata sia dall'anteprima sia dalla stampa finale.

    ``altezza_massima_scheda`` attiva il vincolo di pagina singola: ogni
    verifica (``.scheda-verifica`` o ``.versione``) viene ridotta di font fino
    a rientrare nell'altezza indicata, mai sotto 10px.
    """
    if not codice_html:
        return codice_html
    tipo = normalizza_tipo(tipo_impaginazione)
    codice = _numeri_non_spezzabili(codice_html)
    codice = _inserisci_stile(codice, _css_numerazione())
    codice = _inserisci_stile(codice, _css_impaginazione(tipo))
    codice = _inserisci_stile(codice, _css_font(font_family))
    if compatta_esercizi:
        codice = _inserisci_stile(codice, _css_compatta_esercizi())
    if normalizza_intestazioni:
        codice = _normalizza_intestazioni(codice)
    if tipo == "ottimizzata":
        codice = _raggruppa_esercizi(codice)
    if altezza_massima_scheda:
        valore = f"{float(altezza_massima_scheda):.0f}"
        codice = codice.replace(
            "<div class='versione'>",
            f"<div class='versione' data-altezza-massima='{valore}'>",
        )
    if tipo == "ottimizzata" or altezza_massima_scheda:
        codice = _inserisci_script(codice, _SCRIPT_ADATTAMENTO)
    return codice


__all__ = [
    "ETICHETTE_IMPAGINAZIONE",
    "FONT_SIZE_PREDEFINITO",
    "FORMATI_PAGINA_PX",
    "MARGINE_STAMPA_PX",
    "TIPI_IMPAGINAZIONE",
    "altezza_utile_pagina",
    "applica_opzioni_output",
    "dimensioni_pagina",
    "normalizza_tipo",
]
