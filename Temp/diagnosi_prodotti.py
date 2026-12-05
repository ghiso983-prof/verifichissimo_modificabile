"""Diagnosi della gradualità dei prodotti in tutti i solutori."""

import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).parent.parent))

from metodi.calcoli import numero, prodotto
from metodi.svolgimento import _soluzione_passaggi, svolgimento_per_priorita


def mostra(titolo, vettore):
    print("=" * 60)
    print(titolo)
    print("=" * 60)
    corrente = vettore
    for passo in range(10):
        print(f"{passo:02d}: {corrente}")
        prossimo = svolgimento_per_priorita(corrente)
        if prossimo == corrente:
            break
        corrente = prossimo
    print()


mostra("2 * 3 * 4", [prodotto(numero(2), numero(3), numero(4))])
mostra("2 * (3 * 4)", [prodotto(numero(2), prodotto(numero(3), numero(4)))])

print("HTML 2 * 3 * 4:")
print(_soluzione_passaggi([prodotto(numero(2), numero(3), numero(4))], "livelli"))
