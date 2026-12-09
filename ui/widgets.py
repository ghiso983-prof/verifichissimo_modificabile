from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QEvent,
    QLineF,
    QMimeData,
    QPoint,
    QRect,
    QRectF,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QDrag,
    QFontMetrics,
    QIcon,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from Configurazione.modelli import ElementoComposizione, InfoEsercizio
from core.paths import OUTPUT
from services.services import V2Services
from ui.ui_caricamento import carica_ui, w


def _pittore_icona(taglia: int) -> tuple[QPixmap, QPainter]:
    """Base comune delle icone vettoriali disegnate a runtime."""
    pixmap = QPixmap(taglia, taglia)
    pixmap.fill(Qt.transparent)
    pittore = QPainter(pixmap)
    pittore.setRenderHint(QPainter.Antialiasing)
    penna = QPen(QApplication.palette().color(QPalette.WindowText))
    penna.setWidthF(1.5)
    pittore.setPen(penna)
    pittore.setBrush(Qt.NoBrush)
    return pixmap, pittore


def _icona_occhio(taglia: int = 20) -> QIcon:
    """Icona a occhio: evoca l'anteprima del contenuto."""
    pixmap, pittore = _pittore_icona(taglia)
    colore = QApplication.palette().color(QPalette.WindowText)
    centro = taglia / 2
    percorso = QPainterPath()
    percorso.moveTo(2.5, centro)
    percorso.cubicTo(
        taglia * 0.25, 3.0, taglia * 0.75, 3.0, taglia - 2.5, centro
    )
    percorso.cubicTo(
        taglia * 0.75, taglia - 3.0, taglia * 0.25, taglia - 3.0, 2.5, centro
    )
    pittore.drawPath(percorso)
    raggio = taglia * 0.15
    pittore.setBrush(colore)
    pittore.drawEllipse(
        QRectF(centro - raggio, centro - raggio, raggio * 2, raggio * 2)
    )
    pittore.end()
    return QIcon(pixmap)


def _icona_nuova_posizione(taglia: int = 20) -> QIcon:
    """Due schede impilate con un più: crea una nuova POSIZIONE."""
    pixmap, pittore = _pittore_icona(taglia)
    pittore.drawRoundedRect(QRectF(2.5, 3.0, 11.0, 8.0), 2.0, 2.0)
    pittore.drawRoundedRect(QRectF(5.0, 6.0, 11.0, 8.0), 2.0, 2.0)
    pittore.drawLine(QLineF(12.5, 16.0, 18.0, 16.0))
    pittore.drawLine(QLineF(15.25, 13.25, 15.25, 18.75))
    pittore.end()
    return QIcon(pixmap)


def _icona_alternativa(taglia: int = 20) -> QIcon:
    """Ramo con due schede e un più: aggiunge un'ALTERNATIVA alla posizione."""
    pixmap, pittore = _pittore_icona(taglia)
    pittore.drawLine(QLineF(2.5, 10.0, 6.0, 10.0))
    pittore.drawLine(QLineF(6.0, 4.5, 6.0, 15.5))
    pittore.drawLine(QLineF(6.0, 4.5, 8.5, 4.5))
    pittore.drawLine(QLineF(6.0, 15.5, 8.5, 15.5))
    pittore.drawRoundedRect(QRectF(8.5, 1.5, 7.0, 6.0), 1.5, 1.5)
    pittore.drawRoundedRect(QRectF(8.5, 12.5, 7.0, 6.0), 1.5, 1.5)
    pittore.drawLine(QLineF(13.0, 10.0, 17.0, 10.0))
    pittore.drawLine(QLineF(15.0, 8.0, 15.0, 12.0))
    pittore.end()
    return QIcon(pixmap)


class GroupBox(QGroupBox):
    """Contenitore leggero con titolo, usato per raggruppare i parametri.

    È un ``QGroupBox`` true così che il titolo e il layout siano proprietà
    standard, modificabili direttamente in Qt Designer. Il costruttore accetta
    anche il solo ``parent`` passato da ``QUiLoader``.
    """

    def __init__(self, titolo: str = "", parent: QWidget | None = None) -> None:
        if isinstance(titolo, QWidget):
            titolo, parent = "", titolo
        super().__init__(titolo, parent)
        self.inner = QVBoxLayout(self)
        self.inner.setObjectName("inner")

    def addLayout(self, layout) -> None:
        self.inner.addLayout(layout)

    def addWidget(self, widget) -> None:
        self.inner.addWidget(widget)

    def addRow(self, etichetta: str, widget) -> None:
        form = QFormLayout()
        form.addRow(etichetta, widget)
        self.inner.addLayout(form)


