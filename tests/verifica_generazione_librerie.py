"""Collaudo end-to-end della generazione librerie `.vlib` (interi e frazioni).

Per ogni combinazione tipo/algoritmo:
1. costruisce un albero ``NodoTermine`` con l'espansione generata dal dialogo;
2. salva una vera libreria ``.vlib`` tramite ``PannelloLibrerieVlibWidget``;
3. ricarica la libreria con ``carica_libreria_vlib``;
4. genera più esercizi e verifica in modo INDIPENDENTE (parser MathML proprio,
   solo ``Fraction``) che testo, passaggi e risultato coincidano.

Eseguire con::

    python -B tests/verifica_generazione_librerie.py
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from Configurazione.librerie_vlib import carica_libreria_vlib  # noqa: E402
from studio_espressioni import (  # noqa: E402
    DialogoOpzioniTermine,
    NodoTermine,
    PannelloLibrerieVlibWidget,
    _sorgente,
)

# Collaudo headless: usa il fallback QTextBrowser invece di QtWebEngine,
# che in modalità offscreen può terminare in modo anomalo alla chiusura.
_sorgente._QWebEngineView = None


# ---------------------------------------------------------------------------
# Valutatore MathML indipendente (nessun riuso di metodi.calcoli)
# ---------------------------------------------------------------------------
_ENTITA = {
    "&minus;": "−",
    "&middot;": "⋅",
    "&CenterDot;": "⋅",
    "&dot;": "⋅",
    "&times;": "×",
    "&divide;": "÷",
}


def _normalizza_entita(testo: str) -> str:
    for entita, simbolo in _ENTITA.items():
        testo = testo.replace(entita, simbolo)
    return testo


def _tag(elemento: ET.Element) -> str:
    return elemento.tag.split("}")[-1]


def _raccogli(elemento: ET.Element, token: list) -> None:
    """Converte un frammento MathML in token piatti (num / op)."""
    tag = _tag(elemento)
    if tag in ("math", "mrow"):
        for figlio in elemento:
            _raccogli(figlio, token)
        return
    if tag == "mn":
        testo = (elemento.text or "0").strip().replace("−", "-")
        token.append(("num", Fraction(int(testo), 1)))
        return
    if tag == "mo":
        token.append(("op", (elemento.text or "").strip()))
        return
    if tag == "mfrac":
        figli = list(elemento)
        assert len(figli) == 2, "mfrac malformato"
        numeratore = _valuta_elemento(figli[0])
        denominatore = _valuta_elemento(figli[1])
        assert denominatore != 0, "denominatore nullo nel MathML"
        token.append(("num", numeratore / denominatore))
        return
    if tag == "msup":
        figli = list(elemento)
        assert len(figli) == 2, "msup malformato"
        base = _valuta_elemento(figli[0])
        esponente = _valuta_elemento(figli[1])
        assert esponente.denominator == 1, "esponente non intero"
        assert not (base == 0 and esponente < 0), "potenza di zero negativa"
        token.append(("num", base ** int(esponente)))
        return
    if tag in ("mtext", "menclose"):
        # Testo non matematico o barratura: il contenuto non cambia il valore.
        for figlio in elemento:
            _raccogli(figlio, token)
        return
    raise AssertionError(
        f"Tag MathML inatteso: <{tag}> in {ET.tostring(elemento, encoding='unicode')}"
    )


class _Parser:
    """Discesa ricorsiva: somma < termine < atomo, con ÷ non commutativa."""

    def __init__(self, token: list) -> None:
        self.token = token
        self.indice = 0

    def _guarda(self) -> tuple:
        if self.indice < len(self.token):
            return self.token[self.indice]
        return (None, None)

    def _prende(self) -> tuple:
        valore = self._guarda()
        self.indice += 1
        return valore

    def somma(self) -> Fraction:
        valore = self.termine()
        while True:
            tipo, testo = self._guarda()
            if tipo == "op" and testo in ("+", "−", "-"):
                self._prende()
                destro = self.termine()
                valore = valore + destro if testo == "+" else valore - destro
            else:
                return valore

    def termine(self) -> Fraction:
        valore = self.atomo()
        while True:
            tipo, testo = self._guarda()
            if tipo == "op" and testo in ("⋅", "·", "×", "*", "÷"):
                self._prende()
                destro = self.atomo()
                if testo == "÷":
                    assert destro != 0, "divisione per zero nel MathML"
                    valore /= destro
                else:
                    valore *= destro
            else:
                return valore

    def atomo(self) -> Fraction:
        tipo, testo = self._prende()
        if tipo == "num":
            return testo
        if tipo == "op" and testo in ("−", "-"):
            return -self.atomo()
        if tipo == "op" and testo == "+":
            return self.atomo()
        if tipo == "op" and testo == "(":
            valore = self.somma()
            tipo2, testo2 = self._prende()
            assert tipo2 == "op" and testo2 == ")", f"parentesi non chiusa: {(tipo2, testo2)}"
            return valore
        raise AssertionError(f"Token MathML inatteso: {(tipo, testo)}")


def _valuta_elemento(elemento: ET.Element) -> Fraction:
    token: list = []
    _raccogli(elemento, token)
    parser = _Parser(token)
    valore = parser.somma()
    assert parser.indice == len(token), f"token non consumati: {token[parser.indice:]}"
    return valore


def valuta_math(frammento: str) -> Fraction:
    """Valuta un frammento HTML/MathML con un parser indipendente."""
    match = re.search(r"<math\b[^>]*>.*?</math>", frammento, flags=re.DOTALL)
    assert match is not None, f"Tag <math> assente: {frammento!r}"
    radice = ET.fromstring(_normalizza_entita(match.group(0)))
    return _valuta_elemento(radice)


# ---------------------------------------------------------------------------
# Generazione e salvataggio di una libreria reale
# ---------------------------------------------------------------------------
CASI = (
    ("interi", "espressione_mista", "Interi - Somma e prodotti"),
    ("interi", "divisione", "Interi - Divisione"),
    ("interi", "potenze", "Interi - Potenze"),
    ("frazioni", "somma", "Frazioni - Somma"),
    ("frazioni", "prodotto", "Frazioni - Prodotto"),
    ("frazioni", "divisione", "Frazioni - Divisione"),
    ("frazioni", "potenze", "Frazioni - Potenze"),
)


def _crea_radice(tipo: str, algoritmo: str) -> NodoTermine:
    for _ in range(40):
        valore = _sorgente._estrai_valore_casuale(tipo, 24)
        dialogo = DialogoOpzioniTermine(
            valore_bersaglio=valore, tipo_numero=tipo
        )
        try:
            indice = dialogo.combo_algoritmo.findData(algoritmo)
            if indice < 0:
                raise AssertionError(f"Algoritmo {algoritmo} assente per {tipo}")
            dialogo.combo_algoritmo.setCurrentIndex(indice)
            parametri = dialogo.parametri_correnti()
            vettore = list(dialogo.vettore_anteprima)
        finally:
            dialogo.close()
        if not vettore:
            continue
        radice = NodoTermine(
            profondita=1,
            valore=valore,
            nodo_base=_sorgente._nodo_da_fraction(valore),
            parametri=dict(parametri),
            racchiudi_parentesi=False,
            indice_colore=-1,
        )
        radice.espansione = [
            NodoTermine(
                profondita=2,
                valore=Fraction(_sorgente._valore_da_nodo_o_fraction(elemento)),
                nodo_base=elemento,
                parametri=dict(parametri),
                racchiudi_parentesi=True,
                indice_colore=-1,
                genitore=radice,
            )
            for elemento in vettore
        ]
        return radice
    raise AssertionError(f"Nessuna espansione generabile per {tipo}/{algoritmo}")


def _salva_libreria(radice: NodoTermine, tipo: str, nome: str, cartella: Path) -> Path:
    pannello = PannelloLibrerieVlibWidget(cartella, studio_radice=radice)
    pannello.imposta_tipo_corrente(tipo)
    pannello.edit_nome_es.setText(nome)
    pannello.edit_desc_es.setText("Collaudo automatico generazione librerie.")
    pannello.edit_nuova_lib_id.setText(nome)
    pannello.edit_nuova_lib_nome.setText(nome)
    pannello.combo_modalita_sol.setCurrentText("passo")
    assert pannello._aggiungi_in_memoria(), f"Memoria non aggiornata per {nome}"

    orig_info, orig_crit = QMessageBox.information, QMessageBox.critical
    QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
    QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.Ok)
    try:
        pannello._salva_modifiche()
    finally:
        QMessageBox.information, QMessageBox.critical = orig_info, orig_crit
    percorso = cartella / f"{nome}.vlib"
    assert percorso.is_file(), f"Libreria non salvata: {percorso}"
    return percorso


def _intestazione(percorso: Path) -> list[str]:
    righe = percorso.read_text(encoding="utf-8").splitlines()
    intestazione: list[str] = []
    for riga in righe:
        if riga.strip().startswith("ESERCIZIO"):
            break
        intestazione.append(riga)
    return intestazione


def _collauda_caso(
    tipo: str, algoritmo: str, nome: str, cartella: Path, generazioni: int = 10
) -> tuple[int, int, tuple[str, str] | None]:
    radice = _crea_radice(tipo, algoritmo)
    percorso = _salva_libreria(radice, tipo, nome, cartella)
    info = carica_libreria_vlib("Matematica", percorso, None, radici=(cartella,))
    funzione = info.livelli["livellobase"][0].funzione

    controlli = 0
    esempio: tuple[str, str] | None = None
    for indice in range(generazioni):
        testo, soluzione, risultato = funzione()
        atteso = Fraction(risultato)
        ottenuto = valuta_math(testo)
        assert ottenuto == atteso, (nome, testo, ottenuto, atteso)
        assert "<mn>0</mn>" not in testo, (nome, "zero nel testo", testo)
        controlli += 1
        if indice == 0:
            traccia = re.sub(r"<[^>]+>", "", testo)
            traccia = _normalizza_entita(traccia)
            esempio = (traccia, risultato)

        blocchi = re.findall(r"<math\b[^>]*>.*?</math>", soluzione, flags=re.DOTALL)
        assert blocchi, (nome, "soluzione senza MathML")
        assert valuta_math(blocchi[0]) == atteso, (nome, "primo passaggio", soluzione)
        assert valuta_math(blocchi[-1]) == atteso, (nome, "ultimo passaggio", soluzione)
        for blocco in blocchi[1:-1]:
            if "menclose" in blocco:
                continue
            assert valuta_math(blocco) == atteso, (nome, "passaggio", blocco)
            controlli += 1
    return generazioni, controlli, esempio


def main() -> int:
    generazioni = 10
    if len(sys.argv) > 1:
        generazioni = max(1, int(sys.argv[1]))
    print(f"=== COLLAUDO GENERAZIONE LIBRERIE .VLIB ({generazioni} esercizi per algoritmo) ===")
    totale_esercizi = 0
    totale_controlli = 0
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        for tipo, algoritmo, nome in CASI:
            esercizi, controlli, esempio = _collauda_caso(
                tipo, algoritmo, nome, cartella, generazioni=generazioni
            )
            totale_esercizi += esercizi
            totale_controlli += controlli
            percorso = cartella / f"{nome}.vlib"
            intestazione = _intestazione(percorso)
            print(f"\n[{nome}] {esercizi} esercizi, {controlli} controlli -> OK")
            for riga in intestazione:
                if riga.strip():
                    print("   " + riga.strip())
            if esempio is not None:
                print(f"   Esempio: {esempio[0]} = {esempio[1]}")
    print(
        f"\nRISULTATO: {totale_esercizi} esercizi generati, "
        f"{totale_controlli} controlli indipendenti, 0 errori."
    )
    return 0


if __name__ == "__main__":
    codice = main()
    sys.stdout.flush()
    sys.stderr.flush()
    # Evita il crash di chiusura di Qt in modalità offscreen: il collaudo è
    # già concluso e stampato.
    os._exit(codice)
