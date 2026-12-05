"""Diagnosi della catena di selezione operandi/righe in StudioEspressioni."""

from __future__ import annotations

from fractions import Fraction
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

_app = QApplication.instance() or QApplication([])

from metodi.calcoli import calcolo_totale, numero, prodotto  # noqa: E402
from studio_espressioni import NodoTermine, StudioEspressioniWidget  # noqa: E402


def nodo(base: dict, *, profondita: int = 1, valore=None,
         fattori: list[NodoTermine] | None = None) -> NodoTermine:
    return NodoTermine(
        profondita=profondita,
        valore=Fraction(valore if valore is not None else calcolo_totale([base])),
        nodo_base=base,
        fattori=list(fattori or []),
    )


def testi_token(token) -> list[tuple[str, str]]:
    return [(tipo, testo) for tipo, testo, _nodo in token]


radice = nodo(numero(24), valore=24)
a = nodo(numero(2))
prod = nodo(prodotto(numero(3), numero(5)), valore=15)
d = nodo(numero(7))
radice.espansione = [a, prod, d]
for figlio in radice.espansione:
    figlio.genitore = radice

widget = StudioEspressioniWidget()
widget.radice = radice
lavagna = widget.lavagna_albero

riga_padre = list(radice.espansione)
token_prima = testi_token(lavagna._tokenizza_vettore(riga_padre))
base_prodotto_prima = repr(prod.nodo_base)
base_a_prima = repr(a.nodo_base)

modulo = sys.modules["studio_espressioni_sorgente"]
chiamate_sync = {"n": 0}
sync_originale = NodoTermine.sincronizza_antenati


def sync_spia(self):
    chiamate_sync["n"] += 1
    return sync_originale(self)


NodoTermine.sincronizza_antenati = sync_spia

anteprime = [[numero(1), numero(2)], [numero(5), numero(6)]]


class _DialogoFinto:
    def __init__(self, **_kwargs) -> None:
        self.vettore_anteprima = anteprime.pop(0)

    def exec(self) -> int:
        return QDialog.Accepted

    def parametri_correnti(self) -> dict:
        return {"racchiudi_parentesi": True}


originale = modulo.DialogoOpzioniTermine
modulo.DialogoOpzioniTermine = _DialogoFinto
try:
    lavagna.disegna_albero(radice)
    righe_prima = lavagna._lay_righe.count() - 1

    fattori = prod.assicura_fattori()
    widget._clic_su_termine(fattori[0])
    widget._clic_su_termine(fattori[1])
    righe_dopo = lavagna._lay_righe.count() - 1
finally:
    modulo.DialogoOpzioniTermine = originale
    NodoTermine.sincronizza_antenati = sync_originale

print("righe prima/dopo:", righe_prima, righe_dopo)
print("fattore 0 espansione:", fattori[0].espansione)
print("fattore 1 espansione:", fattori[1].espansione)
print("figli distinti:", [id(f) for f in fattori[0].espansione] != [id(f) for f in fattori[1].espansione])
print("genitori corretti:", all(f.genitore is fattori[0] for f in fattori[0].espansione)
      and all(f.genitore is fattori[1] for f in fattori[1].espansione))
print("profondita figli:", [f.profondita for f in fattori[0].espansione],
      [f.profondita for f in fattori[1].espansione], "padre:", fattori[0].profondita)
print("sincronizza_antenati chiamata:", chiamate_sync["n"])
print("token padre invariati:", testi_token(lavagna._tokenizza_vettore(riga_padre)) == token_prima)
print("nodo_base prodotto invariato:", repr(prod.nodo_base) == base_prodotto_prima)
print("nodo_base a invariato:", repr(a.nodo_base) == base_a_prima)
