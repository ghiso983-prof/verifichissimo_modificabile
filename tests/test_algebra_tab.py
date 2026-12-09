import subprocess, sys, os

from PySide6.QtWidgets import QDialog
from PySide6.QtCore import QCoreApplication

from metodi.algebra import PolinomioAlgebrico, valuta_polinomio
from generatore_grafico_librerie import AlgebraTab, NodoTermine
from fractions import Fraction

class TestAlgebraTab:
    def _tab(self):
        # Crea un tab vuoto per i test
        tab = AlgebraTab()
        tab.imposta_zeri(False)
        return tab

    def test_selezione_multipla_e_divisione(self) -> None:
        from unittest.mock import patch

        from PySide6.QtWidgets import QDialog

        from metodi.algebra import PolinomioAlgebrico, valuta_polinomio

        class _FakeParametri:
            def __init__(self, parent=None):
                pass

            def exec(self):
                return QDialog.Accepted

            def parametri(self):
                return {
                    "n_monomi": 4,
                    "n_visibili": 3,
                    "n_lettere": 2,
                    "lettere": None,
                    "esponente_min": 0,
                    "esponente_max": 3,
                    "mostra_zeri": False,
                }

        class _FakeOperazione:
            def __init__(self, monomi, parent=None):
                pass

            def exec(self):
                return QDialog.Accepted

            def operazione(self):
                return "divisione"

            def n_fattori(self):
                return 1

        class _FakeSomma:
            aperto = False

            def __init__(self, *args, **kwargs):
                _FakeSomma.aperto = True

            def exec(self):
                return QDialog.Rejected

        def totale(vettore):
            somma = PolinomioAlgebrico()
            for elemento in vettore:
                somma = somma.somma(valuta_polinomio(elemento))
            return somma.normalizzato()

        tab = self._tab()
        tab.imposta_tipo_numero("interi")
        with patch.object(_sorgente, "DialogoParametriAlgebra", _FakeParametri):
            tab._genera()
        tab.chk_multipla.setChecked(True)
        for elemento in tab.vettore_corrente[:2]:
            tab._configura_monomio(
                NodoTermine(profondita=1, valore=Fraction(1), nodo_base=elemento)
            )
        self.assertEqual(len(tab._selezionati), 2)
        tab.chk_multipla.setChecked(False)
        atteso = totale(tab.vettore_corrente)
        # La selezione multipla è riservata alla somma: per la divisione si usa
        # un solo monomio.
        tab._selezionati = {next(iter(tab._selezionati))}
        primo = next(
            elemento
            for elemento in tab.vettore_corrente
            if id(elemento) in tab._selezionati
        )
        with patch.object(
            _sorgente, "DialogoOperazioneMonomi", _FakeOperazione
        ), patch.object(_sorgente, "DialogoGeneraSomma", _FakeSomma):
            tab._configura_monomio(
                NodoTermine(profondita=1, valore=Fraction(1), nodo_base=primo)
            )
        self.assertFalse(_FakeSomma.aperto)
        self.assertEqual(tab._selezionati, set())
        # Il monomio consumato dalla divisione non è piů selezionabile.
        self.assertIn(id(primo), tab._vincolati)
        tab.chk_multipla.setChecked(True)
        tab._configura_monomio(
            NodoTermine(profondita=1, valore=Fraction(1), nodo_base=primo)
        )
        self.assertNotIn(id(primo), tab._selezionati)