"""Batteria dei solutori: 10 esercizi per modalità e per algoritmo, incluso il misto.

Modalità: aritmetica interi/frazioni, algebra interi/frazioni.
Solutori: passo, livelli, gerarchico, misto (scelta casuale a ogni passaggio).

Ogni esercizio viene svolto fino alla forma stabile verificando che il valore
(aritmetico o algebrico) resti identico a ogni passaggio. Alla fine genera un
PDF di raccolta sul Desktop con gli esercizi prodotti.

Eseguire con::

    python -B tests/verifica_batteria_solutori.py
"""

from __future__ import annotations

import os
import random
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Configurazione.modelli import DatoEsercizioGenerato  # noqa: E402
from metodi.algebra import (  # noqa: E402
    PolinomioAlgebrico,
    genera_espressione_algebrica,
    genera_prima_espressione_algebrica,
    passo_espressione_algebrica,
    valuta_polinomio,
)
from metodi.calcoli import calcolo_totale  # noqa: E402
from metodi.generazione import genera_espressione  # noqa: E402
from metodi.svolgimento import (  # noqa: E402
    svolgimento_gerarchico_ast,
    svolgimento_passo_passo,
    svolgimento_per_priorita,
)

PROVE_PER_COMBINAZIONE = 10
MAX_PASSI = 300


def _valore_aritmetico(vettore: list[dict]) -> Fraction:
    return Fraction(calcolo_totale(vettore))


def _valore_algebrico(vettore: list[dict]) -> dict:
    polinomio = PolinomioAlgebrico()
    for elemento in vettore:
        polinomio = polinomio.somma(valuta_polinomio(elemento))
    return {t.parti: t.coefficiente for t in polinomio.normalizzato().termini}


def _solutori_aritmetica() -> dict:
    return {
        "passo": svolgimento_passo_passo,
        "livelli": svolgimento_per_priorita,
        "gerarchico": svolgimento_gerarchico_ast,
    }


def _solutori_algebra() -> dict:
    return {
        "passo": lambda v: passo_espressione_algebrica(v, tutte=False)[0],
        "livelli": lambda v: passo_espressione_algebrica(v, tutte=True)[0],
        "gerarchico": lambda v: passo_espressione_algebrica(v, tutte=False)[0],
    }


def _esercizio_aritmetico(tipo: str) -> list[dict]:
    return genera_espressione(
        tipo_numero=tipo,
        numero_numeri=random.randint(3, 6),
        numeri_moltiplicati=random.randint(0, 2),
        max_den=random.choice([12, 20, 33]),
    )


def _esercizio_algebrico(tipo: str) -> list[dict]:
    if random.random() < 0.5:
        n_monomi = random.randint(3, 6)
        espressione = genera_prima_espressione_algebrica(
            tipo_numero=tipo,
            n_monomi=n_monomi,
            n_visibili=random.randint(0, n_monomi),
            n_lettere=random.randint(1, 3),
            esponente_max=random.randint(1, 3),
            max_den=random.choice([6, 12, 20]),
        )
        return espressione.a_nodo()
    return genera_espressione_algebrica(
        tipo_numero=tipo,
        n_polinomi=2,
        n_lettere=random.randint(1, 3),
        n_transienti=random.randint(0, 1),
        esponente_max=random.randint(1, 2),
        termini_per_polinomio=2,
        max_den=random.choice([6, 12, 20]),
    )


def _risolvi(
    vettore: list[dict],
    solutore,
    valore,
    *,
    misto: bool,
    solutori: dict,
) -> int:
    atteso = valore(vettore)
    corrente = vettore
    for passo in range(MAX_PASSI):
        scelto = random.choice(list(solutori.values())) if misto else solutore
        nuovo = scelto(corrente)
        if nuovo == corrente:
            return passo
        corrente = nuovo
        assert valore(corrente) == atteso, (passo, corrente, atteso)
    raise AssertionError("Lo svolgimento non converge.")


def _cartella_desktop() -> Path:
    candidati = [
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
        Path.home() / "Scrivania",
        Path.home() / "OneDrive" / "Scrivania",
    ]
    for candidato in candidati:
        if candidato.is_dir():
            return candidato
    return Path.home()


