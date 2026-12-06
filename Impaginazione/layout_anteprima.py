"""Generazione del codice HTML per le tre modalità di anteprima.

L'HTML generato usa lo stesso CSS di motore_verifica.py in modo che il rendering
nel browser sia identico alle verifiche già generate (MathML nativo, stessi stili).
"""

from __future__ import annotations

import hashlib
import html
import random
from typing import Any

from metodi import normalizza_matematica_html
from Configurazione.modelli import (
    DatoEsercizioGenerato,
    ElementoComposizione,
    InfoEsercizio,
    VerificaGenerata,
)


# Cache in memoria degli esempi: la chiave comprende libreria e singolo
# esercizio, così due alternative della stessa posizione non si sovrascrivono.
_CACHE_ANTEPRIME: dict[str, DatoEsercizioGenerato] = {}


# Entità MathML usate dalle librerie ma non riconosciute come entità HTML5
# dal motore web di Qt. La conversione avviene solo nell'HTML dell'anteprima:
# i contenuti originali delle librerie restano invariati.
_ENTITA_MATHML_NON_HTML5 = {
    "&mathbb;R": "&#x211D;",
    "&mathbb;Z": "&#x2124;",
    "&AND;": "&#x2227;",
}


def _entita_mathml_compatibili_html(contenuto: str) -> str:
    """Sostituisce le entità MathML non HTML5 con riferimenti numerici esatti."""
    for sorgente, destinazione in _ENTITA_MATHML_NON_HTML5.items():
        contenuto = contenuto.replace(sorgente, destinazione)
    return contenuto


def _intestazione_html(font_size: int = 20) -> str:
    """Restituisce l'intestazione HTML+CSS identica a motore_verifica.py._inizio_html().

    Il font_size è in px, come in motore_verifica.py.
    """
    return (
        "<!DOCTYPE html>"
        "<html><head><meta charset='utf-8'><style>"
        ".fr { display: inline-block; vertical-align: middle; font-size: 90%; text-align: center;}"
        ".pagi{margin: 20px 50px 20px 20px;}"
        ".fr span { display: block; margin: 0px 6px 0px 6px; }"
        f"body{{ font-size: {font_size}px;}}"
        ".par{ font-size: 48px;}"
        ".fd { padding-top: .05em; border-top: .125em black solid; }"
        "#tit{padding-left: 20px;}"
        "#tabe{text-align:center; border: 1px solid black;}"
        "td{border: 1px solid black;}"
        "#nom{font-size: 16px;}"
        ".radicenum{padding-top: .05em; border-top: .125em black solid;}"
        ".radfra{font-size: 200%; margin-top: 120px;}"
        ".dimi2{ font-size: 24px; }"
        ".rad{padding-top: .05em; border-top: .100em black solid; }"
        ".traes{color: white; font-size: 12px;}"
        ".bianco{margin: 0px 20px 0px 20px;}"
        ".es-riga{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;}"
        ".es-testo{flex:1;min-width:0;}"
        "mtable{border-collapse:collapse;} "
        "mo[stretchy='true']{font-size:180%;}"
        # Stili aggiuntivi per modalità anteprima generale (tabelle, badge)
        "h1{color:#1e3a8a;font-size:1.3em;margin-top:12px;}"
        ".badge{display:inline-block;padding:2px 8px;font-size:.8em;font-weight:600;"
        "border-radius:4px;background:#e0e7ff;color:#3730a3;}"
        ".tabella-anteprima{width:100%;border-collapse:collapse;margin-top:12px;}"
        ".tabella-anteprima th{background:#f1f5f9;color:#475569;font-weight:600;"
        "text-align:left;padding:8px 12px;border-bottom:2px solid #cbd5e1;font-size:.9em;}"
        ".tabella-anteprima td{padding:8px 12px;border-bottom:1px solid #e2e8f0;}"
        ".info-box{background:#eff6ff;border-left:3px solid #3b82f6;padding:10px 14px;"
        "margin-bottom:14px;font-size:.9em;color:#1e40af;}"
        ".es-soluzione{background:#f0fdf4;border-left:3px solid #16a34a;padding:10px 14px;"
        "margin-top:4px;border-radius:0 6px 6px 0;font-size:.95em;color:#166534;}"
        ".soluzione-titolo{font-weight:bold;font-size:.85em;text-transform:uppercase;"
        "letter-spacing:.05em;margin-bottom:4px;color:#15803d;}"
        ".header-studente{border:1px solid #cbd5e1;background:#f8fafc;border-radius:6px;"
        "padding:10px 14px;margin-bottom:14px;font-size:.9em;color:#334155;}"
        "</style></head><body>"
    )


