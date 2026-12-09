"""Test del contesto AI per le librerie e della pagina «Librerie / IA»."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from Configurazione.guida_ai_librerie import (  # noqa: E402
    componi_contesto,
    elenca_esempi,
    genera_sezione_api,
    genera_sezione_contratto,
    genera_sezione_esempio,
    genera_sezione_librerie,
    genera_sezione_modalita,
    genera_sezione_sandbox,
)
from core.paths import ROOT  # noqa: E402

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


class TestSezioniAutomatiche(unittest.TestCase):
    def test_api_pubbliche_con_dichiarazione_metodo(self) -> None:
        testo = genera_sezione_api(ROOT)
        self.assertIn("crea_esercizio", testo)
        self.assertIn("METODO crea_esercizio DA metodi.generazione", testo)
        # Le funzioni private non vanno esposte all'IA.
        self.assertNotIn("_soluzione_passaggi", testo)

    def test_modalita_lette_dal_codice(self) -> None:
        testo = genera_sezione_modalita(ROOT)
        for modalita in ("totale", "livelli", "passo", "gerarchico_ast"):
            self.assertIn(f"`{modalita}`", testo)
        self.assertIn("PRIORITÀ ALGEBRICA", testo)

    def test_sandbox_dall_allowlist_reale(self) -> None:
        testo = genera_sezione_sandbox(ROOT)
        self.assertIn("`random`", testo)
        self.assertIn("`metodi.generazione`", testo)
        self.assertNotIn("`os`", testo)
        self.assertNotIn("`subprocess`", testo)

    def test_contratto_dal_documento_vlib(self) -> None:
        testo = genera_sezione_contratto(ROOT)
        self.assertIn("METODI ESTERNI", testo)
        self.assertIn("Modelli dati dei motori", testo)


class TestComposizione(unittest.TestCase):
    def test_solo_le_sezioni_scelte(self) -> None:
        testo = componi_contesto(
            ROOT, richiesta="Voglio esercizi sulle frazioni", sezioni=("api",)
        )
        self.assertIn("## API del motore matematico", testo)
        self.assertNotIn("## Contratto VLIB e modelli dati", testo)
        self.assertNotIn("## Import consentiti", testo)
        self.assertIn("## Richiesta", testo)
        self.assertIn("Voglio esercizi sulle frazioni", testo)

    def test_richiesta_vuota_non_aggiunge_sezione(self) -> None:
        testo = componi_contesto(ROOT, richiesta="   ", sezioni=("api",))
        self.assertNotIn("## Richiesta", testo)

    def test_esempio_troncato(self) -> None:
        esempi = elenca_esempi(ROOT)
        self.assertTrue(esempi)
        testo = genera_sezione_esempio(esempi[0])
        self.assertIn("## Esempio di libreria", testo)
        self.assertIn(esempi[0].name, testo)

    def test_elenco_librerie_solo_metadati(self) -> None:
        class FintaLibreria:
            materia = "Matematica"
            nome = "demo"
            livelli = {"base": [1, 2], "1": [3]}
            errore = None

        testo = genera_sezione_librerie([FintaLibreria()])
        self.assertIn("Matematica / demo", testo)
        self.assertIn("3 esercizi", testo)


class TestPaginaLibrerieIA(unittest.TestCase):
    def setUp(self) -> None:
        app()
        from services.services import V2Services
        from ui.main_window import LibrariesTab

        self.tab = LibrariesTab(V2Services())

    def test_testo_iniziale_con_sezioni_predefinite(self) -> None:
        testo = self.tab.context.toPlainText()
        self.assertIn("## API del motore matematico", testo)
        self.assertIn("## Contratto VLIB e modelli dati", testo)
        self.assertIn("## Modalità di svolgimento", testo)
        self.assertIn("## Import consentiti", testo)
        self.assertIn("## Esempio di libreria", testo)

    def test_richiesta_e_sezioni_modificano_l_anteprima(self) -> None:
        self.tab.richiesta.setPlainText("Crea 10 esercizi sulle equazioni")
        self.tab.genera_testo()
        self.assertIn(
            "Crea 10 esercizi sulle equazioni",
            self.tab.context.toPlainText(),
        )
        self.tab.sezioni["contratto"].setChecked(False)
        self.tab.genera_testo()
        self.assertNotIn(
            "## Contratto VLIB e modelli dati",
            self.tab.context.toPlainText(),
        )


if __name__ == "__main__":
    unittest.main()
