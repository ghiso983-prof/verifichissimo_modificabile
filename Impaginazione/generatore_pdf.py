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
from dataclasses import dataclass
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


def _costruisci_html_per_pdf(verifica: VerificaGenerata, nome_verifica: str, cfg: ConfigurazioneGenerazione) -> str:
    """Costruisce il codice HTML ottimizzato per la stampa tipografica su PDF."""
    # Dimensione del font decisa esclusivamente dall'utente: nessun auto-fit.
    font_px = max(
        8, int(getattr(cfg, "font_size", FONT_SIZE_BASE) or FONT_SIZE_BASE)
    )
    font_testo, font_matematica = coppia_tipografica(
        getattr(cfg, "font_family", "Segoe UI")
    )
    formato_css = _formato_css(getattr(cfg, "formato_pagina", "A4"))

    etichetta = str(getattr(verifica, "etichetta_studente", "") or "").strip()
    testata = html.escape(etichetta) if etichetta else html.escape(
        str(getattr(verifica, "titolo_fila", "")
            or f"Verifica numero {verifica.numero_versione}")
    )

    parti = [
        "<!DOCTYPE html>",
        "<html>",
        "<head>",
        "<meta charset='utf-8'>",
        f"<title>{html.escape(nome_verifica)} - {testata}</title>",
        "<style>",
        "  @page {",
        f"    size: {formato_css};",
        "    margin: 15mm;",
        "  }",
        "  body {",
        f"    font-family: {font_testo};",
        f"    font-size: {font_px}px;",
        "    line-height: 1.4;",
        "    color: #000000;",
        "    margin: 0;",
        "    padding: 0;",
        "  }",
        "  .intestazione {",
        "    border-bottom: 1.5px solid #000000;",
        "    padding-bottom: 5px;",
        "    margin-bottom: 10px;",
        "    font-size: 0.9em;",
        "  }",
        "  .riga-titolo {",
        "    display: flex;",
        "    justify-content: space-between;",
        "    font-weight: bold;",
        "    margin-bottom: 8px;",
        "  }",
        "  .riga-studente {",
        "    display: flex;",
        "    justify-content: space-between;",
        "  }",
        "  .es-blocco, .es-riga-testo {",
        "    break-inside: avoid;",
        "    page-break-inside: avoid;",
        "    margin-bottom: 16px;",
        "  }",
        "  .es-riga-testo {",
        "    display: flex;",
        "    justify-content: space-between;",
        "    align-items: flex-start;",
        "  }",
        "  .es-testo {",
        "    flex: 1;",
        "    margin-right: 12px;",
        "  }",
        "  .es-punti {",
        "    font-weight: bold;",
        "    white-space: nowrap;",
        "    font-size: 0.9em;",
        "  }",
        "  .spazio-svolgimento {",
        "    min-height: 32px;",
        "    margin-top: 6px;",
        "    border-bottom: 0.5px dashed #cccccc;",
        "  }",
        "  math {",
        f"    font-family: {font_matematica};",
        "    font-size: 1.15em;",
        "  }",
        "  mfrac { padding: 0 0.1em; }",
        "</style>",
        "</head>",
        "<body>",
        "<div class='intestazione'>",
        "  <div class='riga-titolo'>",
        f"    <span>{html.escape(nome_verifica.upper())}<br>{testata}</span>",
        f"    <span>Punteggio totale: {verifica.punteggio_totale:g} pt</span>",
        "  </div>",
        "  <div class='riga-studente'>",
        "    <span>Cognome e Nome: ____________________________________</span>",
        "    <span>Classe: _______</span>",
        "    <span>Data: ____________</span>",
        "  </div>",
        "</div>",
        "<br><br>",
    ]

    for es in verifica.esercizi:
        parti.append(
            f"<div class='es-blocco'>"
            f"  <div class='es-riga-testo'>"
            f"    <div class='es-testo'><b>{es.numero_esercizio})</b> {normalizza_matematica_html(es.testo)}</div>"
            f"    <div class='es-punti'>[{es.punteggio:g} pt]</div>"
            f"  </div>"
            f"  <div class='spazio-svolgimento'></div>"
            f"</div>"
        )

    parti.append("</body></html>")
    return "\n".join(parti)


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
    font_size_base: int = 16
    font_size_consigliato: int = 16
    rapporto_occupazione: float = 0.0

    @property
    def ha_problemi(self) -> bool:
        return bool(self.verifiche_troppo_grandi)


# Fallback tipografico quando la configurazione non indica una dimensione.
FONT_SIZE_BASE = 16


