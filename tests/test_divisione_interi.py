"""Test degli algoritmi contestuali di generazione e del nodo ``divisione``.

Copre:
- fattorizzazione in primi e denominatori derivati dal numero cliccato;
- somma, prodotto e divisione (interi e frazioni);
- prodotto fattorizzato senza fattori ``1`` superflui;
- assenza totale dello zero in operandi, divisori e termini;
- filtro degli algoritmi per tipo di numero e pagine parametri del dialogo;
- operandi di divisione cliccabili con parentesi obbligatorie sul divisore;
- parentesi con segno meno;
- roundtrip AST/.vlib.

Eseguire con::

    python -m unittest tests.test_divisione_interi
"""

from __future__ import annotations

import os
import random
import unittest
from fractions import Fraction

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from metodi.calcoli import calcolo_totale, numero, valore_elemento  # noqa: E402
from metodi.generazione import (  # noqa: E402
    denominatori_ammessi,
    genera_divisione_frazioni,
    genera_divisione_interi,
    genera_espressione_da_struttura,
    genera_prodotto_da_obiettivo,
    genera_somma_da_obiettivo,
    primi_fattori,
)
from metodi.visualizzazione import mostra_espressione  # noqa: E402
from studio_espressioni import (  # noqa: E402
    DialogoOpzioniTermine,
    LavagnaAlberoWidget,
    NodoTermine,
    algoritmi_per_tipo,
    serializza_struttura_ast,
)


def _nodi(vettore: list[dict]):
    """Itera ricorsivamente tutti i nodi di un vettore ``metodi``."""
    for elemento in vettore:
        yield elemento
        if elemento.get("tipo") == "gruppo":
            yield from _nodi(elemento["elementi"])
        elif elemento.get("tipo") == "prodotto":
            yield from _nodi(elemento["fattori"])
        elif elemento.get("tipo") == "divisione":
            yield from _nodi([elemento["dividendo"], elemento["divisore"]])


def _nessuno_zero(vettore: list[dict]) -> None:
    for elemento in _nodi(vettore):
        tipo = elemento.get("tipo")
        if tipo == "numero":
            assert elemento["valore"] != 0, elemento
        elif tipo == "frac":
            assert elemento["n"] != 0 and elemento["d"] != 0, elemento
        elif tipo == "divisione":
            assert valore_elemento(elemento["divisore"]) != 0, elemento


class TestPrimiEDenominatori(unittest.TestCase):
    def test_primi_fattori(self) -> None:
        self.assertEqual(primi_fattori(30), (2, 3, 5))
        self.assertEqual(primi_fattori(1), ())
        self.assertEqual(primi_fattori(-12), (2, 3))

    def test_denominatori_derivati_dai_primi_del_bersaglio(self) -> None:
        valori = denominatori_ammessi(30, (2, 5))
        self.assertIn(2, valori)
        self.assertIn(10, valori)
        self.assertIn(25, valori)
        self.assertNotIn(3, valori)
        self.assertNotIn(15, valori)
        self.assertNotIn(30, valori)

    def test_denominatori_storici_invariati(self) -> None:
        self.assertEqual(denominatori_ammessi(12), [2, 3, 4, 5, 6, 7, 8, 9, 10])


