"""Test dell'espressione algebrica strutturata e della prima generazione.

Copre:
- T monomi con parti letterali tutte diverse e V visibili scelti a caso;
- monomi invisibili a coefficiente zero, nascosti nella somma e resi come
  ``(0)`` solo dentro un gruppo;
- lettere condivise, esponenti 0..max, coefficienti interi/frazionari;
- casi V = 0 e limiti dei parametri;
- passaggi didattici uno alla volta oppure per livello.

Eseguire con::

    python -m unittest tests.test_algebra_espressione
"""

from __future__ import annotations

import random
import unittest
from fractions import Fraction

from metodi.algebra import (
    EspressioneAlgebrica,
    MonomioAlgebrico,
    genera_prima_espressione_algebrica,
    genera_somma_monomi,
    passo_espressione_algebrica,
    risolvi_espressione_algebrica,
)
from metodi.visualizzazione import mostra_espressione


class TestGenerazioneAlgebrica(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(2026)

    def test_monomi_distinti_e_visibili(self) -> None:
        espressione = genera_prima_espressione_algebrica(
            n_monomi=4,
            n_visibili=2,
            n_lettere=2,
            esponente_max=5,
            num_max=9,
            max_den=30,
        )
        self.assertIsInstance(espressione, EspressioneAlgebrica)
        self.assertEqual(len(espressione.monomi), 4)
        self.assertEqual(espressione.visibili, 2)
        self.assertEqual(espressione.invisibili, 2)

        # Nessun monomio nullo tra i visibili, nessuna parte letterale ripetuta.
        chiavi = [m.parti for m in espressione.monomi]
        self.assertEqual(len(set(chiavi)), len(chiavi))
        for monomio in espressione.monomi[:2]:
            self.assertNotEqual(monomio.coefficiente, 0)
        for monomio in espressione.monomi[2:]:
            self.assertEqual(monomio.coefficiente, 0)
        self.assertTrue(espressione.somma_invisibili().is_zero)
        self.assertFalse(espressione.risultato().is_zero)
        self.assertEqual(len(espressione.a_nodo()), 2)

        # Esponenti nel range richiesto.
        for monomio in espressione.monomi:
            for _lettera, esponente in monomio.parti:
                self.assertTrue(1 <= esponente <= 5)

    def test_visibili_zero_annulla_tutto(self) -> None:
        espressione = genera_prima_espressione_algebrica(
            n_monomi=2, n_visibili=0, n_lettere=2
        )
        self.assertEqual(espressione.visibili, 0)
        self.assertEqual(espressione.invisibili, 2)
        self.assertTrue(espressione.risultato().is_zero)
        self.assertEqual(espressione.a_nodo(), [])
        con_zeri = espressione.a_nodo(mostra_zeri=True)
        self.assertEqual(len(con_zeri), 2)
        self.assertTrue(all(nodo.get("tipo") == "gruppo" for nodo in con_zeri))
        html = mostra_espressione(con_zeri)
        self.assertIn("<mn>0</mn>", html)
        self.assertNotIn("<mi>", html)

    def test_lettere_fisse_condivise(self) -> None:
        espressione = genera_prima_espressione_algebrica(
            n_monomi=3, n_visibili=3, lettere="xyz", esponente_max=4
        )
        for monomio in espressione.monomi:
            self.assertTrue(set(monomio.parti_dict).issubset({"x", "y", "z"}))

    def test_tipo_numerico_frazioni(self) -> None:
        espressione = genera_prima_espressione_algebrica(
            tipo_numero="frazioni", n_monomi=3, n_visibili=2, max_den=12
        )
        for monomio in espressione.monomi_visibili():
            self.assertLessEqual(monomio.coefficiente.denominator, 12)

    def test_troppi_monomi_rispetto_alle_combinazioni(self) -> None:
        with self.assertRaises(ValueError):
            genera_prima_espressione_algebrica(
                lettere="x", esponente_max=1, n_monomi=10
            )

    def test_parametri_non_validi(self) -> None:
        with self.assertRaises(ValueError):
            genera_prima_espressione_algebrica(n_monomi=0)
        with self.assertRaises(ValueError):
            genera_prima_espressione_algebrica(n_monomi=2, n_visibili=3)
        with self.assertRaises(ValueError):
            genera_prima_espressione_algebrica(esponente_max=0)
        with self.assertRaises(ValueError):
            genera_prima_espressione_algebrica(tipo_numero="polinomi")


class TestGeneraSommaMonomi(unittest.TestCase):
    def test_esempio_2a_meno_3b(self) -> None:
        import metodi.algebra as algebra
        from unittest.mock import patch

        def _finto(obiettivo, quantita, **_kwargs):
            if obiettivo == Fraction(2):
                return [Fraction(3), Fraction(-2), Fraction(1)]
            if quantita == 2:
                return [Fraction(2), Fraction(-2)]
            return [Fraction(4), Fraction(-2), Fraction(-2)]

        bersaglio = MonomioAlgebrico(Fraction(2), (("a", 1),))
        selezioni = {
            (("a", 1),): 3,
            (("b", 1),): 2,
            (("c", 1),): 3,
        }
        esistenti = [MonomioAlgebrico(Fraction(-3), (("b", 1),))]
        with patch.object(
            algebra, "_coefficienti_somma", side_effect=_finto
        ):
            risultato = genera_somma_monomi(
                bersaglio, selezioni, esistenti=esistenti
            )
        # 3a - 2a + a  |  +2b assorbe -3b  |  4c - 2c - 2c
        self.assertEqual(
            risultato,
            [
                MonomioAlgebrico(Fraction(3), (("a", 1),)),
                MonomioAlgebrico(Fraction(-2), (("a", 1),)),
                MonomioAlgebrico(Fraction(1), (("a", 1),)),
                MonomioAlgebrico(Fraction(-1), (("b", 1),)),
                MonomioAlgebrico(Fraction(-2), (("b", 1),)),
                MonomioAlgebrico(Fraction(4), (("c", 1),)),
                MonomioAlgebrico(Fraction(-2), (("c", 1),)),
                MonomioAlgebrico(Fraction(-2), (("c", 1),)),
            ],
        )

    def test_minimo_due_per_monomio_non_bersaglio(self) -> None:
        bersaglio = MonomioAlgebrico(Fraction(1), (("x", 1),))
        risultato = genera_somma_monomi(
            bersaglio, {(("x", 1),): 1, (("y", 1),): 1}
        )
        self.assertEqual(
            sum(1 for m in risultato if m.parti == (("y", 1),)), 2
        )

    def test_frazioni(self) -> None:
        bersaglio = MonomioAlgebrico(Fraction(1, 2), (("x", 1),))
        risultato = genera_somma_monomi(
            bersaglio,
            {(("x", 1),): 3, (("y", 1),): 2},
            tipo_numero="frazioni",
            max_den=12,
        )
        totale_x = sum(
            (m.coefficiente for m in risultato if m.parti == (("x", 1),)),
            Fraction(0),
        )
        self.assertEqual(totale_x, Fraction(1, 2))
        for monomio in risultato:
            self.assertNotEqual(monomio.coefficiente, 0)
            self.assertLessEqual(monomio.coefficiente.denominator, 12)


class TestOperazioniMonomi(unittest.TestCase):
    def setUp(self) -> None:
        random.seed(31)

    def _somma_polinomi(self, nodi: list[dict]):
        from metodi.algebra import PolinomioAlgebrico, valuta_polinomio

        totale = PolinomioAlgebrico()
        for nodo in nodi:
            totale = totale.somma(valuta_polinomio(nodo))
        return totale.normalizzato()

    def test_divisione_monomi_conserva_valore(self) -> None:
        from metodi.algebra import (
            MonomioAlgebrico,
            genera_divisione_monomi,
            valuta_polinomio,
        )

        a = MonomioAlgebrico(Fraction(2), (("x", 1),))
        c = MonomioAlgebrico(Fraction(3), (("y", 1),))
        nodo = genera_divisione_monomi([a, c], coefficiente_m=2)
        self.assertEqual(nodo["tipo"], "divisione")
        self.assertEqual(
            [t.parti for t in valuta_polinomio(nodo["dividendo"]).termini],
            [(("x", 2), ("y", 1)), (("x", 1), ("y", 2))],
        )
        self.assertEqual(
            valuta_polinomio(nodo),
            valuta_polinomio(a.a_nodo()).somma(valuta_polinomio(c.a_nodo())).normalizzato(),
        )

    def test_moltiplicazione_monomi_conserva_valore(self) -> None:
        from metodi.algebra import (
            MonomioAlgebrico,
            genera_moltiplicazione_monomi,
            valuta_polinomio,
        )

        selezionati = [
            MonomioAlgebrico(Fraction(2), (("x", 1),)),
            MonomioAlgebrico(Fraction(3), (("y", 1),)),
        ]
        disponibili = [
            MonomioAlgebrico(Fraction(4)),
            MonomioAlgebrico(Fraction(1), (("x", 1),)),
            MonomioAlgebrico(Fraction(1), (("y", 1),)),
        ]
        atteso = (
            valuta_polinomio(selezionati[0].a_nodo())
            .somma(valuta_polinomio(selezionati[1].a_nodo()))
            .normalizzato()
        )
        for n_fattori in (1, 2):
            for _ in range(20):
                nodo, compensazioni = genera_moltiplicazione_monomi(
                    selezionati, disponibili, n_fattori=n_fattori
                )
                totale = self._somma_polinomi(
                    [nodo, *[m.a_nodo() for m in compensazioni]]
                )
                self.assertEqual(totale, atteso)

    def test_incorpora_compensazioni(self) -> None:
        from metodi.algebra import incorpora_compensazioni

        esistenti = [MonomioAlgebrico(Fraction(-3), (("b", 1),))]
        compensazioni = [
            MonomioAlgebrico(Fraction(2), (("b", 1),)),
            MonomioAlgebrico(Fraction(-2), (("b", 1),)),
        ]
        risultato = incorpora_compensazioni(compensazioni, esistenti)
        self.assertEqual(len(risultato), 1)
        self.assertEqual(risultato[0].coefficiente, Fraction(-3))


class TestPassaggiAlgebrici(unittest.TestCase):
    def test_priorita_prodotti_prima_delle_somme(self) -> None:
        from metodi.calcoli import gruppo, monomio, numero, prodotto

        vettore = [
            prodotto(numero(2), gruppo([monomio(3, "x", 1), numero(1)])),
            monomio(5, "x", 1),
        ]
        finale = risolvi_espressione_algebrica(vettore, tutte=False)
        self.assertEqual(finale, [monomio(11, "x", 1), numero(2)])

    def test_prodotto_di_monomi(self) -> None:
        from metodi.calcoli import monomio, prodotto

        finale = risolvi_espressione_algebrica(
            [prodotto(monomio(2, "a", 1), monomio(3, "b", 1))], tutte=False
        )
        self.assertEqual(finale[0]["coefficiente"], 6)
        self.assertEqual(finale[0]["parti"], {"a": 1, "b": 1})

    def test_divisione_semplificata(self) -> None:
        from metodi.calcoli import divisione, gruppo, monomio

        vettore = [
            divisione(
                gruppo(
                    [
                        monomio(6, "a", 2, parti={"a": 2, "x": 1}),
                        monomio(15, "a", 1, parti={"a": 1, "x": 2}),
                    ]
                ),
                monomio(3, "a", 1, parti={"a": 1, "x": 1}),
            )
        ]
        finale = risolvi_espressione_algebrica(vettore, tutte=False)
        self.assertEqual(
            {(m["variabile"], m["grado"], m["coefficiente"]) for m in finale},
            {("a", 1, 2), ("x", 1, 5)},
        )

    def test_un_passo_alla_volta(self) -> None:
        vettore = [
            {"tipo": "monomio", "coefficiente": 4, "variabile": "x", "grado": 1},
            {"tipo": "monomio", "coefficiente": 5, "variabile": "x", "grado": 1},
            {"tipo": "monomio", "coefficiente": 2, "variabile": "x", "grado": 1},
        ]
        primo, cambiato = passo_espressione_algebrica(vettore, tutte=False)
        self.assertTrue(cambiato)
        self.assertEqual(len(primo), 2)
        self.assertEqual(primo[0]["coefficiente"], 9)
        self.assertEqual(primo[1]["coefficiente"], 2)

    def test_un_livello_alla_volta(self) -> None:
        vettore = [
            {"tipo": "monomio", "coefficiente": 4, "variabile": "x", "grado": 1},
            {"tipo": "monomio", "coefficiente": 5, "variabile": "x", "grado": 1},
            {"tipo": "monomio", "coefficiente": 2, "variabile": "x", "grado": 1},
        ]
        dopo, cambiato = passo_espressione_algebrica(vettore, tutte=True)
        self.assertTrue(cambiato)
        self.assertEqual(len(dopo), 1)
        self.assertEqual(dopo[0]["coefficiente"], 11)

    def test_termini_opposti_spariscono(self) -> None:
        vettore = [
            {"tipo": "monomio", "coefficiente": 3, "variabile": "x", "grado": 2},
            {"tipo": "monomio", "coefficiente": -3, "variabile": "x", "grado": 2},
            {"tipo": "monomio", "coefficiente": 2, "variabile": "y", "grado": 1},
        ]
        finale = risolvi_espressione_algebrica(vettore, tutte=False)
        self.assertEqual(
            finale,
            [{"tipo": "monomio", "coefficiente": 2, "variabile": "y", "grado": 1}],
        )

    def test_segno_negativo_del_gruppo(self) -> None:
        vettore = [
            {
                "tipo": "gruppo",
                "segno": -1,
                "elementi": [
                    {"tipo": "monomio", "coefficiente": 2, "variabile": "a", "grado": 1},
                    {"tipo": "monomio", "coefficiente": -3, "variabile": "b", "grado": 1},
                ],
            }
        ]
        primo, cambiato = passo_espressione_algebrica(vettore, tutte=False)
        self.assertTrue(cambiato)
        self.assertEqual(primo[0]["coefficiente"], -2)
        self.assertEqual(primo[1]["coefficiente"], 3)

    def test_monomi_nulli_rimossi_dalla_somma(self) -> None:
        vettore = [
            {"tipo": "monomio", "coefficiente": 0, "variabile": "x", "grado": 2},
            {"tipo": "monomio", "coefficiente": 2, "variabile": "y", "grado": 1},
        ]
        finale = risolvi_espressione_algebrica(vettore, tutte=False)
        self.assertEqual(len(finale), 1)
        self.assertEqual(finale[0]["coefficiente"], 2)

    def test_divisione_complessa_non_salta_i_passaggi(self) -> None:
        from metodi.algebra import valuta_polinomio
        from metodi.calcoli import divisione, gruppo, monomio

        nodo = divisione(
            gruppo([monomio(4, "a", 3), monomio(-6, "a", 2)]),
            gruppo(
                [
                    monomio(2, "a", 1),
                    monomio(3, "a", 2),
                    divisione(monomio(-3, "a", 3), monomio(1, "a", 1)),
                ]
            ),
        )
        corrente = [nodo]
        atteso = valuta_polinomio(nodo).normalizzato()
        passi = 0
        for _ in range(20):
            nuovo, cambiato = passo_espressione_algebrica(corrente, tutte=True)
            if not cambiato:
                break
            passi += 1
            corrente = nuovo
            totale = None
            for elemento in corrente:
                polinomio = valuta_polinomio(elemento)
                totale = (
                    polinomio if totale is None else totale.somma(polinomio)
                )
            self.assertEqual(totale.normalizzato(), atteso)
        self.assertGreaterEqual(passi, 3)

    def test_nessun_cambiamento_se_gia_stabile(self) -> None:
        vettore = [
            {"tipo": "monomio", "coefficiente": 2, "variabile": "x", "grado": 1},
            {"tipo": "monomio", "coefficiente": 3, "variabile": "y", "grado": 1},
        ]
        nuovo, cambiato = passo_espressione_algebrica(vettore, tutte=True)
        self.assertFalse(cambiato)
        self.assertEqual(nuovo, vettore)


class TestShuffleMatematico(unittest.TestCase):
    def test_valore_e_struttura_preservati(self) -> None:
        from fractions import Fraction

        from metodi.algebra import PolinomioAlgebrico, valuta_polinomio
        from metodi.calcoli import divisione, gruppo, monomio, numero, prodotto
        from metodi.generazione import shuffle_matematico

        vettore = [
            divisione(
                gruppo(
                    [
                        monomio(6, "a", 2, parti={"a": 2, "x": 1}),
                        monomio(15, "a", 1, parti={"a": 1, "x": 2}),
                    ]
                ),
                monomio(3, "a", 1, parti={"a": 1, "x": 1}),
            ),
            prodotto(numero(2), gruppo([monomio(3, "b", 1), numero(1)])),
            monomio(5, "c", 2),
        ]

        def totale(nodi):
            somma = PolinomioAlgebrico()
            for nodo in nodi:
                somma = somma.somma(valuta_polinomio(nodo))
            return {t.parti: t.coefficiente for t in somma.normalizzato().termini}

        atteso = totale(vettore)

        def mappa(nodo):
            polinomio = valuta_polinomio(nodo).normalizzato()
            return tuple(sorted((t.parti, t.coefficiente) for t in polinomio.termini))

        for _ in range(25):
            mescolato = shuffle_matematico(vettore)
            self.assertEqual(totale(mescolato), atteso)
            divisione_nodo = next(
                el for el in mescolato if el.get("tipo") == "divisione"
            )
            self.assertEqual(
                mappa(divisione_nodo["dividendo"]),
                mappa(vettore[0]["dividendo"]),
            )
            self.assertEqual(
                mappa(divisione_nodo["divisore"]),
                mappa(vettore[0]["divisore"]),
            )
            prodotto_nodo = next(
                el for el in mescolato if el.get("tipo") == "prodotto"
            )
            self.assertEqual(
                sorted(mappa(f) for f in prodotto_nodo["fattori"]),
                sorted(mappa(f) for f in vettore[1]["fattori"]),
            )


if __name__ == "__main__":
    unittest.main()
