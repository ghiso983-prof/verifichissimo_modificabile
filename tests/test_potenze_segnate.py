"""Test di potenze e segni espliciti nel modello ``metodi``.

Copre:
- ``(-3)^2 = 9`` distinto da ``-3^2 = -9``;
- potenze con esponente negativo;
- priorità della potenza rispetto a prodotto e somma;
- generatori con compensazione e limiti;
- regola del seed per esponenti negativi;
- roundtrip della struttura AST.

Eseguire con::

    python -m unittest tests.test_potenze_segnate
"""

from __future__ import annotations

import os
import random
import unittest
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from metodi.calcoli import (  # noqa: E402
    calcolo_totale,
    numero,
    potenza,
    prodotto,
    segnato,
    valore_elemento,
)
from metodi.generazione import (  # noqa: E402
    genera_espressione_da_struttura,
    genera_potenza_frazioni,
    genera_potenza_interi,
    primi_fattori,
)
from metodi.svolgimento import (  # noqa: E402
    SOLUTORI_SVOLGIMENTO,
    svolgimento_per_priorita,
)
from metodi.visualizzazione import mostra_espressione  # noqa: E402
from studio_espressioni import (  # noqa: E402
    LavagnaAlberoWidget,
    NodoTermine,
    serializza_struttura_ast,
)


def _nodi(vettore: list[dict]):
    for elemento in vettore:
        yield elemento
        for chiave in ("elementi", "fattori"):
            if isinstance(elemento.get(chiave), list):
                yield from _nodi(elemento[chiave])
        for chiave in ("dividendo", "divisore", "base", "elemento"):
            if isinstance(elemento.get(chiave), dict):
                yield from _nodi([elemento[chiave]])


class TestNodiPotenzaESegno(unittest.TestCase):
    def test_base_negativa_genitore_pari(self) -> None:
        dentro = potenza(segnato(-1, numero(3)), 2)
        fuori = segnato(-1, potenza(numero(3), 2))
        self.assertEqual(Fraction(calcolo_totale([dentro])), 9)
        self.assertEqual(Fraction(calcolo_totale([fuori])), -9)
        self.assertIn("(", mostra_espressione([dentro]))
        self.assertNotEqual(mostra_espressione([dentro]), mostra_espressione([fuori]))

    def test_esponente_negativo(self) -> None:
        nodo = potenza(numero(Fraction(2, 3)), -2)
        self.assertEqual(Fraction(calcolo_totale([nodo])), Fraction(9, 4))

    def test_priorita_potenza(self) -> None:
        v = [numero(2), potenza(numero(3), 2)]
        primo = svolgimento_per_priorita(v)
        self.assertEqual(primo[1]["tipo"], "numero")
        self.assertEqual(primo[1]["valore"], 9)

    def test_pillola_singola_mostra_segni_annidati(self) -> None:
        lavagna = LavagnaAlberoWidget()

        def testo(base: dict) -> str:
            nodo = NodoTermine(
                profondita=1, valore=Fraction(1), nodo_base=base
            )
            return lavagna._formatta_nodo(nodo)

        self.assertEqual(testo(potenza(segnato(-1, numero(3)), 2)), "(−3)^2")
        self.assertEqual(testo(segnato(-1, potenza(numero(3), 2))), "−3^2")
        self.assertEqual(testo(segnato(-1, numero(-3))), "−(−3)")
        self.assertEqual(testo(potenza(numero(Fraction(2, 3)), -2)), "(2/3)^-2")

    def test_tutti_i_solutori_convergono(self) -> None:
        casi = [
            [potenza(segnato(-1, numero(3)), 2)],
            [segnato(-1, potenza(numero(3), 2))],
            [prodotto(numero(2), potenza(numero(3), 2))],
            [potenza(numero(Fraction(2, 3)), -2)],
        ]
        for nome, solutore in SOLUTORI_SVOLGIMENTO.items():
            for caso in casi:
                atteso = Fraction(calcolo_totale(caso))
                corrente = caso
                for _ in range(200):
                    nuovo = solutore(corrente)
                    if nuovo == corrente:
                        break
                    corrente = nuovo
                else:
                    self.fail(f"{nome}: non converge su {caso}")
                self.assertEqual(Fraction(calcolo_totale(corrente)), atteso)


class TestGeneratoriPotenze(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(77)

    def test_potenza_interi_conserva_obiettivo(self) -> None:
        for obiettivo in (-11, -1, 1, 7, 12):
            for _ in range(30):
                vettore = genera_potenza_interi(
                    obiettivo, max_base=9, max_esponente=3,
                    max_valore=99, max_compensazione=99,
                )
                self.assertEqual(Fraction(calcolo_totale(vettore)), obiettivo)
                for elemento in _nodi(vettore):
                    if elemento.get("tipo") == "numero":
                        self.assertNotEqual(elemento.get("valore"), 0)
                    if elemento.get("tipo") == "potenza":
                        self.assertNotEqual(elemento.get("esponente"), 0)

    def test_potenza_frazioni_conserva_obiettivo(self) -> None:
        for obiettivo in (Fraction(3, 4), Fraction(1, 10), Fraction(-5, 6)):
            for _ in range(30):
                vettore = genera_potenza_frazioni(
                    obiettivo, max_num=9, max_den=33, max_esponente=3,
                    max_valore=99, max_compensazione=99,
                )
                self.assertEqual(Fraction(calcolo_totale(vettore)), obiettivo)

    def test_seed_esponente_negativo(self) -> None:
        random.seed(5)
        for _ in range(60):
            vettore = genera_potenza_frazioni(
                Fraction(1, 10),
                max_num=9,
                max_den=33,
                max_esponente=3,
                primi_consentiti=(2, 5),
            )
            self.assertEqual(Fraction(calcolo_totale(vettore)), Fraction(1, 10))
            for elemento in vettore:
                if elemento.get("tipo") != "potenza":
                    continue
                base = elemento["base"]
                if int(elemento.get("esponente", 1)) < 0:
                    valore_base = Fraction(valore_elemento(base))
                    self.assertTrue(
                        set(primi_fattori(abs(valore_base.numerator))).issubset({2, 5})
                    )

    def test_roundtrip_struttura_potenza(self) -> None:
        random.seed(3)
        parametri = {"algoritmo": "potenze", "max_esponente": 3}
        radice = NodoTermine(
            profondita=1,
            valore=Fraction(9),
            nodo_base=numero(9),
            parametri=dict(parametri),
            racchiudi_parentesi=False,
        )
        radice.espansione = [
            NodoTermine(
                profondita=2,
                valore=Fraction(9),
                nodo_base=potenza(segnato(-1, numero(3)), 2),
                parametri=dict(parametri),
                genitore=radice,
            )
        ]
        schema = serializza_struttura_ast(radice)
        self.assertIsNotNone(schema)
        for _ in range(10):
            generato = genera_espressione_da_struttura(
                schema, tipo_numero="interi", obiettivo=9
            )
            self.assertEqual(Fraction(calcolo_totale(generato)), 9)


if __name__ == "__main__":
    unittest.main()
