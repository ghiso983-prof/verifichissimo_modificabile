from __future__ import annotations

import json
import re
from functools import partial
from pathlib import Path

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from shiboken6 import isValid

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.guida_ai_librerie import componi_contesto, elenca_esempi
from Configurazione.modelli import (
    AssegnazioneVerifica,
    ConfigurazioneGenerazione,
    InfoEsercizio,
    PersonalizzazioneVerifica,
)
from Impaginazione.generatore_pdf import (
    analizza_spazio,
    genera_pdf_verifiche,
    salva_html_verifiche,
)
from Impaginazione.layout_anteprima import (
    genera_anteprima_esercizio,
    genera_anteprima_messaggio,
    genera_anteprima_testo_esercizio,
    genera_anteprima_verifiche_modale,
)
from Impaginazione.layout_soluzioni import genera_file_soluzioni_html
from Impaginazione.opzioni_anteprima import (
    altezza_utile_pagina,
    applica_opzioni_output,
)
from Impaginazione.riepilogo_facilitati import genera_pdf_riepilogo
from core.paths import CLASSI, LIBRERIE, MISURE_FILE, OUTPUT, ROOT
from layout.adattamento_gui import (
    FinestraProporzionale,
    configura_controlli_selezione,
    riduci_vincoli_interni,
)
from layout.configurazione import CONFIG_PATH, carica_configurazione, profilo_per_schermo
from layout.motore import MotoreLayout
from services.generazione import (
    conta_alunni_facilitati,
    costruisci_assegnazioni,
    genera_verifiche_da_assegnazioni,
)
from services.services import V2Services
from ui.anteprima_hover import (
    DialogoAnteprimaCompleta,
    crea_anteprima,
    posiziona_anteprima,
)
from ui.classes_tab import ClassesTab
from ui.costruttori_interfaccia import costruisci_pagine
from ui.dialogo_anteprima import DialogoAnteprima
from ui.disposizione_finestre import compatta_form
from ui.facilitation_dialog import PersonalizzazioneVerificheDialog
from services.livelli import (
    gruppi_da_elementi,
    pianifica_verifiche_livelli_per_assegnazioni,
)
from ui.levels_position import LevelGroupWidget
from ui.ui_caricamento import carica_ui, w
from ui.widgets import (
    AreaComposizioneVerifica,
    DatiTrascinamentoEsercizio,
    EsercizioRiga,
    GroupBox,
    NamesSelector,
    OutputSelector,
    trascinamento_in_corso,
)


def titolo_anteprima(names: NamesSelector, assegnazione: AssegnazioneVerifica) -> str:
    """Titolo di una scheda: nome alunno oppure «Verifica N. n»."""
    if (
        names.modalita() == "classe"
        and names.modalita_assegnazione() == "per nome"
        and assegnazione.nome
    ):
        return assegnazione.nome
    return f"Verifica N. {assegnazione.numero_verifica}"


