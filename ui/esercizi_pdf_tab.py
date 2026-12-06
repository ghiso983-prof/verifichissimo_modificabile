"""Pagina «Raccolte Esercizi PDF»: composizione e stampa delle raccolte.

La pagina carica ``ui/forms/ExercisesTab.ui`` e collega elenco esercizi,
quantità e generazione del PDF ai servizi di ``services/esercizi.py``.
"""

from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QWidget,
)
from shiboken6 import isValid

from Configurazione.modelli import InfoEsercizio
from Impaginazione.layout_anteprima import (
    genera_anteprima_esercizio,
    genera_anteprima_messaggio,
    genera_anteprima_verifiche_modale,
)
from Impaginazione.generatore_pdf import _costruisci_html_unico_pdf
from Impaginazione.opzioni_anteprima import (
    applica_opzioni_output,
    normalizza_tipo,
    FONT_SIZE_PREDEFINITO,
    MARGINE_STAMPA_PX,
    dimensioni_pagina,
    altezza_utile_pagina,
    _css_numerazione,
    _css_font,
)
from services.esercizi import (
    RaccoltaPreparata,
    SelezioneEsercizio,
    genera_html_raccolta,
    prepara_raccolta,
)
from services.services import V2Services
from ui.anteprima_hover import crea_anteprima, posiziona_anteprima
from ui.dialogo_anteprima import DialogoAnteprima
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
        self._firma_contenuto: tuple | None = None
        self._firma_resa: tuple | None = None

        carica_ui(self, "ExercisesTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.exercise_list = w(self, "exercise_list", QListWidget)
        self.description = w(self, "description", QLabel)
        self.composition = w(self, "composition", QListWidget)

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
        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.apri_anteprima)
        self.dialogo_anteprima.anteprimaRichiesta.connect(
            self._aggiorna_anteprima_modale
        )
        self.dialogo_anteprima.confermaRichiesta.connect(self._conferma_modale)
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
                for selezione in self._selezioni
            ),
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
                # Ricostruiamo l'HTML usando l'unico motore (_costruisci_html_unico_pdf)
                # per garantire identico rendering tra anteprima e PDF finale.
                cfg = tipo_configurazione_raccolta(
                    self.name.text().strip() or "esercizi",
                    self.font_size.value(),
                    self.format.currentText(),
                    self.font_family.currentText(),
                    self.spaziatura_minima.value(),
                )
                html = _costruisci_html_unico_pdf(
                    self._raccolta.esercizi,
                    self.name.text().strip() or "esercizi",
                    cfg,
                )
                # Applichiamo le opzioni di impaginazione (2 colonne, centratura, etc.)
                html = applica_opzioni_output(
                    html,
                    self.dialogo_anteprima.tipo_impaginazione(),
                    normalizza_intestazioni=False,
                    font_family=self.font_family.currentText(),
                    altezza_massima_scheda=None,
                    compatta_esercizi=False,
                )
                # Assicuriamo che la spaziatura minima sia rispettata nel CSS
                html = self._fissa_spaziatura_minima(html, self.spaziatura_minima.value())
                # Aggiorniamo l'oggetto raccolta con il nuovo HTML
                self._raccolta = replace(
                    self._raccolta,
                    html=html,
                    tipo_impaginazione=resa[1],
                    font_family=resa[0],
                )
                self._firma_resa = resa
            return self._raccolta
        # Nuova raccolta: generiamo esercizi e analisi, poi HTML con _costruisci_html_unico_pdf
        raccolta = self._genera_raccolta_con_html_unico()
        self._raccolta = raccolta
        self._firma_contenuto = contenuto
        self._firma_resa = resa
        return raccolta

    def _fissa_spaziatura_minima(self, html: str, spaziatura_minima: int) -> str:
        """Assicura che la spaziatura minima tra verifiche sia rispettata nel CSS.

        Sostituisce margin-bottom:12px con margin-bottom:{spaziatura_minima}px
        nelle regole .es-riga-testo ed .esercizio-anteprima, così la distanza
        non può mai scendere sotto il valore selezionato dall'utente.
        """
        nuovo = html.replace(
            "margin-bottom:12px",
            f"margin-bottom:{spaziatura_minima}px",
        )
        # Gestisce anche il caso con eventuali spazi bianchi
        if nuovo == html:
            nuovo = html.replace(
                "margin-bottom: 12px",
                f"margin-bottom: {spaziatura_minima}px",
            )
        return nuovo

    def _genera_raccolta_con_html_unico(self) -> RaccoltaPreparata:
        """Genera la raccolta usando _costruisci_html_unico_pdf come unica sorgente di verità."""
        from Configurazione.modelli import ConfigurazioneGenerazione

        cfg = tipo_configurazione_raccolta(
            self.name.text().strip() or "esercizi",
            self.font_size.value(),
            self.format.currentText(),
            self.font_family.currentText(),
            self.spaziatura_minima.value(),
        )
        # Genera gli esercizi usando il servizio esistente
        raccolta = prepara_raccolta(
            self._selezioni,
            self.font_size.value(),
            self.format.currentText(),
            self.dialogo_anteprima.tipo_impaginazione(),
            self.font_family.currentText(),
            solleva_su_problemi=False,
        )
        # Ricostruiamo l'HTML usando l'unico motore _costruisci_html_unico_pdf
        # per garantire identico rendering tra anteprima e PDF finale.
        html = _costruisci_html_unico_pdf(
            raccolta.esercizi,
            self.name.text().strip() or "esercizi",
            cfg,
        )
        # Applichiamo le opzioni di impaginazione (2 colonne, centratura, etc.)
        html = applica_opzioni_output(
            html,
            self.dialogo_anteprima.tipo_impaginazione(),
            normalizza_intestazioni=False,
            font_family=self.font_family.currentText(),
            altezza_massima_scheda=None,
            compatta_esercizi=False,
        )
        # Assicuriamo che la spaziatura minima sia rispettata nel CSS
        html = self._fissa_spaziatura_minima(html, self.spaziatura_minima.value())
        # Aggiorniamo l'oggetto raccolta con il nuovo HTML
        raccolta = replace(raccolta, html=html)
        return raccolta

    def _anteprima_modale_html(self) -> str:
        if not self._selezioni:
            return genera_anteprima_messaggio(
                "Aggiungi almeno un esercizio alla composizione "
                "(doppio clic sull'elenco a sinistra)."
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
        if not self._selezioni:
            QMessageBox.information(
                self,
                "Raccolta",
                "Aggiungi almeno un esercizio alla composizione "
                "(doppio clic sull'elenco a sinistra).",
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


def tipo_configurazione_raccolta(
    nome_verifica: str,
    font_size: int,
    formato_pagina: str,
    font_family: str,
    spaziatura_minima: int,
) -> ConfigurazioneGenerazione:
    """Crea una configurazione usata da _costruisci_html_unico_pdf."""
    from Configurazione.modelli import ConfigurazioneGenerazione

    return ConfigurazioneGenerazione(
        nome_verifica=nome_verifica,
        numero_versioni=0,  # Non usato qui: calcolato dal motore
        font_size=font_size,
        formato_pagina=formato_pagina,
        font_family=font_family,
        spaziatura_minima=int(spaziatura_minima or 80),
    )


__all__ = ["EserciziPdfTab"]