def analizza_spazio(
    verifiche: list[VerificaGenerata],
    configurazione: ConfigurazioneGenerazione,
) -> AnalisiImpaginazione:
    """Stima lo spazio e calcola le verifiche complete per pagina.

    La dimensione del font è quella scelta dall'utente (nessun auto-fit): la
    stima serve solo a calcolare quante verifiche intere entrano in un foglio
    e a segnalare eventuali contenuti troppo alti per la pagina.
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

    def stima_altezze(font_size: int) -> list[float]:
        """Altezza stimata di ogni verifica per una data dimensione del font."""
        altezza_riga = font_size * 1.35
        caratteri_per_riga = max(
            28, int((larghezza_px - 2 * margine_px) / (font_size * 0.52))
        )
        altezze: list[float] = []
        for verifica in verifiche:
            altezza = 95.0  # intestazione verifica + nome
            for es in verifica.esercizi:
                testo = re.sub(r"<[^>]+>", " ", str(getattr(es, "testo", "")))
                testo = html.unescape(" ".join(testo.split()))
                righe = max(1, math.ceil(len(testo) / caratteri_per_riga))
                righe += str(getattr(es, "testo", "")).lower().count("<mfrac")
                # Nessun padding fisso arbitrario: conta solo l'altezza reale
                # stimata delle righe, così il font non viene gonfiato.
                altezza += righe * altezza_riga
            altezze.append(altezza)
        return altezze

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
    altezze = stima_altezze(font_size)
    massima_base = max(altezze, default=0.0)
    rapporto = massima_base / utilizzabile if utilizzabile else 0.0

    massima = max(altezze, default=utilizzabile)
    per_pagina = max(1, int(utilizzabile // massima)) if massima > 0 else 1

    troppo_grandi: list[tuple[int, str, float, int]] = []
    messaggi = [
        f"Formato pagina: {formato}. Spazio utilizzabile stimato: {utilizzabile}px.",
        f"Font scelto {font_base}px, dimensione effettiva: "
        f"{font_size}px (occupazione stimata {rapporto:.0%} dello spazio utile).",
        f"Verifiche complete per pagina calcolate automaticamente: {per_pagina}.",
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

    return AnalisiImpaginazione(
        formato=formato,
        altezza_pagina_px=altezza_px,
        spazio_utilizzabile_px=utilizzabile,
        verifiche_per_pagina=per_pagina,
        altezze=altezze,
        verifiche_troppo_grandi=troppo_grandi,
        messaggi=messaggi,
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


def _per_pagina(verifiche: list[VerificaGenerata], cfg: ConfigurazioneGenerazione) -> int:
    """Restituisce il numero automatico di verifiche complete per pagina."""
    manuale = int(getattr(cfg, "versioni_per_pagina", 0) or 0)
    if manuale > 0:
        return manuale
    return analizza_spazio(verifiche, cfg).verifiche_per_pagina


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
            # Il selettore agisce SOLO sulla scheda verifica.
            f".scheda-verifica{{margin-bottom:{spaziatura_minima}px !important;}}"
            ".scheda-verifica:last-child{margin-bottom:0 !important;}"
            # Spaziatura interna tra esercizi: fissa, mai toccata dal selettore.
            ".es-blocco,.es-riga-testo{margin-bottom:16px !important;}"
            # Elementi interni all'esercizio: margini ridotti standard.
            ".es-testo,.es-punteggio{margin-bottom:0 !important;}"
            ".es-testo p,.es-riga p{margin-bottom:4px !important;}"
            # Fogli reali a schermo (dimensioni fisiche del formato scelto).
            "@media screen{"
            "body{background-color:#e2e8f0 !important;margin:0;padding:20px 0;"
            "display:flex;flex-direction:column;align-items:center;}"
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
        # Scheda completa e indivisibile: più schede brevi possono condividere
        # la stessa pagina, ma nessuna viene mai spezzata a metà.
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

    # Script JS di paginazione deterministica sul DOM (misura offsetHeight reale).
    _script_paginazione = (
        "<script id='paginazione-dom-reale'>"
        "(function paginazioneDomReale(){"
        "function eseguiPaginazione(){"
        "var altezzaUtilePx = parseFloat(document.body.getAttribute('data-altezza-utile-px')) || 950;"
        "var contenitore = document.querySelector('main.contenitore-verifiche') || document.body;"
        "var esercizi = Array.from(contenitore.querySelectorAll('.es-blocco'));"
        "if (esercizi.length === 0) return;"
        "var pagine = [];"
        "var paginaAttuale = document.createElement('div');"
        "paginaAttuale.className = 'pagi foglio-a4';"
        "var altezzaAccumulata = 0;"
        "esercizi.forEach(function(es){"
        "var stile = window.getComputedStyle(es);"
        "var mb = parseFloat(stile.marginBottom) || 0;"
        "var altezzaReale = es.offsetHeight + mb;"
        "if (altezzaAccumulata + altezzaReale > altezzaUtilePx && altezzaAccumulata > 0){"
        "pagine.push(paginaAttuale);"
        "paginaAttuale = document.createElement('div');"
        "paginaAttuale.className = 'pagi foglio-a4';"
        "altezzaAccumulata = 0;"
        "}"
        "paginaAttuale.appendChild(es);"
        "altezzaAccumulata += altezzaReale;"
        "});"
        "if (paginaAttuale.children.length > 0){ pagine.push(paginaAttuale); }"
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
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    formato = str(getattr(cfg, "formato_pagina", "A4")).upper()
    pagesize = {"A3": A3, "LETTER": LETTER, "LEGAL": LEGAL}.get(formato, A4)
    font_size = max(9, min(16, int(cfg.font_size * 0.55)))
    stili = getSampleStyleSheet()
    stile_titolo = ParagraphStyle("VerificaTitle", parent=stili["Heading1"], fontSize=font_size + 2, leading=font_size + 4)
    stile_corpo = ParagraphStyle("VerificaBody", parent=stili["Normal"], fontSize=font_size, leading=font_size + 4)
    storia: list[Any] = []
    per_pagina = _per_pagina(verifiche, cfg)

    for inizio in range(0, len(verifiche), per_pagina):
        for v in verifiche[inizio:inizio + per_pagina]:
            etichetta = str(getattr(v, "etichetta_studente", "") or "").strip()
            titolo = html.escape(etichetta) if etichetta else html.escape(
                str(getattr(v, "titolo_fila", "") or f"Verifica numero {v.numero_versione}")
            )
            storia.append(Paragraph(f"<b>{html.escape(nome_verifica.upper())}<br/>{titolo}</b>", stile_titolo))
            storia.append(Paragraph("Cognome e Nome: ___________________ Classe: ____ Data: ________", stile_corpo))
            storia.append(Spacer(1, 14))
            for es in v.esercizi:
                testo = re.sub(r"<[^>]+>", " ", es.testo)
                testo = " ".join(testo.split())
                storia.append(Paragraph(f"<b>{es.numero_esercizio})</b> {testo} <b>[{es.punteggio:g} pt]</b>", stile_corpo))
                storia.append(Spacer(1, 6))
            storia.append(Spacer(1, 10))
        if inizio + per_pagina < len(verifiche):
            storia.append(PageBreak())

    doc = SimpleDocTemplate(str(destinazione), pagesize=pagesize, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
    doc.build(storia)


def _genera_pdf_reportlab_fallback(verifica: VerificaGenerata, nome_verifica: str, destinazione: Path) -> None:
    """Generatore di riserva tramite ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    stili = getSampleStyleSheet()
    stile_titolo = ParagraphStyle(
        "VerificaTitle",
        parent=stili["Heading1"],
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#000000"),
    )
    stile_corpo = ParagraphStyle(
        "VerificaBody",
        parent=stili["Normal"],
        fontSize=10,
        leading=14,
    )

    storia: list[Any] = []
    storia.append(Paragraph(
        f"<b>{html.escape(nome_verifica.upper())}<br/>"
        f"{html.escape(str(getattr(verifica, 'titolo_fila', '') or f'Versione {verifica.numero_versione}'))}</b>",
        stile_titolo,
    ))
    storia.append(Paragraph("Cognome e Nome: _______________________ Classe: _______ Data: _________", stile_corpo))
    storia.append(Spacer(1, 15))

    for es in verifica.esercizi:
        t_clean = re.sub(r"<[^>]+>", " ", es.testo)
        t_clean = " ".join(t_clean.split())
        riga = [[
            Paragraph(f"<b>{es.numero_esercizio})</b> {t_clean}", stile_corpo),
            Paragraph(f"<b>[{es.punteggio:g} pt]</b>", stile_corpo),
        ]]
        t = Table(riga, colWidths=[150 * mm, 30 * mm])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
        storia.append(t)
        storia.append(Spacer(1, 25))

    doc = SimpleDocTemplate(str(destinazione), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm)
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
