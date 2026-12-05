"""Script di diagnosi mirata per la risoluzione AST di prodotti e somme a più livelli."""

import sys
from pathlib import Path

# Assicura l'import dei moduli del progetto
sys.path.insert(0, str(Path(__file__).parent.parent))

from metodi.calcoli import numero, prodotto, gruppo
from metodi.svolgimento import svolgimento_gerarchico_ast, solutore_svolgimento


def esegui_diagnosi(titolo, espressione_iniziale):
    print(f"\n==========================================")
    print(f" DIAGNOSI: {titolo}")
    print(f"==========================================")

    corrente = espressione_iniziale
    passo = 0
    print(f"Passo {passo}: {corrente}")

    solutore = solutore_svolgimento("gerarchico_ast")

    max_passi = 10
    while passo < max_passi:
        prossimo = solutore(corrente)
        if prossimo == corrente:
            print("--> Risoluzione completata (nessun'altra modifica).")
            break
        passo += 1
        corrente = prossimo
        print(f"Passo {passo}: {corrente}")


if __name__ == "__main__":
    # CASO 1: Prodotto piatto a 4 fattori (2 * 3 * 4 * 5)
    expr1 = [prodotto(numero(2), numero(3), numero(4), numero(5))]
    esegui_diagnosi("1. Prodotto piatto a 4 fattori: 2 * 3 * 4 * 5", expr1)

    # CASO 2: Prodotto con Somma annidata: (2 * (3 + 4)) * 5
    expr2 = [
        prodotto(
            prodotto(
                numero(2),
                gruppo([numero(3), numero(4)])
            ),
            numero(5)
        )
    ]
    esegui_diagnosi("2. Prodotto con Somma annidata: (2 * (3 + 4)) * 5", expr2)

    # CASO 3: Misto Somme e Prodotti su più livelli: 1 + (2 * (3 + 4))
    expr3 = [
        numero(1),
        prodotto(
            numero(2),
            gruppo([numero(3), numero(4)])
        )
    ]
    esegui_diagnosi("3. Misto Somma + Prodotto + Parentesi: 1 + (2 * (3 + 4))", expr3)
