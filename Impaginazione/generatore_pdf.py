"""Generazione diretta dei file PDF delle verifiche.

Requisiti:
- Genera direttamente i PDF delle verifiche conservando la qualità dell'impaginazione.
- Formule matematiche in MathML, intestazioni studenti, punteggi allineati, spazi per lo svolgimento.
- Nome modificabile dall'interfaccia (default: 'verifica').
- 1 verifica -> 'verifica.pdf'; più verifiche -> 'verifica_01.pdf', 'verifica_02.pdf', ...
- Se un file esiste già, non sovrascrive silenziosamente: calcola un nome univoco alternativo.
- Salvataggio nella cartella Output.
"""

from __future__ import annotations

import html
import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from metodi import normalizza_matematica_html

from Configurazione.modelli import ConfigurazioneGenerazione, VerificaGenerata
from Impaginazione.opzioni_anteprima import altezza_utile_pagina
from core.motore_verifica import coppia_tipografica
from core.paths import TEMP_DIR


# Unica mappatura formato -> valore CSS di @page size. I nomi arrivano dalla
# sidebar della finestra modale (A4, A3, Letter, Legal) e vengono normalizzati
# in maiuscolo prima della ricerca.
_FORMATI_CSS = {
    "A4": "A4 portrait",
    "A3": "A3 portrait",
    "LETTER": "Letter portrait",
    "LEGAL": "Legal portrait",
}


def _formato_css(formato: str | None) -> str:
    """Restituisce il valore di ``@page size`` per il formato richiesto."""
    return _FORMATI_CSS.get(
        str(formato or "A4").strip().upper(), _FORMATI_CSS["A4"]
    )


def _trova_eseguibile_browser() -> str | None:
    """Cerca un browser per la stampa PDF in modo portabile."""
    for nome in ("msedge", "chrome", "msedge.exe", "chrome.exe"):
        trovato = shutil.which(nome)
        if trovato:
            return trovato
    percorsi = [
        Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),
        Path("C:/Program Files/Microsoft/Edge/Application/msedge.exe"),
        Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
        Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
    ]
    for p in percorsi:
        if p.is_file():
            return str(p)
    return None


@dataclass
class AnalisiImpaginazione:
    """Risultato della stima automatica dello spazio disponibile."""

    formato: str
    altezza_pagina_px: int
    spazio_utilizzabile_px: int
    verifiche_per_pagina: int
    altezze: list[float]
    verifiche_troppo_grandi: list[tuple[int, str, float, int]]
    messaggi: list[str]
    # (indice verifica, numero esercizio, nome, altezza stimata in px)
    esercizi_troppo_grandi: list[tuple[int, int, str, float]] = field(
        default_factory=list
    )
    font_size_base: int = 16
    font_size_consigliato: int = 16
    rapporto_occupazione: float = 0.0

    @property
    def ha_problemi(self) -> bool:
        return bool(self.verifiche_troppo_grandi or self.esercizi_troppo_grandi)


# Fallback tipografico quando la configurazione non indica una dimensione.
FONT_SIZE_BASE = 16


def _stima_altezza_esercizio(
    esercizio, caratteri_per_riga: int, altezza_riga: float
) -> float:
    """Altezza stimata di un singolo esercizio, in pixel."""
    testo = re.sub(r"<[^>]+>", " ", str(getattr(esercizio, "testo", "")))
    testo = html.unescape(" ".join(testo.split()))
    righe = max(1, math.ceil(len(testo) / caratteri_per_riga))
    righe += str(getattr(esercizio, "testo", "")).lower().count("<mfrac")
    # Nessun padding fisso arbitrario: conta solo l'altezza reale stimata
    # delle righe, così il font non viene gonfiato.
    return righe * altezza_riga


