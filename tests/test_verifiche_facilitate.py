"""Test della personalizzazione fine delle verifiche facilitate."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QWidget  # noqa: E402

from Configurazione.compositore import CompositoreVerifiche  # noqa: E402
from Configurazione.modelli import (  # noqa: E402
    AssegnazioneVerifica,
    ConfigurazioneGenerazione,
    PersonalizzazioneVerifica,
    InfoEsercizio,
)
from services.generazione import (  # noqa: E402
    _compositore_con_selezione,
    genera_verifiche_da_assegnazioni,
)
from services.livelli import (  # noqa: E402
    GruppoLivello,
    gruppi_da_elementi,
    pianifica_verifiche_livelli_per_assegnazioni,
)
from ui.facilitation_dialog import PersonalizzazioneVerificheDialog  # noqa: E402

_APP: QApplication | None = None


def app() -> QApplication:
    global _APP
    if _APP is None:
        _APP = QApplication.instance() or QApplication([])
    return _APP


def esercizio(numero: int, libreria: str = "demo") -> InfoEsercizio:
    return InfoEsercizio(
        id_esercizio=f"es{numero}",
        numero=numero,
        livello="livello1",
        etichetta_livello="Livello 1",
        funzione=lambda: ("TESTO", "SOLUZIONE"),
        materia="Matematica",
        libreria=libreria,
        percorso_file=Path(f"{libreria}.vlib"),
        descrizione=f"Descrizione {numero}",
        nome=f"Esempio {numero}",
    )


class TestFiltroAlternative(unittest.TestCase):
    def setUp(self) -> None:
        self.esercizi = [esercizio(n) for n in range(1, 6)]
        self.compositore = CompositoreVerifiche()
        self.compositore.aggiungi_posizione(self.esercizi, 2.0, 2)
        self.ammessi = {
            self.esercizi[0].chiave_univoca,
            self.esercizi[2].chiave_univoca,
            self.esercizi[4].chiave_univoca,
        }
        self.selezione = PersonalizzazioneVerifica(
            posizioni={1}, alternative={1: self.ammessi}
        )

    def test_filtra_solo_le_alternative_scelte(self) -> None:
        filtrato = _compositore_con_selezione(
            self.compositore, self.selezione, 1
        )
        self.assertEqual(
            [e.chiave_univoca for e in filtrato.elementi[0].candidati],
            [e.chiave_univoca for e in (self.esercizi[0], self.esercizi[2], self.esercizi[4])],
        )
        self.assertEqual(filtrato.elementi[0].id_posizione, 1)
        self.assertEqual(filtrato.elementi[0].numero_estrazioni, 2)
        # L'originale non viene mai mutato.
        self.assertEqual(len(self.compositore.elementi[0].candidati), 5)

    def test_errore_se_restano_meno_esercizi_della_quantita(self) -> None:
        selezione = PersonalizzazioneVerifica(
            posizioni={1},
            alternative={1: {self.esercizi[0].chiave_univoca}},
        )
        with self.assertRaises(ValueError):
            _compositore_con_selezione(self.compositore, selezione, 1)

    def test_quantita_ridotta_solo_nella_copia(self) -> None:
        selezione = PersonalizzazioneVerifica(
            posizioni={1}, quantita={1: 1}
        )
        filtrato = _compositore_con_selezione(
            self.compositore, selezione, 1
        )
        self.assertEqual(filtrato.elementi[0].numero_estrazioni, 1)
        self.assertEqual(self.compositore.elementi[0].numero_estrazioni, 2)
        self.assertEqual(selezione.estrazioni(1, 2), 1)
        # Anche con un valore errato, non si supera la quantità normale.
        self.assertEqual(
            PersonalizzazioneVerifica(
                posizioni={1}, quantita={1: 99}
            ).estrazioni(1, 2),
            2,
        )

    def test_generazione_con_quantita_ridotta(self) -> None:
        assegnazione = AssegnazioneVerifica(
            chiave="alunno-1", numero_verifica=1, semplificata=True
        )
        selezione = PersonalizzazioneVerifica(
            posizioni={1}, quantita={1: 1}
        )
        verifiche = genera_verifiche_da_assegnazioni(
            self.compositore,
            ConfigurazioneGenerazione(numero_versioni=1),
            [assegnazione],
            {assegnazione.chiave_personalizzazione: selezione},
        )
        self.assertEqual(len(verifiche), 1)
        self.assertEqual(len(verifiche[0].esercizi), 1)

    def test_generazione_rispetta_selezione_e_non_ripete(self) -> None:
        assegnazioni = [
            AssegnazioneVerifica(
                chiave=f"alunno-{indice}",
                numero_verifica=indice,
                semplificata=True,
            )
            for indice in range(1, 21)
        ]
        personalizzazioni = {
            assegnazione.chiave_personalizzazione: self.selezione
            for assegnazione in assegnazioni
        }
        cfg = ConfigurazioneGenerazione(numero_versioni=1)
        verifiche = genera_verifiche_da_assegnazioni(
            self.compositore,
            cfg,
            assegnazioni,
            personalizzazioni,
        )
        self.assertEqual(len(verifiche), 20)
        ammessi_id = {
            self.esercizi[0].id_esercizio,
            self.esercizi[2].id_esercizio,
            self.esercizi[4].id_esercizio,
        }
        for verifica in verifiche:
            self.assertEqual(len(verifica.esercizi), 2)
            id_estratti = [dato.id_esercizio for dato in verifica.esercizi]
            self.assertEqual(len(set(id_estratti)), 2)
            self.assertTrue(set(id_estratti) <= ammessi_id)


class TestPianificazioneLivelliFacilitata(unittest.TestCase):
    def test_filtra_le_alternative_prima_del_pescaggio(self) -> None:
        esercizi = [esercizio(n) for n in range(1, 6)]
        gruppo = GruppoLivello(
            materia="Matematica",
            libreria="demo",
            livello="Livello 1",
            esercizi_verdi=tuple(esercizi),
            quantita=2,
        )
        ammessi = {
            esercizi[0].chiave_univoca,
            esercizi[1].chiave_univoca,
            esercizi[2].chiave_univoca,
        }
        piano = pianifica_verifiche_livelli_per_assegnazioni(
            [gruppo],
            [{1}, {1}, {1}],
            seed=7,
            alternative_per_verifica=[{1: ammessi}] * 3,
        )
        combinazioni = []
        for riga in piano:
            scelti = [
                esercizio_scelto
                for _elemento, lista in riga[0]
                for esercizio_scelto in lista
            ]
            self.assertEqual(len(scelti), 2)
            self.assertEqual(len({e.chiave_univoca for e in scelti}), 2)
            self.assertTrue(all(e.chiave_univoca in ammessi for e in scelti))
            combinazioni.append(
                frozenset(e.chiave_univoca for e in scelti)
            )
        # Nessuna combinazione ripetuta tra verifiche diverse.
        self.assertEqual(len(combinazioni), len(set(combinazioni)))

    def test_quantita_ridotta_nella_pianificazione(self) -> None:
        esercizi = [esercizio(n) for n in range(1, 6)]
        gruppo = GruppoLivello(
            materia="Matematica",
            libreria="demo",
            livello="Livello 1",
            esercizi_verdi=tuple(esercizi),
            quantita=2,
        )
        piano = pianifica_verifiche_livelli_per_assegnazioni(
            [gruppo],
            [{1}, {1}, {1}],
            seed=3,
            quantita_per_verifica=[{1: 1}] * 3,
        )
        for riga in piano:
            scelti = [
                esercizio_scelto
                for _elemento, lista in riga[0]
                for esercizio_scelto in lista
            ]
            self.assertEqual(len(scelti), 1)


class TestDialogoPersonalizzazione(unittest.TestCase):
    def setUp(self) -> None:
        app()
        self.genitore = QWidget()
        self.esercizi = [esercizio(n) for n in range(1, 5)]
        self.compositore = CompositoreVerifiche()
        self.compositore.aggiungi_posizione(self.esercizi[:3], 2.0, 2)
        self.compositore.aggiungi_posizione([self.esercizi[3]], 2.0, 1)
        self.assegnazioni = [
            AssegnazioneVerifica(
                chiave="a1", numero_verifica=1, semplificata=True, nome="Anna"
            ),
            AssegnazioneVerifica(
                chiave="a2", numero_verifica=2, semplificata=True, nome="Bruno"
            ),
        ]

    def test_due_alunni_affiancati_e_un_selettore_per_livello(self) -> None:
        dialogo = PersonalizzazioneVerificheDialog(
            self.genitore, self.assegnazioni, self.compositore, contesto="genera"
        )
        self.assertEqual(len(dialogo.sezioni), 2)
        sezione = dialogo.sezioni["a1"]
        # Una sola casella per livello: niente selezione dei singoli esercizi.
        self.assertEqual(len(sezione.findChildren(QCheckBox)), 2)
        posizioni = [
            dialogo.griglia_sezioni.getItemPosition(
                dialogo.griglia_sezioni.indexOf(dialogo.sezioni[chiave])
            )[:2]
            for chiave in ("a1", "a2")
        ]
        self.assertEqual(posizioni, [(0, 0), (0, 1)])
        titolo = sezione.gruppi[1].findChild(
            QLabel, "titoloPosizioneFacilitata"
        )
        self.assertEqual(titolo.text(), "Posizione P1")
        # In «Genera verifiche» non compare il selettore della quantità.
        self.assertIsNone(sezione.gruppi[1].selettore_quantita)

    def test_titolo_livello_nel_contesto_livelli(self) -> None:
        dialogo = PersonalizzazioneVerificheDialog(
            self.genitore, self.assegnazioni, self.compositore, contesto="livelli"
        )
        gruppo = dialogo.sezioni["a1"].gruppi[1]
        titolo = gruppo.findChild(QLabel, "titoloPosizioneFacilitata")
        self.assertEqual(titolo.text(), "Livello P1")
        self.assertIsNotNone(gruppo.selettore_quantita)
        self.assertEqual(gruppo.selettore_quantita.minimum(), 1)
        self.assertEqual(gruppo.selettore_quantita.maximum(), 2)
        self.assertEqual(gruppo.selettore_quantita.value(), 2)

    def test_quantita_ridotta_solo_per_quella_verifica(self) -> None:
        dialogo = PersonalizzazioneVerificheDialog(
            self.genitore, self.assegnazioni, self.compositore, contesto="livelli"
        )
        primo = dialogo.sezioni["a1"].gruppi[1]
        secondo = dialogo.sezioni["a2"].gruppi[1]
        primo.selettore_quantita.setValue(1)
        selezioni = dialogo.personalizzazioni()
        self.assertEqual(selezioni["a1"].quantita, {1: 1})
        self.assertEqual(selezioni["a2"].quantita, {})
        self.assertEqual(secondo.selettore_quantita.value(), 2)
        # Non si può superare la quantità normale del livello.
        primo.selettore_quantita.setValue(99)
        self.assertEqual(primo.selettore_quantita.value(), 2)

    def test_deseleziona_l_intero_livello(self) -> None:
        dialogo = PersonalizzazioneVerificheDialog(
            self.genitore, self.assegnazioni, self.compositore, contesto="genera"
        )
        gruppo = dialogo.sezioni["a1"].gruppi[1]
        self.assertEqual(gruppo.conteggio.text(), "3 esercizi · 2 da estrarre · attivo")
        gruppo.casella.setChecked(False)
        self.assertEqual(gruppo.conteggio.text(), "3 esercizi · 2 da estrarre · escluso")
        selezione = dialogo.personalizzazioni()["a1"]
        self.assertEqual(selezione.posizioni, {2})
        self.assertEqual(selezione.alternative, {})


class TestQuantitaPerVerificaIntegrata(unittest.TestCase):
    def test_la_quantita_del_dialogo_arriva_alla_generazione(self) -> None:
        from ui.main_window import LevelsTab

        esercizi = [esercizio(n) for n in range(1, 6)]
        compositore = CompositoreVerifiche()
        compositore.aggiungi_posizione(esercizi, 2.0, 3)
        assegnazioni = [
            AssegnazioneVerifica(
                chiave=f"alunno-{indice}",
                numero_verifica=indice,
                semplificata=True,
            )
            for indice in range(1, 4)
        ]
        personalizzazioni = {
            assegnazione.chiave_personalizzazione: PersonalizzazioneVerifica(
                posizioni={1}, quantita={1: quantita}
            )
            for assegnazione, quantita in zip(assegnazioni, (1, 2, 2))
        }

        class _TabFinto:
            _selezioni_per_verifica = LevelsTab._selezioni_per_verifica

        selezioni = _TabFinto()._selezioni_per_verifica(
            assegnazioni, personalizzazioni, compositore
        )
        self.assertEqual(
            [selezione.quantita for selezione in selezioni],
            [{1: 1}, {1: 2}, {1: 2}],
        )
        piani = pianifica_verifiche_livelli_per_assegnazioni(
            gruppi_da_elementi(compositore.elementi),
            [{1}, {1}, {1}],
            seed=1,
            quantita_per_verifica=[
                selezione.quantita for selezione in selezioni
            ],
        )
        verifiche = genera_verifiche_da_assegnazioni(
            compositore,
            ConfigurazioneGenerazione(numero_versioni=1),
            assegnazioni,
            personalizzazioni,
            pianificazioni=piani,
        )
        self.assertEqual([len(verifica.esercizi) for verifica in verifiche], [1, 2, 2])


if __name__ == "__main__":
    unittest.main()
