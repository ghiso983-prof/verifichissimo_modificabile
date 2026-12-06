"""Test: aggiunta di esercizi a una libreria ``.vlib`` esistente.

Verifica che il blocco ``ESERCIZIO ... FINE ESERCIZIO`` venga inserito
PRIMA di ``FINE LIBRERIA`` (mai in coda, dove il parser lo ignorerebbe),
che i ``METODI ESTERNI`` richiesti vengano integrati nell'intestazione e
che DOPO il caricamento con ``carica_libreria_vlib`` entrambi gli esercizi
restino eseguibili (2/2 PASS).

Eseguire con::

    python -B tests/test_aggiungi_a_libreria.py
"""

from __future__ import annotations

import os
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from Configurazione.librerie_vlib import carica_libreria_vlib  # noqa: E402
from metodi.calcoli import numero  # noqa: E402
from studio_espressioni import NodoTermine, PannelloLibrerieVlibWidget  # noqa: E402


def _foglia(valore: int, profondita: int, genitore: NodoTermine) -> NodoTermine:
    return NodoTermine(
        profondita=profondita,
        valore=Fraction(valore, 1),
        nodo_base=numero(Fraction(valore, 1)),
        genitore=genitore,
    )


def costruisci_albero() -> NodoTermine:
    """Albero semplice: radice con due gruppi espansi (3 e 2 termini)."""
    radice = NodoTermine(
        profondita=1,
        valore=Fraction(9, 1),
        nodo_base=numero(9),
        parametri={"n_termini": 2, "n_prodotti": 0, "num_max": 9, "applica_shuffle": True},
        racchiudi_parentesi=False,
    )
    nodo_a = NodoTermine(
        profondita=2,
        valore=Fraction(5, 1),
        nodo_base=numero(5),
        parametri={"n_termini": 3, "n_prodotti": 0, "num_max": 9, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=radice,
    )
    nodo_a.espansione = [
        _foglia(2, 3, nodo_a),
        _foglia(-1, 3, nodo_a),
        _foglia(3, 3, nodo_a),
    ]
    nodo_b = NodoTermine(
        profondita=2,
        valore=Fraction(4, 1),
        nodo_base=numero(4),
        parametri={"n_termini": 2, "n_prodotti": 0, "num_max": 9, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=radice,
    )
    nodo_b.espansione = [
        _foglia(1, 3, nodo_b),
        _foglia(2, 3, nodo_b),
    ]
    radice.espansione = [nodo_a, nodo_b]
    return radice


class _QMessageBoxStub:
    """Sostituisce i dialoghi modali: registra i messaggi invece di bloccarsi."""

    def __enter__(self) -> "_QMessageBoxStub":
        self._orig = (QMessageBox.information, QMessageBox.critical, QMessageBox.warning)
        self.informazioni: list = []
        self.errori: list = []
        self.avvisi: list = []

        def _info(*args, **_kwargs):
            self.informazioni.append(args[1:3])
            return QMessageBox.Ok

        def _crit(*args, **_kwargs):
            self.errori.append(args[1:3])
            return QMessageBox.Ok

        def _warn(*args, **_kwargs):
            self.avvisi.append(args[1:3])
            return QMessageBox.Ok

        QMessageBox.information = staticmethod(_info)  # type: ignore[assignment]
        QMessageBox.critical = staticmethod(_crit)  # type: ignore[assignment]
        QMessageBox.warning = staticmethod(_warn)  # type: ignore[assignment]
        return self

    def __exit__(self, *_exc) -> bool:
        QMessageBox.information, QMessageBox.critical, QMessageBox.warning = self._orig
        return False


def test_aggiungi_a_libreria_esistente() -> None:
    radice = costruisci_albero()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        pannello = PannelloLibrerieVlibWidget(tmp_dir, studio_radice=radice)
        pannello.imposta_tipo_corrente("interi")

        with _QMessageBoxStub() as stub:
            # 1) Primo esercizio su una libreria nuova.
            pannello.edit_nome_es.setText("Primo esercizio")
            pannello.edit_desc_es.setText("Primo esercizio salvato su libreria nuova.")
            pannello.edit_nuova_lib_id.setText("libreria_collaudo")
            pannello.edit_nuova_lib_nome.setText("Libreria Collaudo")
            pannello.combo_azione.setCurrentIndex(0)
            pannello._aggiungi_in_memoria()
            assert len(pannello.esercizi_memoria) == 1
            pannello._salva_modifiche()

            percorso_vlib = tmp_dir / "libreria_collaudo.vlib"
            assert percorso_vlib.is_file(), "File .vlib non creato dal primo salvataggio"

            # Simula una libreria "vecchia": rimuove due METODI ESTERNI usati
            # dal generatore, per verificare l'integrazione automatica.
            testo_iniziale = percorso_vlib.read_text(encoding="utf-8")
            for dichiarazione in (
                "METODO genera_espressione_da_struttura DA metodi.generazione\n",
                "METODO solutore_svolgimento DA metodi.svolgimento\n",
            ):
                assert dichiarazione in testo_iniziale
                testo_iniziale = testo_iniziale.replace(dichiarazione, "", 1)
            percorso_vlib.write_text(testo_iniziale, encoding="utf-8")

            # 2) Secondo esercizio: "Aggiungi a libreria esistente".
            indice_lib = pannello.combo_lib_esistente.findData(str(percorso_vlib))
            assert indice_lib >= 0, "Libreria appena creata assente dal combo"
            pannello.combo_lib_esistente.setCurrentIndex(indice_lib)
            pannello.combo_azione.setCurrentIndex(1)
            pannello.edit_nome_es.setText("Secondo esercizio")
            pannello.edit_desc_es.setText("Secondo esercizio aggiunto alla libreria esistente.")
            pannello._aggiungi_in_memoria()
            assert len(pannello.esercizi_memoria) == 1
            pannello._salva_modifiche()

        assert not stub.errori, f"Errori mostrati durante il salvataggio: {stub.errori}"

        testo_finale = percorso_vlib.read_text(encoding="utf-8")

        # Nessun esercizio deve trovarsi DOPO FINE LIBRERIA (zona ignorata dal parser).
        posizione_fine = testo_finale.rfind("FINE LIBRERIA")
        assert posizione_fine >= 0, "Manca FINE LIBRERIA nel file finale"
        coda = testo_finale[posizione_fine:]
        assert "ESERCIZIO" not in coda, "Esercizio inserito DOPO FINE LIBRERIA (ignorato dal parser)"
        assert "ESERCIZIO Primo esercizio" in testo_finale[:posizione_fine]
        assert "ESERCIZIO Secondo esercizio" in testo_finale[:posizione_fine]
        assert testo_finale.count("FINE LIBRERIA") == 1

        # I METODI ESTERNI mancanti sono stati reintegrati nell'intestazione.
        for dichiarazione in (
            "METODO genera_espressione_da_struttura DA metodi.generazione\n",
            "METODO solutore_svolgimento DA metodi.svolgimento\n",
        ):
            assert dichiarazione in testo_finale, f"METODO ESTERNO non integrato: {dichiarazione!r}"

        # Caricamento reale: entrambi gli esercizi devono essere eseguibili (2/2).
        info = carica_libreria_vlib("Matematica", percorso_vlib, None, radici=(tmp_dir,))
        funzioni = [es.funzione for lista in info.livelli.values() for es in lista]
        assert len(funzioni) == 2, f"Attesi 2 esercizi caricati, trovati {len(funzioni)}"
        for indice, funzione in enumerate(funzioni, start=1):
            testo_es, soluzione, risultato = funzione()
            assert testo_es and soluzione and risultato, f"Esercizio {indice} non eseguibile"

    print("PASS 2/2 esercizi eseguibili dopo l'aggiunta a libreria esistente")


if __name__ == "__main__":
    test_aggiungi_a_libreria_esistente()
