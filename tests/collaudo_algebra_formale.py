"""Collaudo formale degli algoritmi algebrici (interi e frazioni).

Usa solo gli algoritmi reali del progetto:
- genera_prima_espressione_algebrica (generazione)
- genera_somma_selezionati, genera_divisione_monomi,
  genera_moltiplicazione_inversa (operazioni)
- passo_espressione_algebrica (risoluzione, passo/livelli/misto)

La verifica del valore a ogni passaggio è fatta con un valutatore indipendente
scritto qui (mappa di monomi razionali num/den), non con valuta_polinomio.

Produce due PDF sul Desktop (esercizi e svolgimenti) e una relazione.

Eseguire con::

    python -B tests/collaudo_algebra_formale.py
"""

from __future__ import annotations

import os
import random
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Configurazione.modelli import DatoEsercizioGenerato  # noqa: E402
from metodi.algebra import (  # noqa: E402
    MonomioAlgebrico,
    genera_divisione_monomi,
    genera_moltiplicazione_inversa,
    genera_prima_espressione_algebrica,
    genera_somma_selezionati,
    passo_espressione_algebrica,
)
from metodi.visualizzazione import mostra_espressione  # noqa: E402

GENERAZIONI = 10


# ---------------------------------------------------------------------------
# Valutatore indipendente: mappa (parti_num, parti_den) -> coefficiente
# ---------------------------------------------------------------------------
def _parti(valore) -> tuple:
    return tuple(
        sorted(
            (str(k), int(v))
            for k, v in dict(valore or {}).items()
            if int(v) != 0
        )
    )


def _combina(a: tuple, b: tuple) -> tuple:
    mappa = dict(a)
    for lettera, esponente in b:
        mappa[lettera] = mappa.get(lettera, 0) + esponente
    return tuple(sorted((k, v) for k, v in mappa.items() if v))


def _riduci(chiave: tuple[tuple, tuple]) -> tuple[tuple, tuple]:
    numeratore, denominatore = dict(chiave[0]), dict(chiave[1])
    for lettera in list(denominatore):
        comune = min(numeratore.get(lettera, 0), denominatore[lettera])
        if comune:
            numeratore[lettera] -= comune
            denominatore[lettera] -= comune
            if not numeratore[lettera]:
                numeratore.pop(lettera)
            if not denominatore[lettera]:
                denominatore.pop(lettera)
    return (
        tuple(sorted(numeratore.items())),
        tuple(sorted(denominatore.items())),
    )