# Costante mantenuta per compatibilità coi test esistenti
STILE_BASE_HTML = _intestazione_html(20)


def genera_anteprima_verifica_motore(
    verifica: VerificaGenerata,
    nome_verifica: str,
    font_size: int,
    altezza_pagina: int = 1180,
) -> str:
    """Usa le stesse funzioni di motore_verifica.py senza rigenerare gli esercizi."""
    from core.motore_verifica import (
        _divis, _inizio_html, _intestazione_alunno, _riga_esercizio,
        _intestazione_verifica,
    )

    parti = [_inizio_html(font_size, altezza_pagina) + "<div class='pagi'>"]
    parti.append(_intestazione_verifica(verifica))
    parti.append(_intestazione_alunno())
    for es in verifica.esercizi:
        riga = _riga_esercizio(es.numero_esercizio, normalizza_matematica_html(es.testo), es.punteggio)
        parti.append(_divis(riga + " </br>") + "\n")
    parti.append("</div></body></html>")
    return "".join(parti)


def genera_anteprima_composizione(
    elementi,
    nome_verifica: str,
    font_size: int,
    altezza_pagina: int = 1180,
) -> str:
    """Mostra tutti gli elementi della composizione e tutte le alternative."""
    from core.motore_verifica import _inizio_html, _riga_esercizio

    parti = [_inizio_html(font_size, altezza_pagina) + "<div class='pagi'>"]
    parti.append("Verifica numero 1<br><br>\n")
    for elem in elementi:
        parti.append("<div class='es-riga-testo'>")
        if len(elem.candidati) > 1:
            parti.append(f"<b>{elem.id_posizione})</b><br>")
            for indice, candidato in enumerate(elem.candidati):
                testo = normalizza_matematica_html(
                    str(candidato.funzione()[0])
                )
                parti.append(f"<div>{testo}</div>\n")
                if indice < len(elem.candidati) - 1:
                    parti.append("<div style='text-align:center;font-weight:bold;'>oppure</div>\n")
        else:
            candidato = elem.candidati[0]
            testo = normalizza_matematica_html(str(candidato.funzione()[0]))
            parti.append(_riga_esercizio(elem.id_posizione, testo, elem.punteggio))
        parti.append("</div><br>")
    parti.append("</div></body></html>")
    return "".join(parti)


def genera_anteprima_soluzioni_motore(
    verifiche: list[VerificaGenerata],
    font_size: int,
    altezza_pagina: int = 1180,
) -> str:
    """Usa le stesse funzioni di motore_verifica.py per il fascicolo soluzioni."""
    from core.motore_verifica import (
        _divis, _inizio_html, _intestazione_alunno, _riga_esercizio,
        _intestazione_verifica,
    )

    parti = [_inizio_html(font_size, altezza_pagina)]
    intestazione = _intestazione_alunno()
    for verifica in verifiche:
        parti.append(_intestazione_verifica(verifica) + intestazione)
        for es in verifica.esercizi:
            riga = _riga_esercizio(es.numero_esercizio, normalizza_matematica_html(es.testo), es.punteggio)
            parti.append(_divis(riga + " </br>") + "\n")
            parti.append(_divis(normalizza_matematica_html(es.soluzione) + " </br>") + "\n")
            parti.append("</br> \n")
    parti.append("</body></html>")
    return "".join(parti)


