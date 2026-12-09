"""Test delle regole di impaginazione delle verifiche.

Regole coperte:
- un esercizio più alto di una pagina blocca la generazione;
- il warning «Si/No» decide se proseguire;
- l'HTML di stampa impacchetta le verifiche brevi nella stessa pagina,
  sposta intera una verifica che non entra e distribuisce per esercizi interi
  solo la verifica più alta di una pagina, facendo ripartire la successiva
  da una pagina nuova.
"""

from __future__ import annotations

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from Configurazione.modelli import (  # noqa: E402
    ConfigurazioneGenerazione,
    DatoEsercizioGenerato,
    VerificaGenerata,
)
from Impaginazione.generatore_pdf import (  # noqa: E402
    _costruisci_html_unico_pdf,
    analizza_spazio,
)
from ui.main_window import conferma_spazio  # noqa: E402

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def esercizio(numero: int, testo: str, nome: str = "") -> DatoEsercizioGenerato:
    return DatoEsercizioGenerato(
        id_esercizio=f"e{numero}",
        numero_esercizio=numero,
        materia="Matematica",
        libreria="demo",
        livello="1",
        etichetta_livello="Livello 1",
        posizione_originale=numero,
        punteggio=2.0,
        testo=testo,
        soluzione="",
        numero_versione=1,
        nome=nome,
    )


def verifica(numero: int, esercizi: list[DatoEsercizioGenerato]) -> VerificaGenerata:
    return VerificaGenerata(numero_versione=numero, esercizi=esercizi)


def configurazione() -> ConfigurazioneGenerazione:
    return ConfigurazioneGenerazione(
        nome_verifica="test", font_size=20, formato_pagina="A4"
    )


class TestAnalisiSpazio(unittest.TestCase):
    def test_esercizi_normali_nessun_problema(self) -> None:
        analisi = analizza_spazio(
            [verifica(1, [esercizio(1, "x + 1 = 2"), esercizio(2, "y = 3")])],
            configurazione(),
        )
        self.assertFalse(analisi.ha_problemi)
        self.assertEqual(analisi.esercizi_troppo_grandi, [])

    def test_esercizio_piu_alto_della_pagina_segnalato(self) -> None:
        analisi = analizza_spazio(
            [
                verifica(
                    1,
                    [
                        esercizio(1, "x = 1"),
                        esercizio(2, "parola " * 4000, nome="Esercizio gigante"),
                    ],
                )
            ],
            configurazione(),
        )
        self.assertTrue(analisi.ha_problemi)
        self.assertEqual(len(analisi.esercizi_troppo_grandi), 1)
        indice_verifica, numero, nome, altezza = analisi.esercizi_troppo_grandi[0]
        self.assertEqual((indice_verifica, numero, nome), (1, 2, "Esercizio gigante"))
        self.assertGreater(altezza, analisi.spazio_utilizzabile_px)


class TestConfermaSpazio(unittest.TestCase):
    def setUp(self) -> None:
        app()

    def _verifiche(self) -> list[VerificaGenerata]:
        return [verifica(1, [esercizio(1, "x + 1 = 2")])]

    def test_nessun_problema_prosegue_senza_dialoghi(self) -> None:
        with patch.object(QMessageBox, "question") as domanda:
            self.assertTrue(conferma_spazio(None, self._verifiche(), configurazione()))
            domanda.assert_not_called()

    def test_no_interrompe_e_torna_alle_opzioni(self) -> None:
        # Verifica più alta di una pagina ma con esercizi singoli che ci
        # starebbero: il warning compare e «No» interrompe.
        verifiche = [
            verifica(
                1,
                [esercizio(n, "riga di prova. " * 40) for n in range(1, 11)],
            )
        ]
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No) as domanda:
            self.assertFalse(conferma_spazio(None, verifiche, configurazione()))
            domanda.assert_called_once()

    def test_si_prosegue(self) -> None:
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            self.assertTrue(conferma_spazio(None, self._verifiche(), configurazione()))

    def test_si_con_esercizio_gigante_mostra_errore_e_blocca(self) -> None:
        verifiche = [
            verifica(1, [esercizio(1, "parola " * 4000, nome="Esercizio gigante")])
        ]
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes), \
                patch.object(QMessageBox, "critical") as errore:
            self.assertFalse(conferma_spazio(None, verifiche, configurazione()))
            errore.assert_called_once()
            messaggio = errore.call_args[0][2]
            self.assertIn("Esercizio gigante", messaggio)
            self.assertIn("non è stata generata", messaggio)


class TestHtmlPaginazione(unittest.TestCase):
    def test_impacchetta_le_verifiche_e_gestisce_l_eccezione(self) -> None:
        html = _costruisci_html_unico_pdf(
            [
                verifica(1, [esercizio(1, "x = 1"), esercizio(2, "y = 2")]),
                verifica(2, [esercizio(1, "z = 3")]),
            ],
            "test",
            configurazione(),
        )
        self.assertIn("id='paginazione-dom-reale'", html)
        # Riempimento dinamico: le verifiche brevi condividono la pagina.
        self.assertIn("spaziaturaPx", html)
        self.assertIn("conSpaziatura", html)
        # Eccezione per la verifica più alta di una pagina: esercizi interi e
        # pagina nuova per la verifica successiva.
        self.assertIn("altezzaVerifica", html)
        self.assertIn("prossimaPaginaNuova", html)


if __name__ == "__main__":
    unittest.main()