class OutputSelector(QWidget):
    """Unico punto dell'interfaccia per scegliere la cartella di destinazione."""

    def __init__(self, services: V2Services | QWidget | None = None, parent: QWidget | None = None) -> None:
        if isinstance(services, QWidget):
            services, parent = None, services
        super().__init__(parent)
        self.services = services or V2Services()
        carica_ui(self, "OutputSelector")
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.path = w(self, "path", QLabel)
        w(self, "scegli", QPushButton).clicked.connect(self.scegli)
        w(self, "ripristina", QPushButton).clicked.connect(self.ripristina)
        self.aggiorna()

    def cartella(self) -> Path:
        return self.services.cartella_output()

    def aggiorna(self) -> None:
        # Rilegge il widget per objectName: quando l'istanza è creata da
        # QUiLoader i wrapper dei figli del .ui annidato possono essere
        # sostituiti dopo il riparentaggio.
        etichetta = w(self, "path", QLabel)
        percorso = str(self.cartella())
        limite = etichetta.maximumWidth()
        if limite <= 0:
            limite = etichetta.width() or 260
        etichetta.setText(
            etichetta.fontMetrics().elidedText(percorso, Qt.ElideMiddle, limite)
        )
        etichetta.setToolTip(percorso)

    def scegli(self) -> None:
        scelta = QFileDialog.getExistingDirectory(self, "Seleziona cartella di destinazione", str(self.cartella()))
        if not scelta:
            return
        try:
            self.services.imposta_cartella_output(scelta)
            self.aggiorna()
        except Exception as exc:
            QMessageBox.critical(self, "Destinazione", str(exc))

    def ripristina(self) -> None:
        self.services.ripristina_cartella_output()
        self.aggiorna()
        QMessageBox.information(self, "Destinazione", f"Destinazione predefinita ripristinata:\n{OUTPUT}")

    def controlla(self) -> bool:
        valido, messaggio = self.services.valida_cartella_output()
        if valido:
            return True
        risposta = QMessageBox.question(
            self,
            "Destinazione non valida",
            messaggio + "\n\nRipristinare la cartella predefinita?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if risposta == QMessageBox.Yes:
            self.ripristina()
            return True
        return False


class NamesSelector(QWidget):
    """Sorgente dei nominativi condivisa da generazione normale e per livelli."""

    classeChanged = Signal(object)
    modalitaChanged = Signal(str)

    # Il form può essere sostituito dalle singole pagine senza cambiare la
    # logica: gli objectName e l'ordine delle opzioni restano identici.
    FORM = "NamesSelector"
    SORGENTI = ("Nessun nominativo", "Classe selezionata")
    ASSEGNAZIONI = ("Numerazione crescente", "Per nome")

    def __init__(self, services: V2Services | QWidget | None = None, parent: QWidget | None = None) -> None:
        if isinstance(services, QWidget):
            services, parent = None, services
        super().__init__(parent)
        self.services = services or V2Services()
        carica_ui(self, self.FORM)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.sorgente = w(self, "sorgente", QComboBox)
        self.classe = w(self, "classe", QComboBox)
        self.assegnazione = w(self, "assegnazione", QComboBox)
        if self.sorgente.count() == 0:
            self.sorgente.addItems(list(self.SORGENTI))
        if self.classe.count() == 0:
            self.classe.addItem("— selezionare classe —", None)
            for dato in self.services.classi():
                self.classe.addItem(str(dato.get("nome", Path(dato["percorso"]).stem)), dato)
        if self.assegnazione.count() == 0:
            self.assegnazione.addItems(list(self.ASSEGNAZIONI))
        self.sorgente.currentIndexChanged.connect(self._aggiorna_visibilita)
        self.classe.currentIndexChanged.connect(self._classe_cambiata)
        self._aggiorna_visibilita()

    def _aggiorna_visibilita(self) -> None:
        indice = self.sorgente.currentIndex()
        self.classe.setVisible(indice == 1)
        self.assegnazione.setVisible(indice == 1)
        self.modalitaChanged.emit(self.modalita())

    def _classe_cambiata(self) -> None:
        self.classeChanged.emit(self.classe_selezionata())

    def modalita(self) -> str:
        return "nessuno" if self.sorgente.currentIndex() == 0 else "classe"

    def modalita_assegnazione(self) -> str:
        return "per nome" if self.assegnazione.currentIndex() == 1 else "crescente"

    def classe_selezionata(self) -> dict | None:
        return self.classe.currentData()

    def alunni(self) -> list[dict]:
        """Copie ordinate per cognome e nome, senza toccare i dati originali."""
        if self.modalita() != "classe":
            return []
        from services.ordinamento import ordina_alunni

        dato = self.classe_selezionata() or {}
        return [
            alunno for alunno in ordina_alunni(dato.get("alunni", []) or [])
            if str(alunno.get("nome", "")).strip() or str(alunno.get("cognome", "")).strip()
        ]

    def nomi(self) -> list[str]:
        if self.modalita() == "nessuno":
            return []
        risultato = []
        for alunno in self.alunni():
            nome = (
                f"{str(alunno.get('cognome', '')).strip()} "
                f"{str(alunno.get('nome', '')).strip()}"
            ).strip()
            if nome:
                risultato.append(nome)
        return risultato

    def alunni_facilitabili(self) -> list[dict]:
        from services.generazione import alunni_facilitati

        if self.modalita() != "classe":
            return []
        return alunni_facilitati(self.alunni(), self.services)


class NamesSelectorGenera(NamesSelector):
    """Tre selettori in orizzontale, usati solo da «Genera verifica»."""

    FORM = "NamesSelectorGenera"
    SORGENTI = ("Enumerazione", "Classe")
    ASSEGNAZIONI = ("Numeri", "Nomi")


class EsercizioRiga(QWidget):
    """Riga del catalogo: titolo in card, anteprima e pulsanti di aggiunta.

    La riga è anche la sorgente del drag & drop verso la composizione: il
    trascinamento porta con sé la chiave univoca dell'esercizio, risolta poi
    dal catalogo della scheda «Genera verifiche».

    L'anteprima rapida è legata esclusivamente al pulsante ``anteprima``:
    entrando nel pulsante parte l'hover, uscendone si chiude subito.
    """

    aggiungi = Signal()
    alternativa = Signal()
    doppioClic = Signal()
    anteprimaHover = Signal()
    anteprimaLasciata = Signal()
    anteprimaCliccata = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        carica_ui(self, "EsercizioRiga")
        self.nome = w(self, "nome", QLabel)
        self.scheda_titolo = w(self, "scheda_titolo", QFrame)
        self.anteprima = w(self, "anteprima", QToolButton)
        self.esercizio: InfoEsercizio | None = None
        self._pressione: QPoint | None = None
        self._testo_pieno = ""
        self.piu = w(self, "piu", QToolButton)
        self.pulsante_alternativa = w(self, "alternativa", QToolButton)

        self.anteprima.setIcon(_icona_occhio())
        self.anteprima.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.anteprima.clicked.connect(self.anteprimaCliccata.emit)
        self.piu.setIcon(_icona_nuova_posizione())
        self.piu.setText("")
        self.piu.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.pulsante_alternativa.setIcon(_icona_alternativa())
        self.pulsante_alternativa.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.piu.clicked.connect(self.aggiungi.emit)
        self.pulsante_alternativa.clicked.connect(self.alternativa.emit)

        self.scheda_titolo.setCursor(Qt.OpenHandCursor)
        self.scheda_titolo.setToolTip(
            "Trascina nella composizione: sul vuoto crea una nuova posizione, "
            "su una scheda aggiunge un'alternativa."
        )
        # Le righe con widget coprono l'item del QListWidget: intercettiamo
        # doppio clic e inizio del trascinamento direttamente sul widget.
        self.nome.installEventFilter(self)
        self.scheda_titolo.installEventFilter(self)
        self.anteprima.installEventFilter(self)
        self.installEventFilter(self)

    def impostaEsercizio(self, esercizio: InfoEsercizio) -> None:
        """Associa l'esercizio trascinabile alla riga."""
        self.esercizio = esercizio

    def imposta_modalita(self, modalita: str) -> None:
        """Adatta la riga alla pagina che la usa.

        ``raccolta``: niente alternative (ogni posizione contiene un solo
        esercizio), quindi il pulsante relativo è nascosto e il trascinamento
        crea soltanto nuove posizioni.
        """
        if modalita == "raccolta":
            self.pulsante_alternativa.hide()
            self.scheda_titolo.setToolTip(
                "Trascina nella composizione per creare una nuova posizione."
            )
            self.piu.setToolTip("Aggiungi una nuova posizione")

    def eventFilter(self, oggetto, evento) -> bool:
        if oggetto is self.anteprima:
            if evento.type() == QEvent.Enter:
                if not trascinamento_in_corso():
                    self.anteprimaHover.emit()
            elif evento.type() == QEvent.Leave:
                self.anteprimaLasciata.emit()
            return False
        if oggetto in (self, self.nome, self.scheda_titolo):
            if evento.type() == QEvent.MouseButtonDblClick:
                self.doppioClic.emit()
                return True
            if evento.type() == QEvent.MouseButtonPress:
                if evento.button() == Qt.LeftButton:
                    self._pressione = evento.position().toPoint()
            elif evento.type() == QEvent.MouseMove:
                if self._prova_avvio_trascinamento(evento):
                    return True
            elif evento.type() == QEvent.MouseButtonRelease:
                self._pressione = None
        return super().eventFilter(oggetto, evento)

    def _prova_avvio_trascinamento(self, evento) -> bool:
        """Avvia il drag solo dopo la soglia di movimento del sistema."""
        if self._pressione is None or self.esercizio is None:
            return False
        if not (evento.buttons() & Qt.LeftButton):
            return False
        distanza = (evento.position().toPoint() - self._pressione).manhattanLength()
        if distanza < QApplication.startDragDistance():
            return False
        self._pressione = None
        avvia_trascinamento_esercizio(
            self,
            DatiTrascinamentoEsercizio(
                origine=DatiTrascinamentoEsercizio.ORIGINE_CATALOGO,
                chiave_esercizio=self.esercizio.chiave_univoca,
            ),
        )
        return True

    def impostaNome(self, testo: str) -> None:
        self._testo_pieno = str(testo)
        self.nome.setWordWrap(False)
        self._aggiorna_testo()

    def _aggiorna_testo(self) -> None:
        """Nome su una sola riga, troncato con ... senza toccare i pulsanti."""
        disponibile = max(40, self.nome.width() or 80)
        self.nome.setText(
            QFontMetrics(self.nome.font()).elidedText(
                self._testo_pieno, Qt.ElideRight, disponibile
            )
        )

    def resizeEvent(self, evento: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(evento)
        # compatta_form attiva il word wrap sulle etichette lunghe: qui viene
        # disattivato per mantenere altezze uniformi.
        self.nome.setWordWrap(False)
        self._aggiorna_testo()


# ===========================================================================
# COMPOSIZIONE DELLA VERIFICA: POSIZIONI E ALTERNATIVE
# ===========================================================================
# Nomenclatura del dominio (allineata a docs_ai/CONTRATTO_ARCHITETTURA.md):
#   POSIZIONE   = ElementoComposizione: uno slot logico della verifica.
#   ALTERNATIVA = singolo InfoEsercizio dentro ElementoComposizione.candidati.
# Il primo candidato è la scheda principale; i successivi sono varianti
# affiancate nella stessa posizione. Il motore di estrazione non viene toccato:
# CompositoreVerifiche continua a scegliere a caso tra i candidati.

MIME_ESERCIZIO_COMPOSIZIONE = "application/x-verifichissimo-esercizio-composizione"

# Stato condiviso delle anteprime: durante un QDrag nessuna anteprima (breve o
# completa) deve comparire, né sul catalogo né sulla composizione.
_TRASCINAMENTO_ATTIVO = False


def trascinamento_in_corso() -> bool:
    """True mentre è in corso un drag & drop avviato dalla scheda."""
    return _TRASCINAMENTO_ATTIVO


@dataclass(frozen=True)
class DatiTrascinamentoEsercizio:
    """Payload trasferito durante il drag & drop della composizione.

    ``origine`` distingue un esercizio del catalogo da una scheda già presente
    nella composizione. Nel secondo caso ``id_posizione`` e
    ``indice_alternativa`` identificano esattamente la scheda da spostare.
    """

    ORIGINE_CATALOGO = "catalogo"
    ORIGINE_COMPOSIZIONE = "composizione"

    origine: str
    chiave_esercizio: str
    id_posizione: int | None = None
    indice_alternativa: int | None = None

    @property
    def proviene_da_composizione(self) -> bool:
        return self.origine == self.ORIGINE_COMPOSIZIONE

    def crea_mime_data(self) -> QMimeData:
        mime = QMimeData()
        payload = {
            "origine": self.origine,
            "chiave_esercizio": self.chiave_esercizio,
            "id_posizione": self.id_posizione,
            "indice_alternativa": self.indice_alternativa,
        }
        mime.setData(
            MIME_ESERCIZIO_COMPOSIZIONE,
            QByteArray(json.dumps(payload).encode("utf-8")),
        )
        return mime

    @classmethod
    def da_mime_data(cls, mime: QMimeData | None) -> DatiTrascinamentoEsercizio | None:
        if mime is None or not mime.hasFormat(MIME_ESERCIZIO_COMPOSIZIONE):
            return None
        try:
            payload = json.loads(
                bytes(mime.data(MIME_ESERCIZIO_COMPOSIZIONE)).decode("utf-8")
            )
            origine = str(payload["origine"])
            chiave = str(payload["chiave_esercizio"])
            id_posizione = payload.get("id_posizione")
            indice = payload.get("indice_alternativa")
        except (KeyError, TypeError, ValueError, UnicodeDecodeError):
            return None
        if origine not in (cls.ORIGINE_CATALOGO, cls.ORIGINE_COMPOSIZIONE):
            return None
        return cls(
            origine=origine,
            chiave_esercizio=chiave,
            id_posizione=int(id_posizione) if id_posizione is not None else None,
            indice_alternativa=int(indice) if indice is not None else None,
        )


def avvia_trascinamento_esercizio(
    sorgente: QWidget, dati: DatiTrascinamentoEsercizio
) -> None:
    """Avvia un drag con il payload della composizione.

    Il flag globale resta attivo per tutta la durata di ``QDrag.exec``: i
    gestori di hover delle schede e del catalogo lo controllano per non
    mostrare anteprime durante il trascinamento.
    """
    global _TRASCINAMENTO_ATTIVO
    _TRASCINAMENTO_ATTIVO = True
    try:
        trascinamento = QDrag(sorgente)
        trascinamento.setMimeData(dati.crea_mime_data())
        pixmap = sorgente.grab()
        if not pixmap.isNull():
            if pixmap.width() > 280:
                pixmap = pixmap.scaledToWidth(280, Qt.SmoothTransformation)
            trascinamento.setPixmap(pixmap)
            trascinamento.setHotSpot(
                QPoint(min(20, pixmap.width() // 2), min(14, pixmap.height() // 2))
            )
        trascinamento.exec(Qt.CopyAction)
    finally:
        # Anche se la sorgente viene distrutta durante il drop, questo frame
        # è ancora vivo e ripristina lo stato per i widget successivi.
        _TRASCINAMENTO_ATTIVO = False


def _imposta_proprieta_stile(widget: QWidget, nome: str, valore) -> None:
    """Aggiorna una proprietà dinamica usata dal foglio di stile QSS."""
    if widget.property(nome) == valore:
        return
    widget.setProperty(nome, valore)
    stile = widget.style()
    stile.unpolish(widget)
    stile.polish(widget)
    widget.update()


class SchedaAlternativaComposizione(QFrame):
    """Scheda di una singola ALTERNATIVA appartenente a una POSIZIONE.

    Mostra esclusivamente il titolo dell'esercizio e il cestino. È sorgente e
    destinazione del drag & drop: rilasciandovi un esercizio, questo diventa
    un'alternativa della stessa posizione.
    """

    eliminata = Signal(int, int)
    rilasciata = Signal(object)
    selezionata = Signal(int)
    anteprimaHover = Signal(object)
    anteprimaLasciata = Signal()
    cliccata = Signal(object)

    def __init__(
        self,
        id_posizione: int,
        indice_alternativa: int,
        esercizio: InfoEsercizio,
        parent: QWidget | None = None,
        modalita: str = "verifica",
    ) -> None:
        super().__init__(parent)
        self.id_posizione = int(id_posizione)
        self.indice_alternativa = int(indice_alternativa)
        self.esercizio = esercizio
        self.modalita = "raccolta" if modalita == "raccolta" else "verifica"
        self._titolo_completo = esercizio.nome_visualizzato
        self._pressione: QPoint | None = None
        carica_ui(self, "SchedaAlternativaComposizione")
        self.titolo = w(self, "titolo", QLabel)
        self.cestino = w(self, "cestino", QToolButton)
        self.titolo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.titolo.setToolTip(self._titolo_completo)
        self.cestino.setIcon(
            self.style().standardIcon(QStyle.StandardPixmap.SP_TrashIcon)
        )
        self.cestino.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.cestino.clicked.connect(self._chiedi_eliminazione)
        self.setProperty("alternativa", self.indice_alternativa > 0)
        if self.modalita == "raccolta":
            # Una posizione della raccolta contiene un solo esercizio:
            # nessun rilascio può aggiungere alternative.
            self.setAcceptDrops(False)
            self.setCursor(Qt.ArrowCursor)
            self.setToolTip("Esercizio della raccolta")
        else:
            self.setAcceptDrops(True)
            self.setCursor(Qt.OpenHandCursor)
            self.setToolTip(
                "Trascina su un'altra posizione per aggiungere un'alternativa, "
                "oppure nello spazio vuoto per creare una nuova posizione."
            )
        self.setMinimumHeight(44)
        self._aggiorna_titolo()

    def _chiedi_eliminazione(self) -> None:
        self.eliminata.emit(self.id_posizione, self.indice_alternativa)

    def _aggiorna_titolo(self) -> None:
        larghezza = max(40, self.titolo.width())
        self.titolo.setText(
            QFontMetrics(self.titolo.font()).elidedText(
                self._titolo_completo, Qt.ElideRight, larghezza
            )
        )

    def resizeEvent(self, evento: QResizeEvent) -> None:  # noqa: N802
        super().resizeEvent(evento)
        self._aggiorna_titolo()

    def enterEvent(self, evento) -> None:  # noqa: N802
        super().enterEvent(evento)
        if not trascinamento_in_corso():
            self.anteprimaHover.emit(self.esercizio)

    def leaveEvent(self, evento) -> None:  # noqa: N802
        self.anteprimaLasciata.emit()
        super().leaveEvent(evento)

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton:
            self._pressione = evento.position().toPoint()
            self.selezionata.emit(self.id_posizione)
            evento.accept()
            return
        super().mousePressEvent(evento)

    def mouseMoveEvent(self, evento) -> None:  # noqa: N802
        if (
            self.modalita != "raccolta"
            and self._pressione is not None
            and evento.buttons() & Qt.LeftButton
        ):
            distanza = (
                evento.position().toPoint() - self._pressione
            ).manhattanLength()
            if distanza >= QApplication.startDragDistance():
                self._pressione = None
                avvia_trascinamento_esercizio(
                    self,
                    DatiTrascinamentoEsercizio(
                        origine=DatiTrascinamentoEsercizio.ORIGINE_COMPOSIZIONE,
                        chiave_esercizio=self.esercizio.chiave_univoca,
                        id_posizione=self.id_posizione,
                        indice_alternativa=self.indice_alternativa,
                    ),
                )
                return
        super().mouseMoveEvent(evento)

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if (
            evento.button() == Qt.LeftButton
            and self._pressione is not None
            and self.rect().contains(evento.position().toPoint())
        ):
            self._pressione = None
            self.cliccata.emit(self.esercizio)
            evento.accept()
            return
        self._pressione = None
        super().mouseReleaseEvent(evento)

    def _dati_rilasciabili(self, mime: QMimeData):
        dati = DatiTrascinamentoEsercizio.da_mime_data(mime)
        if dati is None:
            return None
        if dati.proviene_da_composizione and dati.id_posizione == self.id_posizione:
            return None
        return dati

    def dragEnterEvent(self, evento) -> None:  # noqa: N802
        if self._dati_rilasciabili(evento.mimeData()) is None:
            evento.ignore()
            return
        _imposta_proprieta_stile(self, "dropAttivo", True)
        evento.acceptProposedAction()

    def dragMoveEvent(self, evento) -> None:  # noqa: N802
        if self._dati_rilasciabili(evento.mimeData()) is None:
            evento.ignore()
            return
        evento.acceptProposedAction()

    def dragLeaveEvent(self, evento) -> None:  # noqa: N802
        _imposta_proprieta_stile(self, "dropAttivo", False)
        super().dragLeaveEvent(evento)

    def dropEvent(self, evento) -> None:  # noqa: N802
        _imposta_proprieta_stile(self, "dropAttivo", False)
        dati = self._dati_rilasciabili(evento.mimeData())
        if dati is None:
            evento.ignore()
            return
        evento.acceptProposedAction()
        self.rilasciata.emit(dati)


class GruppoPosizioneComposizione(QFrame):
    """Una POSIZIONE logica della verifica con tutte le sue ALTERNATIVE.

    Le schede sono disposte in una griglia di al massimo due colonne. Quando
    le alternative superano le due colonne, la successiva va a capo nella riga
    sotto ma resta figlia di questo gruppo, quindi della stessa posizione.
    """

    COLONNE = 2

    alternativaRilasciata = Signal(object, int)
    eliminazioneRichiesta = Signal(int, int)
    punteggioCambiato = Signal(int, float)
    quantitaCambiata = Signal(int, int)
    spostamentoRichiesto = Signal(int, int)
    selezionata = Signal(int)
    anteprimaHover = Signal(object)
    anteprimaLasciata = Signal()
    anteprimaCompletaRichiesta = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.id_posizione = 0
        self.modalita = "verifica"
        self._schede: list[SchedaAlternativaComposizione] = []
        carica_ui(self, "GruppoPosizioneComposizione")
        self.titolo_posizione = w(self, "titolo_posizione", QLabel)
        self.conteggio_alternative = w(self, "conteggio_alternative", QLabel)
        self.punti = w(self, "punti", QSpinBox)
        self.etichetta_punti = w(self, "pt", QLabel)
        self.pulsante_su = w(self, "su", QToolButton)
        self.pulsante_giu = w(self, "giu", QToolButton)
        self.contenitore_schede = w(self, "contenitore_schede", QWidget)
        self.griglia_schede = self.contenitore_schede.layout()
        self.griglia_schede.setColumnStretch(0, 1)
        self.griglia_schede.setColumnStretch(1, 1)
        for pulsante, icona in (
            (self.pulsante_su, QStyle.StandardPixmap.SP_ArrowUp),
            (self.pulsante_giu, QStyle.StandardPixmap.SP_ArrowDown),
        ):
            pulsante.setIcon(self.style().standardIcon(icona))
            pulsante.setToolButtonStyle(Qt.ToolButtonIconOnly)
        self.pulsante_su.clicked.connect(
            lambda: self.spostamentoRichiesto.emit(self.id_posizione, -1)
        )
        self.pulsante_giu.clicked.connect(
            lambda: self.spostamentoRichiesto.emit(self.id_posizione, 1)
        )
        self.punti.valueChanged.connect(self._valore_cambiato)
        self.setAcceptDrops(True)

    def _valore_cambiato(self, valore: int) -> None:
        if self.modalita == "raccolta":
            self.quantitaCambiata.emit(self.id_posizione, int(valore))
        else:
            self.punteggioCambiato.emit(self.id_posizione, float(valore))

    def imposta_modalita(self, modalita: str) -> None:
        """Configura il controllo numerico della posizione.

        ``verifica``: punteggio in punti (comportamento storico).
        ``raccolta``: numero di ripetizioni dell'esercizio nel PDF.
        """
        self.modalita = "raccolta" if modalita == "raccolta" else "verifica"
        bloccato = self.punti.blockSignals(True)
        try:
            if self.modalita == "raccolta":
                self.punti.setRange(1, 1000)
                self.etichetta_punti.setText("es.")
                self.punti.setToolTip(
                    "Numero di esercizi di questa tipologia da inserire nel PDF."
                )
                self.setAcceptDrops(False)
            else:
                self.punti.setRange(0, 100)
                self.etichetta_punti.setText("pt")
                self.punti.setToolTip(
                    f"Punteggio della posizione P{self.id_posizione}"
                )
                self.setAcceptDrops(True)
        finally:
            self.punti.blockSignals(bloccato)

    def imposta_posizione(self, elemento: ElementoComposizione) -> None:
        """Ricostruisce le alternative della posizione dal modello dati."""
        self.id_posizione = int(elemento.id_posizione)
        self.titolo_posizione.setText(f"P{self.id_posizione}")
        numero = len(elemento.candidati)
        if numero == 1:
            self.conteggio_alternative.setText("1 esercizio")
        elif numero > 1:
            self.conteggio_alternative.setText(f"{numero} alternative")
        else:
            self.conteggio_alternative.setText("nessun esercizio")
        bloccato = self.punti.blockSignals(True)
        try:
            if self.modalita == "raccolta":
                self.punti.setValue(max(1, int(elemento.numero_estrazioni)))
            else:
                self.punti.setValue(int(round(float(elemento.punteggio))))
        finally:
            self.punti.blockSignals(bloccato)
        if self.modalita != "raccolta":
            self.punti.setToolTip(
                f"Punteggio della posizione P{self.id_posizione}"
            )

        self._svuota_schede()
        for indice, esercizio in enumerate(elemento.candidati):
            scheda = SchedaAlternativaComposizione(
                self.id_posizione, indice, esercizio, modalita=self.modalita
            )
            scheda.eliminata.connect(self.eliminazioneRichiesta)
            scheda.rilasciata.connect(
                lambda dati: self.alternativaRilasciata.emit(
                    dati, self.id_posizione
                )
            )
            scheda.selezionata.connect(self.selezionata)
            scheda.anteprimaHover.connect(self.anteprimaHover)
            scheda.anteprimaLasciata.connect(self.anteprimaLasciata)
            scheda.cliccata.connect(self.anteprimaCompletaRichiesta)
            riga = indice // self.COLONNE
            colonna = indice % self.COLONNE
            campitura = (
                self.COLONNE
                if indice == numero - 1 and numero % self.COLONNE == 1
                else 1
            )
            self.griglia_schede.addWidget(scheda, riga, colonna, 1, campitura)
            self._schede.append(scheda)

    def _svuota_schede(self) -> None:
        while self.griglia_schede.count():
            voce = self.griglia_schede.takeAt(0)
            widget = voce.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._schede.clear()

    def imposta_limiti(self, indice: int, totale: int) -> None:
        self.pulsante_su.setEnabled(indice > 0)
        self.pulsante_giu.setEnabled(indice < totale - 1)

    def set_selezionata(self, selezionata: bool) -> None:
        _imposta_proprieta_stile(self, "selezionata", bool(selezionata))

    def mousePressEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton:
            self.selezionata.emit(self.id_posizione)
        super().mousePressEvent(evento)

    def _dati_rilasciabili(self, mime: QMimeData):
        dati = DatiTrascinamentoEsercizio.da_mime_data(mime)
        if dati is None:
            return None
        if dati.proviene_da_composizione and dati.id_posizione == self.id_posizione:
            return None
        return dati

    def dragEnterEvent(self, evento) -> None:  # noqa: N802
        if self._dati_rilasciabili(evento.mimeData()) is None:
            evento.ignore()
            return
        _imposta_proprieta_stile(self, "dropAttivo", True)
        evento.acceptProposedAction()

    def dragMoveEvent(self, evento) -> None:  # noqa: N802
        if self._dati_rilasciabili(evento.mimeData()) is None:
            evento.ignore()
            return
        evento.acceptProposedAction()

    def dragLeaveEvent(self, evento) -> None:  # noqa: N802
        _imposta_proprieta_stile(self, "dropAttivo", False)
        super().dragLeaveEvent(evento)

    def dropEvent(self, evento) -> None:  # noqa: N802
        _imposta_proprieta_stile(self, "dropAttivo", False)
        dati = self._dati_rilasciabili(evento.mimeData())
        if dati is None:
            evento.ignore()
            return
        evento.acceptProposedAction()
        self.alternativaRilasciata.emit(dati, self.id_posizione)


class ZonaNuovaPosizione(QFrame):
    """Zona di rilascio in fondo alla composizione: crea una nuova POSIZIONE."""

    rilasciata = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ZonaNuovaPosizione")
        self.setAcceptDrops(True)
        self.setMinimumHeight(64)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(12, 12, 12, 12)
        disposizione.setAlignment(Qt.AlignCenter)
        self.messaggio = QLabel(
            "Trascina qui un esercizio per creare la prima posizione"
        )
        self.messaggio.setObjectName("suggerimentoNuovaPosizione")
        self.messaggio.setAlignment(Qt.AlignCenter)
        self.messaggio.setWordWrap(True)
        self.messaggio.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        disposizione.addWidget(self.messaggio)

    def imposta_messaggio(self, esistono_posizioni: bool) -> None:
        self.messaggio.setText(
            "Trascina qui un esercizio per creare una nuova posizione"
            if esistono_posizioni
            else "Trascina qui un esercizio per creare la prima posizione"
        )

    def dragEnterEvent(self, evento) -> None:  # noqa: N802
        if DatiTrascinamentoEsercizio.da_mime_data(evento.mimeData()) is None:
            evento.ignore()
            return
        _imposta_proprieta_stile(self, "dropAttivo", True)
        evento.acceptProposedAction()

    def dragMoveEvent(self, evento) -> None:  # noqa: N802
        if DatiTrascinamentoEsercizio.da_mime_data(evento.mimeData()) is None:
            evento.ignore()
            return
        evento.acceptProposedAction()

    def dragLeaveEvent(self, evento) -> None:  # noqa: N802
        _imposta_proprieta_stile(self, "dropAttivo", False)
        super().dragLeaveEvent(evento)

    def dropEvent(self, evento) -> None:  # noqa: N802
        _imposta_proprieta_stile(self, "dropAttivo", False)
        dati = DatiTrascinamentoEsercizio.da_mime_data(evento.mimeData())
        if dati is None:
            evento.ignore()
            return
        evento.acceptProposedAction()
        self.rilasciata.emit(dati)


class AreaComposizioneVerifica(QScrollArea):
    """Superficie visiva della composizione: posizioni impilate e zona finale.

    Riutilizza i segnali della scheda «Genera verifiche»: il controller
    (``GenerateTab``) è l'unico che modifica ``CompositoreVerifiche``.
    """

    nuovaPosizioneRichiesta = Signal(object)
    alternativaRichiesta = Signal(object, int)
    eliminazioneRichiesta = Signal(int, int)
    posizioneSelezionata = Signal(int)
    punteggioCambiato = Signal(int, float)
    quantitaCambiata = Signal(int, int)
    spostamentoRichiesto = Signal(int, int)
    anteprimaHover = Signal(object)
    anteprimaLasciata = Signal()
    anteprimaCompletaRichiesta = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._gruppi: dict[int, GruppoPosizioneComposizione] = {}
        self._id_selezionata: int | None = None
        self.modalita = "verifica"
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.contenitore = QWidget()
        self.contenitore.setObjectName("contenitoreComposizione")
        self.contenitore.setAcceptDrops(True)
        disposizione_radice = QVBoxLayout(self.contenitore)
        disposizione_radice.setContentsMargins(2, 2, 2, 2)
        disposizione_radice.setSpacing(8)

        self.contenitore_posizioni = QWidget()
        self.disposizione_posizioni = QVBoxLayout(self.contenitore_posizioni)
        self.disposizione_posizioni.setContentsMargins(0, 0, 0, 0)
        self.disposizione_posizioni.setSpacing(8)
        disposizione_radice.addWidget(self.contenitore_posizioni)

        self.zona_nuova_posizione = ZonaNuovaPosizione()
        self.zona_nuova_posizione.rilasciata.connect(
            self.nuovaPosizioneRichiesta
        )
        disposizione_radice.addWidget(self.zona_nuova_posizione, 1)

        self.setWidget(self.contenitore)
        self.contenitore.installEventFilter(self)
        self.viewport().setAcceptDrops(True)
        self.viewport().installEventFilter(self)

    def imposta_modalita(self, modalita: str) -> None:
        """Sceglie il significato del controllo numerico delle posizioni.

        ``verifica`` mantiene il punteggio; ``raccolta`` lo trasforma nel
        numero di ripetizioni dell'esercizio.
        """
        self.modalita = "raccolta" if modalita == "raccolta" else "verifica"

    def imposta_posizioni(
        self,
        elementi: list[ElementoComposizione],
        id_selezionata: int | None = None,
    ) -> None:
        """Ricostruisce l'area dai dati del compositore."""
        self._svuota_gruppi()
        for elemento in elementi:
            gruppo = GruppoPosizioneComposizione()
            gruppo.imposta_modalita(self.modalita)
            gruppo.imposta_posizione(elemento)
            gruppo.alternativaRilasciata.connect(self.alternativaRichiesta)
            gruppo.eliminazioneRichiesta.connect(self.eliminazioneRichiesta)
            gruppo.punteggioCambiato.connect(self.punteggioCambiato)
            gruppo.quantitaCambiata.connect(self.quantitaCambiata)
            gruppo.spostamentoRichiesto.connect(self.spostamentoRichiesto)
            gruppo.anteprimaHover.connect(self.anteprimaHover)
            gruppo.anteprimaLasciata.connect(self.anteprimaLasciata)
            gruppo.anteprimaCompletaRichiesta.connect(
                self.anteprimaCompletaRichiesta
            )
            gruppo.selezionata.connect(
                lambda id_posizione: self._seleziona(
                    id_posizione, notifica=True
                )
            )
            self.disposizione_posizioni.addWidget(gruppo)
            self._gruppi[elemento.id_posizione] = gruppo
        totale = len(self._gruppi)
        for indice, gruppo in enumerate(self._gruppi.values()):
            gruppo.imposta_limiti(indice, totale)
        self.zona_nuova_posizione.imposta_messaggio(bool(elementi))
        self.seleziona_posizione(id_selezionata)

    def _svuota_gruppi(self) -> None:
        while self.disposizione_posizioni.count():
            voce = self.disposizione_posizioni.takeAt(0)
            widget = voce.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._gruppi.clear()

    def seleziona_posizione(
        self, id_posizione: int | None, assicura_visibile: bool = False
    ) -> None:
        self._id_selezionata = id_posizione
        for chiave, gruppo in self._gruppi.items():
            gruppo.set_selezionata(chiave == id_posizione)
        if assicura_visibile and id_posizione in self._gruppi:
            self.ensureWidgetVisible(self._gruppi[id_posizione])

    def _seleziona(self, id_posizione: int, notifica: bool) -> None:
        self.seleziona_posizione(id_posizione)
        if notifica:
            self.posizioneSelezionata.emit(id_posizione)

    def eventFilter(self, oggetto, evento) -> bool:  # noqa: N802
        # Lo spazio vuoto sotto le posizioni accetta il rilascio come nuova
        # posizione, anche quando il cursore non è sopra la zona tratteggiata.
        if oggetto in (self.contenitore, self.viewport()):
            if evento.type() in (QEvent.DragEnter, QEvent.DragMove):
                if DatiTrascinamentoEsercizio.da_mime_data(
                    evento.mimeData()
                ) is not None:
                    evento.acceptProposedAction()
                    return True
            elif evento.type() == QEvent.Drop:
                dati = DatiTrascinamentoEsercizio.da_mime_data(
                    evento.mimeData()
                )
                if dati is not None:
                    evento.acceptProposedAction()
                    self.nuovaPosizioneRichiesta.emit(dati)
                    return True
        return super().eventFilter(oggetto, evento)