def genera_anteprima_generale(
    elementi: list[ElementoComposizione],
    mescola_esercizi: bool,
    nome_verifica: str,
) -> str:
    """MODALITÀ A: Anteprima generale della composizione senza eseguire generatori casuali."""
    intestazione = _intestazione_html(16)
    parti = [intestazione, "<div style='margin:20px 50px 20px 20px;'>"]
    parti.append(f"<h1>Anteprima Generale Composizione: {html.escape(nome_verifica)}</h1>")
    parti.append(
        "<div class='info-box'>"
        "<b>Modalità Riepilogo:</b> Mostra la sequenza delle posizioni configurate, "
        "i candidati selezionati e i relativi punteggi. Non consuma numeri casuali."
        "</div>"
    )

    if not elementi:
        parti.append(
            "<p><i>Nessun esercizio ancora aggiunto alla composizione. "
            "Seleziona una libreria a sinistra per iniziare.</i></p>"
        )
        parti.append("</div></body></html>")
        return "".join(parti)

    totale_punti = sum(e.punteggio for e in elementi)
    mescola_txt = "Sì (ordine casuale a ogni versione)" if mescola_esercizi else "No (mantiene l'ordine scelto)"

    parti.append(
        f"<p><b>Posizioni configurate:</b> {len(elementi)} &nbsp;|&nbsp; "
        f"<b>Punteggio totale:</b> <span class='badge badge-punti'>{totale_punti:g} punti</span>"
        f" &nbsp;|&nbsp; <b>Mescola esercizi:</b> {mescola_txt}</p>"
    )

    parti.append("<table class='tabella-anteprima'>")
    parti.append(
        "<tr><th>Posizione</th><th>Tipo</th><th>Libreria e Livello</th>"
        "<th>Esercizi Candidati</th><th>Punti</th></tr>"
    )

    for e in elementi:
        tipo_txt = "<span class='badge'>Alternativa</span>" if e.is_alternativa else "Singolo"
        lib_liv_set = sorted(
            set(f"{c.materia} / {c.libreria} ({c.etichetta_livello})" for c in e.candidati)
        )
        lib_liv_txt = "<br/>".join(lib_liv_set)

        cand_nomi = []
        for c in e.candidati:
            des_breve = (
                f" — <i>{html.escape(c.descrizione)}</i>"
                if c.descrizione and c.descrizione != "Descrizione non disponibile"
                else ""
            )
            cand_nomi.append(
                f"<b>{html.escape(c.nome_visualizzato)}</b>{des_breve}"
            )
        candidati_txt = "<br/>".join(cand_nomi)

        parti.append(
            f"<tr>"
            f"<td><b>#{e.id_posizione}</b></td>"
            f"<td>{tipo_txt}</td>"
            f"<td>{lib_liv_txt}</td>"
            f"<td>{candidati_txt}</td>"
            f"<td><span class='badge badge-punti'>{e.punteggio:g} pt</span></td>"
            f"</tr>"
        )

    parti.append("</table>")
    parti.append("</div></body></html>")
    return "".join(parti)


def genera_anteprima_verifica(
    verifica: VerificaGenerata,
    nome_verifica: str,
    mostra_soluzioni: bool = False,
    font_size: int = 20,
) -> str:
    """MODALITÀ B: Anteprima della verifica reale — rendering identico a motore_verifica.py.

    Usa lo stesso CSS e la stessa struttura HTML di motore_verifica.py in modo che
    le formule MathML vengano rese esattamente come nel documento stampato.
    L'anteprima NON mescola gli esercizi: mostra sempre l'ordine di selezione.
    """
    intestazione = _intestazione_html(font_size)
    parti = [intestazione, "<div class='pagi'>"]

    # Intestazione studente (senza griglia di valutazione, come motore_verifica.py)
    parti.append(
        "<div class='header-studente'>"
        "Cognome e Nome: __________________________ "
        "Classe: ______ &nbsp;&nbsp; "
        f"Punteggio totale: {verifica.punteggio_totale:g} punti"
        "</div>"
    )

    for es in verifica.esercizi:
        testo_html = normalizza_matematica_html(es.testo)
        pts = es.punteggio
        etichetta_pts = f"{pts:g} {'punto' if pts == 1 else 'punti'}"
        riga = (
            "<div class='es-riga'>"
            f"<span class='es-testo'>{es.numero_esercizio}) {testo_html}</span>"
            f"<span class='es-punteggio'>{etichetta_pts}</span>"
            "</div>"
        )
        parti.append(f"<div>{riga} </br></br></div>\n")

        if mostra_soluzioni:
            sol_html = normalizza_matematica_html(es.soluzione)
            parti.append(
                f"<div class='es-soluzione'>"
                f"<div class='soluzione-titolo'>Svolgimento completo:</div>"
                f"{sol_html}"
                f"</div></br>\n"
            )

    parti.append("</div></body></html>")
    return "".join(parti)


def genera_anteprima_singoli(
    esercizi: list[DatoEsercizioGenerato],
    mostra_soluzioni: bool = True,
    font_size: int = 20,
) -> str:
    """MODALITÀ C: Anteprima degli esercizi singoli generati.

    Mostra gli esercizi come se fossero una verifica: solo il testo
    dell'esercizio con punteggio, senza struttura compositiva e senza
    informazioni extra (libreria, livello, id).
    """
    intestazione = _intestazione_html(font_size)
    parti = [intestazione, "<div class='pagi'>"]
    parti.append("<h1>Raccolta Esercizi Singoli Generati</h1>")
    parti.append(f"<p>Totale esercizi generati: <b>{len(esercizi)}</b></p>")

    for idx, es in enumerate(esercizi, start=1):
        testo_html = normalizza_matematica_html(es.testo)
        pts = es.punteggio
        etichetta_pts = f"{pts:g} {'punto' if pts == 1 else 'punti'}"
        riga = (
            "<div class='es-riga'>"
            f"<span class='es-testo'>{idx}) {testo_html}</span>"
            f"<span class='es-punteggio'>{etichetta_pts}</span>"
            "</div>"
        )
        parti.append(f"<div>{riga} </br></div>\n")

        if mostra_soluzioni and es.soluzione.strip():
            sol_html = normalizza_matematica_html(es.soluzione)
            parti.append(
                f"<div class='es-soluzione'>"
                f"<div class='soluzione-titolo'>Svolgimento:</div>"
                f"{sol_html}"
                f"</div></br>\n"
            )

    parti.append("</div></body></html>")
    return "".join(parti)


