"""Componenti della pagina «Verifiche per livelli».

``LevelGroupWidget`` rappresenta un livello aggiunto alla lista: intestazione
con livello, numero di esercizi da estrarre, frecce di riordino e cestino;
sotto, le card dei singoli esercizi in stato verde (disponibile) o rosso
(escluso). Il segno ✓/✗ che cambia lo stato è esterno alla card, così non
interferisce con hover e clic dell'anteprima. Le card non contengono né cestino
né punteggio: quelle azioni appartengono esclusivamente all'intestazione del
livello.

La logica di estrazione resta in ``services/livelli.py`` e nel
``CompositoreVerifiche``: questo modulo si occupa solo della resa grafica e
della raccolta delle scelte dell'utente.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontMetrics, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QStyle,
    QToolButton,
    QWidget,
)

from Configurazione.modelli import InfoEsercizio
from services.livelli import GruppoLivello
from ui.ui_caricamento import carica_ui, w
from ui.widgets import trascinamento_in_corso

# Griglia delle card di un livello: due affiancate, poi si va a capo restando
# nello stesso gruppo logico.
COLONNE_ESERCIZI = 2


class SchedaEsercizioLivello(QFrame):
    """Card del titolo di un sub-esercizio di un livello.

    Il riquadro è verde quando l'esercizio è disponibile e rosso quando è
    escluso. Il segno ✓/✗ che cambia lo stato vive fuori da questa card (in
    ``RigaEsercizioLivello``), così hover e clic restano dedicati all'anteprima.
    """

    anteprimaHover = Signal(object)
    anteprimaLasciata = Signal()
    anteprimaCompletaRichiesta = Signal(object)

    def __init__(
        self,
        esercizio: InfoEsercizio,
        disponibile: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.esercizio = esercizio
        self._titolo_completo = esercizio.nome_visualizzato
        carica_ui(self, "SchedaEsercizioLivello")
        self.titolo = w(self, "titolo", QLabel)
        self.titolo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.titolo.setToolTip(self._titolo_completo)
        self.imposta_disponibile(disponibile)
        self.setCursor(Qt.PointingHandCursor)
        self._aggiorna_titolo()

    def imposta_disponibile(self, attivo: bool) -> None:
        """Aggiorna la resa cromatica senza toccare lo stato logico del gruppo."""
        self.setProperty("disponibile", bool(attivo))
        self.setToolTip(
            "Clic per l'anteprima completa · "
            + ("esercizio disponibile" if attivo else "esercizio escluso")
        )
        for widget in (self, self.titolo):
            stile = widget.style()
            stile.unpolish(widget)
            stile.polish(widget)
            widget.update()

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

    def mouseReleaseEvent(self, evento) -> None:  # noqa: N802
        if evento.button() == Qt.LeftButton and not trascinamento_in_corso():
            self.anteprimaCompletaRichiesta.emit(self.esercizio)
            evento.accept()
            return
        super().mouseReleaseEvent(evento)


class RigaEsercizioLivello(QWidget):
    """Riga di un sub-esercizio: segno di stato esterno + card del titolo.

    Il segno ✓/✗ è volutamente fuori dal riquadro della card: non intercetta
    l'hover e non confonde il clic che apre l'anteprima.
    """

    statoCambiato = Signal(str, bool)
    anteprimaHover = Signal(object)
    anteprimaLasciata = Signal()
    anteprimaCompletaRichiesta = Signal(object)

    def __init__(
        self,
        esercizio: InfoEsercizio,
        disponibile: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.esercizio = esercizio
        disposizione = QHBoxLayout(self)
        disposizione.setContentsMargins(0, 0, 0, 0)
        disposizione.setSpacing(6)

        self.stato = QToolButton(self)
        self.stato.setFixedSize(22, 22)
        self.stato.setCheckable(True)
        self.stato.setChecked(bool(disponibile))
        self.stato.setToolTip("Attiva o disattiva l'esercizio")
        self.scheda = SchedaEsercizioLivello(esercizio, disponibile, self)

        disposizione.addWidget(self.stato, 0, Qt.AlignVCenter)
        disposizione.addWidget(self.scheda, 1)
        self.stato.toggled.connect(self._stato_cambiato)
        self.scheda.anteprimaHover.connect(self.anteprimaHover)
        self.scheda.anteprimaLasciata.connect(self.anteprimaLasciata)
        self.scheda.anteprimaCompletaRichiesta.connect(
            self.anteprimaCompletaRichiesta
        )
        self._aggiorna_stato(bool(disponibile))

    def _stato_cambiato(self, attivo: bool) -> None:
        self.scheda.imposta_disponibile(attivo)
        self._aggiorna_stato(attivo)
        self.statoCambiato.emit(self.esercizio.chiave_univoca, attivo)

    def _aggiorna_stato(self, attivo: bool) -> None:
        self.stato.setText("✓" if attivo else "✗")
        self.stato.setProperty("disponibile", bool(attivo))
        stile = self.stato.style()
        stile.unpolish(self.stato)
        stile.polish(self.stato)
        self.stato.update()


class LevelGroupWidget(QGroupBox):
    """Un livello aggiunto alla lista, con i propri esercizi indipendenti.

    Il numero di esercizi da estrarre è un controllo dell'intestazione del
    livello (stessa posizione del punteggio in «Genera verifiche»), non della
    singola card. Le frecce riordinano il livello nella lista esterna.
    """

    spostamentoRichiesto = Signal(int)
    anteprimaHover = Signal(object)
    anteprimaLasciata = Signal()
    anteprimaCompletaRichiesta = Signal(object)

    def __init__(
        self,
        materia: str | QWidget | None = "",
        libreria: str = "",
        livello: str = "",
        esercizi: list[InfoEsercizio] | tuple[InfoEsercizio, ...] = (),
        quantita: int = 1,
        parent: QWidget | None = None,
    ) -> None:
        # QUiLoader istanzia il custom widget con il solo parent: stessa
        # compatibilità di GroupBox in ui/widgets.py.
        if isinstance(materia, QWidget) or materia is None:
            genitore = materia if isinstance(materia, QWidget) else None
            materia, libreria, livello = "", "", ""
            esercizi, quantita, parent = (), 1, genitore
        super().__init__("", parent)
        self.materia = str(materia)
        self.libreria = str(libreria)
        self.esercizi: tuple[InfoEsercizio, ...] = tuple(esercizi)
        self.quantita = max(1, int(quantita))
        if self.esercizi:
            self.quantita = min(self.quantita, len(self.esercizi))
        self._stati: dict[str, bool] = {
            esercizio.chiave_univoca: True for esercizio in self.esercizi
        }
        self._schede: dict[str, RigaEsercizioLivello] = {}

        carica_ui(self, "LevelGroupWidget")
        self.setTitle(f"{materia} · {libreria}")

        self.livello = w(self, "livello", QLabel)
        self.livello.setText(livello)
        self.conteggio = w(self, "conteggio", QLabel)
        self.selettore_quantita = w(self, "quantita", QSpinBox)
        self.selettore_quantita.valueChanged.connect(self._quantita_cambiata)
        self.cestino = w(self, "cestino", QPushButton)
        self.pulsante_su = w(self, "su", QToolButton)
        self.pulsante_giu = w(self, "giu", QToolButton)
        for pulsante, icona in (
            (self.pulsante_su, QStyle.StandardPixmap.SP_ArrowUp),
            (self.pulsante_giu, QStyle.StandardPixmap.SP_ArrowDown),
            (self.cestino, QStyle.StandardPixmap.SP_TrashIcon),
        ):
            pulsante.setIcon(self.style().standardIcon(icona))
        self.cestino.setText("")
        self.cestino.setProperty("danger", True)
        self.pulsante_su.clicked.connect(
            lambda: self.spostamentoRichiesto.emit(-1)
        )
        self.pulsante_giu.clicked.connect(
            lambda: self.spostamentoRichiesto.emit(1)
        )

        self.contenitore_esercizi = w(self, "contenitore_esercizi", QWidget)
        self.griglia_esercizi = self.contenitore_esercizi.layout()
        self.griglia_esercizi.setColumnStretch(0, 1)
        self.griglia_esercizi.setColumnStretch(1, 1)
        numero = len(self.esercizi)
        for indice, esercizio in enumerate(self.esercizi):
            chiave = esercizio.chiave_univoca
            riga = RigaEsercizioLivello(esercizio, True)
            riga.statoCambiato.connect(self._alterna)
            riga.anteprimaHover.connect(self.anteprimaHover)
            riga.anteprimaLasciata.connect(self.anteprimaLasciata)
            riga.anteprimaCompletaRichiesta.connect(
                self.anteprimaCompletaRichiesta
            )
            riga_griglia = indice // COLONNE_ESERCIZI
            colonna = indice % COLONNE_ESERCIZI
            campitura = (
                COLONNE_ESERCIZI
                if indice == numero - 1 and numero % COLONNE_ESERCIZI == 1
                else 1
            )
            self.griglia_esercizi.addWidget(
                riga, riga_griglia, colonna, 1, campitura
            )
            self._schede[chiave] = riga
        self._aggiorna_conteggio()
        self._aggiorna_limite_quantita()

    def _quantita_cambiata(self, valore: int) -> None:
        self.quantita = max(1, int(valore))

    def _alterna(self, chiave: str, disponibile: bool) -> None:
        if chiave not in self._stati:
            return
        self._stati[chiave] = bool(disponibile)
        self._aggiorna_conteggio()
        # Il numero di estrazioni non può mai superare gli esercizi ancora
        # verdi: il selettore viene abbassato subito, senza attendere errori.
        self._aggiorna_limite_quantita()

    def _aggiorna_limite_quantita(self) -> None:
        verdi = len(self.esercizi_verdi())
        massimo = max(1, verdi)
        bloccato = self.selettore_quantita.blockSignals(True)
        try:
            self.selettore_quantita.setMaximum(massimo)
            if self.quantita > massimo:
                self.quantita = massimo
            self.selettore_quantita.setValue(self.quantita)
            self.selettore_quantita.setEnabled(verdi > 0)
        finally:
            self.selettore_quantita.blockSignals(bloccato)

    def _aggiorna_conteggio(self) -> None:
        verdi = len(self.esercizi_verdi())
        rossi = len(self.esercizi) - verdi
        self.conteggio.setText(f"Disponibili: {verdi} — esclusi: {rossi}")

    def imposta_limiti(self, indice: int, totale: int) -> None:
        self.pulsante_su.setEnabled(indice > 0)
        self.pulsante_giu.setEnabled(indice < totale - 1)

    def chiave_gruppo(self) -> tuple[str, str, str]:
        return (
            self.materia.casefold(),
            self.libreria.casefold(),
            self.livello.text().casefold(),
        )

    def esercizi_verdi(self) -> list[InfoEsercizio]:
        return [
            esercizio for esercizio in self.esercizi
            if self._stati[esercizio.chiave_univoca]
        ]

    def esercizi_selezionati(self) -> list[InfoEsercizio]:
        """Compatibilità con il vecchio nome usato dai test."""
        return self.esercizi_verdi()

    def errore(self) -> str:
        verdi = self.esercizi_verdi()
        quantita = self.quantita
        if not verdi:
            return "Nessun esercizio verde in questo livello."
        if quantita > len(verdi):
            return (
                f"Sono richiesti {quantita} esercizi, ma solo {len(verdi)} "
                "sono disponibili (verdi)."
            )
        return ""

    def gruppo(self) -> GruppoLivello:
        return GruppoLivello(
            materia=self.materia,
            libreria=self.libreria,
            livello=self.livello.text(),
            esercizi_verdi=tuple(self.esercizi_verdi()),
            quantita=self.quantita,
        )

    def aggiungi_a_compositore(self, compositore) -> None:
        compositore.aggiungi_posizione(
            list(self.esercizi_verdi()), 2.0, self.quantita
        )


# Nome storico mantenuto per eventuali riferimenti esterni.
LevelPositionWidget = LevelGroupWidget
