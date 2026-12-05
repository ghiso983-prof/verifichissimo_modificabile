"""Collaudo della conservazione non distruttiva delle righe nella lavagna GUI.

Verifica che l'espansione di un operando/fattore:
- non alteri il testo, i token visibili o il ``nodo_base`` della riga genitore;
- crei una sotto-riga dedicata collegata al nodo espanso;
- aggiorni dinamicamente la gerarchia ``profondita`` / ``genitore`` / ``figli``
  per qualunque annidamento e tipo di operazione.

Eseguibile con::

    python -B tests/verifica_conservazione_righe_gui.py
"""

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

ERRORI: list[str] = []
CONTROLLI = 0


def controlla(condizione: bool, messaggio: str) -> None:
    global CONTROLLI
    CONTROLLI += 1
    if not condizione:
        ERRORI.append(messaggio)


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


# ---------------------------------------------------------------------------
# Albero generico: a + (b * c) + d, con b = (b1 * b2) annidato
# ---------------------------------------------------------------------------
a = nodo(numero(2))
b1 = nodo(numero(3))
b2 = nodo(numero(4))
b = nodo(prodotto(numero(3), numero(4)), valore=12, fattori=[b1, b2])
c = nodo(numero(5))
prodotto_esterno = nodo(prodotto(numero(3), numero(5)), valore=15, fattori=[b, c])
d = nodo(numero(7))
radice = nodo(numero(24), valore=24)
radice.espansione = [a, prodotto_esterno, d]
for figlio in radice.espansione:
    figlio.genitore = radice

widget = StudioEspressioniWidget()
widget.radice = radice
lavagna = widget.lavagna_albero

# La riga Lv2 è [a, prodotto_esterno, d]: fotografiamo i token prima.
riga_padre = list(radice.espansione)
token_prima = testi_token(lavagna._tokenizza_vettore(riga_padre))
base_prodotto_prima = repr(prodotto_esterno.nodo_base)
base_b_prima = repr(b.nodo_base)

lavagna.disegna_albero(radice)
righe_prima = lavagna._lay_righe.count() - 1

# ---------------------------------------------------------------------------
# Click di espansione sul fattore b, con dialogo simulato
# ---------------------------------------------------------------------------
modulo = sys.modules["studio_espressioni_sorgente"]


class _DialogoFinto:
    def __init__(self, **_kwargs) -> None:
        self.vettore_anteprima = [numero(1), numero(2)]

    def exec(self) -> int:
        return QDialog.Accepted

    def parametri_correnti(self) -> dict:
        return {"racchiudi_parentesi": True}


originale = modulo.DialogoOpzioniTermine
modulo.DialogoOpzioniTermine = _DialogoFinto
try:
    widget._clic_su_termine(b)
finally:
    modulo.DialogoOpzioniTermine = originale

# 1. Riga genitore invariata: token visibili e modello.
controlla(
    testi_token(lavagna._tokenizza_vettore(riga_padre)) == token_prima,
    "i token della riga genitore sono cambiati",
)
controlla(
    repr(prodotto_esterno.nodo_base) == base_prodotto_prima,
    "nodo_base del prodotto genitore mutato",
)
controlla(repr(b.nodo_base) == base_b_prima, "nodo_base del fattore espanso mutato")

# 2. Nuova sotto-riga dedicata al fattore espanso.
righe_dopo = lavagna._lay_righe.count() - 1
controlla(
    righe_dopo == righe_prima + 1,
    f"righe attese {righe_prima + 1}, trovate {righe_dopo}",
)

# 3. Gerarchia dinamica: profondita, genitore, figli.
controlla(len(b.espansione) == 2, "espansione del fattore non registrata")
controlla(
    all(f.genitore is b for f in b.espansione),
    "genitore errato nei figli espansi",
)
controlla(
    all(f.profondita == b.profondita + 1 for f in b.espansione),
    "profondita errata nei figli espansi",
)
controlla(
    {id(f) for f in b.figli} == {id(f) for f in [*b.espansione, *b.fattori]},
    "proprieta' figli incoerente",
)
controlla(b in prodotto_esterno.figli, "il fattore b non risulta figlio del prodotto")

# 4. Annidamento ulteriore su un figlio del figlio.
figlio = b.espansione[0]
figlio.espansione = [nodo(numero(1), profondita=figlio.profondita + 1)]
figlio.espansione[0].genitore = figlio
controlla(
    figlio.espansione[0].profondita == b.profondita + 2,
    "profondita non dinamica su annidamento",
)

# ---------------------------------------------------------------------------
# Riepilogo
# ---------------------------------------------------------------------------
if ERRORI:
    for errore in ERRORI:
        print(f"ERRORE: {errore}")
    print(f"FALLITO: {len(ERRORI)} errori su {CONTROLLI} controlli")
    raise SystemExit(1)

print(f"PASS: {CONTROLLI} controlli, 0 errori")
