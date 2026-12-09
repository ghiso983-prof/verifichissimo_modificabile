"""Test delle card e dei controlli della scheda «Verifiche per livelli»."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from Configurazione.modelli import InfoEsercizio  # noqa: E402
from ui.levels_position import (  # noqa: E402
    LevelGroupWidget,
    RigaEsercizioLivello,
    SchedaEsercizioLivello,
)
from ui.main_window import LevelsTab  # noqa: E402

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def esercizio(numero: int) -> InfoEsercizio:
    return InfoEsercizio(
        id_esercizio=f"es{numero}",
        numero=numero,
        livello="livello1",
        etichetta_livello="Livello 1",
        funzione=lambda: ("TESTO", "SOLUZIONE"),
        materia="Matematica",
        libreria="libreria_demo",
        percorso_file=Path("libreria_demo.vlib"),
        descrizione="Descrizione",
        nome=f"Esempio {numero}",
    )


class TestSchedaEsercizioLivello(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.esercizio = esercizio(1)
        self.scheda = SchedaEsercizioLivello(self.esercizio, True)

    def test_senza_cestino_punteggio_o_segno_di_stato(self) -> None:
        self.assertIsNone(self.scheda.findChild(QWidget, "cestino"))
        self.assertIsNone(self.scheda.findChild(QWidget, "stato"))
        self.assertEqual(self.scheda.findChildren(QSpinBox), [])

    def test_hover_breve_e_clic_completo(self) -> None:
        eventi = []
        self.scheda.anteprimaHover.connect(eventi.append)
        self.scheda.anteprimaLasciata.connect(lambda: eventi.append("leave"))
        self.scheda.anteprimaCompletaRichiesta.connect(eventi.append)

        QApplication.sendEvent(self.scheda, QEvent(QEvent.Enter))
        QApplication.sendEvent(self.scheda, QEvent(QEvent.Leave))
        QTest.mouseClick(self.scheda, Qt.LeftButton)

        self.assertEqual(
            eventi,
            [self.esercizio, "leave", self.esercizio],
        )

    def test_hover_soppresso_durante_trascinamento(self) -> None:
        eventi = []
        self.scheda.anteprimaHover.connect(eventi.append)
        with patch("ui.levels_position.trascinamento_in_corso", return_value=True):
            QApplication.sendEvent(self.scheda, QEvent(QEvent.Enter))
        self.assertEqual(eventi, [])


class TestRigaEsercizioLivello(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.esercizio = esercizio(1)
        self.riga = RigaEsercizioLivello(self.esercizio, True)

    def test_segno_di_stato_fuori_dalla_card(self) -> None:
        self.assertIs(self.riga.stato.parent(), self.riga)
        self.assertIs(self.riga.scheda.parent(), self.riga)
        self.assertIsNone(self.riga.scheda.findChild(QWidget, "stato"))

    def test_stato_verde_diventa_rosso(self) -> None:
        ricevuti = []
        self.riga.statoCambiato.connect(
            lambda chiave, attivo: ricevuti.append((chiave, attivo))
        )
        self.assertTrue(self.riga.scheda.property("disponibile"))
        self.riga.stato.click()
        self.assertFalse(self.riga.scheda.property("disponibile"))
        self.assertEqual(self.riga.stato.text(), "✗")
        self.assertEqual(
            ricevuti, [(self.esercizio.chiave_univoca, False)]
        )

    def test_resa_cromatica_verde_rossa(self) -> None:
        applicazione = app()
        precedente = applicazione.styleSheet()
        radice = Path(__file__).resolve().parents[1]
        applicazione.setStyleSheet(
            (radice / "stile_moderno.qss").read_text(encoding="utf-8")
        )
        riga = RigaEsercizioLivello(self.esercizio, True)
        try:
            riga.resize(300, 44)
            riga.show()
            applicazione.processEvents()
            immagine = riga.grab().toImage()
            verde = immagine.pixelColor(
                immagine.width() - 8, immagine.height() - 8
            )
            riga.stato.click()
            applicazione.processEvents()
            immagine = riga.grab().toImage()
            rosso = immagine.pixelColor(
                immagine.width() - 8, immagine.height() - 8
            )
            self.assertGreater(verde.green(), verde.red())
            self.assertGreater(rosso.red(), rosso.green())
        finally:
            riga.hide()
            applicazione.setStyleSheet(precedente)


class TestLevelGroupWidget(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.esercizi = [esercizio(n) for n in range(1, 4)]
        self.gruppo = LevelGroupWidget(
            "Matematica", "libreria_demo", "Livello 1", self.esercizi
        )

    def _schede(self):
        griglia = self.gruppo.griglia_esercizi
        return [
            griglia.itemAt(indice).widget() for indice in range(griglia.count())
        ]

    def test_intestazione_con_cestino_quantita_e_frecce(self) -> None:
        self.assertIsInstance(self.gruppo.cestino, QPushButton)
        self.assertIsInstance(self.gruppo.selettore_quantita, QSpinBox)
        self.assertIsNotNone(self.gruppo.pulsante_su)
        self.assertIsNotNone(self.gruppo.pulsante_giu)
        self.assertEqual(self.gruppo.livello.text(), "Livello 1")

    def test_due_colonne_e_stesso_gruppo_logico(self) -> None:
        schede = self._schede()
        self.assertEqual(len(schede), 3)
        posizioni = [
            self.gruppo.griglia_esercizi.getItemPosition(
                self.gruppo.griglia_esercizi.indexOf(scheda)
            )[:2]
            for scheda in schede
        ]
        self.assertEqual(posizioni[0], (0, 0))
        self.assertEqual(posizioni[1], (0, 1))
        self.assertEqual(posizioni[2][0], 1)
        self.assertTrue(
            all(scheda.parent() is self.gruppo.contenitore_esercizi for scheda in schede)
        )

    def test_quantita_dentro_il_livello(self) -> None:
        self.gruppo.selettore_quantita.setValue(2)
        self.assertEqual(self.gruppo.quantita, 2)
        self.assertEqual(self.gruppo.gruppo().quantita, 2)

    def test_quantita_vincolata_ai_verdi(self) -> None:
        self.gruppo.selettore_quantita.setValue(3)
        chiave = self.esercizi[0].chiave_univoca
        self.gruppo._schede[chiave].stato.click()
        self.assertEqual(self.gruppo.selettore_quantita.maximum(), 2)
        self.assertEqual(self.gruppo.selettore_quantita.value(), 2)
        self.assertEqual(self.gruppo.quantita, 2)
        self.gruppo._schede[chiave].stato.click()
        self.assertEqual(self.gruppo.selettore_quantita.maximum(), 3)
        self.assertEqual(self.gruppo.selettore_quantita.value(), 2)

    def test_quantita_non_puo_superare_il_massimo(self) -> None:
        self.gruppo.selettore_quantita.setValue(99)
        self.assertEqual(self.gruppo.selettore_quantita.value(), 3)
        self.assertEqual(self.gruppo.quantita, 3)

    def test_frecce_emmettono_spostamento(self) -> None:
        richiesti = []
        self.gruppo.spostamentoRichiesto.connect(richiesti.append)
        self.gruppo.pulsante_su.click()
        self.gruppo.pulsante_giu.click()
        self.assertEqual(richiesti, [-1, 1])

    def test_limiti_frecce(self) -> None:
        self.gruppo.imposta_limiti(0, 3)
        self.assertFalse(self.gruppo.pulsante_su.isEnabled())
        self.assertTrue(self.gruppo.pulsante_giu.isEnabled())
        self.gruppo.imposta_limiti(2, 3)
        self.assertTrue(self.gruppo.pulsante_su.isEnabled())
        self.assertFalse(self.gruppo.pulsante_giu.isEnabled())

    def test_segnali_anteprima_inoltrati(self) -> None:
        eventi = []
        self.gruppo.anteprimaHover.connect(eventi.append)
        self.gruppo.anteprimaCompletaRichiesta.connect(eventi.append)
        scheda = self._schede()[0].scheda
        QApplication.sendEvent(scheda, QEvent(QEvent.Enter))
        QTest.mouseClick(scheda, Qt.LeftButton)
        self.assertEqual(eventi, [self.esercizi[0], self.esercizi[0]])


class _TabRiordinoFinto:
    """Esegue il solo riordino di LevelsTab con widget reali."""

    sposta_gruppo = LevelsTab.sposta_gruppo
    _aggiorna_limiti_posizioni = LevelsTab._aggiorna_limiti_posizioni

    def __init__(self, gruppi) -> None:
        self.posizioni = list(gruppi)
        self._host = QWidget()
        self.contenitore_posizioni = QVBoxLayout(self._host)
        for gruppo in gruppi:
            self.contenitore_posizioni.addWidget(gruppo)


class TestRiordinoLivelli(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.gruppi = [
            LevelGroupWidget(
                "Matematica", "lib", f"Livello {n}", [esercizio(n)]
            )
            for n in range(1, 4)
        ]
        self.tab = _TabRiordinoFinto(self.gruppi)

    def test_sposta_gruppo_e_aggiorna_limiti(self) -> None:
        secondo = self.gruppi[1]
        self.tab.sposta_gruppo(secondo, -1)
        self.assertEqual(self.tab.posizioni, [secondo, self.gruppi[0], self.gruppi[2]])
        self.assertFalse(secondo.pulsante_su.isEnabled())
        self.assertTrue(secondo.pulsante_giu.isEnabled())
        self.assertEqual(
            self.tab.contenitore_posizioni.indexOf(secondo), 0
        )


if __name__ == "__main__":
    unittest.main()
