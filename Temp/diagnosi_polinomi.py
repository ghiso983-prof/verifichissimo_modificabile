"""Diagnosi didattica del supporto polinomiale in svolgimento_gerarchico_ast."""

import sys
from fractions import Fraction
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent.parent))

from Frazioni.polynomial import Polinomio
from metodi.calcoli import gruppo, monomio, numero, polinomio, prodotto
from metodi.svolgimento import (
    da_dizionario_a_polinomio,
    svolgimento_gerarchico_ast,
)
from metodi.visualizzazione import mostra_espressione


def esegui(titolo, vettore, atteso):
    print("=" * 60)
    print(titolo)
    print("=" * 60)
    corrente = vettore
    for passo in range(30):
        print(f"{passo:02d}: {corrente}")
        prossimo = svolgimento_gerarchico_ast(corrente)
        if prossimo == corrente:
            break
        corrente = prossimo
    totale = Polinomio((Fraction(0),), "x")
    for elemento in corrente:
        totale = totale.somma(da_dizionario_a_polinomio(elemento))
    print("Valore finale:", totale)
    assert totale == atteso, f"atteso {atteso}, ottenuto {totale}"
    print("OK\n")


esegui(
    "1. 2*(x + 3) - 2x + 1",
    [
        prodotto(numero(2), gruppo([monomio(1, "x", 1), numero(3)])),
        monomio(-2, "x", 1),
        numero(1),
    ],
    __import__("Frazioni").Polinomio((Fraction(7),), "x"),
)

esegui(
    "2. (x + 1)*(x + 2)",
    [
        prodotto(
            gruppo([monomio(1, "x", 1), numero(1)]),
            gruppo([monomio(1, "x", 1), numero(2)]),
        )
    ],
    __import__("Frazioni").Polinomio((Fraction(2), Fraction(3), Fraction(1)), "x"),
)

esegui(
    "3. (x + 3) + (2x + 1)",
    [
        gruppo([monomio(1, "x", 1), numero(3)]),
        gruppo([monomio(2, "x", 1), numero(1)]),
    ],
    __import__("Frazioni").Polinomio((Fraction(4), Fraction(3)), "x"),
)

esegui(
    "4. Polinomio 2x^2 - 3x + x^2 + 3x",
    [
        polinomio(
            [
                monomio(2, "x", 2),
                monomio(-3, "x", 1),
                monomio(1, "x", 2),
                monomio(3, "x", 1),
            ]
        )
    ],
    __import__("Frazioni").Polinomio((Fraction(0), Fraction(0), Fraction(3)), "x"),
)

print("Esempio MathML:", mostra_espressione([prodotto(numero(2), gruppo([monomio(1, "x", 1), numero(3)]))]))