def area_scorrevole(widget: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setObjectName("area")
    area.setWidgetResizable(True)
    area.setWidget(widget)
    return area


def applica_foglio_stile_radice() -> None:
    """Applica ``stile_moderno.qss`` dalla radice se non è già attivo.

    ``verifichissimo.py`` imposta lo stile a livello di QApplication prima di
    creare la finestra; questa funzione rende ``MainWindow`` utilizzabile anche
    da sola (test, finestre secondarie) senza sovrascrivere uno stile già
    applicato.
    """
    app = QApplication.instance()
    if app is None or app.styleSheet():
        return
    percorso = ROOT / "stile_moderno.qss"
    try:
        if percorso.is_file():
            app.setStyleSheet(percorso.read_text(encoding="utf-8"))
    except OSError:
        pass


def conferma_spazio(parent: QWidget, verifiche: list, cfg: ConfigurazioneGenerazione) -> bool:
    """Avvisa se il contenuto supera la pagina e blocca gli esercizi giganti.

    - Nessun problema: si prosegue.
    - Contenuto oltre la pagina: warning Si/No. «No» interrompe la
      generazione e riporta alle opzioni; «Si» prosegue (le verifiche brevi
      condividono la pagina, una verifica più alta di un foglio prosegue
      sulle pagine successive con gli esercizi interi e la verifica seguente
      riparte da una pagina nuova).
    - Esercizio singolo più alto di una pagina intera: messaggio di errore
      con OK, nessuna verifica generata e ritorno all'anteprima.
    """
    analisi = analizza_spazio(verifiche, cfg)
    cfg.versioni_per_pagina = analisi.verifiche_per_pagina
    if not analisi.ha_problemi:
        return True
    testo = "\n".join(analisi.messaggi)
    risposta = QMessageBox.question(
        parent,
        "Verifiche fuori pagina",
        "ATTENZIONE: una o più verifiche o esercizi superano lo spazio della pagina.\n\n"
        + testo
        + "\n\nLe verifiche brevi continueranno a condividere la pagina; una "
        "verifica più alta di una pagina proseguirà sulle pagine successive "
        "con gli esercizi interi, e la verifica seguente ripartirà da una "
        "pagina nuova.\n\nProcedere comunque alla generazione?",
        QMessageBox.Yes | QMessageBox.No,
        QMessageBox.No,
    )
    if risposta != QMessageBox.Yes:
        return False
    if analisi.esercizi_troppo_grandi:
        dettagli = []
        for indice_verifica, numero, nome, altezza in analisi.esercizi_troppo_grandi:
            dettagli.append(
                f"«{nome}» (verifica {indice_verifica}, esercizio {numero}): "
                f"circa {altezza:.0f}px, mentre la pagina {analisi.formato} "
                f"offre {analisi.spazio_utilizzabile_px}px."
            )
        QMessageBox.critical(
            parent,
            "Esercizio troppo grande",
            "Il singolo esercizio è troppo grande per essere rappresentato "
            "in una pagina.\n\n"
            + "\n".join(dettagli)
            + "\n\nLa verifica non è stata generata.",
            QMessageBox.Ok,
        )
        return False
    return True


def convalida_conteggi(parent: QWidget, totale: int, semplificate: int) -> bool:
    """Impedisce che le semplificate superino il totale delle verifiche."""
    if totale < 1:
        QMessageBox.warning(
            parent, "Verifiche", "Il numero totale delle verifiche deve essere almeno 1."
        )
        return False
    if semplificate > totale:
        QMessageBox.warning(
            parent,
            "Verifiche semplificate",
            "Il numero di verifiche semplificate non può superare il numero "
            f"totale di verifiche ({totale}).",
        )
        return False
    return True


def chiedi_personalizzazione(
    parent: QWidget,
    assegnazioni: list[AssegnazioneVerifica],
    compositore: CompositoreVerifiche,
    contesto: str = "genera",
) -> dict[str, PersonalizzazioneVerifica] | None:
    """Mostra un'unica finestra; None significa che l'utente ha annullato."""
    if not any(assegnazione.semplificata for assegnazione in assegnazioni):
        return {}
    if not compositore.elementi:
        raise ValueError("Impossibile personalizzare una composizione vuota.")
    dialogo = PersonalizzazioneVerificheDialog(
        parent, assegnazioni, compositore, contesto=contesto
    )
    if dialogo.exec() != QDialog.Accepted:
        return None
    return dialogo.personalizzazioni()


def esporta(
    parent: QWidget,
    services: V2Services,
    verifiche: list,
    cfg: ConfigurazioneGenerazione,
    assegnazioni: list[AssegnazioneVerifica] | None = None,
    tipo_impaginazione: str = "normale",
) -> None:
    output = services.cartella_output()
    valida, errore = services.valida_cartella_output()
    if not valida:
        raise ValueError(errore)
    # Riempimento dinamico: più verifiche brevi condividono la pagina, ma
    # nessuna verifica viene mai spezzata a metà.
    per_pagina = int(getattr(cfg, "versioni_per_pagina", 0) or 0)
    if per_pagina <= 0:
        per_pagina = analizza_spazio(verifiche, cfg).verifiche_per_pagina
    per_pagina = max(1, per_pagina)
    cfg.versioni_per_pagina = per_pagina
    altezza = altezza_utile_pagina(cfg.formato_pagina) / per_pagina
    # La spaziatura tra verifiche è già applicata dal generatore HTML unico
    # leggendo cfg.spaziatura_minima: nessuna sostituzione testuale qui.
    trasforma = lambda codice: applica_opzioni_output(  # noqa: E731
        codice,
        tipo_impaginazione,
        altezza_massima_scheda=altezza,
    )
    pdfs = genera_pdf_verifiche(
        verifiche, cfg, output, False, trasformazione_html=trasforma
    )
    html = salva_html_verifiche(
        verifiche, cfg, output, trasformazione_html=trasforma
    )
    soluzioni = genera_file_soluzioni_html(
        verifiche, cfg.nome_verifica, output / f"soluzioni_{cfg.nome_verifica}.html"
    )
    creati = [*pdfs, html, soluzioni]
    facilitati = [
        assegnazione for assegnazione in (assegnazioni or [])
        if assegnazione.semplificata
    ]
    if facilitati:
        creati.append(
            genera_pdf_riepilogo(facilitati, output, services=services)
        )
    QMessageBox.information(
        parent,
        "Generazione completata",
        f"File creati in:\n{output}\n\n" + "\n".join(str(p) for p in creati),
    )


class GenerateTab(QWidget):
    # Punteggio iniziale delle nuove posizioni. Non è più selezionabile nella
    # libreria: il punteggio si modifica solo nella riga della composizione.
    PUNTI_INIZIALI = 2.0

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.compositore = CompositoreVerifiche()
        self.verifiche_generate: list = []
        self.ultime_assegnazioni: list[AssegnazioneVerifica] = []
        self.personalizzazioni_alunni: dict[
            str, set[int] | PersonalizzazioneVerifica
        ] = {}

        self.ultima_anteprima = ""
        self._anteprima_hover: QDialog | None = None
        self._anteprima_view: QWebEngineView | None = None
        self._anteprima_id: str | None = None
        self._anteprima_completa: DialogoAnteprimaCompleta | None = None
        carica_ui(self, "GenerateTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.exercise_list = w(self, "exercise_list", QListWidget)
        self.description = w(self, "description", QLabel)
        self.posizione_alternativa = w(self, "posizione_alternativa", QComboBox)
        self.composition = w(self, "composition", AreaComposizioneVerifica)
        # Catalogo degli esercizi attualmente visibili: il drag & drop
        # trasporta solo la chiave univoca, qui viene risolto l'oggetto reale.
        self._catalogo_esercizi: dict[str, InfoEsercizio] = {}

        # Tutti i parametri di configurazione vivono nella finestra modale:
        # la pagina principale conserva soltanto la composizione.
        self.dialogo_anteprima = DialogoAnteprima(
            self, services, modalita="verifica", tipo_nomi="genera"
        )
        self.name = self.dialogo_anteprima.nome_file
        self.versions = self.dialogo_anteprima.versions
        self.semplificate = self.dialogo_anteprima.semplificate
        self.conteggio_classe = self.dialogo_anteprima.conteggio_classe
        self.font_size = self.dialogo_anteprima.font_size
        self.format = self.dialogo_anteprima.format
        self.font_family = self.dialogo_anteprima.font_family
        self.spaziatura_minima = self.dialogo_anteprima.spaziatura_minima
        self.shuffle = self.dialogo_anteprima.shuffle
        self.names = self.dialogo_anteprima.names
        self.name.setText("verifica")

        if self.materia.count() == 0:
            self.materia.addItems(["Matematica", "Fisica"])
        self.exercise_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.exercise_list.clear()
        self.description.setText("Descrizione: -")
        self.posizione_alternativa.setToolTip(
            "Posizione di destinazione del pulsante «+ alternativa»"
        )

        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.apri_anteprima)
        w(self, "svuota", QPushButton).clicked.connect(self.clear_composition)
        splitter = w(self, "splitter", QSplitter)
        # Il .ui usa lo SplitterProporzionale dell'originale: la quota 40/60
        # va impostata sul widget, non con setSizes() in pixel.
        if hasattr(splitter, "imposta_proporzioni"):
            splitter.imposta_proporzioni(40, 60)
        else:
            splitter.setSizes([400, 600])

        self._sincronizzazione_posizione = False
        self.posizione_alternativa.currentIndexChanged.connect(
            self._seleziona_posizione_da_menu
        )
        self.composition.nuovaPosizioneRichiesta.connect(
            self._ricevi_nuova_posizione
        )
        self.composition.alternativaRichiesta.connect(
            self._ricevi_alternativa
        )
        self.composition.eliminazioneRichiesta.connect(
            self._ricevi_eliminazione
        )
        self.composition.posizioneSelezionata.connect(
            self._seleziona_posizione_da_area
        )
        self.composition.punteggioCambiato.connect(self.imposta_punteggio)
        self.composition.spostamentoRichiesto.connect(self.move_position)
        self.composition.anteprimaHover.connect(self._mostra_anteprima_breve)
        self.composition.anteprimaLasciata.connect(self._chiudi_anteprima_hover)
        self.composition.anteprimaCompletaRichiesta.connect(
            self._apri_anteprima_completa
        )

        self.materia.currentTextChanged.connect(self.update_libraries)
        self.library.currentTextChanged.connect(self.update_livelli)
        self.livello.currentIndexChanged.connect(self.update_exercises)
        self.exercise_list.itemSelectionChanged.connect(self.update_description)
        self.exercise_list.viewport().installEventFilter(self)
        self.names.modalitaChanged.connect(self.sincronizza_con_classe)
        self.names.classeChanged.connect(self.sincronizza_con_classe)
        self.dialogo_anteprima.anteprimaRichiesta.connect(
            self._aggiorna_anteprima_modale
        )
        self.dialogo_anteprima.confermaRichiesta.connect(self._conferma_modale)
        self.update_libraries()
        self.sincronizza_con_classe()
        self.refresh_composition()
        compatta_form(self.dialogo_anteprima)

    def apri_anteprima(self) -> None:
        """Apre la finestra modale di anteprima e parametri."""
        self._chiudi_anteprima_hover()
        self.dialogo_anteprima.apri()

    def _anteprima_modale_html(self) -> str:
        """HTML di anteprima: TUTTE le verifiche generate, una scheda ciascuna."""
        try:
            if not self.compositore.elementi:
                return genera_anteprima_messaggio(
                    "Aggiungi almeno un esercizio alla composizione."
                )
            cfg = self.configuration()
            assegnazioni = self.assegnazioni()
            if not assegnazioni:
                return genera_anteprima_messaggio(
                    "Nessuna verifica da generare."
                )
            verifiche = genera_verifiche_da_assegnazioni(
                self.compositore,
                cfg,
                assegnazioni,
                {},
                self.services,
                tipo_assegnazione=self.names.modalita_assegnazione(),
            )
            if not verifiche:
                return genera_anteprima_messaggio(
                    "Anteprima non disponibile."
                )
            titoli = [
                titolo_anteprima(self.names, assegnazione)
                for assegnazione in assegnazioni
            ]
            # Stessi valori del PDF finale: font scelto dall'utente
            # (nessun auto-fit) e verifiche complete per pagina.
            analisi = analizza_spazio(verifiche, cfg)
            html = genera_anteprima_verifiche_modale(
                verifiche,
                font_size=cfg.font_size,
                tipo_impaginazione=self.dialogo_anteprima.tipo_impaginazione(),
                titoli=titoli,
                font_family=cfg.font_family,
                formato_pagina=cfg.formato_pagina,
                verifiche_per_pagina=analisi.verifiche_per_pagina,
                spaziatura_minima=self.spaziatura_minima.value(),
            )
            # Stessa trasformazione dell'HTML/PDF finale: anteprima identica.
            per_pagina = max(1, int(analisi.verifiche_per_pagina or 1))
            return applica_opzioni_output(
                html,
                self.dialogo_anteprima.tipo_impaginazione(),
                altezza_massima_scheda=altezza_utile_pagina(cfg.formato_pagina)
                / per_pagina,
            )
        except Exception as exc:  # l'anteprima non deve bloccare la finestra
            return genera_anteprima_messaggio(
                f"Anteprima non disponibile: {exc}"
            )

    def _aggiorna_anteprima_modale(self) -> None:
        self.dialogo_anteprima.imposta_anteprima(
            self._anteprima_modale_html()
        )

    def _conferma_modale(self) -> None:
        # La modale viene nascosta durante la generazione: i dialoghi del
        # motore (personalizzazione, spazio, esito) non devono essere bloccati.
        dialogo = self.dialogo_anteprima
        dialogo.hide()
        try:
            riuscito = self.generate()
        finally:
            if not riuscito:
                dialogo.show()
        if riuscito:
            dialogo.accept()

    def sincronizza_con_classe(self) -> None:
        """In modalità classe i conteggi sono automatici e non modificabili."""
        if self.names.modalita() == "classe":
            alunni = self.names.alunni()
            self.versions.setValue(len(alunni))
            self.semplificate.setValue(conta_alunni_facilitati(alunni, self.services))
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

    def update_libraries(self) -> None:
        materia = self.materia.currentText()
        libs = [lib for lib in self.services.gestore.librerie if lib.materia == materia]
        self.library.blockSignals(True)
        try:
            self.library.clear()
            self.library.addItems([lib.nome for lib in libs])
        finally:
            self.library.blockSignals(False)
        self.update_livelli()

    def update_livelli(self) -> None:
        """Popola il selettore del livello con i dati già presenti nella libreria."""
        lib = next(
            (x for x in self.services.gestore.librerie if x.nome == self.library.currentText()),
            None,
        )
        self.livello.blockSignals(True)
        try:
            self.livello.clear()
            if lib is not None:
                for chiave, esercizi in lib.livelli.items():
                    etichetta = esercizi[0].etichetta_livello if esercizi else chiave
                    self.livello.addItem(str(etichetta), chiave)
        finally:
            self.livello.blockSignals(False)
        self.update_exercises()

    def _pulisci_righe_esercizi(self) -> None:
        """Rimuove le vecchie righe prima di ricaricare la libreria."""
        for indice in range(self.exercise_list.count()):
            elemento = self.exercise_list.item(indice)
            riga = self.exercise_list.itemWidget(elemento)
            if riga is not None:
                self.exercise_list.setItemWidget(elemento, None)
                riga.deleteLater()
        self.exercise_list.clear()

    def update_exercises(self) -> None:
        # Le righe referenziate dall'anteprima stanno per essere distrutte.
        self._chiudi_anteprima_hover()
        self._pulisci_righe_esercizi()
        self._catalogo_esercizi = {}
        lib = next((x for x in self.services.gestore.librerie if x.nome == self.library.currentText()), None)
        if not lib:
            return
        chiave_livello = self.livello.currentData()
        esercizi = lib.livelli.get(chiave_livello, []) if chiave_livello is not None else []
        for esercizio in esercizi:
            # Il nome è disegnato da EsercizioRiga: se lo si mette anche
            # nell'item, il delegate della lista lo disegna una seconda volta
            # sotto il widget e le due scritte si sovrappongono.
            item = QListWidgetItem()
            item.setData(Qt.UserRole, esercizio)
            item.setSizeHint(QSize(10, 44))
            riga = EsercizioRiga()
            riga.impostaNome(esercizio.nome_visualizzato)
            riga.impostaEsercizio(esercizio)
            self._catalogo_esercizi[esercizio.chiave_univoca] = esercizio
            riga.aggiungi.connect(partial(self._aggiungi_da_riga, item))
            riga.alternativa.connect(partial(self._aggiungi_alternativa_da_riga, item))
            riga.doppioClic.connect(partial(self._aggiungi_da_riga, item))
            riga.anteprimaHover.connect(
                partial(
                    self._mostra_anteprima_breve,
                    esercizio,
                    self.exercise_list,
                )
            )
            riga.anteprimaLasciata.connect(self._chiudi_anteprima_hover)
            riga.anteprimaCliccata.connect(
                partial(self._apri_anteprima_completa, esercizio)
            )
            self.exercise_list.addItem(item)
            self.exercise_list.setItemWidget(item, riga)

    def _seleziona_esercizio_da_riga(self, item: QListWidgetItem) -> None:
        self.exercise_list.clearSelection()
        item.setSelected(True)
        self.exercise_list.setCurrentItem(item)

    def _aggiungi_da_riga(self, item: QListWidgetItem) -> None:
        self._seleziona_esercizio_da_riga(item)
        self.add_exercise(False)

    def _aggiungi_alternativa_da_riga(self, item: QListWidgetItem) -> None:
        self._seleziona_esercizio_da_riga(item)
        if self._id_posizione_selezionata() is None and self.compositore.elementi:
            # Se la combo non è ancora stata popolata, la destinazione è
            # l'ultima posizione occupata, cioè quella inserita per prima.
            id_precedente = self.compositore.elementi[-1].id_posizione
            indice = self.posizione_alternativa.findData(id_precedente)
            if indice >= 0:
                self.posizione_alternativa.setCurrentIndex(indice)
        self.add_exercise(True)

    def update_description(self) -> None:
        items = self.exercise_list.selectedItems()
        if not items:
            self.description.setText("Descrizione: -")
            return
        exercise = items[0].data(Qt.UserRole)
        self.description.setText(
            f"Descrizione: {exercise.descrizione}\nPunteggio consigliato: {exercise.punteggio:g}"
            if hasattr(exercise, "punteggio")
            else f"Descrizione: {exercise.descrizione}"
        )

    def _id_posizione_selezionata(self) -> int | None:
        dato = self.posizione_alternativa.currentData()
        return int(dato) if dato is not None else None

    def _popola_menu_posizioni(self, preferito: int | None) -> None:
        """Elenca solo le posizioni occupate, mantenendo la selezione corrente."""
        self.posizione_alternativa.clear()
        for elemento in self.compositore.elementi:
            if elemento.candidati:
                self.posizione_alternativa.addItem(
                    f"Posizione {elemento.id_posizione}", elemento.id_posizione
                )
        indice = (
            self.posizione_alternativa.findData(preferito)
            if preferito is not None
            else -1
        )
        if indice < 0 and self.posizione_alternativa.count():
            indice = 0
        self.posizione_alternativa.setCurrentIndex(indice)

    def _seleziona_posizione_da_area(self, id_posizione: int) -> None:
        """Sincronizza la combo quando la posizione è scelta nell'area visiva."""
        # Un clic su una scheda può diventare l'inizio di un drag: l'anteprima
        # rapida va chiusa subito, prima che parta il trascinamento.
        self._chiudi_anteprima_hover()
        if self._sincronizzazione_posizione:
            return
        self._sincronizzazione_posizione = True
        try:
            indice = self.posizione_alternativa.findData(id_posizione)
            if indice >= 0:
                self.posizione_alternativa.setCurrentIndex(indice)
        finally:
            self._sincronizzazione_posizione = False

    def _seleziona_posizione_da_menu(self, _indice: int) -> None:
        if self._sincronizzazione_posizione:
            return
        id_posizione = self._id_posizione_selezionata()
        if id_posizione is None:
            return
        self._sincronizzazione_posizione = True
        try:
            self.composition.seleziona_posizione(
                id_posizione, assicura_visibile=True
            )
        finally:
            self._sincronizzazione_posizione = False

    def add_exercise(self, alternative: bool) -> None:
        selezionati = [item.data(Qt.UserRole) for item in self.exercise_list.selectedItems()]
        if not selezionati:
            QMessageBox.warning(self, "Composizione", "Seleziona almeno un esercizio.")
            return

        if alternative:
            id_destinazione = self._id_posizione_selezionata()
            elemento = self._elemento_per_id(id_destinazione)
            if elemento is None:
                QMessageBox.warning(
                    self,
                    "Composizione",
                    "Seleziona una posizione già occupata per aggiungere alternative.",
                )
                return
            for esercizio in selezionati:
                self._aggiungi_candidato(elemento, esercizio)
            self.refresh_composition(elemento.id_posizione)
            return

        selezionati = selezionati[:1]
        elemento = self.compositore.aggiungi_posizione(
            selezionati, self.PUNTI_INIZIALI
        )
        self.refresh_composition(elemento.id_posizione)

    # ------------------------------------------------- Drag & drop composizione

    def _elemento_per_id(self, id_posizione: int | None):
        """Posizione del compositore con l'id indicato, se ancora presente."""
        if id_posizione is None:
            return None
        return next(
            (
                elemento for elemento in self.compositore.elementi
                if elemento.id_posizione == id_posizione
            ),
            None,
        )

    @staticmethod
    def _aggiungi_candidato(elemento, esercizio) -> bool:
        """Aggiunge un'alternativa evitando duplicati nella stessa posizione."""
        if any(
            candidato.chiave_univoca == esercizio.chiave_univoca
            for candidato in elemento.candidati
        ):
            return False
        elemento.candidati.append(esercizio)
        return True

    def _estrai_alternativa(self, elemento, indice: int | None):
        """Rimuove e restituisce l'alternativa; elimina la posizione se resta vuota."""
        if indice is None or not (0 <= indice < len(elemento.candidati)):
            return None
        esercizio = elemento.candidati.pop(indice)
        if not elemento.candidati:
            # rimuovi_posizione rinumera le posizioni rimaste: il chiamante
            # deve usare i riferimenti agli oggetti, non gli id catturati prima.
            self.compositore.rimuovi_posizione(elemento.id_posizione)
        return esercizio

    def _ricevi_nuova_posizione(self, dati: DatiTrascinamentoEsercizio) -> None:
        """Rilascio nel vuoto: l'esercizio fonda una nuova posizione."""
        esercizio = None
        if dati.proviene_da_composizione:
            origine = self._elemento_per_id(dati.id_posizione)
            if origine is not None:
                esercizio = self._estrai_alternativa(
                    origine, dati.indice_alternativa
                )
        else:
            esercizio = self._catalogo_esercizi.get(dati.chiave_esercizio)
        if esercizio is None:
            return
        elemento = self.compositore.aggiungi_posizione(
            [esercizio], self.PUNTI_INIZIALI
        )
        self.refresh_composition(elemento.id_posizione)

    def _ricevi_alternativa(
        self, dati: DatiTrascinamentoEsercizio, id_destinazione: int
    ) -> None:
        """Rilascio su una scheda: l'esercizio diventa alternativa della posizione."""
        destinazione = self._elemento_per_id(id_destinazione)
        if destinazione is None:
            return
        if dati.proviene_da_composizione:
            if dati.id_posizione == id_destinazione:
                return
            origine = self._elemento_per_id(dati.id_posizione)
            if origine is None:
                return
            esercizio = self._estrai_alternativa(
                origine, dati.indice_alternativa
            )
        else:
            esercizio = self._catalogo_esercizi.get(dati.chiave_esercizio)
        if esercizio is None:
            return
        self._aggiungi_candidato(destinazione, esercizio)
        self.refresh_composition(destinazione.id_posizione)

    def _ricevi_eliminazione(self, id_posizione: int, indice: int) -> None:
        elemento = self._elemento_per_id(id_posizione)
        if elemento is None or not (0 <= indice < len(elemento.candidati)):
            return
        del elemento.candidati[indice]
        if not elemento.candidati:
            self.compositore.rimuovi_posizione(id_posizione)
            self.refresh_composition()
        else:
            self.refresh_composition(elemento.id_posizione)

    def refresh_composition(self, id_selezionato: int | None = None) -> None:
        preferito = (
            self._id_posizione_selezionata()
            if id_selezionato is None
            else id_selezionato
        )
        self._sincronizzazione_posizione = True
        try:
            self._popola_menu_posizioni(preferito)
            self.composition.imposta_posizioni(
                list(self.compositore.elementi),
                self._id_posizione_selezionata(),
            )
        finally:
            self._sincronizzazione_posizione = False

    def imposta_punteggio(self, id_posizione: int, valore: float) -> None:
        elemento = self._elemento_per_id(id_posizione)
        if elemento is not None:
            elemento.punteggio = float(valore)

    def move_position(self, id_posizione: int, delta: int) -> None:
        indice = next(
            (
                i for i, elem in enumerate(self.compositore.elementi)
                if elem.id_posizione == id_posizione
            ),
            None,
        )
        if indice is None:
            return
        destinazione = indice + delta
        if 0 <= destinazione < len(self.compositore.elementi):
            self.compositore.sposta_posizione(indice, destinazione)
            # sposta_posizione rinumera gli id in base al nuovo ordine: la
            # posizione spostata ora ha l'id della destinazione (1-based).
            self.refresh_composition(destinazione + 1)

    def clear_composition(self) -> None:
        self.compositore.svuota()
        self.refresh_composition()

    def configuration(self) -> ConfigurazioneGenerazione:
        self.sincronizza_con_classe()
        return self.services.configurazione(
            nome_verifica=self.name.text().strip() or "verifica",
            numero_versioni=self.versions.value(),
            font_size=self.font_size.value(),
            formato_pagina=self.format.currentText(),
            font_family=self.font_family.currentText(),
            mescola_esercizi=self.shuffle.isChecked(),
            spaziatura_minima=self.spaziatura_minima.value(),
        )

    def assegnazioni(self) -> list[AssegnazioneVerifica]:
        return costruisci_assegnazioni(
            modalita=self.names.modalita(),
            alunni=self.names.alunni(),
            totale_manuale=self.versions.value(),
            numero_semplificate=self.semplificate.value(),
            tipo_assegnazione=self.names.modalita_assegnazione(),
            nomi_manuali=self.names.nomi(),
            services=self.services,
        )

    def genera_verifiche(self, cfg: ConfigurazioneGenerazione) -> list | None:
        assegnazioni = self.assegnazioni()
        if not convalida_conteggi(
            self, self.versions.value(), self.semplificate.value()
        ):
            return None
        if not assegnazioni:
            QMessageBox.warning(
                self, "Generazione", "Nessuna verifica da generare."
            )
            return None

        personalizzazioni = chiedi_personalizzazione(
            self, assegnazioni, self.compositore, contesto="genera"
        )
        if personalizzazioni is None:
            return None
        self.personalizzazioni_alunni = personalizzazioni

        verifiche = genera_verifiche_da_assegnazioni(
            self.compositore, cfg, assegnazioni, personalizzazioni, self.services,
            tipo_assegnazione=self.names.modalita_assegnazione(),
        )
        self.verifiche_generate = verifiche
        self.ultime_assegnazioni = assegnazioni
        return verifiche

    def _chiudi_anteprima_hover(self) -> None:
        # La finestra di anteprima è unica e viene riutilizzata: nasconderla
        # evita di distruggere il QWebEngineView durante la consegna degli
        # eventi Enter/Leave del mouse.
        if self._anteprima_hover is not None:
            try:
                self._anteprima_hover.hide()
            except RuntimeError:
                self._anteprima_hover = None
                self._anteprima_view = None
        self._anteprima_id = None

    def hideEvent(self, evento) -> None:  # noqa: N802
        # Cambiando pagina l'anteprima non deve restare sopra la nuova vista.
        self._chiudi_anteprima_hover()
        super().hideEvent(evento)

    def eventFilter(self, oggetto, evento) -> bool:
        # Durante la distruzione PySide6 può ricreare il wrapper Python senza
        # attributi: in quel caso non c'è più anteprima da chiudere.
        exercise_list = getattr(self, "exercise_list", None)
        if exercise_list is not None and not isValid(exercise_list):
            return False
        viewport = exercise_list.viewport() if exercise_list is not None else None
        if oggetto is viewport and evento.type() == QEvent.Leave:
            self._chiudi_anteprima_hover()
        return super().eventFilter(oggetto, evento)

    def _mostra_anteprima_breve(
        self, esercizio: InfoEsercizio, ancora: QWidget | None = None
    ) -> None:
        """Mostra solo la traccia, senza modali, durante l'hover.

        ``ancora`` è l'elenco accanto al quale posizionare il riquadro: per il
        catalogo è la lista di sinistra, per le schede della composizione è
        ``None`` (l'anteprima segue il cursore).
        """
        if trascinamento_in_corso() or not isinstance(esercizio, InfoEsercizio):
            return
        identificativo = str(esercizio.chiave_univoca)
        if (
            self._anteprima_hover is not None
            and self._anteprima_id == identificativo
            and self._anteprima_hover.isVisible()
        ):
            posiziona_anteprima(self._anteprima_hover, ancora)
            return

        try:
            self.ultima_anteprima = genera_anteprima_testo_esercizio(
                esercizio,
                self.PUNTI_INIZIALI,
                self.font_size.value(),
            )
        except Exception as exc:  # l'anteprima non deve bloccare la finestra
            self.ultima_anteprima = genera_anteprima_messaggio(str(exc))

        # Una sola QWebEngineView per tutta la sessione: crearla e distruggerla
        # a ogni movimento del mouse provocava un crash nativo in Qt6Core.
        if (
            self._anteprima_hover is None
            or self._anteprima_view is None
            or not isValid(self._anteprima_hover)
        ):
            self._anteprima_hover, self._anteprima_view = crea_anteprima(self)
            self._anteprima_id = None

        self._anteprima_hover.resize(460, 280)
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
                self.PUNTI_INIZIALI,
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

    def generate_singles(self) -> None:
        try:
            from core.motore_esercizi import genera_raccolta_da_dati
            esercizi = self.compositore.genera_esercizi_singoli(1)
            percorso = genera_raccolta_da_dati(
                esercizi, self.font_size.value(), self.services.cartella_output(),
                f"{self.name.text()}_esercizi.html",
            )
            QMessageBox.information(self, "Generazione", f"File creato:\n{percorso}")
        except Exception as exc:
            QMessageBox.critical(self, "Generazione", str(exc))

    def generate(self) -> bool:
        """Genera ed esporta le verifiche; True se l'operazione è riuscita."""
        try:
            cfg = self.configuration()
            verifiche = self.genera_verifiche(cfg)
            if verifiche is None:
                return False
            if not conferma_spazio(self, verifiche, cfg):
                return False
            esporta(
                self,
                self.services,
                verifiche,
                cfg,
                self.ultime_assegnazioni,
                self.dialogo_anteprima.tipo_impaginazione(),
            )
            return True
        except Exception as exc:
            QMessageBox.critical(self, "Generazione", str(exc))
            return False


class LevelsTab(QWidget):
    """Generazione per livelli con selezione indipendente degli esercizi."""

    PUNTI_INIZIALI = 2.0

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.verifiche_generate: list = []
        self.ultime_assegnazioni: list[AssegnazioneVerifica] = []
        self.personalizzazioni_alunni: dict[
            str, set[int] | PersonalizzazioneVerifica
        ] = {}

        # Stessa anteprima al passaggio del mouse usata dalle altre pagine.
        self.ultima_anteprima = ""
        self._anteprima_hover: QDialog | None = None
        self._anteprima_view: QWebEngineView | None = None
        self._anteprima_id: str | None = None
        self._anteprima_completa: DialogoAnteprimaCompleta | None = None
        carica_ui(self, "LevelsTab")
        self.materia = w(self, "materia", QComboBox)
        self.library = w(self, "library", QComboBox)
        self.livello = w(self, "livello", QComboBox)
        self.cartella = self.materia  # nome usato nelle istruzioni
        self.contenitore_posizioni = self.findChild(QLayout, "layout")

        # I parametri di configurazione sono nella finestra modale: la pagina
        # conserva selezione del livello, elenco aggiunto e composizione.
        self.dialogo_anteprima = DialogoAnteprima(
            self, services, modalita="verifica", tipo_nomi="livelli"
        )
        self.name = self.dialogo_anteprima.nome_file
        self.versions = self.dialogo_anteprima.versions
        self.semplificate = self.dialogo_anteprima.semplificate
        self.conteggio_classe = self.dialogo_anteprima.conteggio_classe
        self.font_size = self.dialogo_anteprima.font_size
        self.font = self.font_size  # compatibilità con il vecchio attributo
        self.format = self.dialogo_anteprima.format
        self.font_family = self.dialogo_anteprima.font_family
        self.spaziatura_minima = self.dialogo_anteprima.spaziatura_minima
        self.shuffle = self.dialogo_anteprima.shuffle
        self.names = self.dialogo_anteprima.names
        self.name.setText("verifica_livelli")

        if self.materia.count() == 0:
            self.materia.addItems(["Matematica", "Fisica"])
        self.livello.clear()
        self.contenitore_posizioni.setAlignment(Qt.AlignTop)
        self.contenitore_posizioni.setContentsMargins(4, 4, 4, 4)

        aggiungi = w(self, "aggiungi", QPushButton)
        aggiungi.setProperty("primary", True)
        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.apri_anteprima)
        splitter = w(self, "splitter", QSplitter)
        # Con il tema applicato la pagina «Genera verifiche» lascia circa il
        # 36% della larghezza alla colonna sinistra: usare la stessa quota fa
        # coincidere la posizione dei parametri.
        if hasattr(splitter, "imposta_proporzioni"):
            splitter.imposta_proporzioni(36, 64)
        else:
            splitter.setSizes([360, 640])

        self.posizioni: list[LevelGroupWidget] = []
        self.materia.currentTextChanged.connect(self._carica_librerie)
        self.library.currentTextChanged.connect(self._carica_livelli)
        aggiungi.clicked.connect(self.aggiungi_gruppo)
        self.names.modalitaChanged.connect(self.sincronizza_con_classe)
        self.names.classeChanged.connect(self.sincronizza_con_classe)
        self.dialogo_anteprima.anteprimaRichiesta.connect(
            self._aggiorna_anteprima_modale
        )
        self.dialogo_anteprima.confermaRichiesta.connect(self._conferma_modale)
        self._carica_librerie()
        self.sincronizza_con_classe()
        compatta_form(self.dialogo_anteprima)

    def apri_anteprima(self) -> None:
        """Apre la finestra modale di anteprima e parametri."""
        self._chiudi_anteprima_hover()
        self.dialogo_anteprima.apri()

    def _anteprima_modale_html(self) -> str:
        """HTML di anteprima: TUTTE le verifiche generate dai livelli aggiunti."""
        try:
            compositore = self.compositore()
            if not compositore.elementi:
                return genera_anteprima_messaggio(
                    "Aggiungi almeno un livello con esercizi verdi."
                )
            cfg = self.configuration()
            assegnazioni = self.assegnazioni()
            if not assegnazioni:
                return genera_anteprima_messaggio(
                    "Nessuna verifica da generare."
                )
            verifiche = genera_verifiche_da_assegnazioni(
                compositore,
                cfg,
                assegnazioni,
                {},
                self.services,
                tipo_assegnazione=self.names.modalita_assegnazione(),
            )
            if not verifiche:
                return genera_anteprima_messaggio(
                    "Anteprima non disponibile."
                )
            titoli = [
                titolo_anteprima(self.names, assegnazione)
                for assegnazione in assegnazioni
            ]
            # Stessi valori del PDF finale: font scelto dall'utente
            # (nessun auto-fit) e verifiche complete per pagina.
            analisi = analizza_spazio(verifiche, cfg)
            html = genera_anteprima_verifiche_modale(
                verifiche,
                font_size=cfg.font_size,
                tipo_impaginazione=self.dialogo_anteprima.tipo_impaginazione(),
                titoli=titoli,
                font_family=cfg.font_family,
                formato_pagina=cfg.formato_pagina,
                verifiche_per_pagina=analisi.verifiche_per_pagina,
                spaziatura_minima=self.spaziatura_minima.value(),
            )
            # Stessa trasformazione dell'HTML/PDF finale: anteprima identica.
            per_pagina = max(1, int(analisi.verifiche_per_pagina or 1))
            return applica_opzioni_output(
                html,
                self.dialogo_anteprima.tipo_impaginazione(),
                altezza_massima_scheda=altezza_utile_pagina(cfg.formato_pagina)
                / per_pagina,
            )
        except Exception as exc:  # l'anteprima non deve bloccare la finestra
            return genera_anteprima_messaggio(
                f"Anteprima non disponibile: {exc}"
            )

    def _aggiorna_anteprima_modale(self) -> None:
        self.dialogo_anteprima.imposta_anteprima(
            self._anteprima_modale_html()
        )

    def _conferma_modale(self) -> None:
        # La modale viene nascosta durante la generazione: i dialoghi del
        # motore (personalizzazione, spazio, esito) non devono essere bloccati.
        dialogo = self.dialogo_anteprima
        dialogo.hide()
        try:
            riuscito = self.generate()
        finally:
            if not riuscito:
                dialogo.show()
        if riuscito:
            dialogo.accept()

    def _libreria_corrente(self):
        nome = self.library.currentText()
        return next(
            (
                lib for lib in self.services.gestore.librerie
                if lib.nome == nome and lib.materia == self.materia.currentText()
            ),
            None,
        )

    def _carica_librerie(self) -> None:
        materia = self.materia.currentText()
        nomi = sorted({
            lib.nome for lib in self.services.gestore.librerie
            if lib.materia == materia
        })
        self.library.blockSignals(True)
        self.library.clear()
        self.library.addItems(nomi)
        self.library.blockSignals(False)
        self._carica_livelli()

    def _carica_livelli(self) -> None:
        self.livello.clear()
        lib = self._libreria_corrente()
        if lib is None:
            return
        if lib.errore:
            self.livello.addItem(f"Libreria non caricabile: {lib.errore}", None)
            return
        disponibili = [
            (etichetta, esercizi)
            for etichetta, esercizi in lib.livelli.items()
            if esercizi
        ]
        if not disponibili:
            self.livello.addItem("Nessun livello con esercizi", None)
            return
        for etichetta, esercizi in disponibili:
            self.livello.addItem(etichetta, list(esercizi))

    def aggiungi_gruppo(self) -> None:
        lib = self._libreria_corrente()
        if lib is None:
            QMessageBox.warning(
                self, "Livelli", "La libreria selezionata non è caricabile."
            )
            return
        indice = self.livello.currentIndex()
        esercizi = self.livello.itemData(indice)
        livello = self.livello.currentText()
        if not isinstance(esercizi, list) or not esercizi:
            QMessageBox.warning(
                self, "Livelli", "Il livello selezionato non contiene esercizi."
            )
            return
        if any(
            widget.chiave_gruppo() == (
                self.materia.currentText().casefold(),
                lib.nome.casefold(),
                livello.casefold(),
            )
            for widget in self.posizioni
        ):
            QMessageBox.information(
                self, "Livelli",
                f"Il livello {lib.nome} / {livello} è già presente nella lista.",
            )
            return

        widget = LevelGroupWidget(
            self.materia.currentText(), lib.nome, livello, esercizi, parent=self
        )
        widget.cestino.clicked.connect(
            lambda _checked=False, w=widget: self.rimuovi_gruppo(w)
        )
        widget.spostamentoRichiesto.connect(
            partial(self.sposta_gruppo, widget)
        )
        widget.anteprimaHover.connect(self._mostra_anteprima_breve)
        widget.anteprimaLasciata.connect(self._chiudi_anteprima_hover)
        widget.anteprimaCompletaRichiesta.connect(
            self._apri_anteprima_completa
        )
        self.posizioni.append(widget)
        self.contenitore_posizioni.addWidget(widget)
        self._aggiorna_limiti_posizioni()

    def sposta_gruppo(self, widget: LevelGroupWidget, delta: int) -> None:
        """Riordina il livello nella lista mantenendo allineati widget e modello."""
        if widget not in self.posizioni:
            return
        indice = self.posizioni.index(widget)
        destinazione = indice + delta
        if not (0 <= destinazione < len(self.posizioni)):
            return
        self.posizioni.pop(indice)
        self.posizioni.insert(destinazione, widget)
        self.contenitore_posizioni.removeWidget(widget)
        self.contenitore_posizioni.insertWidget(destinazione, widget)
        self._aggiorna_limiti_posizioni()

    def _aggiorna_limiti_posizioni(self) -> None:
        totale = len(self.posizioni)
        for indice, widget in enumerate(self.posizioni):
            widget.imposta_limiti(indice, totale)

    def rimuovi_gruppo(self, widget: LevelGroupWidget) -> None:
        if widget not in self.posizioni:
            return
        self._chiudi_anteprima_hover()
        self.posizioni.remove(widget)
        self.contenitore_posizioni.removeWidget(widget)
        widget.hide()
        widget.deleteLater()
        self._aggiorna_limiti_posizioni()

    # -------------------------------------------------------------- Anteprima

    def _chiudi_anteprima_hover(self) -> None:
        # La finestra di anteprima è unica e viene riutilizzata: nasconderla
        # evita di distruggere il QWebEngineView durante la consegna degli
        # eventi Enter/Leave del mouse.
        if self._anteprima_hover is not None:
            try:
                self._anteprima_hover.hide()
            except RuntimeError:
                self._anteprima_hover = None
                self._anteprima_view = None
        self._anteprima_id = None

    def hideEvent(self, evento) -> None:  # noqa: N802
        # Cambiando pagina l'anteprima non deve restare sopra la nuova vista.
        self._chiudi_anteprima_hover()
        super().hideEvent(evento)

    def _mostra_anteprima_breve(
        self, esercizio: InfoEsercizio, ancora: QWidget | None = None
    ) -> None:
        """Mostra solo la traccia durante l'hover sulla card del livello."""
        if trascinamento_in_corso() or not isinstance(esercizio, InfoEsercizio):
            return
        identificativo = str(esercizio.chiave_univoca)
        if (
            self._anteprima_hover is not None
            and self._anteprima_id == identificativo
            and self._anteprima_hover.isVisible()
        ):
            posiziona_anteprima(self._anteprima_hover, ancora)
            return

        try:
            self.ultima_anteprima = genera_anteprima_testo_esercizio(
                esercizio,
                self.PUNTI_INIZIALI,
                self.font_size.value(),
            )
        except Exception as exc:  # l'anteprima non deve bloccare la finestra
            self.ultima_anteprima = genera_anteprima_messaggio(str(exc))

        if (
            self._anteprima_hover is None
            or self._anteprima_view is None
            or not isValid(self._anteprima_hover)
        ):
            self._anteprima_hover, self._anteprima_view = crea_anteprima(self)
            self._anteprima_id = None

        self._anteprima_hover.resize(460, 280)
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
                self.PUNTI_INIZIALI,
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

    def sincronizza_con_classe(self) -> None:
        """In modalità classe i conteggi sono automatici e non modificabili."""
        if self.names.modalita() == "classe":
            alunni = self.names.alunni()
            self.versions.setValue(len(alunni))
            self.semplificate.setValue(conta_alunni_facilitati(alunni, self.services))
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

    def configuration(self) -> ConfigurazioneGenerazione:
        self.sincronizza_con_classe()
        return self.services.configurazione(
            nome_verifica=self.name.text().strip() or "verifica_livelli",
            numero_versioni=self.versions.value(),
            font_size=self.font_size.value(),
            formato_pagina=self.format.currentText(),
            font_family=self.font_family.currentText(),
            mescola_esercizi=self.shuffle.isChecked(),
            spaziatura_minima=self.spaziatura_minima.value(),
        )

    def compositore(self) -> CompositoreVerifiche:
        compositore = CompositoreVerifiche()
        for widget in self.posizioni:
            widget.aggiungi_a_compositore(compositore)
        return compositore

    def assegnazioni(self) -> list[AssegnazioneVerifica]:
        return costruisci_assegnazioni(
            modalita=self.names.modalita(),
            alunni=self.names.alunni(),
            totale_manuale=self.versions.value(),
            numero_semplificate=self.semplificate.value(),
            tipo_assegnazione=self.names.modalita_assegnazione(),
            nomi_manuali=self.names.nomi(),
            services=self.services,
        )

    def _selezioni_per_verifica(
        self,
        assegnazioni: list[AssegnazioneVerifica],
        personalizzazioni: dict[str, set[int] | PersonalizzazioneVerifica],
        compositore: CompositoreVerifiche,
    ) -> list[PersonalizzazioneVerifica | None]:
        """Normalizza vecchie e nuove personalizzazioni per la pianificazione."""
        valide = {elemento.id_posizione for elemento in compositore.elementi}
        risultato: list[PersonalizzazioneVerifica | None] = []
        for assegnazione in assegnazioni:
            if not assegnazione.semplificata:
                risultato.append(None)
                continue
            scelte = personalizzazioni.get(assegnazione.chiave_personalizzazione)
            if scelte is None:
                risultato.append(PersonalizzazioneVerifica(posizioni=set(valide)))
            elif isinstance(scelte, PersonalizzazioneVerifica):
                risultato.append(PersonalizzazioneVerifica(
                    posizioni=set(scelte.posizioni) & valide,
                    alternative={
                        posizione: set(chiavi)
                        for posizione, chiavi in scelte.alternative.items()
                        if posizione in valide
                    },
                    quantita={
                        posizione: int(valore)
                        for posizione, valore in scelte.quantita.items()
                        if posizione in valide
                    },
                ))
            else:
                risultato.append(PersonalizzazioneVerifica(
                    posizioni=set(scelte) & valide
                ))
        return risultato

    def genera_verifiche(
        self,
        cfg: ConfigurazioneGenerazione,
        compositore: CompositoreVerifiche | None = None,
    ) -> list | None:
        if compositore is None:
            compositore = self.compositore()
        if not compositore.elementi:
            QMessageBox.warning(
                self, "Livelli", "Aggiungi almeno un livello con esercizi verdi."
            )
            return None

        assegnazioni = self.assegnazioni()
        if not convalida_conteggi(
            self, self.versions.value(), self.semplificate.value()
        ):
            return None
        if not assegnazioni:
            QMessageBox.warning(
                self, "Generazione", "Nessuna verifica da generare."
            )
            return None

        personalizzazioni = chiedi_personalizzazione(
            self, assegnazioni, compositore, contesto="livelli"
        )
        if personalizzazioni is None:
            return None
        self.personalizzazioni_alunni = personalizzazioni

        gruppi = gruppi_da_elementi(compositore.elementi)
        selezioni = self._selezioni_per_verifica(
            assegnazioni, personalizzazioni, compositore
        )
        posizioni_per_verifica = [
            None if scelta is None else scelta.posizioni for scelta in selezioni
        ]
        alternative_per_verifica = [
            None if scelta is None else scelta.alternative for scelta in selezioni
        ]
        quantita_per_verifica = [
            None if scelta is None else scelta.quantita for scelta in selezioni
        ]
        pianificazioni = pianifica_verifiche_livelli_per_assegnazioni(
            gruppi,
            posizioni_per_verifica,
            seed=cfg.seed,
            alternative_per_verifica=alternative_per_verifica,
            quantita_per_verifica=quantita_per_verifica,
        )

        verifiche = genera_verifiche_da_assegnazioni(
            compositore, cfg, assegnazioni, personalizzazioni, self.services,
            tipo_assegnazione=self.names.modalita_assegnazione(),
            pianificazioni=pianificazioni,
        )
        self.verifiche_generate = verifiche
        self.ultime_assegnazioni = assegnazioni
        return verifiche

    def generate(self) -> bool:
        """Genera ed esporta le verifiche; True se l'operazione è riuscita."""
        try:
            errori = [
                f"{widget.title()}: {widget.errore()}"
                for widget in self.posizioni
                if widget.errore()
            ]
            if errori:
                QMessageBox.warning(self, "Livelli", "\n".join(errori))
                return False
            cfg = self.configuration()
            verifiche = self.genera_verifiche(cfg)
            if verifiche is None:
                return False
            if not conferma_spazio(self, verifiche, cfg):
                return False
            esporta(
                self,
                self.services,
                verifiche,
                cfg,
                self.ultime_assegnazioni,
                self.dialogo_anteprima.tipo_impaginazione(),
            )
            return True
        except ValueError as exc:
            QMessageBox.warning(self, "Verifiche per livelli", str(exc))
            return False
        except Exception as exc:
            QMessageBox.critical(self, "Generazione", str(exc))
            return False

