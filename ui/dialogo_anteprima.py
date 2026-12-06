"""Finestra modale di anteprima con la sidebar dei parametri.

La finestra è condivisa dalle tre pagine principali:

- «Genera verifiche» (``ui.main_window.GenerateTab``);
- «Verifiche per livelli» (``ui.main_window.LevelsTab``);
- «Raccolte Esercizi PDF» (``ui.esercizi_pdf_tab.EserciziPdfTab``).

Il layout è a due colonne: a sinistra l'anteprima A4 reale (``QWebEngineView``),
a destra tutti i controlli di configurazione. Le pagine principali mantengono
solo la composizione e il pulsante blu che apre questa finestra.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from Impaginazione.opzioni_anteprima import ETICHETTE_IMPAGINAZIONE
from services.generazione import conta_alunni_facilitati
from ui.widgets import NamesSelector, NamesSelectorGenera


class DialogoAnteprima(QDialog):
    """Anteprima A4 a sinistra e parametri di generazione a destra.

    La finestra non genera nulla da sola: emette ``anteprimaRichiesta`` quando
    un parametro cambia (con un breve debounce) e ``confermaRichiesta`` quando
    l'utente preme il pulsante di stampa. La pagina chiamante collega i due
    segnali ai propri metodi, riusando i motori esistenti.
    """

    anteprimaRichiesta = Signal()
    confermaRichiesta = Signal()

    def __init__(
        self,
        parent: QWidget,
        services,
        modalita: str = "verifica",
        tipo_nomi: str = "genera",
    ) -> None:
        super().__init__(parent)
        self.services = services
        self.modalita = "esercizi" if modalita == "esercizi" else "verifica"
        self._vista: QWebEngineView | None = None
        self._segnaposto: QLabel | None = None

        self.setWindowTitle("Anteprima e parametri")
        self.setModal(True)
        self.resize(1280, 860)
        self.setMinimumSize(980, 640)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self.anteprimaRichiesta.emit)

        radice = QVBoxLayout(self)
        radice.setContentsMargins(10, 10, 10, 10)
        radice.setSpacing(8)

        corpo = QHBoxLayout()
        corpo.setSpacing(8)
        self._costruisci_anteprima(corpo)
        self._costruisci_sidebar(corpo)
        radice.addLayout(corpo, 1)
        self._costruisci_azioni(radice)

        # I selettori dei nominativi sono gli stessi widget usati dalle pagine:
        # la logica esistente continua a leggerli tramite i riferimenti.
        if self.modalita == "verifica":
            self.names = (
                NamesSelectorGenera(services, self)
                if tipo_nomi == "genera"
                else NamesSelector(services, self)
            )
            self.gruppo_alunni.layout().addWidget(self.names)
            self.names.modalitaChanged.connect(self._parametro_cambiato)
            self.names.classeChanged.connect(self._parametro_cambiato)
            self.names.modalitaChanged.connect(self._sincronizza_conteggi)
            self.names.classeChanged.connect(self._sincronizza_conteggi)
        else:
            self.names = None

        self._collega_parametri()
        self._sincronizza_conteggi()

    # ------------------------------------------------------------------
    # Costruzione dell'interfaccia
    # ------------------------------------------------------------------
    def _costruisci_anteprima(self, corpo: QHBoxLayout) -> None:
        contenitore = QWidget(self)
        contenitore.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._layout_anteprima = QVBoxLayout(contenitore)
        self._layout_anteprima.setContentsMargins(0, 0, 0, 0)
        self._segnaposto = QLabel(
            "L'anteprima A4 verrà mostrata qui.", contenitore
        )
        self._segnaposto.setAlignment(Qt.AlignCenter)
        self._segnaposto.setWordWrap(True)
        self._layout_anteprima.addWidget(self._segnaposto, 1)
        self._contenitore_anteprima = contenitore
        corpo.addWidget(contenitore, 1)

    def _costruisci_sidebar(self, corpo: QHBoxLayout) -> None:
        barra = QScrollArea(self)
        barra.setWidgetResizable(True)
        barra.setMinimumWidth(320)
        barra.setMaximumWidth(430)
        contenuto = QWidget(barra)
        self._layout_sidebar = QVBoxLayout(contenuto)
        self._layout_sidebar.setContentsMargins(0, 0, 0, 0)
        self._layout_sidebar.setSpacing(8)

        self._costruisci_identificazione()
        self._costruisci_tipografia()
        self._costruisci_impaginazione()
        self._costruisci_alunni()
        self._layout_sidebar.addStretch(1)

        barra.setWidget(contenuto)
        corpo.addWidget(barra, 0)

    def _costruisci_identificazione(self) -> None:
        gruppo = QGroupBox("Identificazione e quantità", self)
        form = QFormLayout(gruppo)
        self.nome_file = QLineEdit("verifica", gruppo)
        form.addRow("Nome file", self.nome_file)

        self.versions = QSpinBox(gruppo)
        self.versions.setRange(0, 1000)
        self.versions.setValue(28)
        self.semplificate = QSpinBox(gruppo)
        self.semplificate.setRange(0, 1000)
        self.semplificate.setValue(0)

        self.conteggio_classe: QLabel | None = None
        if self.modalita == "verifica":
            form.addRow("N. verifiche", self.versions)
            form.addRow("N. semplificate", self.semplificate)
            self.conteggio_classe = QLabel("Inserimento manuale", gruppo)
            self.conteggio_classe.setWordWrap(True)
            form.addRow(self.conteggio_classe)

        self._layout_sidebar.addWidget(gruppo)

    def _costruisci_tipografia(self) -> None:
        gruppo = QGroupBox("Tipografia e formato", self)
        form = QFormLayout(gruppo)
        self.font_size = QSpinBox(gruppo)
        self.font_size.setRange(8, 72)
        self.font_size.setValue(20)
        form.addRow("Dimensione font", self.font_size)

        self.format = QComboBox(gruppo)
        self.format.addItems(["A4", "Letter", "Legal"])
        form.addRow("Formato pagina", self.format)

        self.font_family = QComboBox(gruppo)
        self.font_family.addItems(
            ["Segoe UI", "Arial", "Times New Roman", "Calibri"]
        )
        form.addRow("Tipo font", self.font_family)

        self.shuffle = QCheckBox("Mescola esercizi", gruppo)
        if self.modalita == "esercizi":
            self.shuffle.hide()
        form.addRow(self.shuffle)
        self._layout_sidebar.addWidget(gruppo)

    def _costruisci_impaginazione(self) -> None:
        gruppo = QGroupBox("Tipo impaginazione", self)
        disposizione = QVBoxLayout(gruppo)
        self._gruppo_impaginazione = QButtonGroup(self)
        self.radio_normale = QRadioButton(
            ETICHETTE_IMPAGINAZIONE["normale"], gruppo
        )
        self.radio_centrata = QRadioButton(
            ETICHETTE_IMPAGINAZIONE["centrata"], gruppo
        )
        self.radio_ottimizzata = QRadioButton(
            ETICHETTE_IMPAGINAZIONE["ottimizzata"], gruppo
        )
        self.radio_normale.setChecked(True)
        for radio in (
            self.radio_normale,
            self.radio_centrata,
            self.radio_ottimizzata,
        ):
            self._gruppo_impaginazione.addButton(radio)
            disposizione.addWidget(radio)
        self._layout_sidebar.addWidget(gruppo)

    def _costruisci_alunni(self) -> None:
        self.gruppo_alunni = QGroupBox("Alunni e classe", self)
        QVBoxLayout(self.gruppo_alunni)
        self.gruppo_alunni.setVisible(self.modalita == "verifica")
        self._layout_sidebar.addWidget(self.gruppo_alunni)

    def _costruisci_azioni(self, radice: QVBoxLayout) -> None:
        riga = QHBoxLayout()
        riga.addStretch(1)
        self.annulla = QPushButton("✕ Annulla", self)
        self.annulla.setProperty("danger", True)
        self.conferma = QPushButton(
            "🖨️ CONFERMA E GENERA PDF FINALE", self
        )
        self.conferma.setProperty("primary", True)
        riga.addWidget(self.annulla)
        riga.addWidget(self.conferma)
        radice.addLayout(riga)
        self.annulla.clicked.connect(self.reject)
        self.conferma.clicked.connect(self.confermaRichiesta.emit)

    # ------------------------------------------------------------------
    # Parametri e anteprima
    # ------------------------------------------------------------------
    def _collega_parametri(self) -> None:
        self.nome_file.textChanged.connect(self._parametro_cambiato)
        for spin in (self.versions, self.semplificate, self.font_size):
            spin.valueChanged.connect(self._parametro_cambiato)
        for combo in (self.format, self.font_family):
            combo.currentTextChanged.connect(self._parametro_cambiato)
        self.shuffle.toggled.connect(self._parametro_cambiato)
        for radio in (
            self.radio_normale,
            self.radio_centrata,
            self.radio_ottimizzata,
        ):
            radio.toggled.connect(self._parametro_cambiato)

    def _parametro_cambiato(self, *_args) -> None:
        self._timer.start()

    def _sincronizza_conteggi(self, *_args) -> None:
        """In modalità classe i conteggi sono automatici e non modificabili."""
        if self.conteggio_classe is None or self.names is None:
            return
        if self.names.modalita() == "classe":
            alunni = self.names.alunni()
            self.versions.setValue(len(alunni))
            self.semplificate.setValue(
                conta_alunni_facilitati(alunni, self.services)
            )
            self.versions.setEnabled(False)
            self.semplificate.setEnabled(False)
            self.conteggio_classe.setText(
                f"Automatico dalla classe: {len(alunni)} alunni, "
                f"{self.semplificate.value()} verifiche semplificate"
            )
        else:
            self.versions.setEnabled(True)
            self.semplificate.setEnabled(True)
            self.conteggio_classe.setText("Inserimento manuale")

    def tipo_impaginazione(self) -> str:
        if self.radio_ottimizzata.isChecked():
            return "ottimizzata"
        if self.radio_centrata.isChecked():
            return "centrata"
        return "normale"

    def imposta_tipo_impaginazione(self, tipo: str) -> None:
        valore = str(tipo or "normale").strip().lower()
        radio = {
            "centrata": self.radio_centrata,
            "ottimizzata": self.radio_ottimizzata,
        }.get(valore, self.radio_normale)
        radio.setChecked(True)

    def _assicura_vista(self) -> None:
        if self._vista is not None:
            return
        if self._segnaposto is not None:
            self._segnaposto.hide()
        self._vista = QWebEngineView(self._contenitore_anteprima)
        self._layout_anteprima.addWidget(self._vista, 1)

    def imposta_anteprima(self, codice_html: str) -> None:
        self._assicura_vista()
        if self._vista is not None:
            self._vista.setHtml(codice_html or "")

    def apri(self) -> int:
        """Mostra la finestra: l'anteprima viene richiesta all'apertura."""
        self._assicura_vista()
        self._sincronizza_conteggi()
        self._timer.start(0)
        return self.exec()


__all__ = ["DialogoAnteprima"]
