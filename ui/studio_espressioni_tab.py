"""Pagina «Crea Esercizi»: ospita StudioEspressioni.

La pagina mostra esclusivamente lo Studio (sezione C), che occupa tutto lo
spazio disponibile. La logica di generazione Studio resta nel modulo
`studio_espressioni` / `generatore grafico librerie.py`.
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QMessageBox, QVBoxLayout, QWidget, QSizePolicy

from services.services import V2Services

# Import lazy-friendly: il modulo carica il monolite storico.
try:
    from studio_espressioni import StudioEspressioniWidget
except Exception:  # pragma: no cover - dipende dall'ambiente GUI
    StudioEspressioniWidget = None  # type: ignore[assignment]


class StudioEspressioniTab(QWidget):
    """Pagina «Crea Esercizi»: solo StudioEspressioni (C)."""

    def __init__(self, services: V2Services) -> None:
        super().__init__()
        self.services = services
        self.studio: StudioEspressioniWidget | None = None

        # Imposta politica Minimum anche sulla pagina padre prima di aggiungere i figli
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        if StudioEspressioniWidget is None:
            avviso = QLabel(
                "Studio espressioni non disponibile (modulo non caricato).",
                self,
            )
            avviso.setWordWrap(True)
            layout.addWidget(avviso)
            return

        try:
            self.studio = StudioEspressioniWidget(self)
            # Politica di dimensione: l'altezza si adatta al contenuto (Minimum),
            # lo stretch verticale è gestito dal layout padre con addWidget(..., 1)
            policy = self.studio.sizePolicy()
            policy.setVerticalPolicy(QSizePolicy.Minimum)
            self.studio.setSizePolicy(policy)
        except Exception as exc:
            avviso = QLabel("Studio espressioni non disponibile: " + str(exc), self)
            avviso.setWordWrap(True)
            layout.addWidget(avviso)
            self.studio = None
            return

        cartella = self.services.gestore.cartella_librerie / "Matematica"
        self.studio.imposta_cartella_librerie(cartella)
        pannello = self.studio.pannello_librerie
        for bottone in (
            pannello.btn_salva_nuova,
            pannello.btn_aggiungi_esistente,
            pannello.btn_sovrascrivi,
        ):
            bottone.clicked.connect(self._dopo_salvataggio_studio)
        # Riquadro superiore: stretch 1 (priority); eventuale riquadro inferiore: stretch 0
        layout.addWidget(self.studio, 1)
        # Spinge eventuali widget successivi al minimo; il basso della pagina resta aderente al contenuto
        layout.addStretch(0)

    def _dopo_salvataggio_studio(self) -> None:
        """Dopo il salvataggio VLIB ricarica il catalogo app e la lista Studio."""
        if self.studio is None:
            return
        try:
            self.services.ricarica_librerie()
        except Exception as exc:
            QMessageBox.warning(
                self,
                "Librerie",
                "Libreria salvata, ma non è stato possibile ricaricare l'elenco:\n"
                + str(exc),
            )
        try:
            self.studio.pannello_librerie._ricarica_librerie_esistenti()
        except Exception:
            pass

    # Compatibilità: MainWindow chiama questo metodo quando cambia pagina.
    def _chiudi_anteprima_hover(self) -> None:
        return None


__all__ = ["StudioEspressioniTab"]