class TestLibraryTab(QWidget):
    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "TestLibraryTab")
        self.library = w(self, "library", QComboBox)
        self.levels = w(self, "levels", QListWidget)
        self.variants = w(self, "variants", QSpinBox)
        self.levels.setSelectionMode(QAbstractItemView.MultiSelection)
        self.levels.clear()
        self.variants.setRange(1, 1000)
        self.variants.setValue(10)
        genera = w(self, "genera", QPushButton)
        genera.setProperty("primary", True)
        genera.clicked.connect(self.generate)
        self.library.currentTextChanged.connect(self.update_levels)
        self.update_libraries()

    def update_libraries(self) -> None:
        self.library.clear()
        self.library.addItems(sorted({lib.nome for lib in self.services.gestore.librerie}))
        self.update_levels()

    def update_levels(self) -> None:
        lib = next((x for x in self.services.gestore.librerie if x.nome == self.library.currentText()), None)
        self.levels.clear()
        if lib:
            for level, exercises in lib.livelli.items():
                self.levels.addItem(f"{level} ({len(exercises)} esercizi)")

    def generate(self) -> None:
        try:
            lib = next((x for x in self.services.gestore.librerie if x.nome == self.library.currentText()), None)
            if not lib:
                raise ValueError("Nessuna libreria selezionata.")
            selezionati = {item.text().split(" (", 1)[0] for item in self.levels.selectedItems()}
            esercizi = []
            for level, items in lib.livelli.items():
                if not selezionati or level in selezionati:
                    esercizi.extend(items)
            generatori = {
                f"{lib.nome}_{es.id_esercizio}_{indice}": es.funzione
                for indice, es in enumerate(esercizi)
            }
            quantita = {nome: self.variants.value() for nome in generatori}
            from core.motore_esercizi import genera_esercizi
            percorso = genera_esercizi(
                generatori, quantita, 20, self.services.cartella_output(), f"test_{lib.nome}.html"
            )
            QMessageBox.information(self, "Test libreria", f"File creato:\n{percorso}")
        except Exception as exc:
            QMessageBox.critical(self, "Test libreria", str(exc))


