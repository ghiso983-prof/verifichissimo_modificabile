"""Test dell'algebra letterale: monomi multi-lettera, passi e generatore.

Copre:
- normalizzazione e operazioni dei monomi algebrici;
- somma di monomi simili un passo alla volta oppure per livello;
- distribuzione del segno di un gruppo negativo;
- generatore con N polinomi visibili e coppie transienti che si annullano;
- resa MathML del monomio multi-lettera.

Eseguire con::

    python -m unittest tests.test_algebra_polinomi
"""

from __future__ import annotations

import random
import unittest
from fractions import Fraction

from metodi.algebra import (
    MonomioAlgebrico,
    PolinomioAlgebrico,
    genera_espressione_algebrica,
    passo_somma_algebrica,
    risultato_algebrico,
    risolvi_algebrico,
)
from metodi.calcoli import gruppo, monomio
from metodi.visualizzazione import mostra_espressione


def _mappa_coefficienti(vettore: list[dict]) -> dict[tuple, Fraction]:
    """Riduce un vettore a monomi e restituisce parti -> coefficiente."""
    mappa: dict[tuple, Fraction] = {}
    for elemento in vettore:
        if elemento.get("tipo") == "gruppo":
            figli = elemento.get("elementi", [])
        else:
            figli = [elemento]
        for figlio in figli:
            monomio_alg = MonomioAlgebrico.da_nodo(figlio)
            mappa[monomio_alg.parti] = (
                mappa.get(monomio_alg.parti, Fraction(0))
                + monomio_alg.coefficiente
            )
    return {k: v for k, v in mappa.items() if v != 0}


class TestMonomioAlgebrico(unittest.TestCase):
    def test_normalizzazione(self) -> None:
        m = MonomioAlgebrico(Fraction(2), (("y", 1), ("x", 2), ("x", 1)))
        self.assertEqual(m.parti, (("x", 3), ("y", 1)))
        self.assertEqual(m.grado_totale, 4)
        self.assertEqual(m.grado_lettera("x"), 3)

    def test_somma_simili_e_opposti(self) -> None:
        a = MonomioAlgebrico(Fraction(4), (("x", 1),))
        b = MonomioAlgebrico(Fraction(5), (("x", 1),))
        c = MonomioAlgebrico(Fraction(2), (("x", 1),))
        self.assertTrue(a.simile(b))
        self.assertEqual(MonomioAlgebrico(4 + 5 + 2, (("x", 1),)), MonomioAlgebrico(Fraction(11), (("x", 1),)))
        self.assertEqual(a.opposto().coefficiente + a.coefficiente, 0)

    def test_moltiplicazione_e_divisione(self) -> None:
        a = MonomioAlgebrico(Fraction(6, 4), (("x", 2),))
        b = MonomioAlgebrico(Fraction(2), (("x", 1), ("y", 1)))
        prodotto_ab = a.moltiplica(b)
        self.assertEqual(prodotto_ab.coefficiente, Fraction(3))
        self.assertEqual(prodotto_ab.parti_dict, {"x": 3, "y": 1})
        self.assertEqual(prodotto_ab.dividi(b), a)
        non_esatto = MonomioAlgebrico(Fraction(1), (("y", 1),))
        self.assertIsNone(a.dividi(non_esatto))
        with self.assertRaises(ZeroDivisionError):
            a.dividi(MonomioAlgebrico(Fraction(0)))

    def test_nodo_a_una_e_piu_lettere(self) -> None:
        singolo = MonomioAlgebrico(Fraction(3), (("x", 2),))
        nodo_singolo = singolo.a_nodo()
        self.assertEqual(nodo_singolo, monomio(3, "x", 2))
        self.assertNotIn("parti", nodo_singolo)

        multiplo = MonomioAlgebrico(Fraction(-2), (("x", 2), ("y", 1)))
        nodo_multiplo = multiplo.a_nodo()
        self.assertEqual(nodo_multiplo["parti"], {"x": 2, "y": 1})
        self.assertEqual(MonomioAlgebrico.da_nodo(nodo_multiplo), multiplo)

    def test_resa_multi_lettera(self) -> None:
        html = mostra_espressione([MonomioAlgebrico(Fraction(-2), (("x", 2), ("y", 1))).a_nodo()])
        self.assertIn("<mi>x</mi>", html)
        self.assertIn("<mi>y</mi>", html)
        self.assertIn("<msup>", html)


