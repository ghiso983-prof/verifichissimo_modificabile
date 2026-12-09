"""Test della composizione «Genera verifiche»: schede, posizioni e drag & drop."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QComboBox,
    QLabel,
)

from Configurazione.compositore import CompositoreVerifiche  # noqa: E402
from Configurazione.modelli import ElementoComposizione, InfoEsercizio  # noqa: E402
from ui.widgets import (  # noqa: E402
    AreaComposizioneVerifica,
    DatiTrascinamentoEsercizio,
    GruppoPosizioneComposizione,
    SchedaAlternativaComposizione,
)

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def esercizio(nome: str, numero: int = 1) -> InfoEsercizio:
    return InfoEsercizio(
        id_esercizio=f"es{numero}",
        numero=numero,
        livello="livello1",
        etichetta_livello="Livello 1",
        funzione=lambda: ("testo", "soluzione"),
        materia="Matematica",
        libreria="libreria_demo",
        percorso_file=Path("libreria_demo.vlib"),
        descrizione="Esercizio di prova",
        nome=nome,
    )


class TestDatiTrascinamento(unittest.TestCase):
    def test_roundtrip_catalogo(self) -> None:
        dati = DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_CATALOGO,
            chiave_esercizio="Matematica:demo:livello1:es1",
        )
        self.assertEqual(
            DatiTrascinamentoEsercizio.da_mime_data(dati.crea_mime_data()), dati
        )

    def test_roundtrip_composizione(self) -> None:
        dati = DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_COMPOSIZIONE,
            chiave_esercizio="Matematica:demo:livello1:es2",
            id_posizione=3,
            indice_alternativa=1,
        )
        self.assertEqual(
            DatiTrascinamentoEsercizio.da_mime_data(dati.crea_mime_data()), dati
        )

    def test_mime_estraneo(self) -> None:
        from PySide6.QtCore import QMimeData

        self.assertIsNone(
            DatiTrascinamentoEsercizio.da_mime_data(QMimeData())
        )


class TestSchedaEsercizio(unittest.TestCase):
    def setUp(self) -> None:
        app()

    def test_mostra_solo_titolo_e_cestino(self) -> None:
        scheda = SchedaAlternativaComposizione(1, 0, esercizio("Esempio"))
        self.assertEqual(scheda.titolo.toolTip(), "Esempio")
        self.assertIsNotNone(scheda.cestino)
        # L'unica QLabel della scheda è il titolo: nessun testo accessorio.
        self.assertEqual(len(scheda.findChildren(QLabel)), 1)

    def test_cestino_emette_eliminazione(self) -> None:
        scheda = SchedaAlternativaComposizione(2, 1, esercizio("Esempio"))
        ricevuti = []
        scheda.eliminata.connect(
            lambda id_posizione, indice: ricevuti.append((id_posizione, indice))
        )
        scheda.cestino.click()
        self.assertEqual(ricevuti, [(2, 1)])

    def test_rilascio_su_scheda_valido(self) -> None:
        scheda = SchedaAlternativaComposizione(1, 0, esercizio("Esempio"))
        dati = DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_CATALOGO,
            chiave_esercizio="Matematica:demo:livello1:es9",
        )
        self.assertEqual(scheda._dati_rilasciabili(dati.crea_mime_data()), dati)

    def test_rilascio_dalla_stessa_posizione_ignorato(self) -> None:
        scheda = SchedaAlternativaComposizione(1, 0, esercizio("Esempio"))
        dati = DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_COMPOSIZIONE,
            chiave_esercizio="Matematica:demo:livello1:es1",
            id_posizione=1,
            indice_alternativa=1,
        )
        self.assertIsNone(scheda._dati_rilasciabili(dati.crea_mime_data()))


class TestGruppoPosizione(unittest.TestCase):
    def setUp(self) -> None:
        app()

    def _schede(self, gruppo: GruppoPosizioneComposizione):
        griglia = gruppo.griglia_schede
        return [
            griglia.itemAt(indice).widget() for indice in range(griglia.count())
        ]

    def test_due_colonne_e_a_capo_nello_stesso_gruppo(self) -> None:
        gruppo = GruppoPosizioneComposizione()
        elemento = ElementoComposizione(
            id_posizione=1,
            candidati=[
                esercizio("A", 1),
                esercizio("B", 2),
                esercizio("C", 3),
            ],
        )
        gruppo.imposta_posizione(elemento)
        self.assertEqual(gruppo.titolo_posizione.text(), "P1")
        self.assertEqual(gruppo.conteggio_alternative.text(), "3 alternative")
        schede = self._schede(gruppo)
        self.assertEqual(len(schede), 3)
        posizioni = [
            gruppo.griglia_schede.getItemPosition(
                gruppo.griglia_schede.indexOf(scheda)
            )[:2]
            for scheda in schede
        ]
        self.assertEqual(posizioni[0], (0, 0))
        self.assertEqual(posizioni[1], (0, 1))
        # La terza va a capo ma resta nello stesso gruppo logico.
        self.assertEqual(posizioni[2][0], 1)
        self.assertTrue(all(scheda.parent() is gruppo.contenitore_schede for scheda in schede))

    def test_rilascio_sul_gruppo_valido(self) -> None:
        gruppo = GruppoPosizioneComposizione()
        gruppo.imposta_posizione(
            ElementoComposizione(id_posizione=4, candidati=[esercizio("A", 1)])
        )
        dati = DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_CATALOGO,
            chiave_esercizio="Matematica:demo:livello1:es2",
        )
        self.assertEqual(gruppo._dati_rilasciabili(dati.crea_mime_data()), dati)


class TestAreaComposizione(unittest.TestCase):
    def setUp(self) -> None:
        app()

    def test_ricostruisce_gruppi_e_selezione(self) -> None:
        area = AreaComposizioneVerifica()
        elementi = [
            ElementoComposizione(
                id_posizione=1, candidati=[esercizio("A", 1)]
            ),
            ElementoComposizione(
                id_posizione=2,
                candidati=[esercizio("B", 2), esercizio("C", 3)],
            ),
        ]
        area.imposta_posizioni(elementi, 2)
        self.assertEqual(set(area._gruppi), {1, 2})
        self.assertTrue(area._gruppi[2].property("selezionata"))
        self.assertFalse(area._gruppi[1].property("selezionata"))
        self.assertIn("nuova posizione", area.zona_nuova_posizione.messaggio.text())

    def test_zona_vuota_invita_alla_prima_posizione(self) -> None:
        area = AreaComposizioneVerifica()
        area.imposta_posizioni([], None)
        self.assertIn(
            "prima posizione", area.zona_nuova_posizione.messaggio.text()
        )


class _TabRefreshFinto:
    """Collega il refresh reale di GenerateTab a widget veri, senza MainWindow."""

    def __init__(self) -> None:
        from ui.main_window import GenerateTab

        self.compositore = CompositoreVerifiche()
        self.composition = AreaComposizioneVerifica()
        self.posizione_alternativa = QComboBox()
        self._sincronizzazione_posizione = False
        for nome in (
            "refresh_composition",
            "_popola_menu_posizioni",
            "_id_posizione_selezionata",
        ):
            setattr(self, nome, getattr(GenerateTab, nome).__get__(self))


class TestRefreshComposizione(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.tab = _TabRefreshFinto()

    def test_combo_e_area_restano_allineate(self) -> None:
        e1, e2, e3 = (esercizio(f"Esempio {n}", n) for n in range(1, 4))
        self.tab.compositore.aggiungi_posizione([e1], 2.0)
        self.tab.compositore.aggiungi_posizione([e2, e3], 2.0)
        self.tab.refresh_composition()
        self.assertEqual(self.tab.posizione_alternativa.count(), 2)
        self.assertEqual(set(self.tab.composition._gruppi), {1, 2})

        self.tab.compositore.rimuovi_posizione(1)
        self.tab.refresh_composition()
        self.assertEqual(self.tab.posizione_alternativa.count(), 1)
        self.assertEqual(list(self.tab.composition._gruppi), [1])


class _TabComposizioneFinto:
    """Esegue solo i metodi di orchestrazione di GenerateTab, senza GUI."""

    PUNTI_INIZIALI = 2.0

    def __init__(self) -> None:
        from ui.main_window import GenerateTab

        self.compositore = CompositoreVerifiche()
        self._catalogo_esercizi = {}
        self.ultimo_refresh: int | None = -1
        self._elemento_per_id = GenerateTab._elemento_per_id.__get__(self)
        self._estrai_alternativa = GenerateTab._estrai_alternativa.__get__(self)
        self._ricevi_nuova_posizione = GenerateTab._ricevi_nuova_posizione.__get__(self)
        self._ricevi_alternativa = GenerateTab._ricevi_alternativa.__get__(self)
        self._ricevi_eliminazione = GenerateTab._ricevi_eliminazione.__get__(self)
        self.move_position = GenerateTab.move_position.__get__(self)

    def _aggiungi_candidato(self, elemento, esercizio) -> bool:
        from ui.main_window import GenerateTab

        return GenerateTab._aggiungi_candidato(elemento, esercizio)

    def refresh_composition(self, id_selezionato: int | None = None) -> None:
        self.ultimo_refresh = id_selezionato

    def catalogo(self, *esercizi: InfoEsercizio) -> None:
        self._catalogo_esercizi = {
            esercizio.chiave_univoca: esercizio for esercizio in esercizi
        }

    @staticmethod
    def dati_catalogo(esercizio: InfoEsercizio) -> DatiTrascinamentoEsercizio:
        return DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_CATALOGO,
            chiave_esercizio=esercizio.chiave_univoca,
        )


class TestOrchestrazioneComposizione(unittest.TestCase):
    def setUp(self) -> None:
        self.tab = _TabComposizioneFinto()
        self.esercizi = [esercizio(f"Esempio {n}", n) for n in range(1, 6)]
        self.tab.catalogo(*self.esercizi)

    def _dati(self, esercizio: InfoEsercizio) -> DatiTrascinamentoEsercizio:
        return _TabComposizioneFinto.dati_catalogo(esercizio)

    def _dati_da(self, id_posizione: int, indice: int):
        elemento = self.tab._elemento_per_id(id_posizione)
        return DatiTrascinamentoEsercizio(
            origine=DatiTrascinamentoEsercizio.ORIGINE_COMPOSIZIONE,
            chiave_esercizio=elemento.candidati[indice].chiave_univoca,
            id_posizione=id_posizione,
            indice_alternativa=indice,
        )


    def test_nuova_posizione_e_alternative(self) -> None:
        e1, e2, e3, e4 = self.esercizi[:4]
        self.tab._ricevi_nuova_posizione(self._dati(e1))
        self.tab._ricevi_nuova_posizione(self._dati(e2))
        self.tab._ricevi_alternativa(self._dati(e3), 1)
        self.tab._ricevi_alternativa(self._dati(e4), 1)

        elementi = self.tab.compositore.elementi
        self.assertEqual([e.id_posizione for e in elementi], [1, 2])
        self.assertEqual(
            [e.chiave_univoca for e in elementi[0].candidati],
            [e1.chiave_univoca, e3.chiave_univoca, e4.chiave_univoca],
        )
        self.assertEqual(
            [e.chiave_univoca for e in elementi[1].candidati],
            [e2.chiave_univoca],
        )

    def test_sposta_alternativa_tra_posizioni(self) -> None:
        e1, e2, e3 = self.esercizi[:3]
        self.tab._ricevi_nuova_posizione(self._dati(e1))
        self.tab._ricevi_nuova_posizione(self._dati(e2))
        self.tab._ricevi_alternativa(self._dati(e3), 1)

        self.tab._ricevi_alternativa(self._dati_da(1, 1), 2)
        elementi = self.tab.compositore.elementi
        self.assertEqual(
            [e.chiave_univoca for e in elementi[0].candidati],
            [e1.chiave_univoca],
        )
        self.assertEqual(
            [e.chiave_univoca for e in elementi[1].candidati],
            [e2.chiave_univoca, e3.chiave_univoca],
        )

    def test_eliminazione_dell_ultima_alternativa_rimuove_posizione(self) -> None:
        e1, e2 = self.esercizi[:2]
        self.tab._ricevi_nuova_posizione(self._dati(e1))
        self.tab._ricevi_nuova_posizione(self._dati(e2))
        self.tab._ricevi_eliminazione(1, 0)
        elementi = self.tab.compositore.elementi
        self.assertEqual(len(elementi), 1)
        self.assertEqual(elementi[0].id_posizione, 1)
        self.assertEqual(elementi[0].candidati[0].chiave_univoca, e2.chiave_univoca)

    def test_alternativa_trasferita_nel_vuoto_fonda_nuova_posizione(self) -> None:
        e1, e2, e3 = self.esercizi[:3]
        self.tab._ricevi_nuova_posizione(self._dati(e1))
        self.tab._ricevi_nuova_posizione(self._dati(e2))
        self.tab._ricevi_alternativa(self._dati(e3), 1)
        self.tab._ricevi_nuova_posizione(self._dati_da(1, 1))
        elementi = self.tab.compositore.elementi
        self.assertEqual(
            [e.chiave_univoca for e in elementi[0].candidati],
            [e1.chiave_univoca],
        )
        self.assertEqual(
            [e.chiave_univoca for e in elementi[1].candidati],
            [e2.chiave_univoca],
        )
        self.assertEqual(
            [e.chiave_univoca for e in elementi[2].candidati],
            [e3.chiave_univoca],
        )

    def test_duplicato_non_aggiunto(self) -> None:
        e1 = self.esercizi[0]
        self.tab._ricevi_nuova_posizione(self._dati(e1))
        self.tab._ricevi_alternativa(self._dati(e1), 1)
        self.assertEqual(len(self.tab.compositore.elementi[0].candidati), 1)

    def test_spostamento_seleziona_la_posizione_spostata(self) -> None:
        e1, e2 = self.esercizi[:2]
        self.tab._ricevi_nuova_posizione(self._dati(e1))
        self.tab._ricevi_nuova_posizione(self._dati(e2))
        self.tab.move_position(1, 1)
        self.assertEqual(
            self.tab.compositore.elementi[1].candidati[0].chiave_univoca,
            e1.chiave_univoca,
        )
        self.assertEqual(self.tab.ultimo_refresh, 2)


if __name__ == "__main__":
    unittest.main()