class EditorDescrizioneMisure(QStyledItemDelegate):
    """Editor multiriga per le descrizioni delle misure.

    Mantiene la modifica in cella, ma impedisce che il testo lungo venga
    tagliato dal padding dei item o dall'editor predefinito a riga singola.
    """

    def createEditor(self, genitore, opzione, indice):  # noqa: N802
        editor = QPlainTextEdit(genitore)
        editor.setObjectName("editor")
        editor.setWordWrap(True)
        editor.setMinimumHeight(96)
        return editor

    def setEditorData(self, editor, indice) -> None:  # noqa: N802
        editor.setPlainText(str(indice.data(Qt.EditRole) or ""))

    def setModelData(self, editor, modello, indice) -> None:  # noqa: N802
        modello.setData(indice, editor.toPlainText(), Qt.EditRole)

    def updateEditorGeometry(self, editor, opzione, indice) -> None:  # noqa: N802
        rettangolo = opzione.rect
        rettangolo.setHeight(max(rettangolo.height(), 96))
        rettangolo.setWidth(max(rettangolo.width(), 320))
        editor.setGeometry(rettangolo)


class MeasuresTab(QWidget):
    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "MeasuresTab")
        self.layout().setContentsMargins(12, 12, 12, 12)
        self.layout().setSpacing(8)
        w(self, "riga", QLayout).setSpacing(8)
        self.type = w(self, "type", QComboBox)
        self.table = w(self, "table", QTableWidget)
        if self.type.count() == 0:
            self.type.addItems(["compensative", "dispensative"])

        # Stessi vincoli geometrici di «Gestisci classi», applicati solo a
        # questa finestra: la tabella riceve lo spazio e dichiara un minimo.
        self.table.setHorizontalHeaderLabels(["Codice", "Nome", "Descrizione"])
        intestazione = self.table.horizontalHeader()
        intestazione.setMinimumSectionSize(110)
        intestazione.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        intestazione.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        intestazione.setSectionResizeMode(2, QHeaderView.Stretch)
        verticale = self.table.verticalHeader()
        verticale.setMinimumSectionSize(36)
        verticale.setDefaultSectionSize(72)
        self.table.setMinimumHeight(240)
        self.table.setWordWrap(True)
        self.table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.table.setRowCount(0)
        self.table.setItemDelegateForColumn(2, EditorDescrizioneMisure(self.table))

        w(self, "aggiungi", QPushButton).clicked.connect(self.add_measure)
        w(self, "rimuovi", QPushButton).clicked.connect(self.remove_measure)
        salva = w(self, "salva", QPushButton)
        salva.setProperty("primary", True)
        salva.clicked.connect(self.save)
        self.type.currentTextChanged.connect(self.reload)
        self.reload()

    def reload(self) -> None:
        catalogo = self.services.carica_misure()
        tipo = self.type.currentText()
        self.table.setRowCount(0)
        for codice, misura in catalogo[tipo].items():
            riga = self.table.rowCount()
            self.table.insertRow(riga)
            self.table.setRowHeight(riga, 72)
            for colonna, valore in enumerate((codice, misura["nome"], misura["descrizione"])):
                item = QTableWidgetItem(valore)
                if colonna:
                    item.setFlags(item.flags() | Qt.ItemIsEditable)
                allineamento = (
                    Qt.AlignHCenter if colonna == 0 else Qt.AlignLeft
                ) | Qt.AlignVCenter
                item.setTextAlignment(allineamento)
                item.setToolTip(valore)
                self.table.setItem(riga, colonna, item)

    def add_measure(self) -> None:
        try:
            catalogo = self.services.carica_misure()
            codice = self.services.nuovo_codice_misura(catalogo)
            tipo = self.type.currentText()
            catalogo[tipo][codice] = {"nome": "Nuova misura", "descrizione": ""}
            self.services.crea_backup("Aggiunta misura", [MISURE_FILE])
            self.services.salva_misure(catalogo)
            self.reload()
        except Exception as exc:
            QMessageBox.critical(self, "Misure", str(exc))

    def remove_measure(self) -> None:
        riga = self.table.currentRow()
        if riga < 0:
            return
        codice = self.table.item(riga, 0).text()
        catalogo = self.services.carica_misure()
        catalogo[self.type.currentText()].pop(codice, None)
        self.services.crea_backup("Eliminazione misura", [MISURE_FILE])
        self.services.salva_misure(catalogo)
        self.reload()

    def save(self) -> None:
        catalogo = self.services.carica_misure()
        tipo = self.type.currentText()
        aggiornato = {}
        for riga in range(self.table.rowCount()):
            codice = self.table.item(riga, 0).text().strip().upper()
            nome = self.table.item(riga, 1).text().strip()
            descrizione = self.table.item(riga, 2).text().strip()
            if codice:
                aggiornato[codice] = {"nome": nome, "descrizione": descrizione}
        catalogo[tipo] = aggiornato
        self.services.crea_backup("Modifica misure", [MISURE_FILE])
        self.services.salva_misure(catalogo)
        QMessageBox.information(self, "Misure", "Misure salvate.")


