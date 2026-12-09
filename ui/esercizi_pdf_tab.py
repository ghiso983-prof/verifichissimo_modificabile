"""Pagina «Raccolte Esercizi PDF»: composizione e stampa delle raccolte.

La pagina usa la stessa composizione visiva di «Genera verifiche»
(``AreaComposizioneVerifica``: posizioni, schede, drag & drop), con due
differenze tassative per la raccolta:

- ogni posizione contiene **un solo esercizio** (niente alternative);
- il controllo numerico della posizione non è il punteggio ma il **numero di
  ripetizioni** dell'esercizio, esattamente come nella vecchia composizione.

La generazione resta quella storica: ``SelezioneEsercizio`` → ``prepara_raccolta``
→ ``genera_raccolta_pdf``.
"""

from __future__ import annotations

from dataclasses import replace
from functools import partial

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QWidget,
)
from shiboken6 import isValid

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.modelli import InfoEsercizio
from Impaginazione.layout_anteprima import (
    genera_anteprima_esercizio,
    genera_anteprima_messaggio,
    genera_anteprima_testo_esercizio,
)
from services.esercizi import (
    RaccoltaPreparata,
    SelezioneEsercizio,
    genera_html_raccolta,
    prepara_raccolta,
)
from services.services import V2Services
from ui.anteprima_hover import (
    DialogoAnteprimaCompleta,
    crea_anteprima,
    posiziona_anteprima,
)
from ui.dialogo_anteprima import DialogoAnteprima
from ui.disposizione_finestre import compatta_form
from ui.ui_caricamento import carica_ui, w
from ui.widgets import (
    AreaComposizioneVerifica,
    DatiTrascinamentoEsercizio,
    EsercizioRiga,
    trascinamento_in_corso,
)