def esempio_deterministico(
    esercizio: InfoEsercizio,
    punteggio: float = 2.0,
) -> DatoEsercizioGenerato:
    """Genera (e memorizza) un esempio stabile per il singolo esercizio.

    Il seme dipende solo dalla chiave libreria/esercizio e lo stato globale di
    ``random`` viene sempre ripristinato: aprire un'anteprima non può alterare
    le estrazioni della generazione successiva.
    """
    chiave = esercizio.chiave_univoca
    if chiave in _CACHE_ANTEPRIME:
        return _CACHE_ANTEPRIME[chiave]

    stato = random.getstate()
    seme = int.from_bytes(hashlib.sha256(chiave.encode("utf-8")).digest()[:8], "big")
    random.seed(seme)
    try:
        output = esercizio.funzione()
    finally:
        random.setstate(stato)

    if not isinstance(output, (list, tuple)) or len(output) < 2:
        raise TypeError(
            f"L'esercizio {esercizio.nome_visualizzato} ({esercizio.libreria}) "
            "ha restituito un formato non valido. Atteso [testo, soluzione]."
        )

    dato = DatoEsercizioGenerato(
        id_esercizio=esercizio.id_esercizio,
        numero_esercizio=1,
        materia=esercizio.materia,
        libreria=esercizio.libreria,
        livello=esercizio.livello,
        etichetta_livello=esercizio.etichetta_livello,
        posizione_originale=1,
        punteggio=float(punteggio),
        testo="" if output[0] is None else str(output[0]),
        soluzione="" if output[1] is None else str(output[1]),
        numero_versione=1,
        descrizione=esercizio.descrizione,
        nome=esercizio.nome_visualizzato,
    )
    _CACHE_ANTEPRIME[chiave] = dato
    return dato


def genera_anteprima_messaggio(messaggio: str, font_size: int = 16) -> str:
    """Pagina minimale usata dalla modale quando l'anteprima non è disponibile."""
    return (
        _intestazione_html(font_size)
        + "<div class='pagi'>"
        + f"<p>{html.escape(str(messaggio))}</p>"
        + "</div></body></html>"
    )