class LibrariesTab(QWidget):
    """Cartelle/librerie disponibili e composizione del testo per l'IA.

    Il testo è composto a sezioni selezionabili: le parti automatiche sono
    lette dal codice con AST (API del motore, modalità, import consentiti), il
    contratto dal documento VLIB in ``docs_ai``, più un esempio, l'elenco
    delle librerie e la richiesta libera dell'utente.
    """

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        carica_ui(self, "LibrariesTab")
        self.folders = w(self, "folders", QListWidget)
        self.libraries = w(self, "libraries", QListWidget)
        self.context = w(self, "context", QPlainTextEdit)
        self.richiesta = w(self, "richiesta", QPlainTextEdit)
        self.esempio = w(self, "esempio", QComboBox)
        self.sezioni = {
            "api": w(self, "sezione_api", QCheckBox),
            "contratto": w(self, "sezione_contratto", QCheckBox),
            "modalita": w(self, "sezione_modalita", QCheckBox),
            "sandbox": w(self, "sezione_sandbox", QCheckBox),
            "esempio": w(self, "sezione_esempio", QCheckBox),
            "librerie": w(self, "sezione_librerie", QCheckBox),
        }
        self.folders.clear()
        self.libraries.clear()
        self.context.clear()

        w(self, "aggiungi", QPushButton).clicked.connect(self.add_folder)
        w(self, "rimuovi", QPushButton).clicked.connect(self.remove_folder)
        w(self, "ricarica", QPushButton).clicked.connect(self.reload)
        w(self, "crea", QPushButton).clicked.connect(self.create_library)
        w(self, "genera_testo", QPushButton).clicked.connect(self.genera_testo)
        w(self, "copia", QPushButton).clicked.connect(self.copia)
        w(self, "salva", QPushButton).clicked.connect(self.salva)
        w(self, "splitter", QSplitter).setSizes([380, 760])

        # L'anteprima si aggiorna da sola, con un breve debounce, quando
        # cambiano richiesta o sezioni: nessun file viene scritto.
        self._timer_anteprima = QTimer(self)
        self._timer_anteprima.setSingleShot(True)
        self._timer_anteprima.setInterval(250)
        self._timer_anteprima.timeout.connect(self.genera_testo)
        self.richiesta.textChanged.connect(self._timer_anteprima.start)
        self.esempio.currentIndexChanged.connect(self._timer_anteprima.start)
        for casella in self.sezioni.values():
            casella.stateChanged.connect(self._timer_anteprima.start)
        self.esempio.setEnabled(self.sezioni["esempio"].isChecked())
        self.sezioni["esempio"].toggled.connect(self.esempio.setEnabled)

        self.reload()

    # ------------------------------------------------------------------
    # Cartelle e librerie
    # ------------------------------------------------------------------
    def reload(self) -> None:
        self.services.ricarica_librerie()
        self.folders.clear()
        for cartella in self.services.cartelle_esterne():
            self.folders.addItem(cartella["percorso"])
        self.libraries.clear()
        for lib in self.services.gestore.librerie:
            stato = "OK" if not lib.errore else lib.errore
            self.libraries.addItem(f"{lib.materia} / {lib.nome} - {stato}")
        self._popola_esempi()
        self.genera_testo()

    def add_folder(self) -> None:
        cartella = QFileDialog.getExistingDirectory(self, "Seleziona cartella librerie")
        if not cartella:
            return
        try:
            self.services.aggiungi_cartella_estera(cartella)
            self.reload()
        except Exception as exc:
            QMessageBox.critical(self, "Cartelle librerie", str(exc))

    def remove_folder(self) -> None:
        item = self.folders.currentItem()
        if item:
            self.services.rimuovi_cartella_estera(item.text())
            self.reload()

    def create_library(self) -> None:
        dialogo = QDialog(self)
        dialogo.setObjectName("dialogo")
        dialogo.setWindowTitle("Crea libreria")
        form = QFormLayout(dialogo)
        form.setObjectName("form")
        materia = QComboBox()
        materia.setObjectName("materia")
        materia.addItems(["Matematica", "Fisica"])
        tipo = QComboBox()
        tipo.setObjectName("tipo")
        tipo.addItems(["Numeri casuali", "Numeri fissi"])
        nome = QLineEdit("NuovaLibreria")
        nome.setObjectName("nome")
        form.addRow("Materia", materia)
        form.addRow("Tipo", tipo)
        form.addRow("Nome", nome)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.setObjectName("box")
        box.accepted.connect(dialogo.accept)
        box.rejected.connect(dialogo.reject)
        form.addRow(box)
        if dialogo.exec() == QDialog.Accepted:
            safe = re.sub(r"[^A-Za-z0-9_]+", "_", nome.text().strip()) or "NuovaLibreria"
            percorso = LIBRERIE / materia.currentText() / tipo.currentText() / f"{safe}.vlib"
            percorso.parent.mkdir(parents=True, exist_ok=True)
            if not percorso.exists():
                percorso.write_text(
                    'LIBRERIA ' + safe + '\n'
                    '  NOME "' + nome.text().strip() + '"\n'
                    '  DESCRIZIONE "Nuova libreria matematica"\n'
                    '  VERSIONE 1\n'
                    '  METODI ESTERNI\n'
                    '  FINE METODI ESTERNI\n'
                    '  ESERCIZIO "Nuovo esercizio"\n'
                    '    DESCRIZIONE "Descrizione dell’esercizio"\n'
                    '    LIVELLO livellobase\n'
                    '    DATI\n'
                    '    FINE DATI\n'
                    '    CODICE\n'
                    'def genera(dati):\n'
                    '    return ["1 + 1", "Risultato: 2", "2"]\n'
                    'FINE CODICE\n'
                    '  FINE ESERCIZIO\n'
                    'FINE LIBRERIA\n',
                    encoding="utf-8",
                )
            self.reload()

    # ------------------------------------------------------------------
    # Testo per l'IA
    # ------------------------------------------------------------------
    def _popola_esempi(self) -> None:
        selezionato = self.esempio.currentData()
        self.esempio.blockSignals(True)
        try:
            self.esempio.clear()
            for percorso in elenca_esempi(ROOT):
                self.esempio.addItem(
                    percorso.relative_to(ROOT).as_posix(), percorso
                )
            if selezionato is not None:
                indice = self.esempio.findData(selezionato)
                if indice >= 0:
                    self.esempio.setCurrentIndex(indice)
        finally:
            self.esempio.blockSignals(False)

    def _sezioni_scelte(self) -> list[str]:
        return [
            nome for nome, casella in self.sezioni.items() if casella.isChecked()
        ]

    def genera_testo(self) -> None:
        """Ricompone l'anteprima con le sezioni e la richiesta correnti."""
        esempio = self.esempio.currentData()
        testo = componi_contesto(
            ROOT,
            librerie=[
                lib for lib in self.services.gestore.librerie if not lib.errore
            ],
            richiesta=self.richiesta.toPlainText(),
            sezioni=self._sezioni_scelte(),
            esempio=Path(esempio) if esempio else None,
        )
        self.context.setPlainText(testo)

    def copia(self) -> None:
        QApplication.clipboard().setText(self.context.toPlainText())
        QMessageBox.information(self, "Copia", "Testo copiato negli appunti.")

    def salva(self) -> None:
        testo = self.context.toPlainText()
        if not testo.strip():
            QMessageBox.warning(self, "Salva", "Il testo è vuoto: generalo prima.")
            return
        percorso, _filtro = QFileDialog.getSaveFileName(
            self,
            "Salva il testo per l'IA",
            str(OUTPUT / "contesto_ia.md"),
            "Markdown (*.md);;Testo (*.txt)",
        )
        if not percorso:
            return
        try:
            Path(percorso).write_text(testo, encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, "Salva", str(exc))
            return
        QMessageBox.information(self, "Salva", f"Testo salvato:\n{percorso}")
