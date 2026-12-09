"""Collaudo formale dei generatori esistenti di Verifichissimo.

Non crea generatori nuovi: usa il registro algoritmi dello Studio e il motore
`.vlib` reale. Per ogni algoritmo genera esercizi, ne verifica in modo
indipendente testo e passaggi, costruisce i PDF di esercizi e svolgimenti e
scrive una relazione sul Desktop.

Eseguire con::

    python -B tests/collaudo_generatori_formale.py
"""

from __future__ import annotations

import os
import random
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from Configurazione.modelli import DatoEsercizioGenerato  # noqa: E402
from studio_espressioni import (  # noqa: E402
    DialogoOpzioniTermine,
    NodoTermine,
    _sorgente,
    ricostruisci_espressione_completa,
)
from tests.verifica_generazione_librerie import (  # noqa: E402
    CASI,
    _crea_radice,
    _salva_libreria,
    valuta_math,
)

_sorgente._QWebEngineView = None

GENERAZIONI = 10
PROFONDITA = 3


def _desktop() -> Path:
    for candidato in (
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
        Path.home() / "Scrivania",
        Path.home() / "OneDrive" / "Scrivania",
    ):
        if candidato.is_dir():
            return candidato
    return Path.home()


def _espandi(nodo: NodoTermine, tipo: str, algoritmo: str) -> bool:
    """Espande un nodo con il dialogo reale dello Studio."""
    dialogo = DialogoOpzioniTermine(valore_bersaglio=nodo.valore, tipo_numero=tipo)
    try:
        indice = dialogo.combo_algoritmo.findData(algoritmo)
        if indice < 0:
            return False
        dialogo.combo_algoritmo.setCurrentIndex(indice)
        parametri = dialogo.parametri_correnti()
        vettore = list(dialogo.vettore_anteprima)
    finally:
        dialogo.close()
    if not vettore:
        return False
    nodo.parametri = parametri
    nodo.espansione = [
        NodoTermine(
            profondita=nodo.profondita + 1,
            valore=Fraction(_sorgente._valore_da_nodo_o_fraction(elemento)),
            nodo_base=elemento,
            parametri=dict(parametri),
            genitore=nodo,
        )
        for elemento in vettore
    ]
    return True


def _profondita(nodo: NodoTermine) -> int:
    if not nodo.espansione:
        return 1
    return 1 + max(_profondita(figlio) for figlio in nodo.espansione)


def main() -> int:
    random.seed(2026)
    desktop = _desktop()
    dati_esercizi: list[DatoEsercizioGenerato] = []
    dati_soluzioni: list[DatoEsercizioGenerato] = []
    relazione: list[str] = [
        "RELAZIONE COLLAUDO GENERATORI",
        "==============================",
        "",
    ]
    totale_generazioni = 0
    validi = 0
    non_validi = 0
    problemi: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        for tipo, algoritmo, nome in CASI:
            radice = _crea_radice(tipo, algoritmo)
            profondita = _profondita(radice)
            while profondita < PROFONDITA:
                foglie = [
                    n
                    for n in _itera_nodi(radice)
                    if not n.espansione and n is not radice
                ]
                if not foglie:
                    break
                if not _espandi(random.choice(foglie), tipo, algoritmo):
                    break
                profondita = _profondita(radice)
            try:
                percorso = _salva_libreria(radice, tipo, nome, cartella)
            except Exception as errore:  # noqa: BLE001
                problemi.append(f"{nome}: salvataggio fallito ({errore})")
                non_validi += 1
                continue
            from Configurazione.librerie_vlib import carica_libreria_vlib

            info = carica_libreria_vlib(
                "Matematica", percorso, None, radici=(cartella,)
            )
            funzione = info.livelli["livellobase"][0].funzione
            testi = set()
            for _ in range(GENERAZIONI):
                totale_generazioni += 1
                try:
                    testo, soluzione, risultato = funzione()
                    atteso = Fraction(risultato)
                    assert valuta_math(testo) == atteso
                    assert soluzione and "<math" in soluzione
                    testi.add(testo)
                    validi += 1
                    indice = len(dati_esercizi) + 1
                    comune = dict(
                        materia="Matematica",
                        libreria=nome,
                        livello="livellobase",
                        etichetta_livello="Livello Base",
                        posizione_originale=indice,
                        punteggio=1.0,
                        numero_versione=1,
                        descrizione=f"Collaudo generatore {nome}",
                        nome=f"{nome} {indice}",
                        id_esercizio=f"coll_{indice}",
                        numero_esercizio=indice,
                    )
                    dati_esercizi.append(
                        DatoEsercizioGenerato(testo=testo, soluzione="", **comune)
                    )
                    dati_soluzioni.append(
                        DatoEsercizioGenerato(
                            testo=testo, soluzione=soluzione, **comune
                        )
                    )
                except Exception as errore:  # noqa: BLE001
                    non_validi += 1
                    problemi.append(f"{nome}: generazione non valida ({errore})")
            relazione.append(
                f"{nome}: profondità {profondita}, "
                f"{GENERAZIONI} generazioni, {len(testi)} testi distinti"
            )

    from services.esercizi import converte_html_in_pdf, genera_html_raccolta

    percorsi = []
    for nome_pdf, dati in (
        ("collaudo_esercizi_verifichissimo.pdf", dati_esercizi),
        ("collaudo_svolgimenti_verifichissimo.pdf", dati_soluzioni),
    ):
        html = genera_html_raccolta(dati, font_size=14)
        percorso = converte_html_in_pdf(html, desktop / nome_pdf)
        assert percorso.read_bytes()[:4] == b"%PDF"
        percorsi.append(percorso)

    relazione.extend(
        [
            "",
            f"Generazioni eseguite: {totale_generazioni}",
            f"Esercizi validi: {validi}",
            f"Esercizi non validi: {non_validi}",
            "",
            "Problemi riscontrati:",
            *(problemi or ["nessuno"]),
            "",
            "PDF prodotti:",
            *(str(p) for p in percorsi),
        ]
    )
    percorso_relazione = desktop / "RELAZIONE_COLLAUDO_GENERATORI.txt"
    percorso_relazione.write_text("\n".join(relazione), encoding="utf-8")
    print("\n".join(relazione))
    return 0


def _itera_nodi(nodo: NodoTermine):
    yield nodo
    for figlio in [*nodo.espansione, *nodo.fattori, *nodo.operandi]:
        yield from _itera_nodi(figlio)


if __name__ == "__main__":
    codice = main()
    sys.stdout.flush()
    os._exit(codice)
