"""Collaudo del supporto polinomiale nel Risolutore Gerarchico AST.

Verifica:
- generatori ``genera_monomio`` e ``genera_polinomio``;
- conversioni esplicite dizionario -> Motore -> Frazioni e ritorno;
- sviluppo distributivo riga per riga;
- barratura dei monomi opposti e loro rimozione;
- somma dei termini simili;
- rendering MathML dei nodi letterali.

Eseguibile con::

    python -B tests/verifica_polinomi_gerarchico_ast.py
"""

from __future__ import annotations

from fractions import Fraction
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from Frazioni.polynomial import Polinomio  # noqa: E402
from metodi.calcoli import gruppo, monomio, numero, polinomio, prodotto  # noqa: E402
from metodi.generazione import genera_monomio, genera_polinomio  # noqa: E402
from metodi.svolgimento import (  # noqa: E402
    da_dizionario_a_nodo,
    da_dizionario_a_polinomio,
    da_nodo_a_dizionario,
    da_polinomio_a_dizionario,
    svolgimento_gerarchico_ast,
)
from metodi.visualizzazione import mostra_espressione  # noqa: E402

ERRORI: list[str] = []
CONTROLLI = 0


def controlla(condizione: bool, messaggio: str) -> None:
    global CONTROLLI
    CONTROLLI += 1
    if not condizione:
        ERRORI.append(messaggio)


def valore_polinomiale(vettore: list[dict]) -> Polinomio:
    """Somma esatta dei termini del vettore tramite le conversioni esplicite."""
    totale = Polinomio((Fraction(0),), "x")
    for elemento in vettore:
        totale = totale.somma(da_dizionario_a_polinomio(elemento))
    return totale


def risolvi(vettore: list[dict], max_passi: int = 60) -> tuple[list[dict], list[list[dict]]]:
    """Applica lo svolgimento gerarchico fino alla forma stabile."""
    corrente = vettore
    passaggi = [corrente]
    for _ in range(max_passi):
        prossimo = svolgimento_gerarchico_ast(corrente)
        if prossimo == corrente:
            return corrente, passaggi
        corrente = prossimo
        passaggi.append(corrente)
    raise AssertionError("Svolgimento polinomiale non concluso entro max_passi.")


# ---------------------------------------------------------------------------
# 1. Generatori
# ---------------------------------------------------------------------------
for _ in range(20):
    m = genera_monomio("x", max_grado=3, max_coeff=9)
    controlla(m.get("tipo") == "monomio", "genera_monomio: tipo inatteso")
    controlla(0 <= m.get("grado", -1) <= 3, "genera_monomio: grado fuori intervallo")
    controlla(m.get("coefficiente") != 0, "genera_monomio: coefficiente nullo")

for _ in range(20):
    p = genera_polinomio("x", numero_termini=2, max_grado=2)
    controlla(p.get("tipo") == "polinomio", "genera_polinomio: tipo inatteso")
    gradi = [t.get("grado") for t in p.get("termini", [])]
    controlla(len(gradi) == 2, "genera_polinomio: numero termini inatteso")
    controlla(len(set(gradi)) == len(gradi), "genera_polinomio: gradi ripetuti")

try:
    genera_polinomio("x", numero_termini=4, max_grado=2)
    controlla(False, "genera_polinomio: atteso ValueError per troppi termini")
except ValueError:
    controlla(True, "")

# ---------------------------------------------------------------------------
# 2. Conversioni esplicite
# ---------------------------------------------------------------------------
nodo = da_dizionario_a_nodo(monomio(3, "x", 2))
controlla(
    da_dizionario_a_polinomio(monomio(3, "x", 2)) == Polinomio((Fraction(0), Fraction(0), Fraction(3))),
    "conversione monomio -> Polinomio: valore inatteso",
)
controlla(
    da_nodo_a_dizionario(nodo) == monomio(3, "x", 2),
    "conversione Motore -> dizionario: monomio non conservato",
)
controlla(
    da_polinomio_a_dizionario(Polinomio((Fraction(2), Fraction(3)))) == polinomio([monomio(3, "x", 1), numero(2)]),
    "conversione Polinomio -> dizionario: termini inattesi",
)

# ---------------------------------------------------------------------------
# 3. Sviluppo distributivo, barratura e somma dei simili
# ---------------------------------------------------------------------------
finale, passaggi = risolvi(
    [
        prodotto(numero(2), gruppo([monomio(1, "x", 1), numero(3)])),
        monomio(-2, "x", 1),
        numero(1),
    ]
)
controlla(valore_polinomiale(finale) == Polinomio((Fraction(7),)), "distribuzione: atteso 7")
controlla(
    any(
        any(t.get("barrato") for t in passo if isinstance(t, dict))
        for passo in passaggi
    ),
    "distribuzione: manca la barratura dei monomi opposti",
)
controlla(
    gruppo([monomio(2, "x", 1), numero(6)]) in passaggi[1],
    "distribuzione: sviluppo 2*(x+3) = 2x + 6 non mostrato",
)

finale, _ = risolvi(
    [
        prodotto(
            gruppo([monomio(1, "x", 1), numero(1)]),
            gruppo([monomio(1, "x", 1), numero(2)]),
        )
    ]
)
controlla(
    valore_polinomiale(finale) == Polinomio((Fraction(2), Fraction(3), Fraction(1))),
    "prodotto di binomi: atteso x^2 + 3x + 2",
)

finale, _ = risolvi(
    [
        gruppo([monomio(1, "x", 1), numero(3)]),
        gruppo([monomio(2, "x", 1), numero(1)]),
    ]
)
controlla(
    valore_polinomiale(finale) == Polinomio((Fraction(4), Fraction(3))),
    "somma dei simili: atteso 3x + 4",
)

finale, _ = risolvi(
    [
        polinomio(
            [
                monomio(2, "x", 2),
                monomio(-3, "x", 1),
                monomio(1, "x", 2),
                monomio(3, "x", 1),
            ]
        )
    ]
)
controlla(
    valore_polinomiale(finale) == Polinomio((Fraction(0), Fraction(0), Fraction(3))),
    "polinomio: atteso 3x^2",
)

# ---------------------------------------------------------------------------
# 4. Rendering MathML
# ---------------------------------------------------------------------------
html = mostra_espressione([polinomio([monomio(2, "x", 2), numero(-3)])])
controlla("<msup>" in html and "<mi>x</mi>" in html, "rendering: monomio con potenza assente")

# ---------------------------------------------------------------------------
# Riepilogo
# ---------------------------------------------------------------------------
if ERRORI:
    for errore in ERRORI:
        print(f"ERRORE: {errore}")
    print(f"FALLITO: {len(ERRORI)} errori su {CONTROLLI} controlli")
    raise SystemExit(1)

print(f"PASS: {CONTROLLI} controlli, 0 errori")
