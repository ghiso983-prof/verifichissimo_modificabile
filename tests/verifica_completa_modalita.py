"""Collaudo completo di modalità, algoritmi, eliminazione pillole e PDF.

Sezioni:
A. Algoritmi numerici (interi e frazioni): generazione, controllo del valore,
   eliminazione/ripristino delle pillole del livello reale più alto.
B. Algebra: N monomi di cui V visibili, risoluzione passo/livello, genera somma.
C. Librerie temporanee reali `.vlib`: 20 generazioni per esercizio con
   verifica indipendente di testo, passaggi e risultato.
D. Generazione del PDF della raccolta e controllo del file prodotto.

Eseguire con::

    python -B tests/verifica_completa_modalita.py
"""

from __future__ import annotations

import hashlib
import os
import random
import re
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

from Configurazione.librerie_vlib import carica_libreria_vlib  # noqa: E402
from Configurazione.modelli import DatoEsercizioGenerato  # noqa: E402
from metodi.algebra import (  # noqa: E402
    MonomioAlgebrico,
    genera_prima_espressione_algebrica,
    genera_somma_monomi,
    risolvi_espressione_algebrica,
)
from metodi.calcoli import calcolo_totale, numero  # noqa: E402
from studio_espressioni import (  # noqa: E402
    NodoTermine,
    StudioEspressioniWidget,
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


def _mappa_coefficienti(vettore: list[dict]) -> dict[tuple, Fraction]:
    mappa: dict[tuple, Fraction] = {}
    for elemento in vettore:
        if elemento.get("tipo") == "gruppo":
            segno = int(elemento.get("segno", 1))
            figli = elemento.get("elementi", [])
        else:
            segno = 1
            figli = [elemento]
        for figlio in figli:
            monomio = MonomioAlgebrico.da_nodo(figlio)
            mappa[monomio.parti] = (
                mappa.get(monomio.parti, Fraction(0)) + segno * monomio.coefficiente
            )
    return {k: v for k, v in mappa.items() if v != 0}


# ---------------------------------------------------------------------------
# A. Algoritmi numerici + eliminazione pillole
# ---------------------------------------------------------------------------
def _collauda_eliminazione_pillole() -> int:
    controlli = 0
    random.seed(101)
    for tipo, algoritmo, nome in CASI:
        radice = _crea_radice(tipo, algoritmo)
        figli = list(radice.espansione)
        for _ in range(30):
            marcati = [
                figlio
                for figlio in figli
                if random.random() < 0.4
            ]
            for figlio in marcati:
                figlio.eliminato = True
            vettore = ricostruisci_espressione_completa(radice)
            atteso = sum(
                (
                    Fraction(_sorgente._valore_da_nodo_o_fraction(figlio.nodo_base))
                    for figlio in figli
                    if not figlio.eliminato
                ),
                Fraction(0),
            )
            ottenuto = Fraction(_sorgente._calcola_totale_sicuro(vettore))
            assert ottenuto == atteso, (nome, marcati, vettore, ottenuto, atteso)
            # La GUI conserva tutte le pillole, anche quelle eliminate.
            assert len(radice.espansione) == len(figli)
            for figlio in marcati:
                assert figlio.eliminato
            for figlio in marcati:
                figlio.eliminato = False
            controlli += 1

        # Eliminazione annidata: il gruppo genitore esclude il figlio marcato.
        if figli and figli[0].espansione:
            gruppo = figli[0]
            primo = gruppo.espansione[0]
            valore_prima = Fraction(_sorgente._valore_da_nodo_o_fraction(gruppo.nodo_base))
            primo.eliminato = True
            composto = _sorgente._componi_nodo_completo(gruppo)
            resto = sum(
                (
                    Fraction(_sorgente._valore_da_nodo_o_fraction(f.nodo_base))
                    for f in gruppo.espansione
                    if not f.eliminato
                ),
                Fraction(0),
            )
            assert Fraction(_sorgente._valore_da_nodo_o_fraction(composto)) == resto, (
                nome,
                "eliminazione annidata",
            )
            assert valore_prima == sum(
                (
                    Fraction(_sorgente._valore_da_nodo_o_fraction(f.nodo_base))
                    for f in gruppo.espansione
                ),
                Fraction(0),
            )
            primo.eliminato = False
        print(f"A [{nome}] eliminazione pillole OK")
    return controlli


# ---------------------------------------------------------------------------
# B. Algebra strutturata e genera somma
# ---------------------------------------------------------------------------
def _collauda_algebra() -> int:
    controlli = 0
    random.seed(202)
    combinazioni = []
    for tipo in ("interi", "frazioni"):
        for totale, visibili in ((2, 2), (4, 2), (5, 0), (3, 1), (6, 4)):
            for lettere in ("x", "xy", "abc"):
                combinazioni.append((tipo, totale, visibili, lettere))
    for tipo, totale, visibili, lettere in combinazioni:
        if totale > (4 + 1) ** len(lettere):
            continue
        for _ in range(10):
            espressione = genera_prima_espressione_algebrica(
                tipo_numero=tipo,
                n_monomi=totale,
                n_visibili=visibili,
                lettere=lettere,
                esponente_max=4,
                num_max=9,
                max_den=20,
            )
            assert len(espressione.monomi) == totale
            assert len({m.parti for m in espressione.monomi}) == totale
            assert espressione.visibili == visibili
            assert espressione.somma_invisibili().is_zero
            for monomio in espressione.monomi[:visibili]:
                assert not monomio.is_zero
            for monomio in espressione.monomi[visibili:]:
                assert monomio.is_zero
            vettore = espressione.a_nodo()
            finale = risolvi_espressione_algebrica(vettore, tutte=False)
            assert _mappa_coefficienti(finale) == {
                t.parti: t.coefficiente for t in espressione.risultato().termini
            }
            controlli += 1

    # genera somma: i totali per parte restano quelli attesi.
    for tipo in ("interi", "frazioni"):
        for _ in range(60):
            bersaglio = MonomioAlgebrico(
                Fraction(random.choice([-5, -3, -1, 1, 2, 4, 7])),
                (("a", random.randint(1, 3)),),
            )
            disponibili = [
                (("a", random.randint(1, 3)),),
                (("b", 1),),
                (("c", 2),),
                (("a", 1), ("b", 2)),
            ]
            selezioni = {
                parti: random.randint(1, 5)
                for parti in random.sample(
                    disponibili, random.randint(1, len(disponibili))
                )
            }
            selezioni[bersaglio.parti] = random.randint(1, 5)
            esistenti = [
                MonomioAlgebrico(Fraction(-3), (("b", 1),)),
                MonomioAlgebrico(Fraction(2), (("d", 1),)),
            ]
            risultato = genera_somma_monomi(
                bersaglio,
                selezioni,
                esistenti=esistenti,
                tipo_numero=tipo,
                max_den=20,
            )
            mappa = _mappa_coefficienti([m.a_nodo() for m in risultato])
            atteso = {bersaglio.parti: bersaglio.coefficiente}
            for esistente in esistenti:
                atteso[esistente.parti] = (
                    atteso.get(esistente.parti, Fraction(0)) + esistente.coefficiente
                )
            atteso = {k: v for k, v in atteso.items() if v != 0}
            assert mappa == atteso, (tipo, bersaglio, selezioni, mappa, atteso)
            controlli += 1
    print(f"B [Algebra] {controlli} controlli OK")
    return controlli


# ---------------------------------------------------------------------------
# C. Librerie temporanee: 20 generazioni per esercizio
# ---------------------------------------------------------------------------
def _collauda_librerie(cartella: Path, generazioni: int = 20) -> tuple[int, list[tuple[str, str, str]]]:
    esercizi = 0
    raccolta: list[tuple[str, str, str]] = []
    for tipo, algoritmo, nome in CASI:
        radice = _crea_radice(tipo, algoritmo)
        percorso = _salva_libreria(radice, tipo, nome, cartella)
        info = carica_libreria_vlib("Matematica", percorso, None, radici=(cartella,))
        funzione = info.livelli["livellobase"][0].funzione
        for _ in range(generazioni):
            testo, soluzione, risultato = funzione()
            atteso = Fraction(risultato)
            assert valuta_math(testo) == atteso, (nome, testo, risultato)
            assert "<mn>0</mn>" not in testo, (nome, "zero nel testo", testo)
            blocchi = [
                b
                for b in re.findall(
                    r"<math\b[^>]*>.*?</math>", soluzione, flags=re.DOTALL
                )
            ]
            assert blocchi
            assert valuta_math(blocchi[0]) == atteso
            assert valuta_math(blocchi[-1]) == atteso
            for blocco in blocchi[1:-1]:
                if "menclose" in blocco:
                    continue
                assert valuta_math(blocco) == atteso, (nome, blocco)
            esercizi += 1
            raccolta.append((nome, testo, soluzione))
        print(f"C [{nome}] {generazioni} generazioni OK")
    return esercizi, raccolta


# ---------------------------------------------------------------------------
# D. PDF della raccolta
# ---------------------------------------------------------------------------
def _collauda_pdf(raccolta: list[tuple[str, str, str]], cartella: Path) -> str:
    from services.esercizi import converte_html_in_pdf, genera_html_raccolta

    dati = [
        DatoEsercizioGenerato(
            id_esercizio=f"es_{indice}",
            numero_esercizio=indice + 1,
            materia="Matematica",
            libreria=nome,
            livello="livellobase",
            etichetta_livello="Livello Base",
            posizione_originale=indice,
            punteggio=1.0,
            testo=testo,
            soluzione=soluzione,
            numero_versione=1,
            descrizione="Collaudo",
            nome=nome,
        )
        for indice, (nome, testo, soluzione) in enumerate(raccolta[:10])
    ]
    html = genera_html_raccolta(dati, font_size=14)
    assert html.count("<math") >= len(dati), "MathML mancante nell'HTML della raccolta"
    destinazione = cartella / "collaudo_raccolta.pdf"
    try:
        percorso = converte_html_in_pdf(html, destinazione)
    except RuntimeError as exc:
        return f"SKIP (browser non disponibile: {exc})"
    assert percorso.is_file() and percorso.stat().st_size > 1000
    with percorso.open("rb") as file_pdf:
        assert file_pdf.read(4) == b"%PDF", "Il file prodotto non è un PDF"
    digest = hashlib.sha256(percorso.read_bytes()).hexdigest()[:12]
    return f"OK ({percorso.name}, {percorso.stat().st_size} byte, sha {digest})"


def main() -> int:
    print("=== COLLAUDO COMPLETO MODALITA E ALGORITMI ===")
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        controlli_eliminazione = _collauda_eliminazione_pillole()
        controlli_algebra = _collauda_algebra()
        esercizi, raccolta = _collauda_librerie(cartella)
        esito_pdf = _collauda_pdf(raccolta, cartella)
        print(f"D [PDF] {esito_pdf}")
        print(
            f"\nRISULTATO: {controlli_eliminazione} controlli eliminazione, "
            f"{controlli_algebra} controlli algebra, {esercizi} esercizi da libreria, PDF {esito_pdf}."
        )
    return 0


if __name__ == "__main__":
    codice = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(codice)