class TestPassiDidattici(unittest.TestCase):
    def test_un_pezzo_alla_volta(self) -> None:
        v = [monomio(4, "x", 1), monomio(5, "x", 1), monomio(2, "x", 1)]
        dopo_uno, cambiato = passo_somma_algebrica(v, tutte=False)
        self.assertTrue(cambiato)
        # Il primo passo fonde solo la prima coppia: 9x + 2x.
        self.assertEqual(len(dopo_uno), 2)
        self.assertEqual(dopo_uno[0]["coefficiente"], 9)
        self.assertEqual(dopo_uno[1]["coefficiente"], 2)

    def test_un_livello_alla_volta(self) -> None:
        v = [monomio(4, "x", 1), monomio(5, "x", 1), monomio(2, "x", 1)]
        dopo_livello, cambiato = passo_somma_algebrica(v, tutte=True)
        self.assertTrue(cambiato)
        self.assertEqual(len(dopo_livello), 1)
        self.assertEqual(dopo_livello[0]["coefficiente"], 11)

    def test_termini_opposti_spariscono(self) -> None:
        v = [monomio(3, "x", 2), monomio(-3, "x", 2), monomio(2, "y", 1)]
        finale = risolvi_algebrico(v, "livelli")
        self.assertEqual(finale, [monomio(2, "y", 1)])

    def test_distribuzione_segno_gruppo(self) -> None:
        v = [gruppo([monomio(2, "x", 1), monomio(-3, "y", 1)], segno=-1)]
        dopo_uno, cambiato = passo_somma_algebrica(v, tutte=False)
        self.assertTrue(cambiato)
        self.assertEqual(dopo_uno[0]["coefficiente"], -2)
        self.assertEqual(dopo_uno[1]["coefficiente"], 3)

    def test_nessun_cambiamento_se_gia_stabile(self) -> None:
        v = [monomio(2, "x", 1), monomio(3, "y", 1)]
        nuovo, cambiato = passo_somma_algebrica(v, tutte=True)
        self.assertFalse(cambiato)
        self.assertEqual(nuovo, v)


class TestGeneratoreAlgebrico(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(2026)

    def test_polinomi_visibili_e_transienti(self) -> None:
        vettore = genera_espressione_algebrica(
            n_polinomi=2,
            n_lettere=2,
            n_transienti=2,
            termini_per_polinomio=2,
            esponente_max=3,
            mescola=False,
        )
        # 2 polinomi visibili + 2 coppie transienti = 6 blocchi.
        self.assertEqual(len(vettore), 6)
        visibili = vettore[:2]
        atteso = PolinomioAlgebrico()
        for blocco in visibili:
            atteso = atteso.somma(PolinomioAlgebrico.da_nodo(blocco))
        atteso = atteso.normalizzato()
        finale = risultato_algebrico(vettore)
        mappa_finale = _mappa_coefficienti(finale)
        mappa_attesa = {t.parti: t.coefficiente for t in atteso.termini}
        self.assertEqual(mappa_finale, mappa_attesa)

    def test_lettere_fisse_con_esponenti_diversi(self) -> None:
        vettore = genera_espressione_algebrica(
            n_polinomi=3,
            lettere="xy",
            lettere_casuali=False,
            esponente_max=4,
            termini_per_polinomio=2,
            mescola=False,
        )
        for blocco in vettore:
            figli = blocco.get("elementi", [blocco])
            for figlio in figli:
                m = MonomioAlgebrico.da_nodo(figlio)
                self.assertEqual(set(m.parti_dict), {"x", "y"})
                self.assertTrue(1 <= m.parti_dict["x"] <= 4)
                self.assertTrue(1 <= m.parti_dict["y"] <= 4)

    def test_coefficienti_non_nulli(self) -> None:
        vettore = genera_espressione_algebrica(
            tipo_numero="frazioni",
            n_polinomi=4,
            n_lettere=3,
            n_transienti=1,
            esponente_max=2,
            max_den=12,
        )
        for blocco in vettore:
            figli = blocco.get("elementi", [blocco])
            for figlio in figli:
                m = MonomioAlgebrico.da_nodo(figlio)
                self.assertNotEqual(m.coefficiente, 0)

    def test_parametri_non_validi(self) -> None:
        with self.assertRaises(ValueError):
            genera_espressione_algebrica(n_polinomi=0)
        with self.assertRaises(ValueError):
            genera_espressione_algebrica(esponente_max=0)
        with self.assertRaises(ValueError):
            genera_espressione_algebrica(tipo_numero="polinomi")


if __name__ == "__main__":
    unittest.main()
