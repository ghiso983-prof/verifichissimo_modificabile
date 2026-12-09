"""Finestra unica di personalizzazione delle verifiche semplificate DSA.

In questa pagina si attiva o disattiva l'INTERO LIVELLO (la posizione): la
scelta dei singoli esercizi appartiene alla composizione e non viene ripetuta
qui. Le sezioni degli alunni sono disposte due per riga per sfruttare meglio
lo spazio orizzontale.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from Configurazione.compositore import CompositoreVerifiche
from Configurazione.modelli import (
    AssegnazioneVerifica,
    ElementoComposizione,
    PersonalizzazioneVerifica,
)
from ui.ui_caricamento import carica_ui, w


class GruppoPosizioneFacilitata(QFrame):
    """Un livello/posizione attivabile o disattivabile come blocco unico."""

    cambiata = Signal()

    def __init__(
        self,
        elemento: ElementoComposizione,
        contesto: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.id_posizione = int(elemento.id_posizione)
        self.quantita_normale = max(1, int(elemento.numero_estrazioni))
        self.esercizi = list(elemento.candidati)
        self.contesto = contesto
        self.setObjectName("gruppoPosizioneFacilitata")

        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(8, 6, 8, 8)
        disposizione.setSpacing(4)
        intestazione = QHBoxLayout()
        intestazione.setSpacing(6)
        prefisso = "Livello" if contesto == "livelli" else "Posizione"
        titolo = QLabel(f"{prefisso} P{self.id_posizione}")
        titolo.setObjectName("titoloPosizioneFacilitata")
        self.conteggio = QLabel()
        self.conteggio.setObjectName("conteggioPosizioneFacilitata")
        intestazione.addWidget(titolo)
        intestazione.addStretch(1)
        self.selettore_quantita: QSpinBox | None = None
        if contesto == "livelli":
            # Riduce (mai oltre la quantità normale) il numero di esercizi
            # estratti da questo livello, solo per questa verifica facilitata.
            self.selettore_quantita = QSpinBox()
            self.selettore_quantita.setObjectName("quantitaFacilitata")
            self.selettore_quantita.setRange(1, self.quantita_normale)
            self.selettore_quantita.setValue(self.quantita_normale)
            self.selettore_quantita.setToolTip(
                "Esercizi da estrarre per questa verifica: puoi solo ridurre "
                f"il valore normale ({self.quantita_normale})."
            )
            self.selettore_quantita.valueChanged.connect(self._quantita_cambiata)
            intestazione.addWidget(self.selettore_quantita)
            etichetta_quantita = QLabel("da estrarre")
            etichetta_quantita.setObjectName("etichettaQuantitaFacilitata")
            intestazione.addWidget(etichetta_quantita)
        intestazione.addWidget(self.conteggio)
        disposizione.addLayout(intestazione)

        self.casella = QCheckBox("Includi il livello nella verifica")
        self.casella.setObjectName("livelloFacilitato")
        self.casella.setProperty("contesto", contesto)
        self.casella.setChecked(True)
        self.casella.setCursor(Qt.PointingHandCursor)
        nomi = "\n".join(
            f"· {esercizio.nome_visualizzato}" for esercizio in self.esercizi
        )
        self.casella.setToolTip(
            "Attiva o disattiva l'intero livello. Gli esercizi del livello:\n"
            + (nomi or "· nessun esercizio")
        )
        self.casella.toggled.connect(self._cambiata)
        disposizione.addWidget(self.casella)
        self._aggiorna_conteggio()

    def _cambiata(self, _attiva: bool) -> None:
        if self.selettore_quantita is not None:
            self.selettore_quantita.setEnabled(self.casella.isChecked())
        self._aggiorna_conteggio()
        self.cambiata.emit()

    def _quantita_cambiata(self, _valore: int) -> None:
        self._aggiorna_conteggio()
        self.cambiata.emit()

    def _aggiorna_conteggio(self) -> None:
        stato = "attivo" if self.casella.isChecked() else "escluso"
        if self.selettore_quantita is not None:
            self.conteggio.setText(f"{len(self.esercizi)} esercizi · {stato}")
        else:
            self.conteggio.setText(
                f"{len(self.esercizi)} esercizi · "
                f"{self.quantita_normale} da estrarre · {stato}"
            )

    def quantita_scelta(self) -> int:
        if self.selettore_quantita is None:
            return self.quantita_normale
        return int(self.selettore_quantita.value())

    def posizione_attiva(self) -> bool:
        return self.casella.isChecked()


class SezioneAlunno(QGroupBox):
    """Blocco di una verifica facilitata: un alunno con i suoi livelli."""

    def __init__(
        self,
        assegnazione: AssegnazioneVerifica,
        titolo: str,
        elementi: list[ElementoComposizione],
        contesto: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.assegnazione = assegnazione
        self.setObjectName("sezioneAlunno")
        self.setTitle(titolo)

        disposizione = QVBoxLayout(self)
        disposizione.setContentsMargins(10, 10, 10, 10)
        disposizione.setSpacing(6)
        sottotitolo = QLabel(
            "Attiva o disattiva l'intero livello. "
            "La scelta dei singoli esercizi si fa nella composizione."
        )
        sottotitolo.setObjectName("sottotitoloSezioneAlunno")
        sottotitolo.setWordWrap(True)
        disposizione.addWidget(sottotitolo)

        self.gruppi: dict[int, GruppoPosizioneFacilitata] = {}
        for elemento in elementi:
            gruppo = GruppoPosizioneFacilitata(elemento, contesto, self)
            disposizione.addWidget(gruppo)
            self.gruppi[elemento.id_posizione] = gruppo
        if not elementi:
            disposizione.addWidget(QLabel("Nessuna posizione disponibile."))
        disposizione.addStretch(1)

    def personalizzazione(self) -> PersonalizzazioneVerifica:
        """Restituisce le posizioni attive e le quantità ridotte per questo alunno."""
        posizioni: set[int] = set()
        quantita: dict[int, int] = {}
        for id_posizione, gruppo in self.gruppi.items():
            if not gruppo.posizione_attiva():
                continue
            posizioni.add(id_posizione)
            scelta = gruppo.quantita_scelta()
            if scelta != gruppo.quantita_normale:
                quantita[id_posizione] = scelta
        return PersonalizzazioneVerifica(
            posizioni=posizioni,
            quantita=quantita,
        )


class PersonalizzazioneVerificheDialog(QDialog):
    """Una sezione per verifica, con attivazione dell'intero livello."""

    def __init__(
        self,
        parent: QWidget,
        assegnazioni: list[AssegnazioneVerifica],
        compositore: CompositoreVerifiche,
        contesto: str = "genera",
    ) -> None:
        super().__init__(parent)
        self.assegnazioni = [
            assegnazione for assegnazione in assegnazioni
            if assegnazione.semplificata
        ]
        self.elementi = list(compositore.elementi)
        self.contesto = "livelli" if contesto == "livelli" else "genera"
        self.sezioni: dict[str, SezioneAlunno] = {}

        carica_ui(self, "PersonalizzazioneVerificheDialog")
        self.resize(1100, 720)
        self.setMinimumSize(720, 480)

        etichetta = w(self, "QLabel_1", QLabel)
        etichetta.setWordWrap(True)
        elenco = self.findChild(QVBoxLayout, "elenco")
        if elenco is None:
            raise KeyError("Layout elenco (QVBoxLayout) non trovato")
        # Il .ui contiene uno stretch segnaposto: lo elimina e lo ricrea in fondo.
        while elenco.count() and elenco.itemAt(elenco.count() - 1).spacerItem():
            elenco.takeAt(elenco.count() - 1)

        # Due alunni per riga: le sezioni restano leggibili e la finestra non
        # lascia una grande colonna vuota a destra.
        griglia = QGridLayout()
        griglia.setSpacing(8)
        griglia.setColumnStretch(0, 1)
        griglia.setColumnStretch(1, 1)
        elenco.addLayout(griglia)
        self.griglia_sezioni = griglia
        totale = len(self.assegnazioni)
        for indice, assegnazione in enumerate(self.assegnazioni):
            sezione = SezioneAlunno(
                assegnazione,
                self._titolo(assegnazione),
                self.elementi,
                self.contesto,
            )
            self.sezioni[assegnazione.chiave_personalizzazione] = sezione
            campitura = 2 if indice == totale - 1 and totale % 2 == 1 else 1
            griglia.addWidget(sezione, indice // 2, indice % 2, 1, campitura)
        elenco.addStretch(1)

        pulsanti = w(self, "pulsanti", QDialogButtonBox)
        conferma = w(self, "QPushButton_1", QPushButton)
        annulla = w(self, "QPushButton_2", QPushButton)
        conferma.setProperty("primary", True)
        annulla.setProperty("danger", True)
        pulsanti.addButton(conferma, QDialogButtonBox.AcceptRole)
        pulsanti.addButton(annulla, QDialogButtonBox.RejectRole)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)

    @staticmethod
    def _titolo(assegnazione: AssegnazioneVerifica) -> str:
        if assegnazione.nome:
            return (
                f"{assegnazione.nome} — verifica n. {assegnazione.numero_verifica}"
            )
        return f"Verifica semplificata {assegnazione.numero_verifica}"

    def personalizzazioni(self) -> dict[str, PersonalizzazioneVerifica]:
        """Livelli attivi per ogni singola verifica facilitata."""
        return {
            chiave: sezione.personalizzazione()
            for chiave, sezione in self.sezioni.items()
        }


# Nome breve mantenuto per compatibilità con eventuali riferimenti esterni.
PersonalizzazioneDialog = PersonalizzazioneVerificheDialog
