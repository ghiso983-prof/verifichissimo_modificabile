"""Test della composizione della pagina «Raccolte Esercizi PDF».

La raccolta usa la stessa composizione visiva delle verifiche, ma:
- ogni posizione contiene un solo esercizio (nessuna alternativa);
- il controllo numerico è il numero di ripetizioni, non il punteggio.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from Configurazione.modelli import (  # noqa: E402
    ElementoComposizione,
    InfoEsercizio,
    InfoLibreria,
)
from ui.esercizi_pdf_tab import EserciziPdfTab  # noqa: E402
from ui.widgets import AreaComposizioneVerifica  # noqa: E402

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def esercizio(nome: str = "Demo esercizio") -> InfoEsercizio:
    return InfoEsercizio(
        id_esercizio="e1",
        numero=1,
        livello="1",
        etichetta_livello="Livello 1",
        funzione=lambda: ("x + 1 = 2", "x = 1"),
        materia="Matematica",
        libreria="demo",
        percorso_file=Path("demo.vlib"),
        descrizione="Demo",
        nome=nome,
    )


def servizi(esercizi: list[InfoEsercizio]) -> SimpleNamespace:
    lib = InfoLibreria(
        nome="demo",
        materia="Matematica",
        percorso=Path("demo.vlib"),
        livelli={"1": esercizi},
    )
    return SimpleNamespace(gestore=SimpleNamespace(librerie=[lib]))


class TestComposizioneRaccolta(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.tab = EserciziPdfTab(servizi([esercizio()]))

    def test_aggiunta_crea_una_posizione_con_un_solo_esercizio(self) -> None:
        self.tab._aggiungi_da_riga(self.tab.exercise_list.item(0))
        self.assertEqual(len(self.tab.compositore.elementi), 1)
        elemento = self.tab.compositore.elementi[0]
        self.assertEqual(len(elemento.candidati), 1)
        self.assertEqual(elemento.numero_estrazioni, self.tab.QUANTITA_INIZIALE)

    def test_quantita_modificabile_e_usata_nella_raccolta(self) -> None:
        self.tab._aggiungi_da_riga(self.tab.exercise_list.item(0))
        self.tab._imposta_quantita(1, 4)
        selezioni = self.tab._selezioni()
        self.assertEqual(len(selezioni), 1)
        self.assertEqual(selezioni[0].quantita, 4)
        raccolta = self.tab._prepara_raccolta_corrente()
        self.assertEqual(len(raccolta.esercizi), 4)

    def test_eliminazione_e_svuotamento(self) -> None:
        self.tab._aggiungi_da_riga(self.tab.exercise_list.item(0))
        self.tab._ricevi_eliminazione(1, 0)
        self.assertEqual(self.tab.compositore.elementi, [])
        self.tab._aggiungi_da_riga(self.tab.exercise_list.item(0))
        self.tab._svuota()
        self.assertEqual(self.tab.compositore.elementi, [])

    def test_posizione_non_accetta_altri_esercizi(self) -> None:
        self.tab._aggiungi_da_riga(self.tab.exercise_list.item(0))
        gruppo = self.tab.composition._gruppi[1]
        self.assertFalse(gruppo.acceptDrops())
        self.assertEqual(gruppo.modalita, "raccolta")
        for scheda in gruppo._schede:
            self.assertFalse(scheda.acceptDrops())
            self.assertEqual(scheda.modalita, "raccolta")

    def test_hover_mostra_solo_la_traccia(self) -> None:
        esercizio_con_soluzione = esercizio()
        esercizio_con_soluzione.funzione = lambda: (
            "TESTO_TRACCIA",
            "SOLUZIONE_SEGRETA",
        )
        try:
            self.tab._mostra_anteprima(esercizio_con_soluzione)
            self.assertIn("TESTO_TRACCIA", self.tab.ultima_anteprima)
            self.assertNotIn("SOLUZIONE_SEGRETA", self.tab.ultima_anteprima)
        finally:
            self.tab._chiudi_anteprima_hover()


class TestControlloNumericoComposizione(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.esercizio = esercizio()

    def _elemento(self, quantita: int) -> ElementoComposizione:
        return ElementoComposizione(
            id_posizione=1,
            candidati=[self.esercizio],
            punteggio=2.0,
            numero_estrazioni=quantita,
        )

    def test_modalita_raccolta_mostra_le_ripetizioni(self) -> None:
        area = AreaComposizioneVerifica()
        ricevute: list[tuple[int, int]] = []
        area.quantitaCambiata.connect(lambda i, v: ricevute.append((i, v)))
        area.imposta_modalita("raccolta")
        area.imposta_posizioni([self._elemento(7)])
        gruppo = area._gruppi[1]
        self.assertEqual(gruppo.punti.value(), 7)
        self.assertEqual(gruppo.punti.minimum(), 1)
        self.assertEqual(gruppo.punti.maximum(), 1000)
        self.assertEqual(gruppo.etichetta_punti.text(), "es.")
        gruppo.punti.setValue(3)
        self.assertEqual(ricevute, [(1, 3)])

    def test_modalita_verifica_invariata(self) -> None:
        area = AreaComposizioneVerifica()
        punti: list[tuple[int, float]] = []
        area.punteggioCambiato.connect(lambda i, v: punti.append((i, v)))
        area.imposta_posizioni([self._elemento(1)])
        gruppo = area._gruppi[1]
        self.assertEqual(gruppo.punti.value(), 2)
        self.assertEqual(gruppo.punti.minimum(), 0)
        self.assertEqual(gruppo.punti.maximum(), 100)
        self.assertEqual(gruppo.etichetta_punti.text(), "pt")
        self.assertTrue(gruppo.acceptDrops())
        gruppo.punti.setValue(5)
        self.assertEqual(punti, [(1, 5.0)])


if __name__ == "__main__":
    unittest.main()
