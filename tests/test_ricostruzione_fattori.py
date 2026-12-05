"""Verifica che ricostruisci_espressione_completa mantenga le sotto-espressioni
dei fattori espansi di un prodotto.

Eseguibile con::

    python -B tests/test_ricostruzione_fattori.py
"""

from __future__ import annotations

from fractions import Fraction
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from metodi.calcoli import numero, prodotto  # noqa: E402
from studio_espressioni import NodoTermine, ricostruisci_espressione_completa  # noqa: E402


def nodo(
    nodo_base: dict,
    *,
    profondita: int = 1,
    valore: Fraction | None = None,
) -> NodoTermine:
    """Costruisce un NodoTermine minimo con valore coerente al nodo base."""
    return NodoTermine(
        profondita=profondita,
        valore=Fraction(valore if valore is not None else 0),
        nodo_base=nodo_base,
    )


# 1. Radice: prodotto 3 * 4
radice = NodoTermine(
    profondita=1,
    valore=Fraction(12),
    nodo_base=prodotto(numero(3), numero(4)),
)

# 2. Fattore 3 espanso come (1 + 2)
fattori = radice.assicura_fattori()
fattori[0].espansione = [
    nodo(numero(1), profondita=2, valore=Fraction(1)),
    nodo(numero(2), profondita=2, valore=Fraction(2)),
]

# 3. Ricostruzione dell'espressione completa
vettore = ricostruisci_espressione_completa(radice)
print("Vettore ricostruito:")
print(vettore)

# 4. Verifica esplicita: il gruppo (1 + 2) deve stare dentro 'fattori'
primo_fattore = vettore[0]["fattori"][0]
gruppo_presente = (
    vettore[0].get("tipo") == "prodotto"
    and primo_fattore.get("tipo") == "gruppo"
    and primo_fattore.get("elementi") == [numero(1), numero(2)]
)
print()
print(f"Gruppo (1 + 2) presente dentro 'fattori': {'SI' if gruppo_presente else 'NO'}")