class TestGeneratori(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(1234)

    def test_somma_interi(self) -> None:
        for obiettivo in (-7, 3, 11, 12):
            for _ in range(20):
                vettore = genera_somma_da_obiettivo(
                    obiettivo, "interi", n_termini=4, num_max=10
                )
                self.assertEqual(calcolo_totale(vettore), obiettivo)
                self.assertEqual(len(vettore), 4)
                _nessuno_zero(vettore)

    def test_somma_frazioni_limita_i_primi_del_denominatore(self) -> None:
        for obiettivo, primi in (
            (Fraction(1, 10), {2, 5}),
            (Fraction(1, 6), {2, 3}),
            (Fraction(3, 4), {2}),
        ):
            for _ in range(20):
                vettore = genera_somma_da_obiettivo(
                    obiettivo, "frazioni", n_termini=4, num_max=10, max_den=60
                )
                self.assertEqual(calcolo_totale(vettore), obiettivo)
                _nessuno_zero(vettore)
                for elemento in _nodi(vettore):
                    if elemento.get("tipo") == "frac":
                        self.assertTrue(
                            set(primi_fattori(elemento["d"])).issubset(primi),
                            (obiettivo, elemento),
                        )

    def test_prodotto_fattorizzato_senza_uno_superfluo(self) -> None:
        for _ in range(30):
            vettore = genera_prodotto_da_obiettivo(
                12, "interi", n_fattori=2, num_max=10
            )
            self.assertEqual(calcolo_totale(vettore), 12)
            fattori = vettore[0]["fattori"]
            self.assertTrue(all(abs(valore_elemento(f)) != 1 for f in fattori), fattori)
        for _ in range(30):
            vettore = genera_prodotto_da_obiettivo(
                30, "interi", n_fattori=3, num_max=10
            )
            self.assertEqual(calcolo_totale(vettore), 30)
            valori = sorted(abs(valore_elemento(f)) for f in vettore[0]["fattori"])
            self.assertEqual(valori, [2, 3, 5])

    def test_prodotto_frazioni(self) -> None:
        for obiettivo in (Fraction(3, 4), Fraction(-5, 6)):
            for _ in range(20):
                vettore = genera_prodotto_da_obiettivo(
                    obiettivo, "frazioni", n_fattori=2, num_max=10, max_den=30
                )
                self.assertEqual(len(vettore), 1)
                self.assertEqual(vettore[0]["tipo"], "prodotto")
                self.assertEqual(calcolo_totale(vettore), obiettivo)
                _nessuno_zero(vettore)

    def test_divisione_interi(self) -> None:
        for obiettivo in (10, -7, 1):
            for _ in range(20):
                vettore = genera_divisione_interi(obiettivo, max_divisore=9)
                self.assertEqual(len(vettore), 1)
                self.assertEqual(vettore[0]["tipo"], "divisione")
                self.assertEqual(calcolo_totale(vettore), obiettivo)
                _nessuno_zero(vettore)

    def test_divisione_frazioni_numeratori_con_al_massimo_due_primi(self) -> None:
        for obiettivo in (Fraction(3, 4), Fraction(1, 10), Fraction(-5, 6)):
            for _ in range(20):
                vettore = genera_divisione_frazioni(
                    obiettivo, max_num=10, max_den=30
                )
                self.assertEqual(len(vettore), 1)
                self.assertEqual(vettore[0]["tipo"], "divisione")
                self.assertEqual(calcolo_totale(vettore), obiettivo)
                _nessuno_zero(vettore)
                dividendo = vettore[0]["dividendo"]
                divisore_invertito = vettore[0]["divisore"]
                numeratore_a = abs(valore_elemento(dividendo).numerator)
                numeratore_b = abs(divisore_invertito.get("d", 1))
                self.assertLessEqual(len(primi_fattori(numeratore_a)), 2)
                self.assertLessEqual(len(primi_fattori(numeratore_b)), 2)

    def test_zero_rifiutato(self) -> None:
        with self.assertRaises(ValueError):
            genera_somma_da_obiettivo(0)
        with self.assertRaises(ValueError):
            genera_prodotto_da_obiettivo(0)
        with self.assertRaises(ValueError):
            genera_divisione_interi(0)
        with self.assertRaises(ValueError):
            genera_divisione_frazioni(Fraction(0))


class TestSelettoreContestuale(unittest.TestCase):
    def test_filtro_per_tipo(self) -> None:
        self.assertEqual(
            [a.id for a in algoritmi_per_tipo("interi")],
            ["espressione_mista", "divisione", "potenze"],
        )
        self.assertEqual(
            [a.id for a in algoritmi_per_tipo("frazioni")],
            ["somma", "prodotto", "divisione", "potenze"],
        )

    def test_dialogo_interi_mostra_algoritmo_unico_e_divisione(self) -> None:
        dialogo = DialogoOpzioniTermine(
            valore_bersaglio=Fraction(10), tipo_numero="interi"
        )
        try:
            ids = [
                dialogo.combo_algoritmo.itemData(i)
                for i in range(dialogo.combo_algoritmo.count())
            ]
            self.assertEqual(ids, ["espressione_mista", "divisione", "potenze"])
            for algoritmo in ids:
                dialogo.combo_algoritmo.setCurrentIndex(
                    dialogo.combo_algoritmo.findData(algoritmo)
                )
                self.assertEqual(dialogo.parametri_correnti()["algoritmo"], algoritmo)
                self.assertEqual(calcolo_totale(dialogo.vettore_anteprima), 10)
                _nessuno_zero(dialogo.vettore_anteprima)
        finally:
            dialogo.close()

    def test_dialogo_frazioni_ha_tre_algoritmi(self) -> None:
        dialogo = DialogoOpzioniTermine(
            valore_bersaglio=Fraction(3, 4), tipo_numero="frazioni"
        )
        try:
            ids = [
                dialogo.combo_algoritmo.itemData(i)
                for i in range(dialogo.combo_algoritmo.count())
            ]
            self.assertEqual(ids, ["somma", "prodotto", "divisione", "potenze"])
            for algoritmo in ids:
                dialogo.combo_algoritmo.setCurrentIndex(
                    dialogo.combo_algoritmo.findData(algoritmo)
                )
                parametri = dialogo.parametri_correnti()
                self.assertIn("max_den", parametri)
                self.assertEqual(
                    calcolo_totale(dialogo.vettore_anteprima), Fraction(3, 4)
                )
                _nessuno_zero(dialogo.vettore_anteprima)
        finally:
            dialogo.close()

    def test_parentesi_negative(self) -> None:
        dialogo = DialogoOpzioniTermine(
            valore_bersaglio=Fraction(10), tipo_numero="interi"
        )
        try:
            dialogo.combo_algoritmo.setCurrentIndex(
                dialogo.combo_algoritmo.findData("divisione")
            )
            casella = dialogo._controlli_parametri["divisione"]["parentesi_negative"]
            casella.setChecked(True)
            parametri = dialogo.parametri_correnti()
            self.assertEqual(parametri["segno_gruppo"], -1)
            # Il contenuto del gruppo vale -10, così il gruppo con segno meno
            # ricostruisce il valore originale 10.
            self.assertEqual(calcolo_totale(dialogo.vettore_anteprima), -10)
            nodo = NodoTermine(
                profondita=2,
                valore=Fraction(10),
                nodo_base=numero(10),
                parametri=dict(parametri),
            )
            nodo.espansione = [
                NodoTermine(
                    profondita=3,
                    valore=Fraction(valore_elemento(el)),
                    nodo_base=el,
                    parametri=dict(parametri),
                )
                for el in dialogo.vettore_anteprima
            ]
            composto = nodo.as_nodo_composto()
            self.assertEqual(composto["tipo"], "gruppo")
            self.assertEqual(int(composto["segno"]), -1)
            self.assertEqual(calcolo_totale([composto]), 10)
        finally:
            dialogo.close()

    def test_operandi_divisione_cliccabili_e_divisore_raggruppato(self) -> None:
        from metodi.calcoli import divisione

        nodo = NodoTermine(
            profondita=1,
            valore=Fraction(4),
            nodo_base=divisione(numero(20), numero(5)),
        )
        operandi = nodo.assicura_operandi()
        self.assertEqual([op.indice_operando for op in operandi], [0, 1])
        divisore = operandi[1]
        divisore.espansione = [
            NodoTermine(
                profondita=3,
                valore=Fraction(4),
                nodo_base=divisione(numero(10), numero(2)),
                parametri={"algoritmo": "divisione"},
                genitore=divisore,
            )
        ]
        divisore.sincronizza_antenati()
        base = nodo.nodo_base
        self.assertEqual(base["tipo"], "divisione")
        self.assertEqual(base["divisore"]["tipo"], "gruppo")
        self.assertEqual(valore_elemento(base), 4)
        self.assertIn("(", mostra_espressione([base]))
        self.assertIn("÷", mostra_espressione([base]))
        lavagna = LavagnaAlberoWidget()
        token = lavagna._tokenizza_nodo(nodo)
        testi = [t.testo for t in token]
        self.assertIn("÷", testi)
        self.assertIn("(", testi)
        self.assertIn(")", testi)

    def test_roundtrip_struttura_preserva_divisione(self) -> None:
        random.seed(99)
        parametri = {"algoritmo": "divisione", "max_divisore": 9}
        radice = NodoTermine(
            profondita=1,
            valore=Fraction(12),
            nodo_base=numero(12),
            parametri=dict(parametri),
            racchiudi_parentesi=False,
        )
        vettore = genera_divisione_interi(12, max_divisore=9)
        radice.espansione = [
            NodoTermine(
                profondita=2,
                valore=Fraction(valore_elemento(elemento)),
                nodo_base=elemento,
                parametri=dict(parametri),
                genitore=radice,
            )
            for elemento in vettore
        ]
        schema = serializza_struttura_ast(radice)
        self.assertIsNotNone(schema)
        self.assertEqual(schema["figli"][0]["tipo"], "divisione")
        for _ in range(10):
            generato = genera_espressione_da_struttura(
                schema, tipo_numero="interi", obiettivo=12
            )
            self.assertEqual(calcolo_totale(generato), 12)
            self.assertTrue(
                any(el.get("tipo") == "divisione" for el in _nodi(generato))
            )


if __name__ == "__main__":
    unittest.main()