class EserciziPdfTab(QWidget):
    """Pagina «Raccolte Esercizi PDF» basata su ExercisesTab.ui."""

    QUANTITA_INIZIALE = 10

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        # Stessa composizione della verifica, ma con un solo esercizio per
        # posizione e il numero di ripetizioni al posto del punteggio.
        self.compositore = CompositoreVerifiche()
        self._catalogo_esercizi: dict[str, InfoEsercizio] = {}
        self._raccolta: RaccoltaPreparata | None = None
        self._anteprima_hover: QDialog | None = None
        self._anteprima_view: QWebEngineView | None = None
        self._anteprima_id: str | None = None
        self._anteprima_completa: DialogoAnteprimaCompleta | None = None
        self.ultima_anteprima = ""
        self._firma_contenuto: tuple | None = None
        self._firma_resa: tuple | None = None

        carica_ui(self, "ExercisesTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.exercise_list = w(self, "exercise_list", QListWidget)
        self.description = w(self, "description", QLabel)
        self.composition = w(self, "composition", AreaComposizioneVerifica)
        self.composition.imposta_modalita("raccolta")

        # I parametri tipografici vivono nella finestra modale di anteprima.
        self.dialogo_anteprima = DialogoAnteprima(
            self, services, modalita="esercizi"
        )
        self.name = self.dialogo_anteprima.nome_file
        self.font_size = self.dialogo_anteprima.font_size
        self.format = self.dialogo_anteprima.format
        self.font_family = self.dialogo_anteprima.font_family
        self.spaziatura_minima = self.dialogo_anteprima.spaziatura_minima
        self.name.setText("esercizi")

        if self.materia.count() == 0:
            self.materia.addItems(["Matematica", "Fisica"])
        self.exercise_list.setToolTip(
            "Doppio clic (o Invio) per aggiungere l'esercizio alla composizione."
        )
        self.composition.setToolTip(
            "Ogni posizione contiene un solo esercizio; il numero nella riga "
            "indica quante ripetizioni inserire nel PDF."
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
        self.exercise_list.viewport().installEventFilter(self)
        w(self, "svuota", QPushButton).clicked.connect(self._svuota)
        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.apri_anteprima)
        self.dialogo_anteprima.anteprimaRichiesta.connect(
            self._aggiorna_anteprima_modale
        )
        self.dialogo_anteprima.confermaRichiesta.connect(self._conferma_modale)

        # Composizione: nessun segnale di alternativa (una posizione = un
        # esercizio); quantità spostata/rimossa come nella vecchia lista.
        self.composition.nuovaPosizioneRichiesta.connect(
            self._ricevi_nuova_posizione
        )
        self.composition.eliminazioneRichiesta.connect(self._ricevi_eliminazione)
        self.composition.quantitaCambiata.connect(self._imposta_quantita)
        self.composition.spostamentoRichiesto.connect(self._sposta_posizione)
        self.composition.anteprimaHover.connect(self._mostra_anteprima)
        self.composition.anteprimaLasciata.connect(self._chiudi_anteprima_hover)
        self.composition.anteprimaCompletaRichiesta.connect(
            self._apri_anteprima_completa
        )

        compatta_form(self.dialogo_anteprima)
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

    def _pulisci_righe_esercizi(self) -> None:
        """Rimuove le vecchie righe prima di ricaricare la libreria."""
        for indice in range(self.exercise_list.count()):
            elemento = self.exercise_list.item(indice)
            riga = self.exercise_list.itemWidget(elemento)
            if riga is not None:
                self.exercise_list.setItemWidget(elemento, None)
                riga.deleteLater()
        self.exercise_list.clear()

    def _carica_esercizi(self) -> None:
        self._chiudi_anteprima_hover()
        self._pulisci_righe_esercizi()
        self._catalogo_esercizi = {}
        lib = self._libreria_corrente()
        if lib is None:
            self.description.setText("Descrizione: -")
            return
        chiave_livello = self.livello.currentData()
        esercizi = lib.livelli.get(chiave_livello, []) if chiave_livello else []
        for esercizio in esercizi:
            # Come in «Genera verifiche»: card con anteprima, aggiunta e
            # trascinamento verso la composizione.
            item = QListWidgetItem()
            item.setData(Qt.UserRole, esercizio)
            item.setSizeHint(QSize(10, 44))
            riga = EsercizioRiga()
            riga.imposta_modalita("raccolta")
            riga.impostaNome(esercizio.nome_visualizzato)
            riga.impostaEsercizio(esercizio)
            self._catalogo_esercizi[esercizio.chiave_univoca] = esercizio
            riga.aggiungi.connect(partial(self._aggiungi_da_riga, item))
            riga.doppioClic.connect(partial(self._aggiungi_da_riga, item))
            riga.anteprimaHover.connect(
                partial(self._mostra_anteprima, esercizio, self.exercise_list)
            )
            riga.anteprimaLasciata.connect(self._chiudi_anteprima_hover)
            riga.anteprimaCliccata.connect(
                partial(self._apri_anteprima_completa, esercizio)
            )
            self.exercise_list.addItem(item)
            self.exercise_list.setItemWidget(item, riga)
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
    # Composizione: una posizione = un esercizio + ripetizioni
    # ------------------------------------------------------------------
    def _selezioni(self) -> list[SelezioneEsercizio]:
        """Le posizioni correnti nel formato storico della raccolta."""
        return [
            SelezioneEsercizio(
                elemento.candidati[0],
                max(1, int(elemento.numero_estrazioni)),
            )
            for elemento in self.compositore.elementi
            if elemento.candidati
        ]

    def _elemento_per_id(self, id_posizione: int):
        return next(
            (
                elemento
                for elemento in self.compositore.elementi
                if elemento.id_posizione == id_posizione
            ),
            None,
        )

    def _aggiorna_area(self, id_selezionato: int | None = None) -> None:
        self.composition.imposta_posizioni(
            list(self.compositore.elementi), id_selezionato
        )

    def _seleziona_esercizio_da_riga(self, item: QListWidgetItem) -> None:
        self.exercise_list.clearSelection()
        item.setSelected(True)
        self.exercise_list.setCurrentItem(item)

    def _aggiungi_da_riga(self, item: QListWidgetItem) -> None:
        self._seleziona_esercizio_da_riga(item)
        self._aggiungi_esercizio(item)

    def _aggiungi_alla_composizione(self, esercizio: InfoEsercizio) -> None:
        """Crea una posizione con un solo esercizio e le ripetizioni iniziali.

        ``numero_estrazioni`` è usato come numero di ripetizioni della
        raccolta: il compositore resta quello delle verifiche (invariato) e
        viene solo impiegato come contenitore ordinato delle posizioni.
        """
        elemento = self.compositore.aggiungi_posizione([esercizio], punteggio=0.0)
        elemento.numero_estrazioni = self.QUANTITA_INIZIALE
        self._aggiorna_area(elemento.id_posizione)

    def _aggiungi_esercizio(self, item: QListWidgetItem) -> None:
        esercizio = item.data(Qt.UserRole)
        if not isinstance(esercizio, InfoEsercizio):
            return
        self._aggiungi_alla_composizione(esercizio)

    def _ricevi_nuova_posizione(self, dati: DatiTrascinamentoEsercizio) -> None:
        """Rilascio nello spazio vuoto: l'esercizio fonda una nuova posizione."""
        if dati.proviene_da_composizione:
            # Le schede della raccolta non si spostano per trascinamento.
            return
        esercizio = self._catalogo_esercizi.get(dati.chiave_esercizio)
        if esercizio is not None:
            self._aggiungi_alla_composizione(esercizio)

    def _ricevi_eliminazione(self, id_posizione: int, indice: int) -> None:
        elemento = self._elemento_per_id(id_posizione)
        if elemento is None or not (0 <= indice < len(elemento.candidati)):
            return
        del elemento.candidati[indice]
        if not elemento.candidati:
            self.compositore.rimuovi_posizione(id_posizione)
        self._aggiorna_area()

    def _imposta_quantita(self, id_posizione: int, valore: int) -> None:
        elemento = self._elemento_per_id(id_posizione)
        if elemento is not None:
            elemento.numero_estrazioni = max(1, int(valore))

    def _sposta_posizione(self, id_posizione: int, delta: int) -> None:
        indice = next(
            (
                i
                for i, elemento in enumerate(self.compositore.elementi)
                if elemento.id_posizione == id_posizione
            ),
            None,
        )
        if indice is None:
            return
        destinazione = indice + delta
        if 0 <= destinazione < len(self.compositore.elementi):
            self.compositore.sposta_posizione(indice, destinazione)
            self._aggiorna_area(destinazione + 1)

    def _svuota(self) -> None:
        self.compositore.svuota()
        self._aggiorna_area()
        self._raccolta = None
        self._firma_contenuto = None
        self._firma_resa = None

    # ------------------------------------------------------------------
    # Anteprima modale e generazione PDF
    # ------------------------------------------------------------------
    def apri_anteprima(self) -> None:
        """Apre la finestra modale con anteprima A4 e parametri."""
        self.dialogo_anteprima.apri()

    def _firma_contenuto_raccolta(self) -> tuple:
        """Identifica gli esercizi: se non cambia, non vengono rigenerati."""
        return (
            self.font_size.value(),
            self.format.currentText(),
            self.spaziatura_minima.value(),
            tuple(
                (selezione.esercizio.chiave_univoca, selezione.quantita)
                for selezione in self._selezioni()
            ),
        )

    def _html_raccolta(self, esercizi) -> str:
        """HTML della raccolta con lo stesso motore del PDF finale (v11)."""
        return genera_html_raccolta(
            esercizi,
            self.font_size.value(),
            self.format.currentText(),
            self.dialogo_anteprima.tipo_impaginazione(),
            self.font_family.currentText(),
        )

    def _prepara_raccolta_corrente(self) -> RaccoltaPreparata:
        contenuto = self._firma_contenuto_raccolta()
        resa = (
            self.font_family.currentText(),
            self.dialogo_anteprima.tipo_impaginazione(),
            self.spaziatura_minima.value(),
        )
        if self._raccolta is not None and self._firma_contenuto == contenuto:
            # Cambiare solo font o impaginazione non deve estrarre nuovi
            # esercizi: si riusa la raccolta e si ricostruisce il solo HTML.
            if self._firma_resa != resa:
                html = self._html_raccolta(self._raccolta.esercizi)
                self._raccolta = replace(
                    self._raccolta,
                    html=html,
                    tipo_impaginazione=resa[1],
                    font_family=resa[0],
                )
                self._firma_resa = resa
            return self._raccolta
        raccolta = self._genera_raccolta_corrente()
        self._raccolta = raccolta
        self._firma_contenuto = contenuto
        self._firma_resa = resa
        return raccolta

    def _genera_raccolta_corrente(self) -> RaccoltaPreparata:
        """Genera esercizi, analisi e HTML con il motore della raccolta (v11).

        L'anteprima usa lo stesso generatore del PDF finale, così ciò che si
        vede nella finestra è ciò che viene stampato.
        """
        return prepara_raccolta(
            self._selezioni(),
            self.font_size.value(),
            self.format.currentText(),
            self.dialogo_anteprima.tipo_impaginazione(),
            self.font_family.currentText(),
            solleva_su_problemi=False,
        )

    def _anteprima_modale_html(self) -> str:
        if not self._selezioni():
            return genera_anteprima_messaggio(
                "Aggiungi almeno un esercizio alla composizione "
                "(pulsante + accanto all'esercizio)."
            )
        try:
            return self._prepara_raccolta_corrente().html
        except Exception as exc:
            self._raccolta = None
            self._firma_contenuto = None
            self._firma_resa = None
            return genera_anteprima_messaggio(str(exc))

    def _aggiorna_anteprima_modale(self) -> None:
        self.dialogo_anteprima.imposta_anteprima(
            self._anteprima_modale_html()
        )

    def _conferma_modale(self) -> None:
        if not self._selezioni():
            QMessageBox.information(
                self,
                "Raccolta",
                "Aggiungi almeno un esercizio alla composizione "
                "(pulsante + accanto all'esercizio).",
            )
            return
        try:
            self._prepara_raccolta_corrente()
        except Exception as exc:
            QMessageBox.warning(self, "Raccolta", str(exc))
            return
        # La modale viene nascosta durante la stampa: i messaggi di esito
        # restano cliccabili anche con la finestra di anteprima aperta.
        dialogo = self.dialogo_anteprima
        dialogo.hide()
        try:
            riuscito = self._salva_pdf()
        finally:
            if not riuscito:
                dialogo.show()
        if riuscito:
            dialogo.accept()

    def _salva_pdf(self) -> bool:
        if self._raccolta is None:
            return False
        forza = False
        if self._raccolta.analisi.ha_problemi:
            risposta = QMessageBox.question(
                self,
                "Raccolta PDF",
                "La stima segnala contenuti vicini ai margini.\n"
                "L'anteprima ha già ridotto il font: procedere comunque "
                "con la stampa?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if risposta != QMessageBox.Yes:
                return False
            forza = True
        nome_file = f"{(self.name.text().strip() or 'esercizi')}.pdf"
        try:
            percorso = self.services.genera_raccolta_pdf(
                self._raccolta, nome_file=nome_file, forza=forza
            )
        except Exception as exc:
            QMessageBox.critical(
                self,
                "Raccolta PDF",
                f"Errore nella stampa del PDF:\n{exc}",
            )
            return False
        QMessageBox.information(
            self, "Raccolta PDF", f"PDF creato:\n{percorso}"
        )
        return True

    # ------------------------------------------------------------------
    # Anteprima flottante dell'esercizio
    # ------------------------------------------------------------------
    def _mostra_anteprima(
        self, esercizio: InfoEsercizio, ancora: QWidget | None = None
    ) -> None:
        """Anteprima rapida: solo la traccia, mai lo svolgimento.

        La finestra non viene mai posizionata sopra il cursore (quando
        ``ancora`` è ``None`` parte 12px a destra/sotto): così il passaggio del
        mouse non entra/esce dalla scheda in loop e l'anteprima non sfarfalla.
        """
        if trascinamento_in_corso() or not isinstance(esercizio, InfoEsercizio):
            return
        identificativo = esercizio.chiave_univoca
        if (
            self._anteprima_hover is not None
            and self._anteprima_id == identificativo
            and self._anteprima_hover.isVisible()
        ):
            posiziona_anteprima(self._anteprima_hover, ancora)
            return
        self.ultima_anteprima = genera_anteprima_testo_esercizio(
            esercizio,
            2.0,
            self.font_size.value(),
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
        posiziona_anteprima(self._anteprima_hover, ancora)
        self._anteprima_hover.show()

    def _apri_anteprima_completa(self, esercizio: InfoEsercizio) -> None:
        """Apre la modale con titolo, traccia e svolgimento dell'esercizio."""
        if trascinamento_in_corso() or not isinstance(esercizio, InfoEsercizio):
            return
        self._chiudi_anteprima_hover()
        try:
            html = genera_anteprima_esercizio(
                esercizio,
                2.0,
                self.font_size.value(),
                mostra_soluzione=True,
                mostra_punteggio=False,
                titolo=esercizio.nome_visualizzato,
            )
        except Exception as exc:  # l'anteprima non deve bloccare la finestra
            html = genera_anteprima_messaggio(str(exc))
        if self._anteprima_completa is None or not isValid(
            self._anteprima_completa
        ):
            self._anteprima_completa = DialogoAnteprimaCompleta(self)
        self._anteprima_completa.mostra(html, esercizio.nome_visualizzato)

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
