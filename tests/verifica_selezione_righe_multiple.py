"""Collaudo della selezione multipla di operandi nella lavagna a righe.

Verifica i requisiti A-D della conservazione non distruttiva:
- A. i figli espansi hanno ``profondita = genitore.profondita + 1`` e
  ``genitore`` corretto;
- B. ``nodo_base`` e token della riga genitore restano invariati;
- C. ogni espansione genera una riga grafica indipendente;
- D. due selezioni dalla stessa riga producono righe figlie distinte.

Verifica inoltre che ``sincronizza_antenati()`` non venga invocata durante
l'espansione interattiva.

Eseguibile con::

    python -B tests/verifica_selezione_righe_multiple.py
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


# Riga Lv2: [a, prodotto(b * c), d]
radice = nodo(numero(24), valore=24)
a = nodo(numero(2))
prodotto_esterno = nodo(prodotto(numero(3), numero(5)), valore=15)
d = nodo(numero(7))
radice.espansione = [a, prodotto_esterno, d]
for figlio in radice.espansione:
    figlio.genitore = radice

widget = StudioEspressioniWidget()
widget.radice = radice
lavagna = widget.lavagna_albero

riga_padre = list(radice.espansione)
token_prima = testi_token(lavagna._tokenizza_vettore(riga_padre))
base_prodotto_prima = repr(prodotto_esterno.nodo_base)
base_a_prima = repr(a.nodo_base)

modulo = sys.modules["studio_espressioni_sorgente"]
sync_originale = NodoTermine.sincronizza_antenati
chiamate_sync = {"n": 0}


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


dialogo_originale = modulo.DialogoOpzioniTermine
modulo.DialogoOpzioniTermine = _DialogoFinto
try:
    lavagna.disegna_albero(radice)
    righe_prima = lavagna._lay_righe.count() - 1

    fattori = prodotto_esterno.assicura_fattori()
    widget._clic_su_termine(fattori[0])
    widget._clic_su_termine(fattori[1])
    righe_dopo = lavagna._lay_righe.count() - 1
finally:
    modulo.DialogoOpzioniTermine = dialogo_originale
    NodoTermine.sincronizza_antenati = sync_originale

# A. Gerarchia dei figli espansi.
for fattore in fattori:
    controlla(len(fattore.espansione) == 2, "espansione del fattore non registrata")
    controlla(
        all(f.genitore is fattore for f in fattore.espansione),
        "genitore errato nei figli espansi",
    )
    controlla(
        all(f.profondita == fattore.profondita + 1 for f in fattore.espansione),
        "profondita errata nei figli espansi",
    )

# B. Riga genitore invariata.
controlla(
    testi_token(lavagna._tokenizza_vettore(riga_padre)) == token_prima,
    "i token della riga genitore sono cambiati",
)
controlla(
    repr(prodotto_esterno.nodo_base) == base_prodotto_prima,
    "nodo_base del prodotto genitore mutato",
)
controlla(repr(a.nodo_base) == base_a_prima, "nodo_base del termine a mutato")

# C. Una riga grafica indipendente per espansione.
controlla(
    righe_dopo == righe_prima + 2,
    f"righe attese {righe_prima + 2}, trovate {righe_dopo}",
)

# D. Due selezioni dalla stessa riga: espansioni distinte e separate.
controlla(
    {id(f) for f in fattori[0].espansione}
    != {id(f) for f in fattori[1].espansione},
    "le due espansioni condividono gli stessi figli",
)

# Nessuna riscrittura del nodo_base tramite sincronizza_antenati.
controlla(
    chiamate_sync["n"] == 0,
    f"sincronizza_antenati invocata {chiamate_sync['n']} volte durante l'espansione",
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