def analizza_spazio(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
) -> AnalisiImpaginazione:
    """Stima lo spazio e segnala i contenuti che non stanno in una pagina.

    La dimensione del font è quella scelta dall'utente (nessun auto-fit): la
    stima serve a segnalare le verifiche più alte di un foglio e, soprattutto,
    i singoli esercizi che da soli non entrerebbero mai in una pagina (per
    quelli la generazione viene bloccata).
    """
    formati_px = {
        "A4": (794, 1123),
        "A3": (1123, 1587),
        "LETTER": (816, 1056),
        "LEGAL": (816, 1344),
    }
    formato = str(getattr(configurazione, "formato_pagina", "A4")).upper()
    larghezza_px, altezza_px = formati_px.get(formato, formati_px["A4"])
    margine_px = 57  # 15 mm a 96 dpi
    utilizzabile = max(200, altezza_px - 2 * margine_px)

    # La dimensione di partenza è quella scelta dall'utente nella UI.
    font_base = max(
        8,
        int(
            getattr(configurazione, "font_size", FONT_SIZE_BASE)
            or FONT_SIZE_BASE
        ),
    )
    # Font 100% deterministico: è sempre quello scelto dall'utente.
    font_size = font_base
    altezza_riga = font_size * 1.35
    caratteri_per_riga = max(
        28, int((larghezza_px - 2 * margine_px) / (font_size * 0.52))
    )

    altezze = [
        95.0  # intestazione verifica + nome
        + sum(
            _stima_altezza_esercizio(es, caratteri_per_riga, altezza_riga)
            for es in verifica.esercizi
        )
        for verifica in verifiche
    ]
    massima_base = max(altezze, default=0.0)
    rapporto = massima_base / utilizzabile if utilizzabile else 0.0

    massima = max(altezze, default=utilizzabile)
    per_pagina = max(1, int(utilizzabile // massima)) if massima > 0 else 1

    troppo_grandi: list[tuple[int, str, float, int]] = []
    esercizi_troppo_grandi: list[tuple[int, int, str, float]] = []
    messaggi = [
        f"Formato pagina: {formato}. Spazio utilizzabile stimato: {utilizzabile}px.",
        f"Font scelto {font_base}px, dimensione effettiva: "
        f"{font_size}px (occupazione stimata {rapporto:.0%} dello spazio utile).",
        "Le verifiche brevi condividono la pagina; una verifica più alta "
        "di un foglio prosegue sulle pagine successive con gli esercizi interi.",
    ]
    for indice, (verifica, altezza) in enumerate(zip(verifiche, altezze), start=1):
        if altezza <= utilizzabile:
            continue
        pagine = max(2, math.ceil(altezza / utilizzabile))
        etichetta = str(
            getattr(verifica, "etichetta_studente", "")
            or getattr(verifica, "fila", "")
            or f"verifica {indice}"
        )
        troppo_grandi.append((indice, etichetta, altezza, pagine))
        messaggi.append(
            f"{etichetta} (verifica {indice}) supera la pagina {formato}: "
            f"circa {altezza:.0f}px contro {utilizzabile}px disponibili; "
            f"si stima che occupi {pagine} pagine."
        )

    for indice_verifica, verifica in enumerate(verifiche, start=1):
        for es in verifica.esercizi:
            altezza_esercizio = _stima_altezza_esercizio(
                es, caratteri_per_riga, altezza_riga
            )
            if altezza_esercizio <= utilizzabile:
                continue
            numero = int(getattr(es, "numero_esercizio", 0) or 0)
            nome = str(getattr(es, "nome_visualizzato", "") or "").strip()
            if not nome:
                nome = f"esercizio {numero}" if numero else "esercizio"
            esercizi_troppo_grandi.append(
                (indice_verifica, numero, nome, altezza_esercizio)
            )
            messaggi.append(
                f"«{nome}» (verifica {indice_verifica}, esercizio {numero}) "
                f"supera la pagina {formato}: circa {altezza_esercizio:.0f}px "
                f"contro {utilizzabile}px disponibili."
            )

    return AnalisiImpaginazione(
        formato=formato,
        altezza_pagina_px=altezza_px,
        spazio_utilizzabile_px=utilizzabile,
        verifiche_per_pagina=per_pagina,
        altezze=altezze,
        verifiche_troppo_grandi=troppo_grandi,
        messaggi=messaggi,
        esercizi_troppo_grandi=esercizi_troppo_grandi,
        font_size_base=FONT_SIZE_BASE,
        font_size_consigliato=font_size,
        rapporto_occupazione=rapporto,
    )


def stima_verifiche_fuori_pagina(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
) -> tuple[bool, list[str]]:
    """Compatibilità con la vecchia API: usa la nuova stima automatica."""
    analisi = analizza_spazio(verifiche, configurazione)
    return analisi.ha_problemi, [
        messaggio for messaggio in analisi.messaggi if "supera la pagina" in messaggio
    ]


def _risolvi_percorso_univoco(percorso: Path) -> Path:
    """Se il file esiste già, restituisce un percorso alternativo con suffisso progressivo."""
    if not percorso.exists():
        return percorso

    cartella = percorso.parent
    radice = percorso.stem
    estensione = percorso.suffix
    indice = 1
    while True:
        candidato = cartella / f"{radice}_{indice:02d}{estensione}"
        if not candidato.exists():
            return candidato
        indice += 1


def genera_pdf_verifiche(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
    cartella_output: Path | None = None,
    sovrascrivi: bool = False,
    trasformazione_html=None,
) -> list[Path]:
    """Genera un unico PDF con tutte le verifiche create.

    ``trasformazione_html`` è un hook opzionale: riceve l'HTML già impaginato
    dal motore e ne restituisce una versione con le sole opzioni di resa
    (impaginazione a colonne, centratura). Il motore non viene modificato.
    """
    if not verifiche:
        raise ValueError("Nessuna verifica disponibile per generare i PDF.")

    cartella = cartella_output or configurazione.cartella_output
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent.parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)

    # Riempimento dinamico: il numero di verifiche complete per pagina è
    # calcolato da analizza_spazio() quando non è già stato impostato.
    if int(getattr(configurazione, "versioni_per_pagina", 0) or 0) <= 0:
        configurazione.versioni_per_pagina = analizza_spazio(
            verifiche, configurazione
        ).verifiche_per_pagina
    browser_exe = _trova_eseguibile_browser()
    base_nome = (configurazione.nome_verifica or "verifica").strip()
    nome_file = f"{base_nome}.pdf"
    destinazione = cartella / nome_file
    if not sovrascrivi:
        destinazione = _risolvi_percorso_univoco(destinazione)

    html_codice = _costruisci_html_unico_pdf(verifiche, base_nome, configurazione)
    if trasformazione_html is not None:
        html_codice = trasformazione_html(html_codice)
    if browser_exe:
        # I file temporanei della conversione restano dentro l'installazione.
        with tempfile.TemporaryDirectory(dir=str(TEMP_DIR)) as td:
            html_temp = Path(td) / "stampa.html"
            pdf_temp = Path(td) / "stampa.pdf"
            user_data = Path(td) / "profile"
            html_temp.write_text(html_codice, encoding="utf-8")
            cmd = [
                browser_exe,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={user_data}",
                f"--print-to-pdf={pdf_temp}",
                str(html_temp),
            ]
            proc = subprocess.run(cmd, capture_output=True, timeout=30)
            if proc.returncode != 0 or not pdf_temp.is_file():
                raise RuntimeError(
                    f"Errore durante la creazione del PDF unico: "
                    f"{proc.stderr.decode('utf-8', errors='ignore')}"
                )
            destinazione.write_bytes(pdf_temp.read_bytes())
    else:
        _genera_pdf_reportlab_unico(verifiche, base_nome, destinazione, configurazione)
    return [destinazione]


def _costruisci_html_unico_pdf(
    verifiche: list[VerificaGenerata],
    nome_verifica: str,
    cfg: ConfigurazioneGenerazione,
) -> str:
    """Costruisce l'HTML unico per il PDF usando il vecchio sistema di impaginazione.

    Recupera da motore_verifica.py le funzioni di impaginazione (_inizio_html,
    _riga_esercizio, _divis, _intestazione_alunno) e da metodi.py la funzione
    normalizza_matematica_html() per il rendering MathML. Aggiunge le regole @page
    per la stampa PDF.
    """
    from core.motore_verifica import (
        _inizio_html, _riga_esercizio, _divis, _intestazione_alunno,
        _intestazione_verifica,
    )
    from metodi import normalizza_matematica_html

    # Dimensione decisa dall'utente nella UI (nessun valore cablato).
    font_size = max(8, int(getattr(cfg, "font_size", FONT_SIZE_BASE) or FONT_SIZE_BASE))
    formato = str(getattr(cfg, "formato_pagina", "A4")).upper()
    # Unica mappatura condivisa: A4, A3, Letter, Legal.
    formato_css = _formato_css(formato)

    # Spaziatura minima scelta dall'utente (default 80px): vale sia per
    # l'anteprima sia per la stampa, perché entrambe usano questo HTML.
    spaziatura_minima = max(
        0, int(getattr(cfg, "spaziatura_minima", 80) or 0)
    )

    # Altezza utile reale in pixel del foglio (utile per la paginazione JS DOM).
    altezza_utile_px = int(altezza_utile_pagina(cfg.formato_pagina))

    # Dimensioni fisiche reali del foglio per la resa a schermo (mm).
    _MM = {
        "A4": (210, 297),
        "A3": (297, 420),
        "LETTER": (216, 279),
        "LEGAL": (216, 356),
    }
    _larg_mm, _alt_mm = _MM.get(formato, _MM["A4"])

    # Un unico foglio di stile condiviso con l'anteprima: le stesse funzioni
    # di core.motore_verifica, più le sole regole @page e di pagina.
    inizio_html = (
        "<!DOCTYPE html>"
        + _inizio_html(
            font_size, font_family=getattr(cfg, "font_family", "Segoe UI")
        ).replace(
            "</style>",
            f"@page {{ size: {formato_css}; margin: 15mm; }}"
            # --- Stampa: foglio = pagina, nessuna altezza forzata. ---
            "@media print{"
            "html,body{margin:0 !important;padding:0 !important;"
            "min-height:0 !important;height:auto !important;}"
            ".pagi{margin:0 !important;padding:0 !important;"
            "min-height:0 !important;height:auto !important;"
            "display:block !important;"
            "break-after:page;page-break-after:always;}"
            ".pagi:last-child{break-after:auto;page-break-after:auto;}"
            "#contenitore-verifiche{display:block;width:100%;}"
            # Una verifica lunga può proseguire: niente prima pagina bianca.
            ".scheda-verifica{break-inside:auto;page-break-inside:auto;}"
            # Il singolo esercizio resta comunque indivisibile.
            ".es-blocco,.es-riga-testo{break-inside:avoid;"
            "page-break-inside:avoid;}"
            "}"
            # Una verifica è un blocco unico: intestazione + esercizi.
            ".verifica{display:flow-root;break-inside:avoid;"
            "page-break-inside:avoid;}"
            # Spaziatura minima SOLO tra verifiche della stessa pagina:
            # la prima verifica di una pagina parte dal margine superiore.
            f".pagi>.verifica{{margin-bottom:{spaziatura_minima}px !important;}}"
            ".pagi>.verifica:last-child{margin-bottom:0 !important;}"
            # Spaziatura interna tra esercizi: fissa, mai toccata dal selettore.
            ".es-blocco,.es-riga-testo{margin-bottom:16px !important;}"
            # Elementi interni all'esercizio: margini ridotti standard.
            ".es-testo,.es-punteggio{margin-bottom:0 !important;}"
            ".es-testo p,.es-riga p{margin-bottom:4px !important;}"
            # Fogli reali a schermo (dimensioni fisiche del formato scelto).
            "@media screen{"
            "body{background-color:#e2e8f0 !important;margin:0;padding:20px 0;"
            "display:flex;flex-direction:column;align-items:center;}"
            # La misurazione avviene sulla stessa larghezza utile del foglio
            # stampato: senza questo limite le verifiche misurate sarebbero
            # più basse di quelle poi impaginate (testo su meno righe).
            f"main.contenitore-verifiche{{width:{_larg_mm - 30}mm;"
            "max-width:100%;margin:0 auto;}"
            f".pagi.foglio-a4{{background:#ffffff !important;"
            f"width:{_larg_mm}mm;height:{_alt_mm}mm;"
            "padding:15mm !important;box-sizing:border-box;"
            "margin:15px auto !important;"
            "box-shadow:0 4px 14px rgba(0,0,0,0.25);overflow:hidden;"
            "position:relative;}"
            "}"
            "</style>",
            1,
        )
    )

    intestazione = _intestazione_alunno()

    # Aggiunge l'attributo data-altezza-utile-px al tag <body> generato da
    # _inizio_html (non crea un secondo <body>).
    inizio_html = inizio_html.replace(
        "</head><body>",
        f"</head><body data-altezza-utile-px='{altezza_utile_px}'>",
        1,
    )

    parti = [
        inizio_html,
        "<main id='contenitore-verifiche' class='contenitore-verifiche'>",
    ]

    for idx, v in enumerate(verifiche, start=1):
        # Ogni verifica è un blocco unico (intestazione + esercizi): il
        # paginatore la sposta intera e non la spezza mai tra due pagine.
        parti.append("<div class='verifica'>")
        parti.append("<div class='es-blocco scheda-verifica'>")
        parti.append(_intestazione_verifica(v))
        parti.append(intestazione + "\n")
        parti.append("</div>")
        for es in v.esercizi:
            testo_html = normalizza_matematica_html(es.testo)
            riga = _riga_esercizio(es.numero_esercizio, testo_html, es.punteggio)
            parti.append(
                f"<div class='es-blocco es-riga-testo'>"
                f"{riga} </br></div>\n"
            )
        parti.append("</div>")

    # Script JS di paginazione deterministica sul DOM (misura offsetHeight reale).
    # Regole:
    # - le verifiche brevi continuano a condividere la stessa pagina;
    # - una verifica che non entra nella pagina restante, ma entra in una
    #   pagina vuota, viene spostata intera alla pagina successiva;
    # - eccezione: se una verifica supera da sola una pagina intera, i suoi
    #   esercizi vengono distribuiti sulle pagine successive sempre interi,
    #   mai spezzati; finita la verifica, la successiva riparte da una pagina
    #   nuova.
    _script_paginazione = (
        "<script id='paginazione-dom-reale'>"
        "(function paginazioneDomReale(){"
        "function eseguiPaginazione(){"
        "var altezzaUtilePx = parseFloat(document.body.getAttribute('data-altezza-utile-px')) || 950;"
        f"var spaziaturaPx = {spaziatura_minima};"
        "var contenitore = document.querySelector('main.contenitore-verifiche') || document.body;"
        "var verifiche = [];"
        "for (var i = 0; i < contenitore.children.length; i++) {"
        "  var figlio = contenitore.children[i];"
        "  if (figlio.classList && figlio.classList.contains('verifica')) { verifiche.push(figlio); }"
        "}"
        "if (verifiche.length === 0) return;"
        "function nuovaPagina() {"
        "  var pagina = document.createElement('div');"
        "  pagina.className = 'pagi foglio-a4';"
        "  return pagina;"
        "}"
        "function altezzaBlocco(blocco) {"
        "  var stile = window.getComputedStyle(blocco);"
        "  var margini = (parseFloat(stile.marginTop) || 0) + (parseFloat(stile.marginBottom) || 0);"
        "  return blocco.getBoundingClientRect().height + margini;"
        "}"
        "var pagine = [];"
        "var paginaAttuale = nuovaPagina();"
        "var altezzaAccumulata = 0;"
        "var prossimaPaginaNuova = false;"
        "function chiudiPagina() {"
        "  if (paginaAttuale.children.length > 0) { pagine.push(paginaAttuale); }"
        "  paginaAttuale = nuovaPagina();"
        "  altezzaAccumulata = 0;"
        "}"
        "function aggiungiFrammento(blocchi) {"
        "  var frammento = document.createElement('div');"
        "  frammento.className = 'verifica';"
        "  blocchi.forEach(function(blocco){ frammento.appendChild(blocco); });"
        "  paginaAttuale.appendChild(frammento);"
        "}"
        "verifiche.forEach(function(verifica){"
        "  if (prossimaPaginaNuova) { chiudiPagina(); prossimaPaginaNuova = false; }"
        "  var blocchi = [];"
        "  for (var j = 0; j < verifica.children.length; j++) {"
        "    var blocco = verifica.children[j];"
        "    if (blocco.classList && blocco.classList.contains('es-blocco')) { blocchi.push(blocco); }"
        "  }"
        "  var altezze = blocchi.map(altezzaBlocco);"
        "  var altezzaVerifica = altezze.reduce(function(totale, h){ return totale + h; }, 0);"
        "  var conSpaziatura = altezzaAccumulata > 0 ? altezzaAccumulata + spaziaturaPx + altezzaVerifica : altezzaVerifica;"
        # Caso normale: la verifica entra nello spazio rimasto: si impacchetta.
        "  if (conSpaziatura <= altezzaUtilePx) {"
        "    aggiungiFrammento(blocchi);"
        "    altezzaAccumulata = conSpaziatura;"
        "    return;"
        "  }"
        # Non entra qui, ma entra in una pagina vuota: si sposta intera.
        "  if (altezzaVerifica <= altezzaUtilePx) {"
        "    chiudiPagina();"
        "    aggiungiFrammento(blocchi);"
        "    altezzaAccumulata = altezzaVerifica;"
        "    return;"
        "  }"
        # Eccezione: la verifica supera una pagina intera.
        "  var indice = 0;"
        "  while (indice < blocchi.length) {"
        "    var unita = [blocchi[indice]];"
        "    var altezzaUnita = altezze[indice];"
        "    if (indice === 0 && blocchi.length > 1) {"
        "      unita.push(blocchi[1]);"
        "      altezzaUnita += altezze[1];"
        "    }"
        "    if (altezzaAccumulata > 0 && altezzaAccumulata + altezzaUnita > altezzaUtilePx) {"
        "      chiudiPagina();"
        "    }"
        "    aggiungiFrammento(unita);"
        "    altezzaAccumulata += altezzaUnita;"
        "    indice += unita.length;"
        "  }"
        "  prossimaPaginaNuova = true;"
        "});"
        "if (paginaAttuale.children.length > 0) { pagine.push(paginaAttuale); }"
        "contenitore.innerHTML = '';"
        "pagine.forEach(function(p){ contenitore.appendChild(p); });"
        "}"
        "if (document.readyState === 'complete'){ eseguiPaginazione(); }"
        "else { window.addEventListener('load', eseguiPaginazione); }"
        "})();"
        "</script>"
    )
    parti.append(_script_paginazione)
    parti.append("</main></body></html>")
    return "\n".join(parti)



def _genera_pdf_reportlab_unico(
    verifiche: list[VerificaGenerata],
    nome_verifica: str,
    destinazione: Path,
    cfg: ConfigurazioneGenerazione,
) -> None:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A3, A4, LETTER, LEGAL
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    formato = str(getattr(cfg, "formato_pagina", "A4")).upper()
    pagesize = {"A3": A3, "LETTER": LETTER, "LEGAL": LEGAL}.get(formato, A4)
    font_size = max(9, min(16, int(cfg.font_size * 0.55)))
    stili = getSampleStyleSheet()
    stile_titolo = ParagraphStyle("VerificaTitle", parent=stili["Heading1"], fontSize=font_size + 2, leading=font_size + 4)
    stile_corpo = ParagraphStyle("VerificaBody", parent=stili["Normal"], fontSize=font_size, leading=font_size + 4)
    storia: list[Any] = []

    for v in verifiche:
        etichetta = str(getattr(v, "etichetta_studente", "") or "").strip()
        titolo = html.escape(etichetta) if etichetta else html.escape(
            str(getattr(v, "titolo_fila", "") or f"Verifica numero {v.numero_versione}")
        )
        # Le verifiche brevi condividono la pagina; una verifica intera non
        # viene spezzata finché entra in un foglio, e ogni esercizio resta
        # indivisibile. ReportLab spezza solo ciò che supera una pagina.
        elementi: list[Any] = [
            Paragraph(f"<b>{html.escape(nome_verifica.upper())}<br/>{titolo}</b>", stile_titolo),
            Paragraph("Cognome e Nome: ___________________ Classe: ____ Data: ________", stile_corpo),
            Spacer(1, 14),
        ]
        for es in v.esercizi:
            testo = re.sub(r"<[^>]+>", " ", es.testo)
            testo = " ".join(testo.split())
            elementi.append(KeepTogether([
                Paragraph(f"<b>{es.numero_esercizio})</b> {testo} <b>[{es.punteggio:g} pt]</b>", stile_corpo),
                Spacer(1, 6),
            ]))
        elementi.append(Spacer(1, 10))
        storia.append(KeepTogether(elementi))

    doc = SimpleDocTemplate(str(destinazione), pagesize=pagesize, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    doc.build(storia)


def salva_html_verifiche(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
    cartella_output: Path | None = None,
    nome_file: str | None = None,
    trasformazione_html=None,
) -> Path:
    """Salva l'HTML stampabile delle verifiche, intestazioni incluse.

    È lo stesso HTML usato per produrre il PDF: salvarlo permette di
    verificare concretamente numerazione, nomi e scelta degli esercizi.
    """
    cartella = cartella_output or configurazione.cartella_output
    if not cartella.is_absolute():
        cartella = Path(__file__).resolve().parent.parent / cartella
    cartella.mkdir(parents=True, exist_ok=True)
    base_nome = (configurazione.nome_verifica or "verifica").strip()
    percorso = cartella / (nome_file or f"{base_nome}_verifiche.html")
    codice = _costruisci_html_unico_pdf(verifiche, base_nome, configurazione)
    if trasformazione_html is not None:
        codice = trasformazione_html(codice)
    percorso.write_text(codice, encoding="utf-8")
    return percorso
