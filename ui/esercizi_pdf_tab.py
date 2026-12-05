"""Pagina «Raccolte Esercizi PDF»: composizione e stampa delle raccolte.

La pagina carica ``ui/forms/ExercisesTab.ui`` e collega elenco esercizi,
quantità e generazione del PDF ai servizi di ``services/esercizi.py``.
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid

from Configurazione.modelli import InfoEsercizio
from Impaginazione.layout_anteprima import genera_anteprima_esercizio
from services.esercizi import (
    RaccoltaPreparata,
    SelezioneEsercizio,
    prepara_raccolta,
)
from services.services import V2Services
from ui.anteprima_hover import crea_anteprima, posiziona_anteprima
from ui.disposizione_finestre import compatta_form
from ui.ui_caricamento import carica_ui, w


class EserciziPdfTab(QWidget):
    """Pagina «Raccolte Esercizi PDF» basata su ExercisesTab.ui."""

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self._selezioni: list[SelezioneEsercizio] = []
        self._raccolta: RaccoltaPreparata | None = None
        self._anteprima_hover: QDialog | None = None
        self._anteprima_view: QWebEngineView | None = None
        self._anteprima_id: str | None = None
        self.ultima_anteprima = ""

        carica_ui(self, "ExercisesTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.exercise_list = w(self, "exercise_list", QListWidget)
        self.description = w(self, "description", QLabel)
        self.composition = w(self, "composition", QListWidget)
        self.name = w(self, "name", QLineEdit)
        self.font_size = w(self, "font_size", QSpinBox)
        self.format = w(self, "format", QComboBox)
        self.font_family = w(self, "font_family", QComboBox)

        if self.materia.count() == 0:
            self.materia.addItems(["Matematica", "Fisica"])
        self.font_size.setRange(8, 72)
        self.font_size.setValue(20)
        self.exercise_list.setToolTip(
            "Doppio clic (o Invio) per aggiungere l'esercizio alla composizione."
        )
        self.composition.setToolTip(
            "Doppio clic su una voce per modificarne la quantità."
        )
        splitter = w(self, "splitter", QSplitter)
        if hasattr(splitter, "imposta_proporzioni"):
            splitter.imposta_proporzioni(40, 60)
        else:
            splitter.setSizes([400, 600])

        self.materia.currentTextChanged.connect(self._carica_librerie)
        self.library.currentTextChanged.connect(self._carica_livelli)
        self.livello.currentIndexChanged.connect(self._carica_esercizi)
        self.exercise_list.itemSelectionChanged.connect(self._aggiorna_descrizione)
        self.exercise_list.itemActivated.connect(self._aggiungi_esercizio)
        self.exercise_list.itemEntered.connect(self._mostra_anteprima)
        self.exercise_list.viewport().setMouseTracking(True)
        self.exercise_list.viewport().installEventFilter(self)
        self.composition.itemActivated.connect(self._modifica_quantita)
        w(self, "svuota", QPushButton).clicked.connect(self._svuota)
        w(self, "genera", QPushButton).clicked.connect(self._genera)

        combo_compatte = (self.format, self.font_family)
        politiche = {combo: combo.sizePolicy() for combo in combo_compatte}
        compatta_form(self)
        for combo, politica in politiche.items():
            combo.setSizePolicy(politica)

        self._carica_librerie()

    # ------------------------------------------------------------------
    # Caricamento librerie / esercizi
    # ------------------------------------------------------------------
    def _carica_librerie(self) -> None:
        materia = self.materia.currentText()
        nomi = [
            lib.nome
            for lib in self.services.gestore.librerie
            if lib.materia == materia
        ]
        self.library.blockSignals(True)
        try:
            self.library.clear()
            self.library.addItems(nomi)
        finally:
            self.library.blockSignals(False)
        self._carica_livelli()

    def _libreria_corrente(self):
        nome = self.library.currentText()
        return next(
            (
                lib
                for lib in self.services.gestore.librerie
                if lib.nome == nome and lib.materia == self.materia.currentText()
            ),
            None,
        )

    def _carica_livelli(self) -> None:
        lib = self._libreria_corrente()
        self.livello.blockSignals(True)
        try:
            self.livello.clear()
            if lib is not None and not lib.errore:
                for chiave, esercizi in lib.livelli.items():
                    etichetta = esercizi[0].etichetta_livello if esercizi else chiave
                    self.livello.addItem(str(etichetta), chiave)
        finally:
            self.livello.blockSignals(False)
        self._carica_esercizi()

    def _carica_esercizi(self) -> None:
        self._chiudi_anteprima_hover()
        self.exercise_list.clear()
        lib = self._libreria_corrente()
        if lib is None:
            self.description.setText("Descrizione: -")
            return
        chiave_livello = self.livello.currentData()
        esercizi = lib.livelli.get(chiave_livello, []) if chiave_livello else []
        for esercizio in esercizi:
            item = QListWidgetItem(esercizio.nome_visualizzato)
            item.setData(Qt.UserRole, esercizio)
            item.setToolTip(esercizio.descrizione)
            self.exercise_list.addItem(item)
        self.description.setText("Descrizione: -")

    def _aggiorna_descrizione(self) -> None:
        items = self.exercise_list.selectedItems()
        if not items:
            self.description.setText("Descrizione: -")
            return
        esercizio = items[0].data(Qt.UserRole)
        if isinstance(esercizio, InfoEsercizio):
            self.description.setText(f"Descrizione: {esercizio.descrizione}")

    # ------------------------------------------------------------------
    # Composizione e quantità
    # ------------------------------------------------------------------
    def _aggiungi_esercizio(self, item: QListWidgetItem) -> None:
        esercizio = item.data(Qt.UserRole)
        if not isinstance(esercizio, InfoEsercizio):
            return
        quantita, conferma = QInputDialog.getInt(
            self,
            "Quantità",
            f"Copie di «{esercizio.nome_visualizzato}»:",
            10,
            1,
            999,
        )
        if not conferma:
            return
        for selezione in self._selezioni:
            if selezione.esercizio.chiave_univoca == esercizio.chiave_univoca:
                selezione.quantita += quantita
                break
        else:
            self._selezioni.append(SelezioneEsercizio(esercizio, quantita))
        self._aggiorna_composizione()

    def _aggiorna_composizione(self) -> None:
        self.composition.clear()
        for indice, selezione in enumerate(self._selezioni):
            item = QListWidgetItem(
                f"{indice + 1}) {selezione.esercizio.nome_visualizzato} "
                f"× {selezione.quantita}"
            )
            item.setData(Qt.UserRole, indice)
            self.composition.addItem(item)

    def _modifica_quantita(self, item: QListWidgetItem) -> None:
        indice = item.data(Qt.UserRole)
        if not isinstance(indice, int) or not 0 <= indice < len(self._selezioni):
            return
        selezione = self._selezioni[indice]
        quantita, conferma = QInputDialog.getInt(
            self,
            "Quantità",
            f"Copie di «{selezione.esercizio.nome_visualizzato}»:",
            selezione.quantita,
            1,
            999,
        )
        if conferma:
            selezione.quantita = quantita
            self._aggiorna_composizione()

    def _svuota(self) -> None:
        self._selezioni.clear()
        self.composition.clear()
        self._raccolta = None

    # ------------------------------------------------------------------
    # Anteprima e generazione PDF
    # ------------------------------------------------------------------
    def _genera(self) -> None:
        if not self._selezioni:
            QMessageBox.information(
                self,
                "Raccolta",
                "Aggiungi almeno un esercizio alla composizione "
                "(doppio clic sull'elenco a sinistra).",
            )
            return
        try:
            raccolta = prepara_raccolta(
                self._selezioni,
                self.font_size.value(),
                self.format.currentText(),
            )
        except Exception as exc:
            QMessageBox.warning(self, "Raccolta", str(exc))
            return
        self._raccolta = raccolta
        if self._mostra_anteprima_raccolta(raccolta):
            self._salva_pdf()

    def _mostra_anteprima_raccolta(self, raccolta: RaccoltaPreparata) -> bool:
        dialogo = QDialog(self)
        dialogo.setWindowTitle("Anteprima raccolta PDF")
        dialogo.resize(900, 700)
        disposizione = QVBoxLayout(dialogo)
        vista = QWebEngineView(dialogo)
        vista.setHtml(raccolta.html)
        disposizione.addWidget(vista, 1)
        riga_pulsanti = QHBoxLayout()
        salva = QPushButton("Salva PDF", dialogo)
        salva.setProperty("primary", True)
        chiudi = QPushButton("Chiudi", dialogo)
        riga_pulsanti.addStretch(1)
        riga_pulsanti.addWidget(salva)
        riga_pulsanti.addWidget(chiudi)
        disposizione.addLayout(riga_pulsanti)
        salva.clicked.connect(dialogo.accept)
        chiudi.clicked.connect(dialogo.reject)
        return dialogo.exec() == QDialog.Accepted

    def _salva_pdf(self) -> None:
        if self._raccolta is None:
            return
        nome_file = f"{(self.name.text().strip() or 'esercizi')}.pdf"
        try:
            percorso = self.services.genera_raccolta_pdf(
                self._raccolta, nome_file=nome_file
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Raccolta PDF",
                f"Errore nella stampa del PDF:\n{exc}",
            )
            return
        QMessageBox.information(
            self, "Raccolta PDF", f"PDF creato:\n{percorso}"
        )

    # ------------------------------------------------------------------
    # Anteprima flottante dell'esercizio
    # ------------------------------------------------------------------
    def _mostra_anteprima(self, item: QListWidgetItem) -> None:
        esercizio = item.data(Qt.UserRole)
        if not isinstance(esercizio, InfoEsercizio):
            return
        identificativo = esercizio.chiave_univoca
        if (
            self._anteprima_hover is not None
            and self._anteprima_id == identificativo
            and self._anteprima_hover.isVisible()
        ):
            return
        self.ultima_anteprima = genera_anteprima_esercizio(
            esercizio,
            2.0,
            self.font_size.value(),
            mostra_punteggio=False,
        )
        if (
            self._anteprima_hover is None
            or self._anteprima_view is None
            or not isValid(self._anteprima_hover)
        ):
            self._anteprima_hover, self._anteprima_view = crea_anteprima(self)
            self._anteprima_id = None
        if self._anteprima_id != identificativo:
            self._anteprima_view.setHtml(self.ultima_anteprima)
            self._anteprima_id = identificativo
        posiziona_anteprima(self._anteprima_hover, self.exercise_list)
        self._anteprima_hover.show()

    def _chiudi_anteprima_hover(self) -> None:
        # Compatibilità con MainWindow: la finestra è unica e riutilizzabile,
        # nasconderla evita di distruggere la QWebEngineView durante gli eventi.
        if self._anteprima_hover is not None:
            try:
                self._anteprima_hover.hide()
            except RuntimeError:
                self._anteprima_hover = None
                self._anteprima_view = None
        self._anteprima_id = None

    def eventFilter(self, oggetto, evento) -> bool:  # noqa: N802
        exercise_list = getattr(self, "exercise_list", None)
        if exercise_list is None or not isValid(exercise_list):
            return False
        if oggetto is exercise_list.viewport() and evento.type() == QEvent.Leave:
            self._chiudi_anteprima_hover()
        return super().eventFilter(oggetto, evento)

    def hideEvent(self, evento) -> None:  # noqa: N802
        self._chiudi_anteprima_hover()
        super().hideEvent(evento)


__all__ = ["EserciziPdfTab"]