class MainWindow(FinestraProporzionale):
    def __init__(self, percorso_configurazione=CONFIG_PATH) -> None:
        super().__init__()
        applica_foglio_stile_radice()
        self.setWindowTitle("Verifichissimo v2")
        self.configura_dimensioni(1320, 860, frazione=0.95)
        self.services = V2Services()

        carica_ui(self, "MainWindow")
        centrale = w(self, "centrale", QWidget)
        self.output = w(self, "output", OutputSelector)
        self.output.services = self.services
        self.output.aggiorna()
        self.output.controlla()

        self.nav = w(self, "navList", QListWidget)
        self.nav.clear()
        self.nav.setFixedWidth(160)
        self.interfaccia = costruisci_pagine(self.services)
        self.nav.addItems(list(self.interfaccia.voci))

        self.pages = w(self, "pages", QStackedWidget)
        while self.pages.count():
            vecchia = self.pages.widget(0)
            self.pages.removeWidget(vecchia)
            vecchia.deleteLater()
        for identificativo in self.interfaccia.ids:
            self.pages.addWidget(self.interfaccia.widgets[identificativo])
        self.generate_tab = self.interfaccia.istanze["genera_verifiche"]
        self.levels_tab = self.interfaccia.istanze["verifiche_per_livelli"]
        self.esercizi_pdf_tab = self.interfaccia.istanze["esercizi_pdf"]
        self.studio_espressioni_tab = self.interfaccia.istanze["studio_espressioni"]
        # Alias storico: altre parti della finestra usano ancora questo nome.
        self.exercises_tab = self.studio_espressioni_tab
        self.classes_tab = self.interfaccia.istanze["gestisci_classi"]
        riduci_vincoli_interni(self)
        configura_controlli_selezione(self)

        messaggio = (
            f"{len(self.services.gestore.librerie)} librerie caricate — "
            f"destinazione: {self.services.cartella_output()}"
        )
        if self.services.avvisi:
            messaggio += (
                f" — {len(self.services.avvisi)} avvisi: "
                + self.services.avvisi[0]
            )
        self.statusBar().showMessage(messaggio)

        # La disposizione grafica è un dato di configurazione: il programma
        # legge direttamente il file di layout senza dipendere da moduli
        # dell'editor grafico (non più presente nel progetto).
        configurazione, avvisi, _valido = carica_configurazione(
            percorso_configurazione
        )
        profilo = profilo_per_schermo(configurazione, self)
        configurazione["ultimo_profilo"] = profilo["id"]
        self.layout_engine = MotoreLayout(
            self,
            pages=self.pages,
            nav=self.nav,
            centrale=centrale,
            configurazione=configurazione,
        )
        self.layout_engine.avvisi.extend(avvisi)
        self.layout_engine.applica()
        if avvisi:
            self.statusBar().showMessage(f"{messaggio} — {avvisi[0]}")

        self.nav.currentRowChanged.connect(self._mostra_pagina)
        self.nav.setCurrentRow(0)
        self.adatta_dopo_configurazione()
        self.centra_finestra()
        self.installEventFilter(self)

    def _chiudi_anteprime(self) -> None:
        """Nasconde tutte le anteprime: nessuna deve sopravvivere alla pagina."""
        for pagina in (
            self.generate_tab,
            self.levels_tab,
            self.esercizi_pdf_tab,
            self.studio_espressioni_tab,
        ):
            pagina._chiudi_anteprima_hover()

    def eventFilter(self, oggetto, evento) -> bool:
        if oggetto is self and evento.type() in (
            QEvent.WindowDeactivate,
            QEvent.Hide,
        ):
            self._chiudi_anteprime()
        return super().eventFilter(oggetto, evento)

    def _mostra_pagina(self, indice: int) -> None:
        """Navigazione compatibile con il layout classico e con i dock."""
        self._chiudi_anteprime()
        motore = getattr(self, "layout_engine", None)
        if motore is not None and motore.modalita_dock:
            motore.mostra_pagina(indice)
        else:
            self.pages.setCurrentIndex(indice)

    def closeEvent(self, event) -> None:
        self._chiudi_anteprime()
        if self.classes_tab.ha_modifiche():
            risposta = QMessageBox.question(
                self,
                "Modifiche non salvate",
                "Le modifiche alle classi non sono state salvate. Cosa vuoi fare?",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel,
            )
            if risposta == QMessageBox.Cancel:
                event.ignore()
                return
            if risposta == QMessageBox.Save:
                if not self.classes_tab.salva_modifiche():
                    event.ignore()
                    return
            else:
                self.classes_tab.annulla_modifiche(silent=True)
        event.accept()
