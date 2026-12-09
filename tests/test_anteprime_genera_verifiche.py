"""Test delle anteprime e delle icone della scheda «Genera verifiche»."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QFrame  # noqa: E402

from Configurazione.modelli import InfoEsercizio  # noqa: E402
from Impaginazione.layout_anteprima import (  # noqa: E402
    genera_anteprima_esercizio,
    genera_anteprima_testo_esercizio,
)
from ui.widgets import (  # noqa: E402
    DatiTrascinamentoEsercizio,
    EsercizioRiga,
    SchedaAlternativaComposizione,
    avvia_trascinamento_esercizio,
    trascinamento_in_corso,
)

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def esercizio() -> InfoEsercizio:
    return InfoEsercizio(
        id_esercizio="es1",
        numero=1,
        livello="livello1",
        etichetta_livello="Livello 1",
        funzione=lambda: ("TESTO_TRACCIA", "SOLUZIONE_SEGRETA"),
        materia="Matematica",
        libreria="libreria_demo",
        percorso_file=Path("libreria_demo.vlib"),
        descrizione="Descrizione Segreta",
        nome="Titolo Segreto",
    )


class TestAnteprimaRapida(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.esercizio = esercizio()

    def test_contiene_solo_il_testo_dell_esercizio(self) -> None:
        html = genera_anteprima_testo_esercizio(self.esercizio)
        self.assertIn("TESTO_TRACCIA", html)
        self.assertNotIn("SOLUZIONE_SEGRETA", html)
        self.assertNotIn("Titolo Segreto", html)
        self.assertNotIn("Descrizione Segreta", html)

    def test_anteprima_completa_contiene_titolo_e_soluzione(self) -> None:
        html = genera_anteprima_esercizio(
            self.esercizio, titolo="Titolo Segreto"
        )
        self.assertIn("Titolo Segreto", html)
        self.assertIn("SOLUZIONE_SEGRETA", html)


class TestRigaCatalogo(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.riga = EsercizioRiga()
        self.riga.impostaEsercizio(esercizio())

    def test_titolo_dentro_la_card(self) -> None:
        self.assertIsInstance(self.riga.scheda_titolo, QFrame)
        self.assertIs(self.riga.nome.parent(), self.riga.scheda_titolo)

    def test_pulsanti_con_icone_non_vuote(self) -> None:
        for pulsante in (
            self.riga.anteprima,
            self.riga.piu,
            self.riga.pulsante_alternativa,
        ):
            self.assertFalse(pulsante.icon().isNull())
            self.assertEqual(pulsante.text(), "")

    def test_hover_solo_sul_pulsante_anteprima(self) -> None:
        eventi = []
        self.riga.anteprimaHover.connect(lambda: eventi.append("hover"))
        self.riga.anteprimaLasciata.connect(lambda: eventi.append("leave"))

        QApplication.sendEvent(self.riga.anteprima, QEvent(QEvent.Enter))
        QApplication.sendEvent(self.riga.anteprima, QEvent(QEvent.Leave))
        # L'ingresso sulla card del titolo non deve attivare l'anteprima.
        QApplication.sendEvent(self.riga.scheda_titolo, QEvent(QEvent.Enter))
        self.assertEqual(eventi, ["hover", "leave"])

    def test_clic_sul_pulsante_anteprima(self) -> None:
        ricevuti = []
        self.riga.anteprimaCliccata.connect(lambda: ricevuti.append(True))
        self.riga.anteprima.click()
        self.assertEqual(ricevuti, [True])

    def test_hover_soppresso_durante_trascinamento(self) -> None:
        eventi = []
        self.riga.anteprimaHover.connect(lambda: eventi.append("hover"))
        with patch("ui.widgets._TRASCINAMENTO_ATTIVO", True):
            QApplication.sendEvent(self.riga.anteprima, QEvent(QEvent.Enter))
        self.assertEqual(eventi, [])


class TestAnteprimaSchedaComposizione(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.esercizio = esercizio()
        self.scheda = SchedaAlternativaComposizione(1, 0, self.esercizio)
    def test_hover_emette_l_esercizio_e_leave_chiude(self) -> None:
        eventi = []
        self.scheda.anteprimaHover.connect(eventi.append)
        self.scheda.anteprimaLasciata.connect(lambda: eventi.append("leave"))

        QApplication.sendEvent(self.scheda, QEvent(QEvent.Enter))
        QApplication.sendEvent(self.scheda, QEvent(QEvent.Leave))

        self.assertEqual(eventi, [self.esercizio, "leave"])

    def test_clic_senza_trascinamento_apre_anteprima_completa(self) -> None:
        ricevuti = []
        self.scheda.cliccata.connect(ricevuti.append)
        QTest.mouseClick(self.scheda, Qt.LeftButton)
        self.assertEqual(ricevuti, [self.esercizio])

    def test_hover_soppresso_durante_trascinamento(self) -> None:
        eventi = []
        self.scheda.anteprimaHover.connect(eventi.append)
        with patch("ui.widgets._TRASCINAMENTO_ATTIVO", True):
            QApplication.sendEvent(self.scheda, QEvent(QEvent.Enter))
        self.assertEqual(eventi, [])


class _DragFinto:
    """Sostituisce QDrag per verificare il flag di soppressione anteprime."""

    ultimo: _DragFinto | None = None

    def __init__(self, sorgente) -> None:
        self.sorgente = sorgente
        self.anteprima_attiva_durante_exec: bool | None = None
        _DragFinto.ultimo = self

    def setMimeData(self, mime) -> None:  # noqa: N802
        self.mime = mime

    def setPixmap(self, pixmap) -> None:  # noqa: N802
        pass

    def setHotSpot(self, punto) -> None:  # noqa: N802
        pass

    def exec(self, azione):  # noqa: N802
        self.anteprima_attiva_durante_exec = trascinamento_in_corso()
        return azione


class TestSoppressioneDuranteDrag(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.scheda = SchedaAlternativaComposizione(1, 0, esercizio())

    def test_flag_attivo_solo_durante_il_drag(self) -> None:
        dati = DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_COMPOSIZIONE,
            chiave_esercizio="Matematica:demo:livello1:es1",
            id_posizione=1,
            indice_alternativa=0,
        )
        with patch("ui.widgets.QDrag", _DragFinto):
            avvia_trascinamento_esercizio(self.scheda, dati)
        self.assertTrue(_DragFinto.ultimo.anteprima_attiva_durante_exec)
        self.assertFalse(trascinamento_in_corso())


if __name__ == "__main__":
    unittest.main()
