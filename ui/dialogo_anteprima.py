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
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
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

from Impaginazione.opzioni_anteprima import (
    ETICHETTE_IMPAGINAZIONE,
    FONT_SIZE_PREDEFINITO,
    MARGINE_STAMPA_PX,
    normalizza_tipo,
    dimensioni_pagina,
    altezza_utile_pagina,
)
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
        self._adatta_alla_schermo()

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        # Breve debounce: l'anteprima si aggiorna quasi istantaneamente anche
        # quando un solo cambio di controllo emette più segnali.
        self._timer.setInterval(120)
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
            # Ogni cambio di Nominativi / Classe / Assegnazione rigenera
            # subito l'anteprima, prima di leggere i conteggi aggiornati.
            self.names.modalitaChanged.connect(self._rigenera_anteprima)
            self.names.classeChanged.connect(self._rigenera_anteprima)
            self.names.sorgente.currentIndexChanged.connect(
                self._rigenera_anteprima
            )
            self.names.classe.currentIndexChanged.connect(
                self._rigenera_anteprima
            )
            self.names.assegnazione.currentIndexChanged.connect(
                self._rigenera_anteprima
            )
            self.names.modalitaChanged.connect(self._sincronizza_conteggi)
            self.names.classeChanged.connect(self._sincronizza_conteggi)
        else:
            self.names = None

        self._collega_parametri()
        self._sincronizza_conteggi()

    # ------------------------------------------------------------------
    # Dimensionamento della finestra
    # ------------------------------------------------------------------
    def _adatta_alla_schermo(self) -> None:
        """Dimensiona la modale all'85% dello schermo disponibile."""
        schermo = QApplication.primaryScreen()
        if schermo is None:
            self.resize(1280, 860)
            self.setMinimumSize(900, 560)
            return
        area = schermo.availableGeometry()
        larghezza = max(640, int(area.width() * 0.85))
        altezza = max(480, int(area.height() * 0.85))
        self.resize(larghezza, altezza)
        self.setMinimumSize(min(900, larghezza), min(560, altezza))

    def _campo(
        self, etichetta: str, widget: QWidget, genitore: QWidget
    ) -> QWidget:
        """Etichetta sopra il controllo, per compattare la sidebar."""
        contenitore = QWidget(genitore)
        disposizione = QVBoxLayout(contenitore)
        disposizione.setContentsMargins(0, 0, 0, 0)
        disposizione.setSpacing(2)
        disposizione.addWidget(QLabel(etichetta, contenitore))
        widget.setParent(contenitore)
        disposizione.addWidget(widget)
        return contenitore

    # ------------------------------------------------------------------
    # Costruzione dell'interfaccia a due colonne
    # ------------------------------------------------------------------
    def _costruisci_anteprima(self, corpo: QHBoxLayout) -> None:
        """Vista anteprima A4 a sinistra (~65-70% della larghezza)."""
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
        corpo.addWidget(contenitore, 1)  # quota 1 = spazio espandibile

    def _costruisci_sidebar(self, corpo: QHBoxLayout) -> None:
        """Sidebar parametri a destra (~30-35% della larghezza)."""
        barra = QScrollArea(self)
        barra.setWidgetResizable(True)
        barra.setMinimumWidth(300)
        barra.setMaximumWidth(400)
        contenuto = QWidget(barra)
        self._layout_sidebar = QVBoxLayout(contenuto)
        self._layout_sidebar.setContentsMargins(0, 0, 0, 0)
        self._layout_sidebar.setSpacing(6)

        self._costruisci_identificazione()
        self._costruisci_tipografia()
        self._costruisci_minima_spaziatura()
        self._costruisci_impaginazione()
        self._costruisci_alunni()
        self._layout_sidebar.addStretch(1)

        barra.setWidget(contenuto)
        corpo.addWidget(barra, 0)  # quota 0 = larghezza fissa

    def _costruisci_identificazione(self) -> None:
        titolo = (
            "File PDF"
            if self.modalita == "esercizi"
            else "Identificazione e quantità"
        )
        gruppo = QGroupBox(titolo, self)
        disposizione = QVBoxLayout(gruppo)
        self.nome_file = QLineEdit("verifica", gruppo)
        disposizione.addWidget(
            self._campo("Nome file PDF", self.nome_file, gruppo)
        )

        self.conteggio_classe: QLabel | None = None
        if self.modalita == "verifica":
            self.versions = QSpinBox(gruppo)
            self.versions.setRange(0, 1000)
            self.versions.setValue(28)
            self.semplificate = QSpinBox(gruppo)
            self.semplificate.setRange(0, 1000)
            self.semplificate.setValue(0)
            riga = QHBoxLayout()
            riga.addWidget(self._campo("N. verifiche", self.versions, gruppo))
            riga.addWidget(
                self._campo("N. semplificate", self.semplificate, gruppo)
            )
            disposizione.addLayout(riga)
            self.conteggio_classe = QLabel("Inserimento manuale", gruppo)
            self.conteggio_classe.setWordWrap(True)
            disposizione.addWidget(self.conteggio_classe)
        else:
            # Le batterie non hanno conteggi: nessun input numerico ambiguo
            # sopra il nome del PDF.
            self.versions = None
            self.semplificate = None

        self._layout_sidebar.addWidget(gruppo)

    def _costruisci_tipografia(self) -> None:
        gruppo = QGroupBox("Tipografia e formato", self)
        disposizione = QVBoxLayout(gruppo)
        self.font_size = QSpinBox(gruppo)
        self.font_size.setRange(8, 72)
        self.font_size.setValue(FONT_SIZE_PREDEFINITO)
        self.format = QComboBox(gruppo)
        self.format.addItems(["A4", "A3", "Letter", "Legal"])

        riga = QHBoxLayout()
        riga.addWidget(self._campo("Dimensione font", self.font_size, gruppo))
        riga.addWidget(self._campo("Formato pagina", self.format, gruppo))
        disposizione.addLayout(riga)

        self.font_family = QComboBox(gruppo)
        self.font_family.addItems(
            ["Segoe UI", "Arial", "Times New Roman", "Calibri"]
        )
        disposizione.addWidget(
            self._campo("Tipo font", self.font_family, gruppo)
        )

        self.shuffle = QCheckBox("Mescola esercizi", gruppo)
        if self.modalita == "esercizi":
            self.shuffle.hide()
        disposizione.addWidget(self.shuffle)
        self._layout_sidebar.addWidget(gruppo)

    def _costruisci_minima_spaziatura(self) -> None:
        """Selettore: Spaziatura Minima tra Verifiche.

        Default 80px per le verifiche, 20px per le batterie di esercizi.
        """
        gruppo = QGroupBox("Spaziature & Layout", self)
        disposizione = QVBoxLayout(gruppo)

        self.spaziatura_minima = QSpinBox(gruppo)
        self.spaziatura_minima.setRange(10, 200)
        self.spaziatura_minima.setValue(
            80 if self.modalita == "verifica" else 20
        )
        self.spaziatura_minima.setSuffix(" px")
        disposizione.addWidget(
            self._campo(
                "Spaziatura minima tra verifiche:", self.spaziatura_minima, gruppo
            )
        )
        # Descrizione breve
        info = QLabel(
            "Lo spazio bianco residuo in fondo alla pagina viene distribuito "
            "aggiungendo distanza tra le verifiche, ma non scenderà mai sotto "
            f"il valore selezionato (attualmente {self.spaziatura_minima.value()} px).",
            gruppo,
        )
        info.setWordWrap(True)
        info.setStyleSheet("font-size: 9pt; color: #666; margin-top: 4px;")
        disposizione.addWidget(info)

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
        self.radio_centrata.setObjectName("radio_centrata")
        self.radio_centrata.setObjectName("radio_centrata")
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
        self.gruppo_impaginazione = gruppo
        # Le batterie di esercizi usano sempre l'impaginazione normale:
        # la scelta non viene mostrata nella loro sidebar.
        gruppo.setVisible(self.modalita != "esercizi")
        self._layout_sidebar.addWidget(gruppo)

    def _costruisci_alunni(self) -> None:
        self.gruppo_alunni = QGroupBox("Alunni e classe", self)
        QVBoxLayout(self.gruppo_alunni)
        self.gruppo_alunni.setVisible(self.modalita == "verifica")
        self._layout_sidebar.addWidget(self.gruppo_alunni)

    def _costruisci_azioni(self, radice: QVBoxLayout) -> None:
        """Riga azioni finali in basso: Annulla / Conferma."""
        contenitore = QWidget(self)
        riga = QHBoxLayout(contenitore)
        riga.setContentsMargins(0, 6, 0, 0)
        riga.addStretch(1)
        self.annulla = QPushButton("✕ Annulla", contenitore)
        self.annulla.setProperty("danger", True)
        self.conferma = QPushButton(
            "🖨️ CONFERMA E GENERA PDF FINALE", contenitore
        )
        self.conferma.setProperty("primary", True)
        riga.addWidget(self.annulla)
        riga.addWidget(self.conferma)
        radice.addWidget(contenitore)
        self.annulla.clicked.connect(self.reject)
        self.conferma.clicked.connect(self.confermaRichiesta.emit)

    # ------------------------------------------------------------------
    # Collegamento dei segnali dei parametri
    # ------------------------------------------------------------------
    def _collega_parametri(self) -> None:
        self.nome_file.textChanged.connect(self._rigenera_anteprima)
        if self.font_size is not None:
            self.font_size.valueChanged.connect(self._rigenera_anteprima)
        if self.format is not None:
            self.format.currentIndexChanged.connect(self._rigenera_anteprima)
        if self.font_family is not None:
            self.font_family.currentIndexChanged.connect(self._rigenera_anteprima)
        if self.shuffle is not None:
            self.shuffle.stateChanged.connect(self._rigenera_anteprima)
        for radio in (
            self.radio_normale,
            self.radio_centrata,
            self.radio_ottimizzata,
        ):
            if radio.isEnabled():
                radio.toggled.connect(self._rigenera_anteprima)
        if self.spaziatura_minima is not None:
            self.spaziatura_minima.valueChanged.connect(
                self._rigenera_anteprima
            )

    def _rigenera_anteprima(self, *_args) -> None:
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
        if self.modalita == "esercizi":
            return "normale"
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