def _eval_indipendente(nodo: dict) -> dict:
    """Valuta un nodo metodi come mappa di monomi razionali esatti."""
    tipo = nodo.get("tipo")
    if tipo == "numero":
        return {((), ()): Fraction(nodo.get("valore", 0))}
    if tipo == "frac":
        return {
            ((), ()): Fraction(
                int(nodo.get("segno", 1)) * int(nodo.get("n", 0)),
                int(nodo.get("d", 1)),
            )
        }
    if tipo == "monomio":
        coefficiente = Fraction(nodo.get("coefficiente", 0))
        parti = nodo.get("parti")
        if not parti:
            grado = int(nodo.get("grado", 0))
            parti = {nodo.get("variabile", "x"): grado} if grado else {}
        return {(_parti(parti), ()): coefficiente}
    if tipo == "gruppo":
        totale: dict = {}
        for figlio in nodo.get("elementi", []):
            for chiave, coefficiente in _eval_indipendente(figlio).items():
                totale[chiave] = totale.get(chiave, Fraction(0)) + coefficiente
        if int(nodo.get("segno", 1)) < 0:
            totale = {k: -v for k, v in totale.items()}
        return {k: v for k, v in totale.items() if v != 0}
    if tipo == "prodotto":
        totale = {((), ()): Fraction(1)}
        for fattore in nodo.get("fattori", []):
            parziale: dict = {}
            valutato = _eval_indipendente(fattore)
            for (num1, den1), c1 in totale.items():
                for (num2, den2), c2 in valutato.items():
                    chiave = _riduci((_combina(num1, num2), _combina(den1, den2)))
                    parziale[chiave] = parziale.get(chiave, Fraction(0)) + c1 * c2
            totale = parziale
        return {k: v for k, v in totale.items() if v != 0}
    if tipo == "divisione":
        numeratore = _eval_indipendente(nodo.get("dividendo", {}))
        denominatore = _eval_indipendente(nodo.get("divisore", {}))
        risultato: dict = {}
        for (num_n, den_n), c_n in numeratore.items():
            for (num_d, den_d), c_d in denominatore.items():
                if c_d == 0:
                    raise ZeroDivisionError("Divisore nullo.")
                chiave = _riduci((_combina(num_n, den_d), _combina(den_n, num_d)))
                risultato[chiave] = risultato.get(chiave, Fraction(0)) + c_n / c_d
        return {k: v for k, v in risultato.items() if v != 0}
    if tipo == "segnato":
        segno = int(nodo.get("segno", 1))
        return {
            k: segno * v
            for k, v in _eval_indipendente(nodo.get("elemento", {})).items()
        }
    if tipo == "potenza":
        base = _eval_indipendente(nodo.get("base", {}))
        esponente = int(nodo.get("esponente", 1))
        if len(base) != 1:
            raise ValueError("Potenza di un non-monomio.")
        (num, den), coefficiente = next(iter(base.items()))
        if esponente >= 0:
            return {
                (_combina(tuple((l, e * esponente) for l, e in num), ()), _combina(tuple((l, e * esponente) for l, e in den), ())): coefficiente ** esponente
            }
        reciproco = -esponente
        return {
            (_combina((), tuple((l, e * reciproco) for l, e in den)), _combina((), tuple((l, e * reciproco) for l, e in num))): Fraction(1) / (coefficiente ** reciproco)
        }
    raise ValueError("Nodo non valutabile: " + str(tipo))


def _valore_vettore(vettore: list[dict]) -> dict:
    totale: dict = {}
    for elemento in vettore:
        for chiave, coefficiente in _eval_indipendente(elemento).items():
            totale[chiave] = totale.get(chiave, Fraction(0)) + coefficiente
    return {k: v for k, v in totale.items() if v != 0}


# ---------------------------------------------------------------------------
def _desktop() -> Path:
    for candidato in (
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
        Path.home() / "Scrivania",
        Path.home() / "OneDrive" / "Scrivania",
    ):
        if candidato.is_dir():
            return candidato
    return Path.home()


def _solutore(modalita: str):
    if modalita == "passo":
        return lambda v: passo_espressione_algebrica(v, tutte=False)[0]
    if modalita == "livelli":
        return lambda v: passo_espressione_algebrica(v, tutte=True)[0]
    return lambda v: passo_espressione_algebrica(v, tutte=(random.random() < 0.5))[0]