def genera_anteprima_verifiche_modale(
    verifiche: list[VerificaGenerata],
    font_size: int = 20,
    tipo_impaginazione: str = "normale",
    titoli: list[str] | None = None,
    font_family: str = "Segoe UI",
    formato_pagina: str = "A4",
    verifiche_per_pagina: int | None = None,
) -> str:
    """Anteprima integrale di TUTTE le verifiche generate per la finestra modale.

    I fogli A4 bianchi raggruppano lo stesso numero di verifiche complete
    calcolato dal motore di stampa (``verifiche_per_pagina``): nessuna
    verifica viene mai spezzata tra due fogli. Riusa le stesse funzioni di
    ``core.motore_verifica`` senza modificarle. Il titolo è «Verifica N. n»
    oppure il nome dell'alunno; nessun titolo generico.
    """
    from core.motore_verifica import _inizio_html, _riga_esercizio
    from Impaginazione.opzioni_anteprima import (
        applica_opzioni_output,
        dimensioni_pagina,
    )

    if not verifiche:
        return genera_anteprima_messaggio("Nessuna verifica generata.")
    larghezza_px, altezza_px = dimensioni_pagina(formato_pagina)
    larghezza_mm = round(larghezza_px * 25.4 / 96, 1)
    altezza_mm = round(altezza_px * 25.4 / 96, 1)
    massima = altezza_px
    colonne = 2 if tipo_impaginazione == "ottimizzata" else 1
    per_pagina = max(1, int(verifiche_per_pagina or 1))

    parti = [
        _inizio_html(font_size, font_family=font_family),
        # Resa "foglio di carta": sfondo grigio neutro e fogli A4 bianchi
        # centrati con ombra, margini e proporzioni reali.
        "<style>"
        "body{background-color:#e5e7eb !important;margin:0;padding:20px 0;"
        "display:flex;flex-direction:column;align-items:center;"
        'font-family:"Segoe UI", Arial, sans-serif;}'
        f".foglio-a4{{background:#ffffff !important;width:{larghezza_mm}mm;"
        f"min-height:{altezza_mm}mm;padding:15mm 20mm;margin-bottom:25px;"
        "box-shadow:0 4px 15px rgba(0,0,0,0.18);border-radius:2px;"
        "box-sizing:border-box;position:relative;page-break-after:always;}"
        ".foglio-a4:last-child{page-break-after:auto;}"
        ".quesito-row{display:flex !important;"
        "justify-content:space-between !important;"
        "align-items:baseline !important;width:100% !important;"
        "margin-bottom:8px;}"
        ".intestazione-anteprima{font-weight:bold;margin-bottom:8px;}"
        ".verifica-in-foglio{margin-bottom:1.2em;}"
        ".verifica-in-foglio:last-child{margin-bottom:0;}"
        "</style>",
    ]
    for inizio in range(0, len(verifiche), per_pagina):
        gruppo = list(
            enumerate(verifiche[inizio:inizio + per_pagina], start=inizio)
        )
        parti.append(
            f"<section class='scheda-verifica foglio-a4' "
            f"data-altezza-massima='{massima}'>"
        )
        for indice, verifica in gruppo:
            titolo = ""
            if titoli and indice < len(titoli):
                titolo = str(titoli[indice] or "")
            titolo = titolo.strip() or f"Verifica N. {verifica.numero_versione}"
            parti.append(
                "<div class='verifica-in-foglio'>"
                f"<div class='intestazione-anteprima'>{html.escape(titolo)}</div>"
                f"<div class='esercizi-anteprima' data-colonne='{colonne}'>"
            )
            for esercizio in verifica.esercizi:
                riga = _riga_esercizio(
                    esercizio.numero_esercizio,
                    normalizza_matematica_html(esercizio.testo),
                    esercizio.punteggio,
                )
                # Stessa classe di margine del PDF: spaziatura identica.
                parti.append(f"<div class='esercizio-anteprima'>{riga}</div>")
            parti.append("</div></div>")
        parti.append("</section>")
    parti.append("</body></html>")
    return applica_opzioni_output(
        "".join(parti),
        tipo_impaginazione,
        normalizza_intestazioni=False,
        altezza_massima_scheda=massima,
    )


def genera_anteprima_verifica_modale(
    verifica: VerificaGenerata,
    font_size: int = 20,
    tipo_impaginazione: str = "normale",
    mostra_intestazione: bool = False,
    titolo: str = "",
    font_family: str = "Segoe UI",
    formato_pagina: str = "A4",
) -> str:
    """Anteprima della singola verifica: delega alla versione multi-verifica."""
    return genera_anteprima_verifiche_modale(
        [verifica],
        font_size,
        tipo_impaginazione,
        [titolo] if mostra_intestazione else None,
        font_family,
        formato_pagina,
    )


def genera_anteprima_esercizio(
    esercizio: InfoEsercizio,
    punteggio: float = 2.0,
    font_size: int = 16,
    mostra_soluzione: bool = True,
    mostra_punteggio: bool = False,
) -> str:
    """Restituisce l'HTML della piccola finestra di anteprima del singolo esercizio."""
    dato = esempio_deterministico(esercizio, punteggio)
    titolo = html.escape(
        str(esercizio.descrizione or f"{esercizio.libreria} - {esercizio.nome_visualizzato}")
    )
    parti = [
        _intestazione_html(font_size),
        "<div class='pagi'>",
        f"<h1>{titolo}</h1>",
        "<div class='info-box'>"
        f"{html.escape(esercizio.materia)} / {html.escape(esercizio.libreria)} — "
        f"{html.escape(esercizio.etichetta_livello)} — esempio stabile"
        "</div>",
    ]
    parti.append(
        "<div class='es-riga'>"
        f"<span class='es-testo'>{normalizza_matematica_html(dato.testo)}</span>"
        + (
            "<span class='es-punteggio'>"
            f"{float(punteggio):g} {'punto' if float(punteggio) == 1 else 'punti'}"
            "</span>"
            if mostra_punteggio
            else ""
        )
        + "</div>"
    )
    if mostra_soluzione and dato.soluzione.strip():
        parti.append(
            "<div class='es-soluzione'>"
            "<div class='soluzione-titolo'>Svolgimento:</div>"
            f"{normalizza_matematica_html(dato.soluzione)}"
            "</div>"
        )
    parti.append("</div></body></html>")
    return _entita_mathml_compatibili_html("".join(parti))