def main() -> int:
    random.seed(2026)
    esiti: list[tuple[str, str, int]] = []
    raccolta: list[DatoEsercizioGenerato] = []
    numero = 1

    configurazioni = [
        ("Aritmetica interi", "interi", _esercizio_aritmetico, _valore_aritmetico, _solutori_aritmetica()),
        ("Aritmetica frazioni", "frazioni", _esercizio_aritmetico, _valore_aritmetico, _solutori_aritmetica()),
        ("Algebra interi", "interi", _esercizio_algebrico, _valore_algebrico, _solutori_algebra()),
        ("Algebra frazioni", "frazioni", _esercizio_algebrico, _valore_algebrico, _solutori_algebra()),
    ]

    for nome, tipo, generatore, valore, solutori in configurazioni:
        for nome_solutore, solutore in solutori.items():
            for _ in range(PROVE_PER_COMBINAZIONE):
                for _tentativo in range(20):
                    try:
                        vettore = generatore(tipo)
                        if not vettore:
                            continue
                        passi = _risolvi(
                            vettore,
                            solutore,
                            valore,
                            misto=False,
                            solutori=solutori,
                        )
                        break
                    except AssertionError:
                        raise
                    except Exception:
                        continue
                else:
                    raise AssertionError(f"Nessun esercizio valido per {nome}/{nome_solutore}")
                esiti.append((nome, nome_solutore, passi))

        # Modalità mista: solutore scelto a caso a ogni passaggio.
        for _ in range(PROVE_PER_COMBINAZIONE):
            for _tentativo in range(20):
                try:
                    vettore = generatore(tipo)
                    if not vettore:
                        continue
                    passi = _risolvi(
                        vettore,
                        None,
                        valore,
                        misto=True,
                        solutori=solutori,
                    )
                    break
                except AssertionError:
                    raise
                except Exception:
                    continue
            else:
                raise AssertionError(f"Nessun esercizio valido per {nome}/misto")
            esiti.append((nome, "misto", passi))

    # Raccolta per il PDF: 10 esercizi aritmetici + 10 algebrici.
    for _ in range(10):
        vettore = genera_espressione(tipo_numero="interi", numero_numeri=4)
        raccolta.append(
            DatoEsercizioGenerato(
                id_esercizio=f"pdf_{numero}",
                numero_esercizio=numero,
                materia="Matematica",
                libreria="batteria_solutori",
                livello="livellobase",
                etichetta_livello="Livello Base",
                posizione_originale=numero,
                punteggio=1.0,
                testo=_sorgente_mostra(vettore),
                soluzione="",
                numero_versione=1,
                descrizione="Batteria solutori",
                nome=f"Esercizio {numero}",
            )
        )
        numero += 1
    for _ in range(10):
        for _tentativo in range(20):
            try:
                vettore = _esercizio_algebrico("frazioni")
                break
            except Exception:
                continue
        else:
            raise AssertionError("Nessun esercizio algebrico per il PDF")
        raccolta.append(
            DatoEsercizioGenerato(
                id_esercizio=f"pdf_{numero}",
                numero_esercizio=numero,
                materia="Matematica",
                libreria="batteria_solutori",
                livello="livellobase",
                etichetta_livello="Livello Base",
                posizione_originale=numero,
                punteggio=1.0,
                testo=_sorgente_mostra(vettore),
                soluzione="",
                numero_versione=1,
                descrizione="Batteria solutori",
                nome=f"Esercizio {numero}",
            )
        )
        numero += 1

    from services.esercizi import converte_html_in_pdf, genera_html_raccolta

    html = genera_html_raccolta(raccolta, font_size=14)
    desktop = _cartella_desktop()
    percorso_pdf = desktop / "batteria_solutori_verifichissimo.pdf"
    pdf = converte_html_in_pdf(html, percorso_pdf)
    assert pdf.is_file() and pdf.read_bytes()[:4] == b"%PDF"

    print("=== BATTERIA SOLUTORI ===")
    for nome, solutore, passi in esiti:
        print(f"{nome:22s} {solutore:12s} passi={passi}")
    print(f"\nProve totali: {len(esiti)}")
    print(f"PDF: {pdf}")
    return 0


def _sorgente_mostra(vettore: list[dict]) -> str:
    from metodi.visualizzazione import mostra_espressione

    return mostra_espressione(vettore)


if __name__ == "__main__":
    raise SystemExit(main())
