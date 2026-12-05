"""Esempio didattico leggibile dello svolgimento polinomiale gerarchico."""

import sys
from fractions import Fraction
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent.parent))

from metodi.calcoli import gruppo, monomio, numero, prodotto
from metodi.svolgimento import svolgimento_gerarchico_ast


def testo(x: dict) -> str:
    tipo = x.get("tipo")
    if tipo == "numero":
        return str(x.get("valore", 0))
    if tipo == "monomio":
        coefficiente = Fraction(x.get("coefficiente", 0))
        grado = int(x.get("grado", 0))
        variabile = x.get("variabile", "x")
        segno = "−" if coefficiente < 0 else ""
        assoluto = abs(coefficiente)
        if grado == 0:
            corpo = str(assoluto)
        else:
            coefficiente_testo = "" if assoluto == 1 else str(assoluto)
            corpo = coefficiente_testo + variabile
            if grado > 1:
                corpo += "^" + str(grado)
        return segno + corpo
    if tipo == "gruppo":
        interno = testo_vettore(x.get("elementi", []))
        segno = "−" if int(x.get("segno", 1)) < 0 else ""
        return segno + "(" + interno + ")"
    if tipo == "polinomio":
        return testo_vettore(x.get("termini", []))
    if tipo == "prodotto":
        return "·".join(testo(f) for f in x.get("fattori", []))
    return str(x)


def testo_vettore(vettore: list[dict]) -> str:
    parti: list[str] = []
    for indice, elemento in enumerate(vettore):
        corrente = testo(elemento)
        if elemento.get("barrato"):
            corrente += " [barrato]"
        if indice == 0:
            parti.append(corrente)
        elif corrente.startswith("−"):
            parti.append("− " + corrente[1:])
        else:
            parti.append("+ " + corrente)
    return " ".join(parti)


def mostra(titolo: str, vettore: list[dict]) -> None:
    print(titolo)
    corrente = vettore
    for passo in range(30):
        print(f"  {passo:02d}  {testo_vettore(corrente)}")
        prossimo = svolgimento_gerarchico_ast(corrente)
        if prossimo == corrente:
            break
        corrente = prossimo
    print()


mostra(
    "2·(x + 3) − 2x + 1",
    [
        prodotto(numero(2), gruppo([monomio(1, "x", 1), numero(3)])),
        monomio(-2, "x", 1),
        numero(1),
    ],
)

mostra(
    "(x + 1)·(x + 2)",
    [
        prodotto(
            gruppo([monomio(1, "x", 1), numero(1)]),
            gruppo([monomio(1, "x", 1), numero(2)]),
        )
    ],
)