def main() -> int:
    random.seed(4242)
    desktop = _desktop()
    relazione = ["RELAZIONE COLLAUDO ALGEBRA", "=========================", ""]
    esercizi_pdf: list[DatoEsercizioGenerato] = []
    soluzioni_pdf: list[DatoEsercizioGenerato] = []
    validi = 0
    non_validi = 0
    generazioni = 0
    problemi: list[str] = []

    for tipo in ("interi", "frazioni"):
        for indice in range(GENERAZIONI):
            generazioni += 1
            try:
                n_lettere = random.randint(1, 2)
                esponente_max = random.randint(1, 3)
                n_monomi = min(
                    random.randint(3, 6), (esponente_max + 1) ** n_lettere
                )
                espressione = genera_prima_espressione_algebrica(
                    tipo_numero=tipo,
                    n_monomi=n_monomi,
                    n_visibili=random.randint(0, n_monomi),
                    n_lettere=n_lettere,
                    esponente_min=0,
                    esponente_max=esponente_max,
                    max_den=random.choice([6, 12, 20]),
                )
                vettore = espressione.a_nodo()
                # Due operazioni reali annidate.
                for _ in range(2):
                    if not vettore:
                        break
                    posizione = random.randrange(len(vettore))
                    bersaglio = _eval_indipendente(vettore[posizione])
                    monomi = [
                        MonomioAlgebrico(coefficiente, chiave[0])
                        for chiave, coefficiente in bersaglio.items()
                        if not chiave[1]
                    ]
                    if not monomi:
                        continue
                    operazione = random.choice(("somma", "divisione", "moltiplicazione"))
                    if operazione == "somma":
                        nuovo = [
                            m.a_nodo()
                            for m in genera_somma_selezionati(
                                monomi,
                                {m.parti: 3 for m in monomi},
                                esistenti=[],
                                tipo_numero=tipo,
                                max_den=20,
                            )
                        ]
                    elif operazione == "divisione":
                        nuovo = [
                            genera_divisione_monomi(
                                monomi, coefficiente_m=random.randint(1, 5)
                            )
                        ]
                    else:
                        altri = [
                            MonomioAlgebrico(coefficiente, chiave[0])
                            for elemento in vettore
                            if elemento is not vettore[posizione]
                            for chiave, coefficiente in _eval_indipendente(elemento).items()
                            if not chiave[1]
                        ]
                        nodo, esterni = genera_moltiplicazione_inversa(
                            [*monomi, *altri],
                            monomi,
                            tipo_numero=tipo,
                        )
                        nuovo = [nodo, *[m.a_nodo() for m in esterni]]
                    vettore[posizione:posizione + 1] = nuovo

                atteso = _valore_vettore(vettore)
                modalita = ("passo", "livelli", "misto")[indice % 3]
                solutore = _solutore(modalita)
                passaggi = [vettore]
                corrente = vettore
                for _ in range(250):
                    nuovo = solutore(corrente)
                    if nuovo == corrente:
                        break
                    passaggi.append(nuovo)
                    corrente = nuovo
                    assert _valore_vettore(corrente) == atteso, (tipo, indice)
                else:
                    raise AssertionError("Svolgimento non convergente.")
                validi += 1
                testo = mostra_espressione(vettore)
                soluzione = "".join(
                    "<p>" + mostra_espressione(v) + "</p>" for v in passaggi
                )
                numero = len(esercizi_pdf) + 1
                comune = dict(
                    id_esercizio=f"alg_{numero}",
                    numero_esercizio=numero,
                    materia="Matematica",
                    libreria="collaudo_algebra",
                    livello="livellobase",
                    etichetta_livello="Livello Base",
                    posizione_originale=numero,
                    punteggio=1.0,
                    numero_versione=1,
                    descrizione=f"Collaudo algebra {tipo}",
                    nome=f"Algebra {tipo} {numero}",
                )
                esercizi_pdf.append(
                    DatoEsercizioGenerato(testo=testo, soluzione="", **comune)
                )
                soluzioni_pdf.append(
                    DatoEsercizioGenerato(testo=testo, soluzione=soluzione, **comune)
                )
                relazione.append(
                    f"{tipo}: esercizio {indice + 1}, modalità {modalita}, "
                    f"{len(passaggi)} passaggi, verificato"
                )
            except Exception as errore:  # noqa: BLE001
                non_validi += 1
                problemi.append(f"{tipo} {indice + 1}: {errore}")

    from services.esercizi import converte_html_in_pdf, genera_html_raccolta

    percorsi = []
    for nome_file, dati in (
        ("collaudo_algebra_esercizi.pdf", esercizi_pdf),
        ("collaudo_algebra_svolgimenti.pdf", soluzioni_pdf),
    ):
        html = genera_html_raccolta(dati, font_size=14)
        percorso = converte_html_in_pdf(html, desktop / nome_file)
        assert percorso.read_bytes()[:4] == b"%PDF"
        percorsi.append(percorso)

    relazione.extend(
        [
            "",
            f"Generazioni eseguite: {generazioni}",
            f"Esercizi validi: {validi}",
            f"Esercizi non validi: {non_validi}",
            "",
            "Problemi riscontrati:",
            *(problemi or ["nessuno"]),
            "",
            "PDF prodotti:",
            *(str(p) for p in percorsi),
        ]
    )
    percorso_relazione = desktop / "RELAZIONE_COLLAUDO_ALGEBRA.txt"
    percorso_relazione.write_text("\n".join(relazione), encoding="utf-8")
    print("\n".join(relazione))
    return 0


if __name__ == "__main__":
    codice = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(codice)
