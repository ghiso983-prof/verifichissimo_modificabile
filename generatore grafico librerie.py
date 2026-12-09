from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
import copy
import math
from pathlib import Path
import random
import re
import sys
import traceback
from typing import Any, Callable

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGraphicsPathItem,
    QGraphicsScene,
    QGraphicsSimpleTextItem,
    QGraphicsTextItem,
    QGraphicsView,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

try:
    from PySide6.QtWebEngineWidgets import QWebEngineView as _QWebEngineView
except Exception:
    _QWebEngineView = None


# ---------------------------------------------------------------------------
# Import opzionali / sicuri da metodi.* con fallback autonomo
# ---------------------------------------------------------------------------
try:
    from metodi.calcoli import calcolo_totale as _lib_calcolo_totale
    from metodi.calcoli import divisione as _lib_divisione
    from metodi.calcoli import gruppo as _lib_gruppo
    from metodi.calcoli import numero as _lib_numero
    from metodi.calcoli import prodotto as _lib_prodotto
    from metodi.calcoli import valore_elemento as _lib_valore_elemento
except Exception:
    _lib_calcolo_totale = None
    _lib_divisione = None
    _lib_gruppo = None
    _lib_numero = None
    _lib_prodotto = None
    _lib_valore_elemento = None

try:
    from metodi.generazione import casuale_intero as _lib_casuale_intero
    from metodi.generazione import genera_divisione_frazioni as _lib_genera_divisione_frazioni
    from metodi.generazione import genera_divisione_interi as _lib_genera_divisione_interi
    from metodi.generazione import genera_espressione as _lib_genera_espressione
    from metodi.generazione import genera_espressione_da_struttura as _lib_genera_espressione_da_struttura
    from metodi.generazione import genera_potenza_frazioni as _lib_genera_potenza_frazioni
    from metodi.generazione import genera_potenza_interi as _lib_genera_potenza_interi
    from metodi.generazione import genera_prodotto_da_obiettivo as _lib_genera_prodotto
    from metodi.generazione import genera_somma_da_obiettivo as _lib_genera_somma
    from metodi.generazione import primi_fattori as _lib_primi_fattori
    from metodi.generazione import shuffle_espressione as _lib_shuffle_espressione
    from metodi.generazione import shuffle_matematico as _lib_shuffle_matematico
except Exception:
    _lib_casuale_intero = None
    _lib_genera_divisione_frazioni = None
    _lib_genera_divisione_interi = None
    _lib_genera_espressione = None
    _lib_genera_espressione_da_struttura = None
    _lib_genera_potenza_frazioni = None
    _lib_genera_potenza_interi = None
    _lib_genera_prodotto = None
    _lib_genera_somma = None
    _lib_primi_fattori = None
    _lib_shuffle_espressione = None
    _lib_shuffle_matematico = None

try:
    from metodi.algebra import (
        MonomioAlgebrico as _lib_MonomioAlgebrico,
        PolinomioAlgebrico as _lib_PolinomioAlgebrico,
        genera_divisione_monomi as _lib_genera_divisione_monomi,
        genera_moltiplicazione_inversa as _lib_genera_moltiplicazione_inversa,
        genera_moltiplicazione_monomi as _lib_genera_moltiplicazione_monomi,
        genera_prima_espressione_algebrica as _lib_genera_prima_algebrica,
        genera_somma_monomi as _lib_genera_somma_monomi,
        genera_somma_selezionati as _lib_genera_somma_selezionati,
        incorpora_compensazioni as _lib_incorpora_compensazioni,
        passo_espressione_algebrica as _lib_passo_algebrica,
        risolvi_espressione_algebrica as _lib_risolvi_algebrica,
        valuta_polinomio as _lib_valuta_polinomio,
    )
except Exception:
    _lib_MonomioAlgebrico = None
    _lib_PolinomioAlgebrico = None
    _lib_genera_divisione_monomi = None
    _lib_genera_moltiplicazione_inversa = None
    _lib_genera_moltiplicazione_monomi = None
    _lib_genera_prima_algebrica = None
    _lib_genera_somma_monomi = None
    _lib_genera_somma_selezionati = None
    _lib_incorpora_compensazioni = None
    _lib_passo_algebrica = None
    _lib_risolvi_algebrica = None
    _lib_valuta_polinomio = None

try:
    from metodi.svolgimento import svolgimento_passo_passo as _lib_passo_passo
    from metodi.svolgimento import svolgimento_per_priorita as _lib_per_priorita
    from metodi.svolgimento import svolgimento_gerarchico_ast as _lib_gerarchico_ast
except Exception:
    _lib_passo_passo = None
    _lib_per_priorita = None
    _lib_gerarchico_ast = None

try:
    from metodi.visualizzazione import (
        mat as _lib_mat,
        mn as _lib_mn,
        mostra_espressione as _lib_mostra_espressione,
        normalizza_matematica_html as _lib_norm_html,
        riga as _lib_riga,
    )
except Exception:
    _lib_mat = None
    _lib_mn = None
    _lib_mostra_espressione = None
    _lib_norm_html = None
    _lib_riga = None


# ---------------------------------------------------------------------------
# Normalizzazione HTML/MathML con gestione esplicita di · (cdot)
# ---------------------------------------------------------------------------
_ENTITA_MATHML_NON_HTML5 = {
    "&mathbb;R": "ℝ",
    "&mathbb;Z": "ℤ",
    "&AND;": "∧",
    "&middot;": "·",
    "&CenterDot;": "·",
    "&dot;": "·",
}


def normalizza_con_cdot(testo_o_mml: Any) -> str:
    s = "" if testo_o_mml is None else str(testo_o_mml)
    if callable(_lib_norm_html):
        try:
            s = str(_lib_norm_html(s))
        except Exception:
            pass
    s = s.replace("\u22c5", "·").replace("\u00b7", "·").replace("⋅", "·")
    for k, v in _ENTITA_MATHML_NON_HTML5.items():
        s = s.replace(k, v)
    s = re.sub(
        r"<mo[^>]*>\s*·\s*</mo>",
        '<mo style="font-family:\'DejaVu Sans\',Arial,sans-serif;font-weight:bold;">·</mo>',
        s,
    )
    return re.sub(r"\s+", " ", s).strip()


def _mn_sicuro(val: Any) -> str:
    if callable(_lib_mn):
        try:
            return str(_lib_mn(val))
        except Exception:
            pass
    if isinstance(val, Fraction):
        if val.denominator == 1:
            return f"<mn>{val.numerator}</mn>"
        segno = "<mo>−</mo>" if val < 0 else ""
        num = abs(int(val.numerator))
        den = int(val.denominator)
        return f"{segno}<mfrac><mn>{num}</mn><mn>{den}</mn></mfrac>"
    return f"<mn>{normalizza_con_cdot(val)}</mn>"


def _riga_sicura(cont: Any) -> str:
    if callable(_lib_riga):
        try:
            return str(_lib_riga(cont))
        except Exception:
            pass
    return f"<mrow>{cont}</mrow>"


def _mat_sicuro(cont: Any) -> str:
    if callable(_lib_mat):
        try:
            return str(_lib_mat(cont))
        except Exception:
            pass
    return f"<math>{cont}</math>"


def _nodo_da_fraction(val: Fraction) -> dict:
    if callable(_lib_numero):
        try:
            nodo = _lib_numero(val)
            if isinstance(nodo, dict):
                return nodo
        except Exception:
            pass
    if val.denominator == 1:
        return {"tipo": "numero", "valore": int(val.numerator)}
    segno = -1 if val.numerator < 0 else 1
    return {"tipo": "frac", "n": abs(int(val.numerator)), "d": int(val.denominator), "segno": segno}


def _nodo_prodotto_sicuro(a_nodo: dict, b_nodo: dict, fallback_val: Fraction) -> dict:
    if callable(_lib_prodotto):
        try:
            p = _lib_prodotto(a_nodo, b_nodo)
            if isinstance(p, dict):
                return p
        except Exception:
            pass
    return {"tipo": "prodotto", "fattori": [a_nodo, b_nodo], "valore_atteso": fallback_val}


def _nodo_gruppo_sicuro(figli: list[dict], segno: int = 1) -> dict:
    if callable(_lib_gruppo):
        try:
            g = _lib_gruppo(figli, segno=segno)
            if isinstance(g, dict):
                return g
        except Exception:
            pass
    return {"tipo": "gruppo", "elementi": figli, "segno": segno}


def _valore_da_nodo_o_fraction(el: Any) -> Fraction:
    if isinstance(el, Fraction):
        return el
    if isinstance(el, int) and not isinstance(el, bool):
        return Fraction(el, 1)
    if callable(_lib_valore_elemento):
        try:
            v = _lib_valore_elemento(el)
            if isinstance(v, Fraction):
                return v
            if isinstance(v, (int, float)):
                return Fraction(str(v))
        except Exception:
            pass
    if isinstance(el, dict):
        if "valore_atteso" in el and isinstance(el["valore_atteso"], Fraction):
            return el["valore_atteso"]
        tipo = el.get("tipo")
        if tipo == "numero":
            return Fraction(str(el.get("valore", 0)))
        if tipo == "frac":
            segno = int(el.get("segno", 1))
            return Fraction(segno * int(el.get("n", 0)), int(el.get("d", 1)))
        if tipo == "prodotto":
            acc = Fraction(1, 1)
            for f in el.get("fattori", []):
                acc *= _valore_da_nodo_o_fraction(f)
            return acc
        if tipo == "divisione":
            divisore = _valore_da_nodo_o_fraction(
                el.get("divisore", {"tipo": "numero", "valore": 1})
            )
            if divisore == 0:
                raise ZeroDivisionError("Divisione per zero.")
            return (
                _valore_da_nodo_o_fraction(
                    el.get("dividendo", {"tipo": "numero", "valore": 0})
                )
                / divisore
            )
        if tipo == "potenza":
            base = _valore_da_nodo_o_fraction(
                el.get("base", {"tipo": "numero", "valore": 1})
            )
            esponente = int(el.get("esponente", 1))
            if base == 0 and esponente < 0:
                raise ZeroDivisionError("Potenza con base zero ed esponente negativo.")
            return base ** esponente
        if tipo == "segnato":
            return Fraction(int(el.get("segno", 1))) * _valore_da_nodo_o_fraction(
                el.get("elemento", {"tipo": "numero", "valore": 0})
            )
        if tipo == "gruppo":
            acc = sum((_valore_da_nodo_o_fraction(x) for x in el.get("elementi", [])), Fraction(0, 1))
            return -acc if int(el.get("segno", 1)) < 0 else acc
    return Fraction(0, 1)


def _calcola_totale_sicuro(vettore: list[dict]) -> Fraction:
    if not vettore:
        return Fraction(0, 1)
    if callable(_lib_calcolo_totale):
        try:
            t = _lib_calcolo_totale(vettore)
            if isinstance(t, Fraction):
                return t
            if isinstance(t, (int, float)):
                return Fraction(str(t))
        except Exception:
            pass
    return sum((_valore_da_nodo_o_fraction(x) for x in vettore), Fraction(0, 1))


def _mostra_elemento_mml(el: dict) -> str:
    tipo = el.get("tipo")
    if tipo == "numero":
        v = int(el.get("valore", 0))
        segno = "<mo>−</mo>" if v < 0 else ""
        return f"{segno}<mn>{abs(v)}</mn>"
    if tipo == "frac":
        segno = "<mo>−</mo>" if int(el.get("segno", 1)) < 0 else ""
        n = abs(int(el.get("n", 0)))
        d = int(el.get("d", 1))
        if d == 1:
            return f"{segno}<mn>{n}</mn>"
        return f"{segno}<mfrac><mn>{n}</mn><mn>{d}</mn></mfrac>"
    if tipo == "prodotto":
        fattori = el.get("fattori", [])
        parti = [_mostra_elemento_mml(f) for f in fattori]
        return "<mo>·</mo>".join(parti)
    if tipo == "divisione":
        def _operando(nd: dict) -> str:
            testo = _mostra_elemento_mml(nd)
            if nd.get("tipo") in ("numero", "frac", "monomio", "gruppo"):
                return testo
            return f"<mo>(</mo>{testo}<mo>)</mo>"

        return (
            _operando(el.get("dividendo", {}))
            + "<mo>÷</mo>"
            + _operando(el.get("divisore", {}))
        )
    if tipo == "potenza":
        base = el.get("base", {})
        testo_base = _mostra_elemento_mml(base)
        if base.get("tipo") not in ("numero", "frac", "monomio", "gruppo"):
            testo_base = f"<mrow><mo>(</mo>{testo_base}<mo>)</mo></mrow>"
        esponente = int(el.get("esponente", 1))
        resa_esponente = (
            ("<mo>−</mo>" if esponente < 0 else "") + f"<mn>{abs(esponente)}</mn>"
        )
        return f"<msup>{testo_base}{resa_esponente}</msup>"
    if tipo == "segnato":
        segno = "<mo>−</mo>" if int(el.get("segno", 1)) < 0 else ""
        return segno + _mostra_elemento_mml(el.get("elemento", {}))
    if tipo == "gruppo":
        segno = "<mo>−</mo>" if int(el.get("segno", 1)) < 0 else ""
        figli = el.get("elementi", [])
        interno = _mostra_vettore_mml(figli)
        return f"{segno}<mo>(</mo>{interno}<mo>)</mo>"
    val = _valore_da_nodo_o_fraction(el)
    return _mn_sicuro(val)


def _mostra_vettore_mml(vettore: list[dict]) -> str:
    if not vettore:
        return "<mn>0</mn>"
    parti: list[str] = []
    for idx, el in enumerate(vettore):
        val = _valore_da_nodo_o_fraction(el)
        if idx > 0 and val >= 0 and el.get("tipo") not in ("gruppo",) or (idx > 0 and val >= 0):
            parti.append("<mo>+</mo>")
        parti.append(_mostra_elemento_mml(el))
    return "".join(parti)


def _mostra_espressione_sicura(vettore: list[dict]) -> str:
    if not vettore:
        return ""
    if callable(_lib_mostra_espressione):
        try:
            res = _lib_mostra_espressione(vettore)
            if isinstance(res, str) and res.strip():
                return normalizza_con_cdot(res)
        except Exception:
            pass
    return _mat_sicuro(_riga_sicura(_mostra_vettore_mml(vettore)))


def _esegui_passo_sicuro(
    vettore: list[dict], *, per_priorita: bool, gerarchico: bool = False
) -> list[dict]:
    if gerarchico:
        fn = _lib_gerarchico_ast
    else:
        fn = _lib_per_priorita if per_priorita else _lib_passo_passo
    if callable(fn):
        try:
            res = fn([dict(x) for x in vettore])
            if isinstance(res, list) and res and res != vettore:
                return res
        except Exception:
            pass

    # Fallback didattico passo-passo / PRIORITÀ ALGEBRICA se la libreria non è caricata
    nuovo: list[dict] = []
    ridotto_una_volta = False
    for el in vettore:
        tipo = el.get("tipo")
        if tipo == "gruppo" and (not ridotto_una_volta or per_priorita):
            figli = list(el.get("elementi", []))
            segno_g = int(el.get("segno", 1))
            while len(figli) > 1:
                a = _valore_da_nodo_o_fraction(figli[0])
                b = _valore_da_nodo_o_fraction(figli[1])
                figli = [_nodo_da_fraction(a + b)] + figli[2:]
                if not per_priorita:
                    break
            if len(figli) == 1:
                val_g = _valore_da_nodo_o_fraction(figli[0])
                if segno_g < 0:
                    val_g = -val_g
                nuovo.append(_nodo_da_fraction(val_g))
                ridotto_una_volta = True
                continue
        if tipo == "prodotto" and (not ridotto_una_volta or per_priorita):
            val_p = _valore_da_nodo_o_fraction(el)
            nuovo.append(_nodo_da_fraction(val_p))
            ridotto_una_volta = True
            continue
        if tipo == "divisione" and (not ridotto_una_volta or per_priorita):
            val_d = _valore_da_nodo_o_fraction(el)
            nuovo.append(_nodo_da_fraction(val_d))
            ridotto_una_volta = True
            continue
        nuovo.append(el)

    if not ridotto_una_volta and len(nuovo) > 1:
        a = _valore_da_nodo_o_fraction(nuovo[0])
        b = _valore_da_nodo_o_fraction(nuovo[1])
        return [_nodo_da_fraction(a + b)] + nuovo[2:]

    if not ridotto_una_volta and len(nuovo) == 1:
        val_u = _valore_da_nodo_o_fraction(nuovo[0])
        return [_nodo_da_fraction(val_u)]

    return nuovo


# ---------------------------------------------------------------------------
# Visualizzatore HTML (QWebEngineView se disponibile, con fallback QTextBrowser)
# ---------------------------------------------------------------------------
def prepara_html_esercizio(frammento_html_o_mathml: str, font_size: int = 18) -> str:
    testo = normalizza_con_cdot(frammento_html_o_mathml)
    return (
        "<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'>"
        "<style>"
        f"body{{font-family:'DejaVu Sans',Arial,sans-serif;font-size:{font_size}px;line-height:1.35;"
        "margin:6px 10px;background:#ffffff;color:#111111;}}"
        "math,mrow,mi,mn,mo,mfrac{font-family:'DejaVu Sans',Arial,sans-serif;}"
        "</style></head><body>"
        f"{testo}"
        "</body></html>"
    )


class VistaFormulaHtml(QWidget):
    def __init__(self, *, min_h: int = 58, max_h: int = 105, font_size: int = 18, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.font_size = font_size
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self._web = None
        self._browser = None

        if _QWebEngineView is not None:
            try:
                self._web = _QWebEngineView(self)
                self._web.setMinimumHeight(min_h)
                self._web.setMaximumHeight(max_h)
                self._web.setStyleSheet("background:#ffffff; border:none;")
                lay.addWidget(self._web)
            except Exception:
                self._web = None

        if self._web is None:
            self._browser = QTextBrowser(self)
            self._browser.setStyleSheet("background:#ffffff; color:#111111; border:none;")
            self._browser.setMinimumHeight(min_h)
            self._browser.setMaximumHeight(max_h)
            lay.addWidget(self._browser)

    def _html_fallback_leggibile(self, frammento: str) -> str:
        s = normalizza_con_cdot(frammento)
        s = re.sub(
            r"<mfrac\b[^>]*>\s*(?:<mrow\b[^>]*>)?\s*(.*?)\s*(?:</mrow>)?\s*(?:<mrow\b[^>]*>)?\s*(.*?)\s*(?:</mrow>)?\s*</mfrac>",
            r"(\1/\2)",
            s,
            flags=re.DOTALL | re.IGNORECASE,
        )
        s = re.sub(r"</?(?:math|mrow|mn|mi|mo)\b[^>]*>", "", s, flags=re.IGNORECASE)
        return (
            "<!DOCTYPE html><html lang='it'><head><meta charset='utf-8'>"
            "<style>"
            f"body{{font-family:'DejaVu Sans',Arial,sans-serif;font-size:{self.font_size}px;"
            "margin:6px 10px;background:#ffffff;color:#111111;}}"
            "</style></head><body>"
            f"<p>{s}</p>"
            "</body></html>"
        )

    def imposta_contenuto(self, contenuto: str) -> None:
        if self._web is not None:
            self._web.setHtml(prepara_html_esercizio(contenuto, font_size=self.font_size))
        elif self._browser is not None:
            self._browser.setHtml(self._html_fallback_leggibile(contenuto))


# ---------------------------------------------------------------------------
# Generazione casuale autonoma (Fraction + random + math)
# ---------------------------------------------------------------------------
def _intero_random(min_v: int, max_v: int, escludi_zero: bool = True) -> int:
    if callable(_lib_casuale_intero):
        try:
            v = int(_lib_casuale_intero(min_v, max_v, escludi_zero=escludi_zero))
            if not (escludi_zero and v == 0):
                return v
        except Exception:
            pass
    while True:
        v = random.randint(min_v, max_v)
        if not (escludi_zero and v == 0):
            return v


def _denominatori_da_primi(p1: int = 2, p2: int = 3, max_den: int = 24) -> tuple[int, ...]:
    valori: set[int] = set()
    a = 0
    while p1**a <= max_den:
        b = 0
        while (p1**a) * (p2**b) <= max_den:
            d = (p1**a) * (p2**b)
            if d > 1:
                valori.add(d)
            b += 1
        a += 1
    return tuple(sorted(valori)) or (2, 3, 4, 6, 8, 9, 12)


def _estrai_valore_casuale(tipo_numero: str, max_den: int = 24) -> Fraction:
    if tipo_numero == "interi":
        return Fraction(_intero_random(-12, 12, escludi_zero=True), 1)
    semi = _denominatori_da_primi(2, 3, max_den=max(4, min(max_den, 36)))
    riserva: list[Fraction] = []
    for _ in range(300):
        num = _intero_random(-9, 9, escludi_zero=True)
        den = random.choice(semi)
        f = Fraction(num, den)
        if f == 0 or f.denominator <= 1 or f.denominator > max_den:
            # In modalità frazioni non si parte mai da un intero.
            continue
        if abs(f.numerator) == 1:
            riserva.append(f)
            continue
        return f
    if riserva:
        return random.choice(riserva)
    # Riserva deterministica: cerca una coppia coprima con numeratore > 1.
    for num in (3, 5, 7, 9, 2, 4, 6, 8):
        for den in semi:
            if math.gcd(num, den) == 1 and den <= max_den:
                return Fraction(-num if random.random() < 0.5 else num, den)
    return Fraction(_intero_random(-9, 9, escludi_zero=True), random.choice(semi))


def _shuffle_sicuro(vettore: list[dict]) -> list[dict]:
    if len(vettore) <= 1:
        return list(vettore)
    if callable(_lib_shuffle_espressione):
        try:
            s = _lib_shuffle_espressione(list(vettore))
            if isinstance(s, list) and len(s) == len(vettore):
                return s
        except Exception:
            pass
    copia = list(vettore)
    random.shuffle(copia)
    return copia


def genera_livello_da_obiettivo(
    *,
    obiettivo: Fraction,
    tipo_numero: str,
    n_termini: int,
    n_prodotti: int,
    num_max: int = 10,
    max_den: int = 33,
    soglia_segno: int = 30,
    tetto_num_prod: int = 35,
    tetto_num_ult: int = 75,
    applica_shuffle: bool = True,
    permissivo: bool = False,
) -> tuple[list[dict], int]:
    n_termini_ok = max(2, min(8, int(n_termini)))
    n_prod = max(0, min(int(n_prodotti), n_termini_ok - 1))
    n_singoli = max(0, n_termini_ok - n_prod - 1)

    t_prod = tetto_num_prod * 2 if permissivo else tetto_num_prod
    t_ult_num = tetto_num_ult * 2 if permissivo else tetto_num_ult
    t_ult_den = max_den * 2 if permissivo else max_den
    soglia = soglia_segno * 2 if permissivo else soglia_segno
    max_tentativi = 250 if not permissivo else 500
    semi = _denominatori_da_primi(2, 3, max_den=max(4, max_den))

    scarti = 0
    for _ in range(max_tentativi):
        termini: list[dict] = []
        somma_corrente = Fraction(0, 1)
        mcm_corrente = 1
        fallito = False

        tipo_effettivo = (
            "frazioni" if (tipo_numero == "frazioni" or obiettivo.denominator != 1) else "interi"
        )

        if tipo_effettivo == "interi":
            for _ in range(n_prod):
                a = _intero_random(-num_max, num_max, escludi_zero=True)
                b = _intero_random(-num_max, num_max, escludi_zero=True)
                val_p = Fraction(a * b, 1)
                if abs(val_p.numerator) > t_prod:
                    fallito = True
                    break
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_p > 0 and segno_voluto < 0) or (val_p < 0 and segno_voluto > 0):
                        a = -a
                        val_p = Fraction(a * b, 1)
                termini.append(
                    _nodo_prodotto_sicuro(_nodo_da_fraction(Fraction(a)), _nodo_da_fraction(Fraction(b)), val_p)
                )
                somma_corrente += val_p

            if fallito:
                scarti += 1
                continue

            for _ in range(n_singoli):
                v = _intero_random(-num_max, num_max, escludi_zero=True)
                val_f = Fraction(v, 1)
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_f > 0 and segno_voluto < 0) or (val_f < 0 and segno_voluto > 0):
                        v = -v
                        val_f = Fraction(v, 1)
                termini.append(_nodo_da_fraction(val_f))
                somma_corrente += val_f

            ultimo = obiettivo - somma_corrente
            if ultimo == 0 or ultimo.denominator != 1:
                scarti += 1
                continue
            if not permissivo and (
                abs(ultimo.numerator) > t_ult_num or abs(ultimo.numerator) > max(20, num_max * 4)
            ):
                scarti += 1
                continue
            termini.append(_nodo_da_fraction(ultimo))
        else:
            for _ in range(n_prod):
                f1 = Fraction(_intero_random(-min(9, num_max), min(9, num_max), True), random.choice(semi))
                f2 = Fraction(_intero_random(-min(9, num_max), min(9, num_max), True), random.choice(semi))
                val_p = f1 * f2
                if val_p == 0 or abs(val_p.numerator) > t_prod or val_p.denominator > max_den:
                    fallito = True
                    break
                if math.lcm(mcm_corrente, val_p.denominator) > max_den:
                    fallito = True
                    break
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_p > 0 and segno_voluto < 0) or (val_p < 0 and segno_voluto > 0):
                        f1 = -f1
                        val_p = f1 * f2
                termini.append(_nodo_prodotto_sicuro(_nodo_da_fraction(f1), _nodo_da_fraction(f2), val_p))
                somma_corrente += val_p
                mcm_corrente = math.lcm(mcm_corrente, val_p.denominator)

            if fallito:
                scarti += 1
                continue

            for _ in range(n_singoli):
                val_f = Fraction(
                    _intero_random(-min(9, num_max), min(9, num_max), True),
                    random.choice(semi),
                )
                if abs(somma_corrente.numerator) > soglia:
                    segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                    if (val_f > 0 and segno_voluto < 0) or (val_f < 0 and segno_voluto > 0):
                        val_f = -val_f
                if math.lcm(mcm_corrente, val_f.denominator) > max_den:
                    fallito = True
                    break
                termini.append(_nodo_da_fraction(val_f))
                somma_corrente += val_f
                mcm_corrente = math.lcm(mcm_corrente, val_f.denominator)

            if fallito:
                scarti += 1
                continue

            ultimo = obiettivo - somma_corrente
            if ultimo == 0:
                scarti += 1
                continue
            if abs(ultimo.numerator) > t_ult_num or ultimo.denominator > t_ult_den:
                scarti += 1
                continue
            termini.append(_nodo_da_fraction(ultimo))

        if applica_shuffle:
            termini = _shuffle_sicuro(termini)
        return termini, scarti

    if not permissivo:
        return genera_livello_da_obiettivo(
            obiettivo=obiettivo,
            tipo_numero=tipo_numero,
            n_termini=n_termini_ok,
            n_prodotti=n_prod,
            num_max=num_max,
            max_den=max_den,
            soglia_segno=soglia_segno,
            tetto_num_prod=tetto_num_prod,
            tetto_num_ult=tetto_num_ult,
            applica_shuffle=applica_shuffle,
            permissivo=True,
        )

    parte_a = Fraction(
        _intero_random(-6, 6, escludi_zero=True),
        obiettivo.denominator if tipo_numero == "frazioni" else 1,
    )
    parte_b = obiettivo - parte_a
    if parte_b == 0:
        parte_a = obiettivo / 2
        parte_b = obiettivo - parte_a
    return [_nodo_da_fraction(parte_a), _nodo_da_fraction(parte_b)], scarti


# ---------------------------------------------------------------------------
# Registro degli algoritmi di generazione per il selettore contestuale
# ---------------------------------------------------------------------------
# Per aggiungere un algoritmo (es. frazioni, catene, equazioni) basta:
#   1. creare la funzione generatrice in ``metodi.generazione``;
#   2. aggiungere una ``SpecificaAlgoritmo`` a ``ALGORITMI_GENERAZIONE``;
#   3. elencare i parametri con ``ParametroAlgoritmo``.
# ``DialogoOpzioniTermine`` costruisce da sola i controlli Qt e le pagine.
ALGORITMO_PREDEFINITO = "espressione_mista"


@dataclass(frozen=True)
class ParametroAlgoritmo:
    """Parametro modificabile di un algoritmo nel selettore contestuale.

    ``tipo`` vale ``int`` (QSpinBox) oppure ``bool`` (QCheckBox).
    ``tipi_visibili`` vuoto significa che il parametro compare per ogni tipo
    di numero; altrimenti compare solo per i tipi elencati.
    """

    chiave: str
    etichetta: str
    tipo: str = "int"
    minimo: int = 0
    massimo: int = 100
    predefinito: Any = 0
    tipi_visibili: tuple[str, ...] = ()

    def visibile_per(self, tipo_numero: str) -> bool:
        return not self.tipi_visibili or tipo_numero in self.tipi_visibili


@dataclass(frozen=True)
class SpecificaAlgoritmo:
    """Descrizione dichiarativa di un algoritmo selezionabile.

    ``genera(obiettivo, tipo_numero, parametri)`` restituisce
    ``(vettore, messaggio_anteprima)``. Il vettore deve avere somma uguale a
    ``obiettivo`` per non alterare il valore del nodo espanso.
    ``anteprima(vettore, parametri)`` prepara facoltativamente il vettore per
    la sola resa visiva (es. parentesi esterna), senza modificare i dati.
    """

    id: str
    nome: str
    tipi_numero: tuple[str, ...]
    parametri: tuple[ParametroAlgoritmo, ...]
    genera: Callable[[Fraction, str, dict[str, Any]], tuple[list[dict], str]]
    anteprima: Callable[[list[dict], dict[str, Any]], list[dict]] = lambda vettore, _parametri: vettore
    mostra_nel_menu: bool = True
    # Tipi per cui la voce compare nel menu; vuoto = tutti quelli supportati.
    tipi_menu: tuple[str, ...] = ()


def _genera_espressione_mista_da_registro(
    obiettivo: Fraction,
    tipo_numero: str,
    parametri: dict[str, Any],
) -> tuple[list[dict], str]:
    """Adattatore dell'algoritmo storico ``genera_livello_da_obiettivo``."""
    vettore, scarti = genera_livello_da_obiettivo(
        obiettivo=obiettivo,
        tipo_numero=tipo_numero,
        n_termini=int(parametri.get("n_termini", 4)),
        n_prodotti=int(parametri.get("n_prodotti", 1)),
        num_max=int(parametri.get("num_max", 10)),
        max_den=int(parametri.get("max_den", 33)),
        soglia_segno=int(parametri.get("soglia_segno", 30)),
        tetto_num_prod=int(parametri.get("tetto_num_prod", 35)),
        tetto_num_ult=int(parametri.get("tetto_num_ult", 75)),
        applica_shuffle=bool(parametri.get("applica_shuffle", True)),
    )
    return vettore, f"Anteprima aggiornata (scarti: {scarti})"


def _anteprima_espressione_mista(
    vettore: list[dict], parametri: dict[str, Any]
) -> list[dict]:
    """Riproduce la resa storica: gruppo esterno solo se richiesto."""
    if int(parametri.get("segno_gruppo", 1)) < 0:
        # Il segno negativo viene applicato dal dialogo attorno al gruppo.
        return vettore
    if parametri.get("racchiudi_parentesi", True):
        return [_nodo_gruppo_sicuro(vettore, segno=1)]
    return vettore


def _genera_somma_da_registro(
    obiettivo: Fraction,
    tipo_numero: str,
    parametri: dict[str, Any],
) -> tuple[list[dict], str]:
    """Adattatore di ``metodi.generazione.genera_somma_da_obiettivo``."""
    if not callable(_lib_genera_somma):
        raise RuntimeError("Generatore «genera_somma_da_obiettivo» non disponibile.")
    vettore = _lib_genera_somma(
        obiettivo,
        tipo_numero=tipo_numero,
        n_termini=int(parametri.get("n_termini", 4)),
        num_max=int(parametri.get("num_max", 10)),
        max_den=int(parametri.get("max_den", 33)),
    )
    return vettore, "Anteprima aggiornata (somma)"


def _genera_prodotto_da_registro(
    obiettivo: Fraction,
    tipo_numero: str,
    parametri: dict[str, Any],
) -> tuple[list[dict], str]:
    """Adattatore di ``metodi.generazione.genera_prodotto_da_obiettivo``."""
    if not callable(_lib_genera_prodotto):
        raise RuntimeError("Generatore «genera_prodotto_da_obiettivo» non disponibile.")
    vettore = _lib_genera_prodotto(
        obiettivo,
        tipo_numero=tipo_numero,
        n_fattori=int(parametri.get("n_fattori", 2)),
        num_max=int(parametri.get("num_max", 10)),
        max_den=int(parametri.get("max_den", 33)),
    )
    return vettore, "Anteprima aggiornata (prodotto)"


def _genera_divisione_da_registro(
    obiettivo: Fraction,
    tipo_numero: str,
    parametri: dict[str, Any],
) -> tuple[list[dict], str]:
    """Adattatore dei generatori di divisione per interi e frazioni."""
    if tipo_numero == "interi":
        if not callable(_lib_genera_divisione_interi):
            raise RuntimeError("Generatore «genera_divisione_interi» non disponibile.")
        vettore = _lib_genera_divisione_interi(
            obiettivo,
            max_divisore=int(parametri.get("max_divisore", 9)),
        )
    elif tipo_numero == "frazioni":
        if not callable(_lib_genera_divisione_frazioni):
            raise RuntimeError("Generatore «genera_divisione_frazioni» non disponibile.")
        vettore = _lib_genera_divisione_frazioni(
            obiettivo,
            max_num=int(parametri.get("max_num", 10)),
            max_den=int(parametri.get("max_den", 33)),
        )
    else:
        raise ValueError(f"Tipo di numero non gestito dalla divisione: {tipo_numero}")
    return vettore, "Anteprima aggiornata (divisione)"


def _genera_potenze_da_registro(
    obiettivo: Fraction,
    tipo_numero: str,
    parametri: dict[str, Any],
) -> tuple[list[dict], str]:
    """Adattatore dei generatori di potenze con compensazione."""
    if tipo_numero == "interi":
        if not callable(_lib_genera_potenza_interi):
            raise RuntimeError("Generatore «genera_potenza_interi» non disponibile.")
        vettore = _lib_genera_potenza_interi(
            obiettivo,
            max_base=int(parametri.get("max_base", 9)),
            max_esponente=int(parametri.get("max_esponente", 3)),
            max_valore=int(parametri.get("max_valore", 99)),
            max_compensazione=int(parametri.get("max_compensazione", 99)),
        )
    elif tipo_numero == "frazioni":
        if not callable(_lib_genera_potenza_frazioni):
            raise RuntimeError("Generatore «genera_potenza_frazioni» non disponibile.")
        primi = None
        if callable(_lib_primi_fattori) and obiettivo.denominator > 1:
            primi = _lib_primi_fattori(obiettivo.denominator)
        vettore = _lib_genera_potenza_frazioni(
            obiettivo,
            max_num=int(parametri.get("num_max", 9)),
            max_den=int(parametri.get("max_den", 33)),
            max_esponente=int(parametri.get("max_esponente", 3)),
            max_valore=int(parametri.get("max_valore", 99)),
            max_compensazione=int(parametri.get("max_compensazione", 99)),
            primi_consentiti=primi,
        )
    else:
        raise ValueError(f"Tipo di numero non gestito dalle potenze: {tipo_numero}")
    return vettore, "Anteprima aggiornata (potenze)"


ALGORITMI_GENERAZIONE: tuple[SpecificaAlgoritmo, ...] = (
    SpecificaAlgoritmo(
        id=ALGORITMO_PREDEFINITO,
        nome="Somma e prodotti (legacy)",
        tipi_numero=("interi", "frazioni"),
        parametri=(
            ParametroAlgoritmo("n_termini", "Termini:", "int", 2, 8, 4),
            ParametroAlgoritmo("n_prodotti", "Moltiplicazioni:", "int", 0, 4, 1),
            ParametroAlgoritmo("num_max", "Num max ([-n, +n]):", "int", 1, 25, 10),
            ParametroAlgoritmo(
                "max_den", "Max den:", "int", 4, 120, 33, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo("soglia_segno", "Soglia segno:", "int", 5, 300, 30),
            ParametroAlgoritmo("tetto_num_prod", "Tetto num prodotti:", "int", 5, 300, 35),
            ParametroAlgoritmo("tetto_num_ult", "Tetto num ultimo:", "int", 5, 600, 75),
            ParametroAlgoritmo(
                "applica_shuffle", "Shuffle finale per rompere alternanza segni", "bool",
                predefinito=True,
            ),
            ParametroAlgoritmo(
                "racchiudi_parentesi",
                "Racchiudi tra parentesi nell'espressione generale",
                "bool",
                predefinito=True,
            ),
            ParametroAlgoritmo(
                "parentesi_negative", "Parentesi con segno meno", "bool",
                predefinito=False,
            ),
        ),
        genera=_genera_espressione_mista_da_registro,
        anteprima=_anteprima_espressione_mista,
        tipi_menu=("interi",),
    ),
    SpecificaAlgoritmo(
        id="somma",
        nome="Somma",
        tipi_numero=("frazioni",),
        parametri=(
            ParametroAlgoritmo("n_termini", "Termini:", "int", 2, 8, 4),
            ParametroAlgoritmo("num_max", "Num max ([-n, +n]):", "int", 1, 25, 10),
            ParametroAlgoritmo(
                "max_den", "Max den:", "int", 4, 120, 33, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo(
                "racchiudi_parentesi",
                "Racchiudi tra parentesi nell'espressione generale",
                "bool",
                predefinito=True,
            ),
            ParametroAlgoritmo(
                "parentesi_negative", "Parentesi con segno meno", "bool",
                predefinito=False,
            ),
        ),
        genera=_genera_somma_da_registro,
    ),
    SpecificaAlgoritmo(
        id="prodotto",
        nome="Moltiplicazione",
        tipi_numero=("frazioni",),
        parametri=(
            ParametroAlgoritmo("n_fattori", "Fattori:", "int", 2, 4, 2),
            ParametroAlgoritmo("num_max", "Num max ([-n, +n]):", "int", 1, 25, 10),
            ParametroAlgoritmo(
                "max_den", "Max den:", "int", 4, 120, 33, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo(
                "parentesi_negative", "Parentesi con segno meno", "bool",
                predefinito=False,
            ),
        ),
        genera=_genera_prodotto_da_registro,
    ),
    SpecificaAlgoritmo(
        id="divisione",
        nome="Divisione",
        tipi_numero=("interi", "frazioni"),
        parametri=(
            ParametroAlgoritmo(
                "max_divisore", "Divisore max:", "int", 2, 30, 9, tipi_visibili=("interi",)
            ),
            ParametroAlgoritmo(
                "max_num", "Numeratore max:", "int", 1, 25, 10, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo(
                "max_den", "Max den:", "int", 4, 120, 33, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo(
                "parentesi_negative", "Parentesi con segno meno", "bool",
                predefinito=False,
            ),
        ),
        genera=_genera_divisione_da_registro,
    ),
    SpecificaAlgoritmo(
        id="potenze",
        nome="Potenze",
        tipi_numero=("interi", "frazioni"),
        parametri=(
            ParametroAlgoritmo(
                "max_base", "Base max:", "int", 2, 30, 9, tipi_visibili=("interi",)
            ),
            ParametroAlgoritmo(
                "num_max", "Numeratore max:", "int", 1, 25, 9, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo(
                "max_den", "Max den:", "int", 4, 120, 33, tipi_visibili=("frazioni",)
            ),
            ParametroAlgoritmo("max_esponente", "Esponente max:", "int", 2, 6, 3),
            ParametroAlgoritmo("max_valore", "Valore potenza max:", "int", 10, 999, 99),
            ParametroAlgoritmo("max_compensazione", "Compensazione max:", "int", 10, 999, 99),
        ),
        genera=_genera_potenze_da_registro,
    ),
)


def algoritmi_per_tipo(
    tipo_numero: str,
    *,
    includi_legacy: bool = False,
) -> list[SpecificaAlgoritmo]:
    """Elenca gli algoritmi compatibili con il tipo di numero in uso.

    Il menu contestuale mostra solo gli algoritmi correnti; quelli storici
    restano richiamabili con ``includi_legacy=True`` per i nodi già configurati.
    """
    return [
        algoritmo
        for algoritmo in ALGORITMI_GENERAZIONE
        if tipo_numero in algoritmo.tipi_numero
        and (
            includi_legacy
            or (
                algoritmo.mostra_nel_menu
                and tipo_numero in (algoritmo.tipi_menu or algoritmo.tipi_numero)
            )
        )
    ]


def specifica_algoritmo(algoritmo_id: str) -> SpecificaAlgoritmo | None:
    """Restituisce la specifica dell'algoritmo richiesto, se registrato."""
    for algoritmo in ALGORITMI_GENERAZIONE:
        if algoritmo.id == algoritmo_id:
            return algoritmo
    return None


def genera_vettore_algoritmo(
    algoritmo: str,
    obiettivo: Fraction,
    tipo_numero: str,
    parametri: dict[str, Any] | None = None,
) -> list[dict]:
    """Genera un vettore con l'algoritmo scelto, filtrato per tipo di numero."""
    specifica = specifica_algoritmo(algoritmo)
    if specifica is None or tipo_numero not in specifica.tipi_numero:
        # Algoritmo rimosso o non più disponibile per questo tipo (es. nodo
        # salvato con la vecchia somma separata per gli interi).
        specifica = specifica_algoritmo(ALGORITMO_PREDEFINITO)
    if specifica is None:
        raise ValueError(f"Nessun algoritmo disponibile per il tipo '{tipo_numero}'.")
    vettore, _messaggio = specifica.genera(obiettivo, tipo_numero, dict(parametri or {}))
    return vettore


# ---------------------------------------------------------------------------
# Modello ad albero con colore di selezione dedicato per ogni numero espanso
# ---------------------------------------------------------------------------
PALETTE_SELEZIONE: list[dict[str, Any]] = [
    {
        "pill_bg": QColor("#2563eb"),
        "pill_hov": QColor("#1d4ed8"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#eff6ff"),
        "box_border": QColor("#93c5fd"),
    },
    {
        "pill_bg": QColor("#059669"),
        "pill_hov": QColor("#047857"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#ecfdf5"),
        "box_border": QColor("#6ee7b7"),
    },
    {
        "pill_bg": QColor("#7c3aed"),
        "pill_hov": QColor("#6d28d9"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#f5f3ff"),
        "box_border": QColor("#c4b5fd"),
    },
    {
        "pill_bg": QColor("#d97706"),
        "pill_hov": QColor("#b45309"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#fffbeb"),
        "box_border": QColor("#fcd34d"),
    },
    {
        "pill_bg": QColor("#db2777"),
        "pill_hov": QColor("#be185d"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#fdf2f8"),
        "box_border": QColor("#f9a8d4"),
    },
    {
        "pill_bg": QColor("#0891b2"),
        "pill_hov": QColor("#0e7490"),
        "pill_fg": QColor("#ffffff"),
        "box_bg": QColor("#ecfeff"),
        "box_border": QColor("#67e8f9"),
    },
]

COLORE_NON_SELEZIONATO_BG = QColor("#e2e8f0")
COLORE_NON_SELEZIONATO_HOV = QColor("#cbd5e1")
COLORE_NON_SELEZIONATO_FG = QColor("#1e293b")


@dataclass
class NodoTermine:
    profondita: int
    valore: Fraction
    nodo_base: dict
    espansione: list["NodoTermine"] = field(default_factory=list)
    parametri: dict[str, Any] = field(default_factory=dict)
    racchiudi_parentesi: bool = True
    indice_colore: int = -1
    # Sotto-nodi dei fattori di un prodotto. Servono solo alla lavagna
    # interattiva per rendere cliccabili i singoli operandi; il modello
    # matematico resta quello di ``nodo_base``.
    fattori: list["NodoTermine"] = field(default_factory=list)
    genitore: "NodoTermine | None" = field(default=None, repr=False, compare=False)
    indice_fattore: int = -1
    # Operandi di una divisione (0 = dividendo, 1 = divisore). Come per i
    # fattori servono alla lavagna per rendere cliccabili i singoli numeri;
    # il modello matematico resta ``nodo_base``.
    operandi: list["NodoTermine"] = field(default_factory=list)
    indice_operando: int = -1
    # In modalità bloccata la pillola resta visibile (rossa) ma il termine
    # viene escluso dal vettore che descrive l'equazione.
    eliminato: bool = False

    @property
    def livello(self) -> int:
        """Alias storico deprecato di ``profondita`` (PROFONDITÀ AST)."""
        return self.profondita

    @livello.setter
    def livello(self, val: int) -> None:
        self.profondita = val

    @property
    def figli(self) -> list["NodoTermine"]:
        """Figli gerarchici del nodo: sotto-righe espanse, fattori e operandi.

        È una vista derivata di sola lettura: non introduce un nuovo stato nel
        modello, ma espone in modo dinamico la struttura gerarchica usata per
        l'aggiornamento di ``profondita`` e ``genitore``.
        """
        return [*self.espansione, *self.fattori, *self.operandi]

    def as_nodo_composto(self) -> dict:
        if self.espansione:
            figli_nodi = [figlio.as_nodo_composto() for figlio in self.espansione]
            segno = int((self.parametri or {}).get("segno_gruppo", 1))
            if len(figli_nodi) == 1 and not self.racchiudi_parentesi and segno > 0:
                return figli_nodi[0]
            return _nodo_gruppo_sicuro(figli_nodi, segno=segno)
        if self.operandi:
            base = self.nodo_base if isinstance(self.nodo_base, dict) else {}
            if base.get("tipo") == "gruppo":
                return {
                    "tipo": "gruppo",
                    "segno": int(base.get("segno", 1)),
                    "elementi": [
                        operando.as_nodo_composto() for operando in self.operandi
                    ],
                }
            return {
                "tipo": "divisione",
                "dividendo": self.operandi[0].as_nodo_composto(),
                "divisore": (
                    self.operandi[1].as_nodo_composto()
                    if len(self.operandi) > 1
                    else _nodo_da_fraction(Fraction(1))
                ),
            }
        return self.nodo_base

    def svuota_sottoalberi(self) -> None:
        """Rimuove ricorsivamente le sotto-righe espanse (PROFONDITÀ AST)."""
        for f in self.espansione:
            f.svuota_sottoalberi()
        self.espansione.clear()
        self.indice_colore = -1
        self.sincronizza_antenati()

    # Alias storico deprecato: usare ``svuota_sottoalberi``.
    svuota_sottolivelli = svuota_sottoalberi

    def assicura_fattori(self) -> list["NodoTermine"]:
        """Crea/riusa i nodi cliccabili dei fattori di un prodotto."""
        if self.nodo_base.get("tipo") != "prodotto":
            return []
        fattori_base = list(self.nodo_base.get("fattori", []) or [])
        if len(self.fattori) != len(fattori_base):
            self.fattori = []
            for idx, el in enumerate(fattori_base):
                self.fattori.append(
                    NodoTermine(
                        profondita=self.profondita,
                        valore=_valore_da_nodo_o_fraction(el),
                        nodo_base=el,
                        parametri=dict(self.parametri or {}),
                        racchiudi_parentesi=True,
                        indice_colore=-1,
                        genitore=self,
                        indice_fattore=idx,
                    )
                )
        else:
            for idx, figlio in enumerate(self.fattori):
                figlio.genitore = self
                figlio.indice_fattore = idx
        return self.fattori

    def assicura_operandi(self) -> list["NodoTermine"]:
        """Crea/riusa i nodi cliccabili degli operandi di una divisione.

        L'indice 0 è il dividendo, l'indice 1 il divisore. Ogni operando è un
        normale ``NodoTermine`` espandibile, così anche il divisore può essere
        configurato con un algoritmo.
        """
        base = self.nodo_base if isinstance(self.nodo_base, dict) else {}
        tipo = base.get("tipo")
        if tipo == "divisione":
            operandi_base = [base.get("dividendo", {}), base.get("divisore", {})]
        elif tipo == "gruppo":
            operandi_base = list(base.get("elementi", []))
        else:
            return []
        if len(self.operandi) != len(operandi_base):
            self.operandi = []
            for idx, el in enumerate(operandi_base):
                self.operandi.append(
                    NodoTermine(
                        profondita=self.profondita,
                        valore=Fraction(_valore_da_nodo_o_fraction(el)),
                        nodo_base=el,
                        parametri=dict(self.parametri or {}),
                        racchiudi_parentesi=True,
                        indice_colore=-1,
                        genitore=self,
                        indice_operando=idx,
                    )
                )
        else:
            for idx, figlio in enumerate(self.operandi):
                figlio.genitore = self
                figlio.indice_operando = idx
        return self.operandi

    def sincronizza_antenati(self) -> None:
        """Riallinea i contenitori dopo una modifica al sottoalbero.

        La lavagna può espandere un singolo fattore di un prodotto o un singolo
        operando di una divisione. Il genitore viene ricomposto con il gruppo
        espanso: per il divisore il raggruppamento è obbligatorio, altrimenti
        ``a ÷ (b ÷ c)`` diventerebbe ``a ÷ b ÷ c``.
        """
        corrente: NodoTermine | None = self
        while corrente is not None:
            genitore = corrente.genitore
            if genitore is None:
                break
            if corrente.indice_fattore >= 0:
                base = genitore.nodo_base
                if isinstance(base, dict) and base.get("tipo") == "prodotto":
                    fattori = list(base.get("fattori", []) or [])
                    if 0 <= corrente.indice_fattore < len(fattori):
                        fattori[corrente.indice_fattore] = corrente.as_nodo_composto()
                        genitore.nodo_base = {**base, "fattori": fattori}
            elif corrente.indice_operando >= 0:
                base = genitore.nodo_base
                if isinstance(base, dict) and base.get("tipo") == "divisione":
                    chiave = (
                        "dividendo" if corrente.indice_operando == 0 else "divisore"
                    )
                    composto = corrente.as_nodo_composto()
                    atomico = composto.get("tipo") in (
                        "numero", "frac", "monomio", "gruppo"
                    )
                    if not atomico:
                        composto = _nodo_gruppo_sicuro([composto], segno=1)
                    genitore.nodo_base = {**base, chiave: composto}
                elif isinstance(base, dict) and base.get("tipo") == "gruppo":
                    elementi = list(base.get("elementi", []))
                    if 0 <= corrente.indice_operando < len(elementi):
                        elementi[corrente.indice_operando] = (
                            corrente.as_nodo_composto()
                        )
                        genitore.nodo_base = {**base, "elementi": elementi}
            corrente = genitore

    def rigenera_ricorsivo(self, tipo_numero: str) -> None:
        # Prima i figli strutturali (operandi e fattori), poi l'eventuale
        # espansione del nodo corrente: così il pulsante ↻ di una divisione
        # rigenera anche i numeri configurati dentro dividendo e divisore.
        for figlio in (*self.operandi, *self.fattori):
            if figlio.espansione or figlio.fattori or figlio.operandi:
                figlio.rigenera_ricorsivo(tipo_numero)
        if not self.espansione:
            return
        p = self.parametri or {
            "n_termini": len(self.espansione),
            "n_prodotti": 1,
            "num_max": 10,
            "max_den": 33,
            "soglia_segno": 30,
            "tetto_num_prod": 35,
            "tetto_num_ult": 75,
            "applica_shuffle": True,
            "racchiudi_parentesi": self.racchiudi_parentesi,
        }
        nuovi_vettori = genera_vettore_algoritmo(
            str(p.get("algoritmo", ALGORITMO_PREDEFINITO)),
            self.valore,
            tipo_numero,
            p,
        )

        vecchie_espansioni = [f.espansione for f in self.espansione]
        vecchi_parametri = [f.parametri for f in self.espansione]
        vecchi_parentesi = [f.racchiudi_parentesi for f in self.espansione]
        vecchi_colori = [f.indice_colore for f in self.espansione]

        nuova_lista: list[NodoTermine] = []
        for idx, el in enumerate(nuovi_vettori):
            val_nuovo = _valore_da_nodo_o_fraction(el)
            figlio = NodoTermine(
                profondita=self.profondita + 1,
                valore=val_nuovo,
                nodo_base=el,
                espansione=vecchie_espansioni[idx] if idx < len(vecchie_espansioni) else [],
                parametri=dict(vecchi_parametri[idx]) if idx < len(vecchi_parametri) else dict(p),
                racchiudi_parentesi=vecchi_parentesi[idx] if idx < len(vecchi_parentesi) else True,
                indice_colore=vecchi_colori[idx] if idx < len(vecchi_colori) else -1,
                genitore=self,
            )
            if figlio.espansione:
                figlio.rigenera_ricorsivo(tipo_numero)
            nuova_lista.append(figlio)

        self.espansione = nuova_lista


def _valore_nodo_sicuro(elemento: dict) -> Fraction:
    """Valore numerico del nodo, con fallback per i nodi letterali.

    La lavagna algebrica usa ``nodo_base`` per la resa: il campo ``valore``
    resta numerico e non deve mai far fallire il disegno di un monomio o di una
    divisione letterale.
    """
    try:
        return Fraction(_valore_da_nodo_o_fraction(elemento))
    except Exception:
        return Fraction(0)


def _componi_nodo_completo(nodo: NodoTermine) -> dict:
    """Ricompone un nodo rispettando espansione, operandi, fattori e nodo base.

    La precedenza è: sotto-riga espansa, operandi di divisione, fattori di
    prodotto, infine il dizionario originario. Il segno del gruppo espanso è
    conservato in ``parametri["segno_gruppo"]``.
    """
    espansione = [figlio for figlio in (nodo.espansione or []) if not figlio.eliminato]
    if espansione:
        figli = [_componi_nodo_completo(figlio) for figlio in espansione]
        segno = int((nodo.parametri or {}).get("segno_gruppo", 1))
        if len(figli) == 1 and not nodo.racchiudi_parentesi and segno > 0:
            return figli[0]
        return _nodo_gruppo_sicuro(figli, segno=segno)
    operandi = [operando for operando in (nodo.operandi or []) if not operando.eliminato]
    if operandi:
        base = nodo.nodo_base if isinstance(nodo.nodo_base, dict) else {}
        if base.get("tipo") == "gruppo":
            return {
                "tipo": "gruppo",
                "segno": int(base.get("segno", 1)),
                "elementi": [
                    _componi_nodo_completo(operando) for operando in operandi
                ],
            }
        return {
            "tipo": "divisione",
            "dividendo": _componi_nodo_completo(operandi[0]),
            "divisore": (
                _componi_nodo_completo(operandi[1])
                if len(operandi) > 1
                else _nodo_da_fraction(Fraction(1))
            ),
        }
    fattori = [fattore for fattore in (nodo.fattori or []) if not fattore.eliminato]
    if fattori:
        return {
            "tipo": "prodotto",
            "fattori": [_componi_nodo_completo(fattore) for fattore in fattori],
        }
    return copy.deepcopy(nodo.nodo_base)


def ricostruisci_espressione_completa(radice: NodoTermine | None) -> list[dict]:
    if radice is None:
        return []
    if radice.espansione:
        return [
            _componi_nodo_completo(figlio)
            for figlio in radice.espansione
            if not figlio.eliminato
        ]
    if radice.eliminato:
        return []
    return [_componi_nodo_completo(radice)]


def _parametri_serializzabili_nodo(
    nodo: NodoTermine,
    *,
    max_den_predefinito: int = 33,
) -> dict[str, Any]:
    """Estrae i parametri associati a un ``NodoTermine`` per il salvataggio.

    I parametri storici restano sempre presenti; i metadati dell'algoritmo
    scelto vengono aggiunti solo quando non è quello predefinito, così le
    librerie già esistenti continuano a serializzarsi esattamente come prima.
    """
    p = dict(nodo.parametri or {})
    parametri: dict[str, Any] = {
        "num_max": int(p.get("num_max", 10)),
        "max_den": int(p.get("max_den", max_den_predefinito)),
        "soglia_segno": int(p.get("soglia_segno", 30)),
        "tetto_num_prod": int(p.get("tetto_num_prod", 35)),
        "tetto_num_ult": int(p.get("tetto_num_ult", 75)),
        "applica_shuffle": bool(p.get("applica_shuffle", True)),
    }
    algoritmo = str(p.get("algoritmo", ALGORITMO_PREDEFINITO))
    if algoritmo != ALGORITMO_PREDEFINITO:
        parametri["algoritmo"] = algoritmo
        parametri["max_divisore"] = int(p.get("max_divisore", 9))
    if int(p.get("segno_gruppo", 1)) < 0:
        parametri["segno_gruppo"] = -1
    return parametri


def _termine_serializzato(parametri: dict[str, Any]) -> dict[str, Any]:
    """Serializza una foglia conservando i parametri solo se non predefiniti."""
    termine: dict[str, Any] = {"tipo": "termine"}
    if str(parametri.get("algoritmo", ALGORITMO_PREDEFINITO)) != ALGORITMO_PREDEFINITO:
        termine["parametri"] = dict(parametri)
    return termine


def _serializza_dict_ast(
    elemento: dict[str, Any],
    *,
    parametri_default: dict[str, Any],
) -> dict[str, Any]:
    """Serializza un nodo dizionario non espanso in ``NodoTermine``."""
    tipo = elemento.get("tipo")
    if tipo == "prodotto":
        fattori = [
            _serializza_dict_ast(f, parametri_default=parametri_default)
            for f in (elemento.get("fattori") or [])
            if isinstance(f, dict)
        ] or [{"tipo": "termine"}, {"tipo": "termine"}]
        return {
            "tipo": "prodotto",
            "fattori": fattori,
            "parametri": dict(parametri_default),
        }
    if tipo == "gruppo":
        elementi = [
            _serializza_dict_ast(e, parametri_default=parametri_default)
            for e in (elemento.get("elementi") or [])
            if isinstance(e, dict)
        ] or [{"tipo": "termine"}]
        return {
            "tipo": "gruppo",
            "racchiudi_parentesi": True,
            "segno": -1 if int(elemento.get("segno", 1)) < 0 else 1,
            "n_termini": len(elementi),
            "n_prodotti": sum(1 for f in elementi if f.get("tipo") == "prodotto"),
            "parametri": dict(parametri_default),
            "figli": elementi,
        }
    if tipo == "divisione":
        return {
            "tipo": "divisione",
            "dividendo": _serializza_dict_ast(
                elemento.get("dividendo") or {"tipo": "termine"},
                parametri_default=parametri_default,
            ),
            "divisore": _serializza_dict_ast(
                elemento.get("divisore") or {"tipo": "termine"},
                parametri_default=parametri_default,
            ),
            "parametri": dict(parametri_default),
        }
    if tipo == "potenza":
        return {
            "tipo": "potenza",
            "base": _serializza_dict_ast(
                elemento.get("base") or {"tipo": "termine"},
                parametri_default=parametri_default,
            ),
            "esponente": int(elemento.get("esponente", 1)),
            "parametri": dict(parametri_default),
        }
    if tipo == "segnato":
        return {
            "tipo": "segnato",
            "segno": -1 if int(elemento.get("segno", 1)) < 0 else 1,
            "elemento": _serializza_dict_ast(
                elemento.get("elemento") or {"tipo": "termine"},
                parametri_default=parametri_default,
            ),
            "parametri": dict(parametri_default),
        }
    return _termine_serializzato(parametri_default)


def _serializza_nodo_ricorsivo(
    nodo: NodoTermine,
    *,
    max_den_predefinito: int = 33,
) -> dict[str, Any]:
    """Converte ricorsivamente un ``NodoTermine`` nello schema AST serializzabile."""
    parametri = _parametri_serializzabili_nodo(nodo, max_den_predefinito=max_den_predefinito)
    max_den_locale = parametri["max_den"]

    if nodo.espansione:
        figli = [
            _serializza_nodo_ricorsivo(figlio, max_den_predefinito=max_den_locale)
            for figlio in nodo.espansione
        ]
        return {
            "tipo": "gruppo",
            "racchiudi_parentesi": bool(nodo.racchiudi_parentesi),
            "segno": -1 if int(parametri.get("segno_gruppo", 1)) < 0 else 1,
            "n_termini": len(figli),
            "n_prodotti": sum(1 for f in figli if f.get("tipo") == "prodotto"),
            "parametri": parametri,
            "figli": figli,
        }

    base = nodo.nodo_base if isinstance(nodo.nodo_base, dict) else {}
    if nodo.fattori or base.get("tipo") == "prodotto":
        if nodo.fattori:
            fattori = [
                _serializza_nodo_ricorsivo(f, max_den_predefinito=max_den_locale)
                for f in nodo.fattori
            ]
        else:
            fattori = [
                _serializza_dict_ast(f, parametri_default=parametri)
                for f in (base.get("fattori") or [])
                if isinstance(f, dict)
            ]
        return {
            "tipo": "prodotto",
            "fattori": fattori or [{"tipo": "termine"}, {"tipo": "termine"}],
            "parametri": parametri,
        }

    if base.get("tipo") == "gruppo":
        return _serializza_dict_ast(base, parametri_default=parametri)

    if base.get("tipo") == "divisione":
        operandi = list(nodo.operandi or [])
        if len(operandi) >= 2:
            dividendo = _serializza_nodo_ricorsivo(
                operandi[0], max_den_predefinito=max_den_locale
            )
            divisore = _serializza_nodo_ricorsivo(
                operandi[1], max_den_predefinito=max_den_locale
            )
        else:
            dividendo = _serializza_dict_ast(
                base.get("dividendo") or {"tipo": "termine"},
                parametri_default=parametri,
            )
            divisore = _serializza_dict_ast(
                base.get("divisore") or {"tipo": "termine"},
                parametri_default=parametri,
            )
        return {
            "tipo": "divisione",
            "dividendo": dividendo,
            "divisore": divisore,
            "parametri": parametri,
        }

    if base.get("tipo") == "potenza":
        return {
            "tipo": "potenza",
            "base": _serializza_dict_ast(
                base.get("base") or {"tipo": "termine"},
                parametri_default=parametri,
            ),
            "esponente": int(base.get("esponente", 1)),
            "parametri": parametri,
        }

    if base.get("tipo") == "segnato":
        return {
            "tipo": "segnato",
            "segno": -1 if int(base.get("segno", 1)) < 0 else 1,
            "elemento": _serializza_dict_ast(
                base.get("elemento") or {"tipo": "termine"},
                parametri_default=parametri,
            ),
            "parametri": parametri,
        }

    return _termine_serializzato(parametri)


def serializza_struttura_ast(
    radice: NodoTermine | None,
    *,
    max_den_predefinito: int = 33,
) -> dict[str, Any] | None:
    """Serializza l'intera gerarchia ``NodoTermine`` per il blocco ``DATI`` `.vlib`.

    Restituisce ``None`` quando la radice è una semplice foglia non espansa,
    così il salvataggio mantiene i parametri piatti legacy quando la lavagna
    non contiene ancora una struttura ad albero.
    """
    if radice is None:
        return None
    base = radice.nodo_base if isinstance(radice.nodo_base, dict) else {}
    if not radice.espansione and not radice.fattori and not radice.operandi and base.get("tipo") not in ("prodotto", "gruppo", "divisione", "potenza", "segnato"):
        return None
    return _serializza_nodo_ricorsivo(radice, max_den_predefinito=max_den_predefinito)


@dataclass
class EsercizioRandomVlib:
    nome: str
    descrizione: str
    # DIFFICOLTA del .vlib; ``livello_vlib`` è il nome storico del campo.
    livello_vlib: str
    tipo_numero: str
    modalita_salvataggio: str
    libreria_target: str
    esercizio_da_sostituire: str = ""
    annidata: bool = True
    mescola: bool = True
    max_den: int = 40
    numero_numeri: int = 4
    numeri_moltiplicati: int = 1
    # Chiave storica .vlib della PRIORITÀ ALGEBRICA.
    modalita_soluzione: str = "livelli"
    dati_extra: dict[str, Any] = field(default_factory=dict)
    struttura_ast: dict[str, Any] | None = None

    @property
    def difficolta_vlib(self) -> str:
        """Alias univoco del metadato ``DIFFICOLTA`` nei file ``.vlib``."""
        return self.livello_vlib

    @difficolta_vlib.setter
    def difficolta_vlib(self, valore: str) -> None:
        self.livello_vlib = valore


# ---------------------------------------------------------------------------
# Dialogo opzioni/parametri del termine cliccato
# ---------------------------------------------------------------------------
class DialogoOpzioniTermine(QDialog):
    """Finestra contestuale del numero/nodo cliccato.

    In alto il selettore mostra esclusivamente gli algoritmi compatibili con
    il tipo di numero in uso (``algoritmi_per_tipo``). Ogni algoritmo ha la
    propria pagina di parametri, costruita automaticamente dalle
    ``ParametroAlgoritmo`` della specifica: per aggiungere un algoritmo non
    serve modificare questa classe.
    """

    def __init__(
        self,
        *,
        valore_bersaglio: Fraction,
        tipo_numero: str,
        parametri_iniziali: dict[str, Any] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)

        self.valore_bersaglio = valore_bersaglio
        self.tipo_numero = tipo_numero
        self.vettore_anteprima: list[dict] = []
        self.ultimo_scarti: int = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)

        self.setWindowTitle(f"Opzioni per {valore_bersaglio} ({tipo_numero})")
        self.resize(470, 430)

        self.algoritmi = algoritmi_per_tipo(tipo_numero)
        if not self.algoritmi:
            raise ValueError(f"Nessun algoritmo disponibile per il tipo '{tipo_numero}'.")

        cfg = parametri_iniziali or {}
        algoritmo_iniziale = str(cfg.get("algoritmo", self.algoritmi[0].id))
        specifica_iniziale = specifica_algoritmo(algoritmo_iniziale)
        if (
            specifica_iniziale is not None
            and tipo_numero in specifica_iniziale.tipi_numero
            and specifica_iniziale not in self.algoritmi
        ):
            # Nodo configurato con un algoritmo storico: resta selezionabile
            # nella sua finestra senza riapparire nel menu degli algoritmi nuovi.
            self.algoritmi = [specifica_iniziale, *self.algoritmi]

        riga_algoritmo = QFormLayout()
        riga_algoritmo.setVerticalSpacing(3)
        self.combo_algoritmo = QComboBox()
        for algoritmo in self.algoritmi:
            self.combo_algoritmo.addItem(algoritmo.nome, algoritmo.id)
        indice = self.combo_algoritmo.findData(algoritmo_iniziale)
        self.combo_algoritmo.setCurrentIndex(indice if indice >= 0 else 0)
        riga_algoritmo.addRow("Algoritmo:", self.combo_algoritmo)
        layout.addLayout(riga_algoritmo)

        # Una pagina di parametri per algoritmo: i controlli sono creati dai
        # metadati, quindi ogni nuova specifica ottiene la propria pagina.
        self.stack_parametri = QStackedWidget()
        self._pagine_parametri: dict[str, QWidget] = {}
        self._controlli_parametri: dict[str, dict[str, QWidget]] = {}
        for algoritmo in self.algoritmi:
            pagina = QWidget()
            form = QFormLayout(pagina)
            form.setContentsMargins(0, 0, 0, 0)
            form.setVerticalSpacing(3)
            controlli: dict[str, QWidget] = {}
            for parametro in algoritmo.parametri:
                if parametro.tipo == "bool":
                    casella = QCheckBox(parametro.etichetta)
                    casella.setChecked(
                        bool(cfg.get(parametro.chiave, parametro.predefinito))
                    )
                    casella.stateChanged.connect(self._aggiorna_anteprima)
                    if parametro.visibile_per(tipo_numero):
                        form.addRow("", casella)
                    controlli[parametro.chiave] = casella
                else:
                    spin = QSpinBox()
                    spin.setRange(parametro.minimo, parametro.massimo)
                    spin.setValue(
                        int(cfg.get(parametro.chiave, parametro.predefinito))
                    )
                    spin.valueChanged.connect(self._aggiorna_anteprima)
                    if parametro.visibile_per(tipo_numero):
                        form.addRow(parametro.etichetta, spin)
                    controlli[parametro.chiave] = spin
            self._pagine_parametri[algoritmo.id] = pagina
            self._controlli_parametri[algoritmo.id] = controlli
            self.stack_parametri.addWidget(pagina)
        layout.addWidget(self.stack_parametri)

        self.lbl_info = QLabel("")
        layout.addWidget(self.lbl_info)

        self.vista_anteprima = VistaFormulaHtml(min_h=64, max_h=88, font_size=17, parent=self)
        layout.addWidget(self.vista_anteprima)

        pulsanti = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        layout.addWidget(pulsanti)

        self.combo_algoritmo.currentIndexChanged.connect(self._cambia_algoritmo)
        self._cambia_algoritmo()

    def _algoritmo_corrente(self) -> SpecificaAlgoritmo:
        specifica = specifica_algoritmo(str(self.combo_algoritmo.currentData()))
        if specifica is None:
            raise ValueError("Algoritmo selezionato non riconosciuto.")
        return specifica

    def _cambia_algoritmo(self, *_args: Any) -> None:
        specifica = self._algoritmo_corrente()
        pagina = self._pagine_parametri.get(specifica.id)
        if pagina is not None:
            self.stack_parametri.setCurrentWidget(pagina)
        self._aggiorna_anteprima()

    def parametri_correnti(self) -> dict[str, Any]:
        """Restituisce l'algoritmo scelto e i soli parametri della sua pagina."""
        specifica = self._algoritmo_corrente()
        parametri: dict[str, Any] = {"algoritmo": specifica.id}
        for chiave, controllo in self._controlli_parametri.get(specifica.id, {}).items():
            if isinstance(controllo, QCheckBox):
                parametri[chiave] = controllo.isChecked()
            elif isinstance(controllo, QSpinBox):
                parametri[chiave] = controllo.value()
        if "parentesi_negative" in parametri:
            parametri["segno_gruppo"] = -1 if parametri["parentesi_negative"] else 1
        return parametri

    # ------------------------------------------------------------------
    # Alias di compatibilità con la versione storica del dialogo.
    # Restano disponibili anche quando l'algoritmo selezionato è un altro:
    # i controlli dell'algoritmo predefinito vivono nella loro pagina.
    # ------------------------------------------------------------------
    def _controllo_predefinito(self, chiave: str) -> Any:
        return self._controlli_parametri.get(ALGORITMO_PREDEFINITO, {}).get(chiave)

    @property
    def spin_termini(self) -> Any:
        return self._controllo_predefinito("n_termini")

    @property
    def spin_prodotti(self) -> Any:
        return self._controllo_predefinito("n_prodotti")

    @property
    def spin_num_max(self) -> Any:
        return self._controllo_predefinito("num_max")

    @property
    def spin_max_den(self) -> Any:
        return self._controllo_predefinito("max_den")

    @property
    def spin_soglia_segno(self) -> Any:
        return self._controllo_predefinito("soglia_segno")

    @property
    def spin_tetto_prod(self) -> Any:
        return self._controllo_predefinito("tetto_num_prod")

    @property
    def spin_tetto_ult(self) -> Any:
        return self._controllo_predefinito("tetto_num_ult")

    @property
    def chk_parentesi(self) -> Any:
        return self._controllo_predefinito("racchiudi_parentesi")

    @property
    def chk_shuffle(self) -> Any:
        return self._controllo_predefinito("applica_shuffle")

    def _aggiorna_anteprima(self) -> None:
        if not hasattr(self, "vista_anteprima"):
            return
        specifica = self._algoritmo_corrente()
        try:
            parametri = self.parametri_correnti()
            obiettivo = self.valore_bersaglio
            if int(parametri.get("segno_gruppo", 1)) < 0:
                # Il gruppo esterno avrà segno meno: il contenuto deve valere
                # -obiettivo perché il totale resti invariato.
                obiettivo = -obiettivo
            vettore, messaggio = specifica.genera(
                obiettivo,
                self.tipo_numero,
                parametri,
            )
            self.vettore_anteprima = vettore
            self.ultimo_scarti = 0
            self.lbl_info.setText(messaggio)
            vista = specifica.anteprima(vettore, parametri)
            if int(parametri.get("segno_gruppo", 1)) < 0:
                vista = [_nodo_gruppo_sicuro(vista, segno=-1)]
            self.vista_anteprima.imposta_contenuto(
                _mostra_espressione_sicura(vista)
            )
        except Exception as exc:
            self.vettore_anteprima = []
            self.lbl_info.setText(f"Avviso: {exc}")
            self.vista_anteprima.imposta_contenuto(f"<p style='color:#a00;'>{exc}</p>")


# ---------------------------------------------------------------------------
# Pillola arrotondata SENZA bordo e CON colore diverso dallo sfondo, testo dentro
# ---------------------------------------------------------------------------
@dataclass
class _TokenRiga:
    """Token di una riga della lavagna: tipo, testo e nodo associato.

    ``parti`` descrive la resa compatta della pillola:
    ``("t", testo)`` normale, ``("e", testo)`` apice, ``("f", "num/den")``
    frazione verticale.
    """

    tipo: str
    testo: str = ""
    nodo: "NodoTermine | None" = None
    parti: list[tuple[str, str]] = field(default_factory=list)
    colore_selezione: "QColor | None" = None


class _PillolaNumeroItem(QGraphicsPathItem):
    def __init__(
        self,
        rect: QRectF,
        testo: str,
        font: QFont,
        colore_sfondo: QColor,
        colore_hover: QColor,
        colore_testo: QColor,
        nodo: NodoTermine,
        on_clic: Any,
        *,
        parti: list[tuple[str, str]] | None = None,
        colore_selezione: QColor | None = None,
    ) -> None:
        super().__init__()
        self.rect = rect
        self.testo = testo
        self.font = font
        self.colore_sfondo = colore_sfondo
        self.colore_hover = colore_hover
        self.colore_testo = colore_testo
        self.nodo = nodo
        self.on_clic = on_clic
        self.parti = list(parti or [("t", testo)])
        self.colore_selezione = colore_selezione
        self._hover = False

        raggio = min(rect.height() / 2.0, 9.0)
        path = QPainterPath()
        path.addRoundedRect(rect, raggio, raggio)
        self.setPath(path)

        self.setPen(QPen(Qt.NoPen))
        self.setBrush(QBrush(self.colore_sfondo))
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.PointingHandCursor)

    def _font_apice(self) -> QFont:
        font = QFont(self.font)
        font.setPointSizeF(max(6.0, self.font.pointSizeF() - 2.0))
        return font

    def _font_frazione(self) -> QFont:
        font = QFont(self.font)
        font.setPointSizeF(max(6.0, self.font.pointSizeF() - 2.5))
        return font

    def _pezzi(self) -> list[tuple[str, str, float]]:
        """Segmenti con la larghezza calcolata."""
        fm = QFontMetrics(self.font)
        fm_apice = QFontMetrics(self._font_apice())
        fm_frazione = QFontMetrics(self._font_frazione())
        pezzi: list[tuple[str, str, float]] = []
        for tipo, testo in self.parti:
            if tipo == "f" and "/" in testo:
                numeratore, denominatore = testo.split("/", 1)
                larghezza = max(
                    float(fm_frazione.horizontalAdvance(numeratore)),
                    float(fm_frazione.horizontalAdvance(denominatore)),
                ) + 6.0
            elif tipo == "e":
                larghezza = float(fm_apice.horizontalAdvance(testo)) + 1.0
            else:
                larghezza = float(fm.horizontalAdvance(testo))
            pezzi.append((tipo, testo, larghezza))
        return pezzi

    def _larghezza_parti(self) -> float:
        pezzi = self._pezzi()
        return sum(w for _t, _x, w in pezzi) + max(0, len(pezzi) - 1) * 1.0

    def paint(self, painter: QPainter, option: Any, widget: QWidget | None = None) -> None:
        painter.setRenderHint(QPainter.Antialiasing, True)
        riquadro = self.rect
        if self.colore_selezione is not None:
            # Secondo riquadro di selezione attorno alla pillola.
            esterno = QPainterPath()
            raggio_est = min(self.rect.height() / 2.0, 10.0)
            esterno.addRoundedRect(self.rect, raggio_est, raggio_est)
            painter.setPen(QPen(self.colore_selezione, 2.0))
            painter.setBrush(QBrush(self.colore_selezione.lighter(185)))
            painter.drawPath(esterno)
            riquadro = self.rect.adjusted(3.0, 3.0, -3.0, -3.0)

        percorso = QPainterPath()
        raggio = min(riquadro.height() / 2.0, 8.0)
        percorso.addRoundedRect(riquadro, raggio, raggio)
        painter.setPen(QPen(Qt.NoPen))
        painter.setBrush(
            QBrush(self.colore_hover if self._hover else self.colore_sfondo)
        )
        painter.drawPath(percorso)

        fm = QFontMetrics(self.font)
        pezzi = self._pezzi()
        larghezza = sum(w for _t, _x, w in pezzi) + max(0, len(pezzi) - 1) * 1.0
        x = riquadro.center().x() - larghezza / 2.0
        base_y = riquadro.center().y() + (fm.ascent() - fm.descent()) / 2.0

        painter.setPen(QPen(self.colore_testo))
        for tipo, testo, larghezza_pezzo in pezzi:
            if tipo == "e":
                painter.setFont(self._font_apice())
                painter.drawText(
                    QPointF(x, base_y - fm.ascent() * 0.45), testo
                )
            elif tipo == "f" and "/" in testo:
                numeratore, denominatore = testo.split("/", 1)
                font_frazione = self._font_frazione()
                fm_frazione = QFontMetrics(font_frazione)
                painter.setFont(font_frazione)
                centro = x + larghezza_pezzo / 2.0
                linea_y = riquadro.center().y()
                spazio = 1.0
                painter.drawText(
                    QPointF(
                        centro - fm_frazione.horizontalAdvance(numeratore) / 2.0,
                        linea_y - spazio - fm_frazione.descent(),
                    ),
                    numeratore,
                )
                painter.drawLine(
                    QPointF(x + 1.0, linea_y),
                    QPointF(x + larghezza_pezzo - 1.0, linea_y),
                )
                painter.drawText(
                    QPointF(
                        centro - fm_frazione.horizontalAdvance(denominatore) / 2.0,
                        linea_y + spazio + fm_frazione.ascent(),
                    ),
                    denominatore,
                )
            else:
                painter.setFont(self.font)
                painter.drawText(QPointF(x, base_y), testo)
            x += larghezza_pezzo + 1.0

    def hoverEnterEvent(self, event: Any) -> None:
        self._hover = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event: Any) -> None:
        self._hover = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event: Any) -> None:
        if event.button() == Qt.LeftButton and callable(self.on_clic):
            self.on_clic(self.nodo)
            event.accept()
            return
        super().mousePressEvent(event)


# ---------------------------------------------------------------------------
# Lavagna a riquadri colorati ravvicinati
# ---------------------------------------------------------------------------
class LavagnaAlberoWidget(QWidget):
    termine_cliccato = Signal(object)
    elimina_sottoalbero_richiesto = Signal(object)
    rigenera_sottoalbero_richiesto = Signal(object)
    # Alias storici deprecati: riguardano la PROFONDITÀ AST, non la DIFFICOLTA.
    elimina_livello_richiesto = elimina_sottoalbero_richiesto
    refresh_livello_richiesto = rigenera_sottoalbero_richiesto

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._lay_outer = QVBoxLayout(self)
        self._lay_outer.setContentsMargins(0, 0, 0, 0)
        self._lay_outer.setSpacing(0)

        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setStyleSheet("background:#ffffff; border:none;")
        self._lay_outer.addWidget(self._scroll)

        self._contenitore = QWidget()
        self._contenitore.setStyleSheet("background:#ffffff;")
        self._lay_righe = QVBoxLayout(self._contenitore)
        self._lay_righe.setContentsMargins(4, 3, 4, 3)
        self._lay_righe.setSpacing(2)
        self._lay_righe.setAlignment(Qt.AlignTop)
        self._lay_righe.addStretch()
        self._scroll.setWidget(self._contenitore)

    def _formatta_valore(self, val: Fraction) -> str:
        segno = "−" if val < 0 else ""
        assoluto = abs(val)
        if assoluto.denominator == 1:
            return segno + str(assoluto.numerator)
        return segno + f"{assoluto.numerator}/{assoluto.denominator}"

    def _formatta_nodo(self, nd: NodoTermine) -> str:
        """Testo della pillola ricavato dal nodo strutturale."""
        return self._formatta_elemento(nd.nodo_base)

    def _formatta_elemento(self, el: Any) -> str:
        """Formattazione ricorsiva e compatta di un nodo del modello metodi."""
        if not isinstance(el, dict):
            return normalizza_con_cdot(str(el))
        tipo = el.get("tipo")
        if tipo == "numero":
            valore = el.get("valore", 0)
            return self._formatta_valore(
                valore if isinstance(valore, Fraction) else Fraction(int(valore))
            )
        if tipo == "frac":
            return self._formatta_valore(
                Fraction(
                    int(el.get("segno", 1)) * int(el.get("n", 0)),
                    int(el.get("d", 1)),
                )
            )
        if tipo == "monomio":
            coefficiente = Fraction(el.get("coefficiente", 0))
            parti = el.get("parti")
            if not parti:
                grado = int(el.get("grado", 0))
                parti = {el.get("variabile", "x"): grado} if grado else {}
            letterale = "".join(
                str(lettera) if int(esp) == 1 else f"{lettera}^{int(esp)}"
                for lettera, esp in sorted(dict(parti).items())
                if int(esp)
            )
            segno = "−" if coefficiente < 0 else ""
            assoluto = abs(coefficiente)
            if letterale and assoluto == 1:
                corpo = letterale
            elif letterale:
                corpo = self._formatta_valore(assoluto) + letterale
            else:
                corpo = self._formatta_valore(assoluto)
            return segno + corpo
        if tipo == "potenza":
            base = el.get("base", {})
            testo_base = self._formatta_elemento(base)
            atomica = base.get("tipo") == "gruppo" or (
                base.get("tipo") == "numero"
                and _valore_da_nodo_o_fraction(base) >= 0
            )
            if not atomica:
                testo_base = f"({testo_base})"
            return f"{testo_base}^{int(el.get('esponente', 1))}"
        if tipo == "segnato":
            segno = "−" if int(el.get("segno", 1)) < 0 else "+"
            interno = self._formatta_elemento(el.get("elemento", {}))
            if interno.startswith(("+", "−", "-")):
                interno = f"({interno})"
            return f"{segno}{interno}"
        if tipo == "divisione":
            return (
                f"({self._formatta_elemento(el.get('dividendo', {}))}"
                f" ÷ {self._formatta_elemento(el.get('divisore', {}))})"
            )
        if tipo == "prodotto":
            return "·".join(
                self._formatta_elemento(f) for f in el.get("fattori", [])
            )
        if tipo == "gruppo":
            segno = "−" if int(el.get("segno", 1)) < 0 else ""
            interno = " + ".join(
                self._formatta_elemento(f) for f in el.get("elementi", [])
            )
            return f"{segno}({interno})"
        return self._formatta_valore(_valore_da_nodo_o_fraction(el))

    def _tokenizza_vettore(
        self,
        nodi: list[NodoTermine],
        *,
        inline: bool = False,
        separatore: str = "+",
    ) -> list[_TokenRiga]:
        """Trasforma una riga in pillole e operatori, senza calcolare i prodotti."""
        token: list[_TokenRiga] = []
        for idx, nd in enumerate(nodi):
            if idx > 0:
                # L'operatore va sempre mostrato tra due termini: '+' per la
                # somma, '×' o '÷' per le righe annidate delle operazioni.
                token.append(_TokenRiga("op", separatore))
            token.extend(self._tokenizza_nodo(nd, inline=inline))
        return token

    def _tokenizza_gruppo(self, nodi: list[NodoTermine]) -> list[_TokenRiga]:
        return [
            _TokenRiga("paren", "("),
            *self._tokenizza_vettore(nodi, inline=True),
            _TokenRiga("paren", ")"),
        ]

    def _parti_el(self, el: dict) -> list[tuple[str, str]]:
        """Segmenti compatti: testo normale, apici e frazioni verticali."""
        if not isinstance(el, dict):
            return [("t", str(el))]
        tipo = el.get("tipo")
        if tipo == "numero":
            valore = Fraction(el.get("valore", 0))
            segno = [("t", "−")] if valore < 0 else []
            assoluto = abs(valore)
            corpo = (
                [("f", f"{assoluto.numerator}/{assoluto.denominator}")]
                if assoluto.denominator > 1
                else [("t", str(assoluto.numerator))]
            )
            return segno + corpo
        if tipo == "frac":
            segno = [("t", "−")] if int(el.get("segno", 1)) < 0 else []
            return segno + [("f", f"{int(el.get('n', 0))}/{int(el.get('d', 1))}")]
        if tipo == "monomio":
            coefficiente = Fraction(el.get("coefficiente", 0))
            segno = [("t", "−")] if coefficiente < 0 else []
            assoluto = abs(coefficiente)
            lettere = el.get("parti")
            if not lettere:
                grado = int(el.get("grado", 0))
                lettere = {el.get("variabile", "x"): grado} if grado else {}
            corpo: list[tuple[str, str]] = []
            if assoluto.denominator > 1:
                corpo.append(("f", f"{assoluto.numerator}/{assoluto.denominator}"))
            elif assoluto != 1 or not lettere:
                corpo.append(("t", str(assoluto.numerator)))
            for lettera, esponente in sorted(dict(lettere).items()):
                if int(esponente) <= 0:
                    continue
                corpo.append(("t", str(lettera)))
                if int(esponente) != 1:
                    corpo.append(("e", str(int(esponente))))
            return segno + (corpo or [("t", "0")])
        if tipo == "potenza":
            base = el.get("base", {})
            parti = self._parti_el(base)
            esponente = str(int(el.get("esponente", 1)))
            semplice = (
                base.get("tipo") == "numero"
                and Fraction(base.get("valore", 0)) > 0
            )
            if semplice:
                return parti + [("e", esponente)]
            return [("t", "(")] + parti + [("t", ")"), ("e", esponente)]
        if tipo == "segnato":
            segno = "−" if int(el.get("segno", 1)) < 0 else ""
            return ([("t", segno)] if segno else []) + self._parti_el(
                el.get("elemento", {})
            )
        return [("t", self._formatta_elemento(el))]

    def _token_numerico(self, nd: NodoTermine) -> _TokenRiga:
        """Pillola compatta del nodo: frazioni verticali e apici senza segni."""
        colore = (nd.parametri or {}).get("colore_selezione")
        return _TokenRiga(
            "pill",
            testo=self._formatta_nodo(nd),
            nodo=nd,
            parti=self._parti_el(nd.nodo_base),
            colore_selezione=QColor(colore) if colore else None,
        )

    def _tokenizza_elemento(self, nd: NodoTermine) -> list[_TokenRiga]:
        """Token di un nodo elementare: una sola pillola testuale."""
        return [self._token_numerico(nd)]

    def _tokenizza_nodo(
        self,
        nd: NodoTermine,
        *,
        inline: bool = False,
    ) -> list[_TokenRiga]:
        base = nd.nodo_base if isinstance(nd.nodo_base, dict) else {}
        if base.get("tipo") == "gruppo" and (nd.parametri or {}).get(
            "mostra_elementi"
        ):
            return self._tokenizza_operando_divisione(nd)
        if (nd.parametri or {}).get("mostra_annidata"):
            # L'operazione è mostrata come singola pillola: la sua struttura
            # compare nella riga annidata dedicata.
            return [self._token_numerico(nd)]
        if base.get("tipo") == "prodotto":
            token: list[_TokenRiga] = []
            for idx, fattore in enumerate(nd.assicura_fattori()):
                if idx > 0:
                    token.append(_TokenRiga("op", "×"))
                token.extend(self._tokenizza_fattore(fattore))
            return token or [self._token_numerico(nd)]
        if base.get("tipo") == "divisione":
            operandi = nd.assicura_operandi()
            if len(operandi) == 2:
                token = self._tokenizza_operando_divisione(operandi[0])
                token.append(_TokenRiga("op", "÷"))
                token.extend(self._tokenizza_operando_divisione(operandi[1]))
                return token
        if base.get("tipo") in ("potenza", "segnato"):
            return self._tokenizza_elemento(nd)
        # ``inline`` resta nella firma per compatibilità, ma l'espansione non
        # viene mai resa dentro la riga genitore: ogni espansione è una
        # sotto-riga separata (PROFONDITÀ AST).
        return [self._token_numerico(nd)]

    def _tokenizza_operando_divisione(self, nd: NodoTermine) -> list[_TokenRiga]:
        """Operando di divisione: gruppo espanso in una pillola per monomio.

        È obbligatorio per il divisore: ``a ÷ (b ÷ c)`` non può diventare
        ``a ÷ b ÷ c``. Per uniformità si raggruppa anche il dividendo composto.
        """
        base = nd.nodo_base if isinstance(nd.nodo_base, dict) else {}
        if base.get("tipo") == "gruppo":
            elementi = nd.assicura_operandi()
            if elementi:
                token: list[_TokenRiga] = [_TokenRiga("paren", "(")]
                if int(base.get("segno", 1)) < 0:
                    token.append(_TokenRiga("op", "−"))
                for idx, elemento in enumerate(elementi):
                    if idx > 0:
                        token.append(_TokenRiga("op", "+"))
                    token.extend(self._tokenizza_nodo(elemento, inline=True))
                token.append(_TokenRiga("paren", ")"))
                return token
        composto = (
            bool(nd.espansione)
            or base.get("tipo") in ("prodotto", "divisione", "gruppo", "polinomio")
            or len(nd.fattori) > 1
            or len(nd.operandi) > 0
        )
        token = self._tokenizza_nodo(nd, inline=True)
        if composto:
            return [_TokenRiga("paren", "("), *token, _TokenRiga("paren", ")")]
        return token

    def _tokenizza_fattore(self, fattore: NodoTermine) -> list[_TokenRiga]:
        base = fattore.nodo_base if isinstance(fattore.nodo_base, dict) else {}
        if base.get("tipo") == "gruppo" and (fattore.parametri or {}).get(
            "mostra_elementi"
        ):
            elementi = fattore.assicura_operandi()
            if elementi:
                token: list[_TokenRiga] = [_TokenRiga("paren", "(")]
                if int(base.get("segno", 1)) < 0:
                    token.append(_TokenRiga("op", "−"))
                for idx, elemento in enumerate(elementi):
                    if idx > 0:
                        token.append(_TokenRiga("op", "+"))
                    token.extend(self._tokenizza_nodo(elemento, inline=True))
                token.append(_TokenRiga("paren", ")"))
                return token
        if base.get("tipo") == "prodotto":
            token: list[_TokenRiga] = [_TokenRiga("paren", "(")]
            for idx, sotto in enumerate(fattore.assicura_fattori()):
                if idx > 0:
                    token.append(_TokenRiga("op", "×"))
                token.extend(self._tokenizza_fattore(sotto))
            token.append(_TokenRiga("paren", ")"))
            return token
        if base.get("tipo") == "divisione":
            return [
                _TokenRiga("paren", "("),
                *self._tokenizza_nodo(fattore, inline=True),
                _TokenRiga("paren", ")"),
            ]
        # Anche un fattore espanso continua a mostrare il proprio token
        # originario: la sub-espressione compare nella riga figlia dedicata.
        return self._tokenizza_elemento(fattore)

    def _larghezza_token(self, token: _TokenRiga, fm: QFontMetrics) -> float:
        if token.tipo == "pill":
            if not token.parti:
                return max(44.0, float(fm.horizontalAdvance(token.testo)) + 22.0)
            larghezza = 0.0
            for tipo, testo in token.parti:
                if tipo == "f" and "/" in testo:
                    numeratore, denominatore = testo.split("/", 1)
                    larghezza += max(
                        float(fm.horizontalAdvance(numeratore)),
                        float(fm.horizontalAdvance(denominatore)),
                    ) + 6.0
                elif tipo == "e":
                    larghezza += float(fm.horizontalAdvance(testo)) * 0.7 + 1.0
                else:
                    larghezza += float(fm.horizontalAdvance(testo))
            return max(44.0, larghezza + 26.0)
        if token.tipo == "gap":
            return 7.0
        base = float(fm.horizontalAdvance(token.testo))
        if token.tipo == "paren":
            return max(8.0, base + 5.0)
        return max(12.0, base + 9.0)

    def _costruisci_riga_pills(
        self,
        *,
        nodo_controllo: NodoTermine,
        nodi_riga: list[NodoTermine],
        etichetta: str,
        profondita: int,
        stile_riquadro: dict[str, Any] | None = None,
        separatore: str = "+",
        mostra_controlli: bool = True,
    ) -> QWidget:
        riga_w = QWidget()
        riga_w.setStyleSheet("background:#ffffff;")
        riga_w.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        lay = QHBoxLayout(riga_w)
        lay.setContentsMargins(profondita * 12, 0, 2, 0)
        lay.setSpacing(4)

        if mostra_controlli:
            btn_del = QPushButton("Elimina")
            btn_del.setFixedHeight(22)
            btn_del.setToolTip("Cancella questo nodo e tutti i sottoalberi sottostanti")
            btn_del.setStyleSheet(
                "background:#dc2626; color:#ffffff; border:1px solid #991b1b; "
                "border-radius:6px; font-weight:bold; font-size:10px; padding:0 6px;"
            )
            btn_del.clicked.connect(lambda _c=False, nd=nodo_controllo: self.elimina_sottoalbero_richiesto.emit(nd))
            lay.addWidget(btn_del)

            btn_ref = QPushButton("Rigenera")
            btn_ref.setFixedHeight(22)
            btn_ref.setToolTip("Rigenera i numeri a caso di questo nodo e aggiorna i sottoalberi sottostanti")
            btn_ref.setStyleSheet(
                "background:#2563eb; color:#ffffff; border:1px solid #1e40af; "
                "border-radius:6px; font-weight:bold; font-size:10px; padding:0 6px;"
            )
            btn_ref.clicked.connect(lambda _c=False, nd=nodo_controllo: self.rigenera_sottoalbero_richiesto.emit(nd))
            lay.addWidget(btn_ref)

        lbl = QLabel(normalizza_con_cdot(etichetta))
        lbl.setFixedHeight(20)
        lbl.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        lbl.setStyleSheet("color:#222222; font-weight:bold;")
        lay.addWidget(lbl)

        font_nodo = QFont("DejaVu Sans", 10, QFont.DemiBold)
        fm = QFontMetrics(font_nodo)

        token = self._tokenizza_vettore(nodi_riga, separatore=separatore)
        larghezze = [self._larghezza_token(t, fm) for t in token]
        gap = 2.0
        larghezza_contenuto = sum(larghezze) + gap * max(0, len(larghezze) - 1)

        ha_box = stile_riquadro is not None
        pad_x = 8.0 if ha_box else 0.0
        pad_y = 3.0 if ha_box else 0.0
        # Altezza pensata per contenere frazioni verticali e apici.
        altezza_pillola = 30.0
        alt_vista = int(altezza_pillola + pad_y * 2.0 + 4.0)
        larg_vista = int(max(110.0, larghezza_contenuto + pad_x * 2.0 + 10.0))

        # Altezza fissa: il layout verticale non deve allungare le righe né
        # spingere l'espressione completa fuori dalla vista.
        riga_w.setFixedHeight(alt_vista + 2)

        scene = QGraphicsScene(riga_w)
        scene.setBackgroundBrush(QBrush(QColor("#ffffff")))
        view = QGraphicsView(scene, riga_w)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        view.setFrameShape(QGraphicsView.NoFrame)
        view.setStyleSheet("background:#ffffff; border:none;")
        view.setRenderHint(QPainter.Antialiasing, True)
        view.setFixedSize(larg_vista, alt_vista)

        if ha_box and stile_riquadro is not None:
            box_rect = QRectF(1.0, 1.0, larg_vista - 4.0, alt_vista - 3.0)
            box_path = QPainterPath()
            box_path.addRoundedRect(box_rect, 10.0, 10.0)
            box_item = QGraphicsPathItem(box_path)
            box_item.setBrush(QBrush(stile_riquadro["box_bg"]))
            box_item.setPen(QPen(stile_riquadro["box_border"], 1.4))
            box_item.setZValue(0)
            scene.addItem(box_item)

        x_pos = 4.0 + pad_x
        y_pill = 1.0 + pad_y
        y_testo = y_pill + max(0.0, (altezza_pillola - float(fm.height())) / 2.0)

        for t, w in zip(token, larghezze):
            if t.tipo == "pill" and t.nodo is not None:
                nd = t.nodo
                if nd.eliminato:
                    c_bg, c_hov, c_fg = (
                        QColor("#fee2e2"),
                        QColor("#fecaca"),
                        QColor("#991b1b"),
                    )
                elif nd.indice_colore >= 0:
                    st = PALETTE_SELEZIONE[nd.indice_colore % len(PALETTE_SELEZIONE)]
                    c_bg, c_hov, c_fg = st["pill_bg"], st["pill_hov"], st["pill_fg"]
                else:
                    c_bg, c_hov, c_fg = (
                        COLORE_NON_SELEZIONATO_BG,
                        COLORE_NON_SELEZIONATO_HOV,
                        COLORE_NON_SELEZIONATO_FG,
                    )

                rect = QRectF(x_pos, y_pill, w, altezza_pillola)
                pillola = _PillolaNumeroItem(
                    rect=rect,
                    testo=t.testo,
                    font=font_nodo,
                    colore_sfondo=c_bg,
                    colore_hover=c_hov,
                    colore_testo=c_fg,
                    nodo=nd,
                    on_clic=self.termine_cliccato.emit,
                    parti=t.parti,
                    colore_selezione=t.colore_selezione,
                )
                pillola.setZValue(2)
                pillola.setToolTip(
                    "Termine eliminato — clicca per ripristinarlo"
                    if nd.eliminato
                    else f"Valore: {t.testo} — clicca per selezionare colore e generare la sotto-espressione"
                )
                scene.addItem(pillola)
            elif t.tipo in ("op", "paren") and t.testo:
                item = QGraphicsSimpleTextItem(t.testo)
                item.setFont(font_nodo)
                item.setBrush(QBrush(QColor("#333333")))
                item.setAcceptedMouseButtons(Qt.NoButton)
                item.setZValue(1)
                item.setPos(
                    x_pos
                    + max(0.0, (w - float(fm.horizontalAdvance(t.testo))) / 2.0),
                    y_testo,
                )
                scene.addItem(item)
            x_pos += w + gap

        scene.setSceneRect(0.0, 0.0, float(larg_vista), float(alt_vista))
        lay.addWidget(view)
        lay.addStretch()
        return riga_w

    def _pulisci_righe(self) -> None:
        while self._lay_righe.count() > 1:
            item = self._lay_righe.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def disegna_vettore(
        self,
        nodi: list[NodoTermine],
        *,
        etichetta: str = "",
        operazioni: list[tuple] | None = None,
    ) -> None:
        """Disegna un vettore come riga di pillole e, sotto, le operazioni annidate.

        ``operazioni`` è una lista di ``(nodo, separatore, titolo)``: il nodo
        contiene la struttura (fattori o operandi) e viene mostrato su un
        livello GUI superiore, senza far parte del vettore reale.
        """
        self._pulisci_righe()
        if not nodi:
            return
        riga_w = self._costruisci_riga_pills(
            nodo_controllo=nodi[0],
            nodi_riga=nodi,
            etichetta=etichetta,
            profondita=0,
            stile_riquadro=None,
        )
        self._lay_righe.insertWidget(self._lay_righe.count() - 1, riga_w)

        for voce in operazioni or []:
            nodo, separatore, titolo = voce[0], voce[1], voce[2]
            on_elimina = voce[3] if len(voce) > 3 else None
            base = nodo.nodo_base if isinstance(nodo.nodo_base, dict) else {}
            if base.get("tipo") == "prodotto":
                componenti = nodo.assicura_fattori()
            elif base.get("tipo") == "divisione":
                componenti = nodo.assicura_operandi()
            else:
                continue
            if not componenti:
                continue
            riga_op = self._costruisci_riga_pills(
                nodo_controllo=nodo,
                nodi_riga=componenti,
                etichetta=titolo,
                profondita=1,
                stile_riquadro=None,
                separatore=separatore,
                mostra_controlli=False,
            )
            if callable(on_elimina):
                pulsante = QPushButton("Elimina passaggio")
                pulsante.setFixedHeight(22)
                pulsante.setStyleSheet(
                    "background:#fef2f2; color:#991b1b; border:1px solid #fca5a5; "
                    "border-radius:6px; font-weight:bold; font-size:10px; padding:0 6px;"
                )
                pulsante.clicked.connect(
                    lambda _c=False, nd=nodo: on_elimina(nd)
                )
                layout_riga = riga_op.layout()
                if layout_riga is not None:
                    layout_riga.insertWidget(0, pulsante)
            self._lay_righe.insertWidget(self._lay_righe.count() - 1, riga_op)

    def disegna_albero(self, radice: NodoTermine | None) -> None:
        self._pulisci_righe()

        if radice is None:
            return

        def _aggiungi_sottoalbero(
            nodo_ctrl: NodoTermine,
            nodi_riga: list[NodoTermine],
            titolo: str,
            profondita: int,
            stile_riquadro: dict[str, Any] | None,
        ) -> None:
            riga_w = self._costruisci_riga_pills(
                nodo_controllo=nodo_ctrl,
                nodi_riga=nodi_riga,
                etichetta=titolo,
                profondita=profondita,
                stile_riquadro=stile_riquadro,
            )
            self._lay_righe.insertWidget(self._lay_righe.count() - 1, riga_w)

            def _nodi_token_visibili(nd: NodoTermine):
                """Nodi realmente resi come token: il nodo, i suoi fattori e operandi."""
                yield nd
                for fattore in nd.fattori:
                    yield from _nodi_token_visibili(fattore)
                for operando in nd.operandi:
                    yield from _nodi_token_visibili(operando)

            for nd in nodi_riga:
                for visibile in _nodi_token_visibili(nd):
                    if not visibile.espansione:
                        continue
                    st_figlio = (
                        PALETTE_SELEZIONE[
                            visibile.indice_colore % len(PALETTE_SELEZIONE)
                        ]
                        if visibile.indice_colore >= 0
                        else None
                    )
                    _aggiungi_sottoalbero(
                        nodo_ctrl=visibile,
                        nodi_riga=visibile.espansione,
                        titolo=(
                            ("− " if int(visibile.parametri.get("segno_gruppo", 1)) < 0 else "")
                            + f"Prof. AST {visibile.profondita + 1}:"
                        ),
                        profondita=profondita + 1,
                        stile_riquadro=st_figlio,
                    )

        _aggiungi_sottoalbero(
            nodo_ctrl=radice,
            nodi_riga=[radice],
            titolo="Prof. AST 1:",
            profondita=0,
            stile_riquadro=None,
        )


# ---------------------------------------------------------------------------
# Vista 2: Soluzioni con passaggi visibili (HTML), '+' e 'Svolgi tutto'
# ---------------------------------------------------------------------------
class PannelloSoluzioniWidget(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.vettori_passaggi: list[list[dict]] = []
        self.risultato_finale: Any = Fraction(0)
        self.modalita_algebra = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(5)

        box_top = QGroupBox("Espressione iniziale")
        lay_top = QVBoxLayout(box_top)
        lay_top.setContentsMargins(6, 4, 6, 4)
        self.vista_espressione = VistaFormulaHtml(min_h=56, max_h=78, font_size=18, parent=self)
        lay_top.addWidget(self.vista_espressione)
        layout.addWidget(box_top)

        barra_alg = QHBoxLayout()
        self.combo_algoritmo = QComboBox()
        self.combo_algoritmo.addItems([
            "PRIORITÀ ALGEBRICA (svolgimento_per_priorita)",
            "Passo singolo (svolgimento_passo_passo)",
            "PROFONDITÀ AST (svolgimento_gerarchico_ast)",
        ])
        self.btn_piu = QPushButton("+ Aggiungi passaggio")
        self.btn_piu.clicked.connect(self._aggiungi_passaggio)

        self.btn_svolgi_tutto = QPushButton("Svolgi tutto")
        self.btn_svolgi_tutto.clicked.connect(self._svolgi_tutto)

        self.btn_reset = QPushButton("Azzera passaggi")
        self.btn_reset.clicked.connect(self._azzera_passaggi)

        barra_alg.addWidget(self.combo_algoritmo)
        barra_alg.addWidget(self.btn_piu)
        barra_alg.addWidget(self.btn_svolgi_tutto)
        barra_alg.addWidget(self.btn_reset)
        layout.addLayout(barra_alg)

        box_passaggi = QGroupBox("Passaggi di svolgimento")
        lay_passaggi = QVBoxLayout(box_passaggi)
        lay_passaggi.setContentsMargins(4, 4, 4, 4)

        self._scroll_passaggi = QScrollArea(self)
        self._scroll_passaggi.setWidgetResizable(True)
        self._scroll_passaggi.setStyleSheet("background:#ffffff; border:1px solid #d0d7de;")
        lay_passaggi.addWidget(self._scroll_passaggi)

        self._cont_passaggi = QWidget()
        self._cont_passaggi.setStyleSheet("background:#ffffff;")
        self._lay_passaggi = QVBoxLayout(self._cont_passaggi)
        self._lay_passaggi.setContentsMargins(6, 6, 6, 6)
        self._lay_passaggi.setSpacing(6)
        self._lay_passaggi.addStretch()
        self._scroll_passaggi.setWidget(self._cont_passaggi)

        layout.addWidget(box_passaggi, stretch=3)

        box_res = QGroupBox("Risultato finale")
        lay_res = QVBoxLayout(box_res)
        lay_res.setContentsMargins(6, 4, 6, 4)
        self.vista_risultato = VistaFormulaHtml(min_h=52, max_h=72, font_size=18, parent=self)
        lay_res.addWidget(self.vista_risultato)
        layout.addWidget(box_res)

    # "livelli" è la chiave storica .vlib della PRIORITÀ ALGEBRICA.
    MODALITA_ALGORITMI = ("livelli", "passo", "gerarchico_ast")

    @property
    def livelli_vettori(self) -> list[list[dict]]:
        """Alias storico deprecato di ``vettori_passaggi``."""
        return self.vettori_passaggi

    @livelli_vettori.setter
    def livelli_vettori(self, valore: list[list[dict]]) -> None:
        self.vettori_passaggi = valore

    def modalita_attiva(self) -> str:
        """Restituisce la modalità di svolgimento selezionata nel pannello."""
        idx = self.combo_algoritmo.currentIndex()
        if 0 <= idx < len(self.MODALITA_ALGORITMI):
            return self.MODALITA_ALGORITMI[idx]
        return "gerarchico_ast"

    def imposta_modalita_attiva(self, modalita: str) -> None:
        """Seleziona la modalità di svolgimento indicata, se disponibile."""
        modalita = str(modalita or "").strip().lower()
        if modalita in self.MODALITA_ALGORITMI:
            self.combo_algoritmo.setCurrentIndex(self.MODALITA_ALGORITMI.index(modalita))

    def _e_ridotto_finale(self, vec: list[dict]) -> bool:
        if self.modalita_algebra:
            if not vec:
                return True
            if callable(_lib_passo_algebrica):
                _nuovo, cambiato = _lib_passo_algebrica(vec, tutte=False)
                return not cambiato
            return True
        if len(vec) != 1:
            return False
        el = vec[0]
        if el.get("barrato"):
            return False
        tipo = el.get("tipo")
        if tipo == "numero":
            return True
        if tipo == "frac":
            d = int(el.get("d", 1))
            n = abs(int(el.get("n", 0)))
            return d > 1 and math.gcd(n, d) == 1
        return False

    def carica_espressione(self, vettore: list[dict]) -> None:
        self.modalita_algebra = False
        self.vettori_passaggi = [vettore] if vettore else []
        self.risultato_finale = _calcola_totale_sicuro(vettore) if vettore else Fraction(0)
        self.vista_espressione.imposta_contenuto(_mostra_espressione_sicura(vettore) if vettore else "")
        self.vista_risultato.imposta_contenuto("")
        self._ricostruisci_vista_passaggi()

    def carica_espressione_algebrica(self, vettore: list[dict]) -> None:
        """Carica un'espressione algebrica e ne prepara lo svolgimento a passi."""
        self.modalita_algebra = True
        self.vettori_passaggi = [vettore] if vettore else []
        self.risultato_finale = (
            _lib_risolvi_algebrica(vettore, tutte=False)
            if vettore and callable(_lib_risolvi_algebrica)
            else []
        )
        self.vista_espressione.imposta_contenuto(
            _mostra_espressione_sicura(vettore) if vettore else ""
        )
        self.vista_risultato.imposta_contenuto("")
        self._ricostruisci_vista_passaggi()

    def _azzera_passaggi(self) -> None:
        if self.vettori_passaggi:
            self.vettori_passaggi = [self.vettori_passaggi[0]]
            self.vista_risultato.imposta_contenuto("")
            self._ricostruisci_vista_passaggi()

    def _ricostruisci_vista_passaggi(self) -> None:
        while self._lay_passaggi.count() > 1:
            item = self._lay_passaggi.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for idx, vec in enumerate(self.vettori_passaggi):
            riga_w = QWidget()
            riga_w.setStyleSheet("background:#f8fafc; border:1px solid #e2e8f0; border-radius:6px;")
            lay = QHBoxLayout(riga_w)
            lay.setContentsMargins(8, 4, 8, 4)
            lay.setSpacing(8)

            lbl = QLabel(f"Passaggio {idx}:")
            lbl.setFixedWidth(100)
            lbl.setStyleSheet("font-weight:bold; color:#1e293b; border:none; background:transparent;")
            lay.addWidget(lbl)

            vista = VistaFormulaHtml(min_h=48, max_h=66, font_size=17, parent=riga_w)
            vista.imposta_contenuto(_mostra_espressione_sicura(vec))
            lay.addWidget(vista, stretch=1)

            self._lay_passaggi.insertWidget(self._lay_passaggi.count() - 1, riga_w)

        if self.modalita_algebra:
            self.vista_risultato.imposta_contenuto(
                _mostra_espressione_sicura(
                    self.risultato_finale
                    or [{"tipo": "numero", "valore": 0}]
                )
            )
        elif self.vettori_passaggi and self._e_ridotto_finale(self.vettori_passaggi[-1]):
            self.vista_risultato.imposta_contenuto(
                _mat_sicuro(_riga_sicura(_mn_sicuro(self.risultato_finale)))
            )

    def _aggiungi_passaggio(self) -> None:
        if not self.vettori_passaggi:
            return
        corrente = self.vettori_passaggi[-1]
        if self.modalita_algebra:
            if self._e_ridotto_finale(corrente):
                return
            indice_algoritmo = self.combo_algoritmo.currentIndex()
            nuovo, _cambiato = _lib_passo_algebrica(
                corrente, tutte=(indice_algoritmo == 0)
            )
            if not nuovo or nuovo == corrente:
                nuovo = _lib_risolvi_algebrica(corrente, tutte=False)
            self.vettori_passaggi.append(nuovo)
            self._ricostruisci_vista_passaggi()
            return
        if self._e_ridotto_finale(corrente):
            self.vista_risultato.imposta_contenuto(
                _mat_sicuro(_riga_sicura(_mn_sicuro(self.risultato_finale)))
            )
            return

        indice_algoritmo = self.combo_algoritmo.currentIndex()
        nuovo = _esegui_passo_sicuro(
            corrente,
            per_priorita=indice_algoritmo == 0,
            gerarchico=indice_algoritmo == 2,
        )
        if not nuovo or nuovo == corrente:
            nuovo = [_nodo_da_fraction(self.risultato_finale)]
        self.vettori_passaggi.append(nuovo)
        self._ricostruisci_vista_passaggi()

    def _svolgi_tutto(self) -> None:
        if not self.vettori_passaggi:
            return
        indice_algoritmo = self.combo_algoritmo.currentIndex()
        if self.modalita_algebra:
            for _ in range(80):
                if self._e_ridotto_finale(self.vettori_passaggi[-1]):
                    break
                corrente = self.vettori_passaggi[-1]
                nuovo, _cambiato = _lib_passo_algebrica(
                    corrente, tutte=(indice_algoritmo == 0)
                )
                if not nuovo or nuovo == corrente:
                    break
                self.vettori_passaggi.append(nuovo)
            self._ricostruisci_vista_passaggi()
            return
        for _ in range(80):
            if self._e_ridotto_finale(self.vettori_passaggi[-1]):
                break
            corrente = self.vettori_passaggi[-1]
            nuovo = _esegui_passo_sicuro(
                corrente,
                per_priorita=indice_algoritmo == 0,
                gerarchico=indice_algoritmo == 2,
            )
            if not nuovo or nuovo == corrente:
                self.vettori_passaggi.append([_nodo_da_fraction(self.risultato_finale)])
                break
            self.vettori_passaggi.append(nuovo)
        self._ricostruisci_vista_passaggi()


# ---------------------------------------------------------------------------
# Vista 3: Librerie (.vlib) con generazione RANDOM + svolgimento completo
# ---------------------------------------------------------------------------
def _conta_termini_nodo(nd: NodoTermine) -> int:
    """Conta il numero di termini "pillola" visibili nell'albero NodoTermine.
    Cammina i figli additivi (somma) e i fattori di prodotto."""
    if nd is None:
        return 0
    # Se è una somma espansa, conta ricorsivamente i sotto-nodi
    if nd.espansione:
        return sum(_conta_termini_nodo(figlio) for figlio in nd.espansione)
    # Se è un prodotto, conta i fattori ricorsivamente
    base = nd.nodo_base if isinstance(nd.nodo_base, dict) else {}
    if base.get("tipo") == "prodotto":
        total = 0
        fattori = list(nd.fattori) if nd.fattori else nd.assicura_fattori()
        for f in fattori:
            total += _conta_termini_nodo(f)
        return total or 1  # almeno un fattore
    total = 0
    for figlio in nd.figli:
        total += _conta_termini_nodo(figlio)
    return total if total > 0 else 1


def _conta_prodotti_nodo(nd: NodoTermine | None) -> int:
    """Conta i nodi prodotto presenti nell'albero ``NodoTermine``."""
    if nd is None:
        return 0
    if nd.espansione:
        return sum(_conta_prodotti_nodo(figlio) for figlio in nd.espansione)
    base = nd.nodo_base if isinstance(nd.nodo_base, dict) else {}
    if base.get("tipo") == "prodotto":
        fattori = list(nd.fattori) if nd.fattori else nd.assicura_fattori()
        return 1 + sum(_conta_prodotti_nodo(f) for f in fattori)
    return 0

# Dichiarazioni METODI ESTERNI richieste dal codice generato per gli esercizi.
# Vengono integrate nell'intestazione della libreria di destinazione quando
# si aggiunge un esercizio a un file .vlib esistente.
# ``svolgimento_stesso_livello`` è l'alias storico della PRIORITÀ ALGEBRICA:
# resta dichiarato per le .vlib esistenti, non per codice nuovo.
DICHIARAZIONI_METODI_ESERCIZIO = (
    "METODO genera_espressione DA metodi.generazione\n",
    "METODO genera_espressione_da_struttura DA metodi.generazione\n",
    "METODO genera_annidata DA metodi.generazione\n",
    "METODO shuffle_espressione DA metodi.generazione\n",
    "METODO calcolo_totale DA metodi.calcoli\n",
    "METODO svolgimento_passo_passo DA metodi.svolgimento\n",
    "METODO svolgimento_stesso_livello DA metodi.svolgimento\n",
    "METODO solutore_svolgimento DA metodi.svolgimento\n",
    "METODO mostra_espressione DA metodi.visualizzazione\n",
    "METODO mat DA metodi.visualizzazione\n",
    "METODO riga DA metodi.visualizzazione\n",
    "METODO mn DA metodi.visualizzazione\n",
)

class PannelloLibrerieVlibWidget(QWidget):
    MAX_DEN_PREDEFINITO = 40

    def __init__(
        self,
        cartella_librerie: Path,
        parent: QWidget | None = None,
        studio_radice: NodoTermine | None = None,
        pannello_soluzioni: PannelloSoluzioniWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.cartella_librerie = cartella_librerie
        self.esercizi_memoria: list[EsercizioRandomVlib] = []
        self.tipo_corrente: str = "frazioni"
        self._studio_radice = studio_radice
        self._pannello_soluzioni = pannello_soluzioni

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        self._costruisci_gui(layout)

        self.setMinimumHeight(0)
        politica = self.sizePolicy()
        politica.setVerticalPolicy(QSizePolicy.Minimum)
        self.setSizePolicy(politica)

        self._ricarica_librerie_esistenti()
        self._aggiorna_stato_controlli()

    def set_pannello_soluzioni(self, pannello: PannelloSoluzioniWidget | None) -> None:
        """Collega il pannello Soluzioni da cui ereditare la modalità di svolgimento."""
        self._pannello_soluzioni = pannello

    @property
    def combo_livello_es(self) -> QComboBox:
        """Alias storico deprecato di ``combo_difficolta_es``."""
        return self.combo_difficolta_es

    @property
    def combo_modalita_sol(self) -> QComboBox:
        """Alias di compatibilità: la modalità vive nel pannello Soluzioni."""
        if self._pannello_soluzioni is not None:
            return self._pannello_soluzioni.combo_algoritmo
        return self._combo_modalita_compat

    def _modalita_soluzione_attiva(self) -> str:
        if self._pannello_soluzioni is not None:
            return self._pannello_soluzioni.modalita_attiva()
        return self._combo_modalita_compat.currentText() or "gerarchico_ast"

    def _costruisci_gui(self, layout: QVBoxLayout) -> None:
        """Costruisce il pannello su righe orizzontali compatte."""
        box_es = QGroupBox("Algoritmo RANDOM + svolgimento per libreria (.vlib)")
        box_es.setMinimumHeight(0)
        righe_es = QVBoxLayout(box_es)
        righe_es.setContentsMargins(6, 3, 6, 3)
        righe_es.setSpacing(4)

        # Riga 1 - metadati dell'esercizio.
        riga_1 = QHBoxLayout()
        riga_1.setSpacing(4)
        self.edit_nome_es = QLineEdit()
        self.edit_nome_es.setPlaceholderText("Nome esercizio")
        self.edit_desc_es = QLineEdit()
        self.edit_desc_es.setPlaceholderText("Descrizione esercizio")
        self.combo_difficolta_es = QComboBox()
        for etichetta, valore in (
            ("Base", "livellobase"),
            ("1", "livello1"),
            ("2", "livello2"),
            ("3", "livello3"),
            ("4", "livello4"),
            ("5", "livello5"),
            ("6", "livello6"),
            ("7", "livello7"),
        ):
            self.combo_difficolta_es.addItem(etichetta, valore)
        # Compatibilità: vecchio combo modalità, non più mostrato nel pannello.
        # La modalità attiva viene ereditata dal pannello Soluzioni quando collegato.
        self._combo_modalita_compat = QComboBox(self)
        self._combo_modalita_compat.addItems(list(PannelloSoluzioniWidget.MODALITA_ALGORITMI))
        self._combo_modalita_compat.setCurrentText("gerarchico_ast")
        self._combo_modalita_compat.hide()
        riga_1.addWidget(self.edit_nome_es, 2)
        riga_1.addWidget(self.edit_desc_es, 3)
        riga_1.addWidget(QLabel("Difficoltà:"))
        riga_1.addWidget(self.combo_difficolta_es)
        righe_es.addLayout(riga_1)

        # Riga 2 - destinazione della libreria.
        riga_2 = QHBoxLayout()
        riga_2.setSpacing(4)
        self.combo_azione = QComboBox()
        self.combo_azione.addItems([
            "Nuova libreria",
            "Aggiungi a libreria esistente",
            "Sovrascrivi intera libreria",
        ])
        self.combo_azione.currentIndexChanged.connect(self._aggiorna_stato_controlli)
        self.combo_lib_esistente = QComboBox()
        riga_2.addWidget(QLabel("Destinazione:"))
        riga_2.addWidget(self.combo_azione, 2)
        riga_2.addWidget(QLabel("Libreria esistente:"))
        riga_2.addWidget(self.combo_lib_esistente, 3)
        righe_es.addLayout(riga_2)

        # Riga 3 - parametri della nuova libreria e bersaglio.
        riga_3 = QHBoxLayout()
        riga_3.setSpacing(4)
        self.edit_nuova_lib_id = QLineEdit()
        self.edit_nuova_lib_id.setPlaceholderText("ID nuova libreria")
        self.edit_nuova_lib_nome = QLineEdit()
        self.edit_nuova_lib_nome.setPlaceholderText("Nome nuova libreria")
        self.edit_es_target = QLineEdit()
        self.edit_es_target.setPlaceholderText("Esercizio target")
        riga_3.addWidget(self.edit_nuova_lib_id, 2)
        riga_3.addWidget(self.edit_nuova_lib_nome, 2)
        riga_3.addWidget(QLabel("Esercizio target:"))
        riga_3.addWidget(self.edit_es_target, 3)
        righe_es.addLayout(riga_3)

        layout.addWidget(box_es)

        box_mem = QGroupBox("Esercizi random in memoria")
        lay_mem = QVBoxLayout(box_mem)
        lay_mem.setContentsMargins(6, 3, 6, 3)
        lay_mem.setSpacing(4)
        self.lista_memoria = QListWidget()
        self.lista_memoria.setMinimumHeight(70)
        self.lista_memoria.setMaximumHeight(120)
        lay_mem.addWidget(self.lista_memoria)

        # Riga 4 - azioni sulla memoria.
        riga_memoria = QHBoxLayout()
        self.btn_aggiungi_memoria = QPushButton("Metti esercizio in memoria")
        self.btn_aggiungi_memoria.clicked.connect(self._aggiungi_in_memoria)
        self.btn_metti_memoria = self.btn_aggiungi_memoria
        self.btn_rimuovi_memoria = QPushButton("Rimuovi selezionato")
        self.btn_rimuovi_memoria.clicked.connect(self._rimuovi_selezionato)
        self.btn_rimuovi_mem = self.btn_rimuovi_memoria  # alias storico
        riga_memoria.addWidget(self.btn_metti_memoria)
        riga_memoria.addWidget(self.btn_rimuovi_memoria)
        lay_mem.addLayout(riga_memoria)

        # Riga 5 - azioni di salvataggio su file.
        riga_salva = QHBoxLayout()
        self.btn_salva_nuova = QPushButton("Salva Nuova Libreria")
        self.btn_salva_nuova.clicked.connect(lambda _c=False: self._salva_azione(0))
        self.btn_aggiungi_esistente = QPushButton("Aggiungi a Libreria")
        self.btn_aggiungi_esistente.clicked.connect(lambda _c=False: self._salva_azione(1))
        self.btn_sovrascrivi = QPushButton("Sovrascrivi Libreria")
        self.btn_sovrascrivi.clicked.connect(lambda _c=False: self._salva_azione(2))
        riga_salva.addWidget(self.btn_salva_nuova)
        riga_salva.addWidget(self.btn_aggiungi_esistente)
        riga_salva.addWidget(self.btn_sovrascrivi)
        lay_mem.addLayout(riga_salva)

        layout.addWidget(box_mem)

    def imposta_tipo_corrente(self, tipo_numero: str) -> None:
        self.tipo_corrente = tipo_numero

    def _ricarica_librerie_esistenti(self) -> None:
        self.combo_lib_esistente.clear()
        if self.cartella_librerie.exists():
            for p in sorted(self.cartella_librerie.rglob("*.vlib")):
                self.combo_lib_esistente.addItem(str(p.relative_to(self.cartella_librerie)), str(p))
        self._popola_esercizi_da_libreria()

    def set_studio_radice(self, radice: NodoTermine | None) -> None:
        """Imposta il riferimento alla radice dell'albero NodoTermine attuale della lavagna.
        Viene usato per serializzare i conteggi reali dei termini nell'esercizio VLIB."""
        self._studio_radice = radice

    def _popola_esercizi_da_libreria(self) -> None:
        """Aggiorna il completamento automatico dell'esercizio target."""
        nomi: list[str] = []
        percorso_str = self.combo_lib_esistente.currentData()
        if percorso_str:
            p = Path(percorso_str)
            if p.exists():
                testo = p.read_text(encoding="utf-8", errors="ignore")
                nomi = [
                    m.group(1).strip()
                    for m in re.finditer(r"^ESERCIZIO\s+(.+)$", testo, flags=re.MULTILINE)
                ]
        completatore = QCompleter(nomi, self.edit_es_target)
        completatore.setCaseSensitivity(Qt.CaseInsensitive)
        completatore.setFilterMode(Qt.MatchContains)
        self.edit_es_target.setCompleter(completatore)

    def _aggiorna_stato_controlli(self) -> None:
        """Abilita/disabilita i campi in base alla destinazione scelta."""
        idx = self.combo_azione.currentIndex()
        is_nuova = idx == 0
        is_modifica = idx == 2
        self.edit_nuova_lib_id.setEnabled(is_nuova)
        self.edit_nuova_lib_nome.setEnabled(is_nuova)
        self.combo_lib_esistente.setEnabled(not is_nuova)
        self.edit_es_target.setEnabled(is_modifica)
        if not is_nuova:
            self._popola_esercizi_da_libreria()

    # Alias storico mantenuto per compatibilità con eventuali chiamate esterne.
    _aggiorna_stato_libreria_target = _aggiorna_stato_controlli

    def _nomi_esercizi_esistenti_in_libreria(self, percorso: Path | None) -> set[str]:
        nomi: set[str] = set()
        if percorso and percorso.exists():
            testo = percorso.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r"^ESERCIZIO\s+(.+)$", testo, flags=re.MULTILINE):
                nomi.add(m.group(1).strip().casefold())
        for item in self.esercizi_memoria:
            if item.libreria_target == (str(percorso) if percorso else ""):
                nomi.add(item.nome.strip().casefold())
        return nomi

    def _aggiungi_in_memoria_impl(self) -> None:
        nome = self.edit_nome_es.text().strip()
        desc = self.edit_desc_es.text().strip()
        difficolta = self.combo_difficolta_es.currentData() or "livellobase"
        if not nome or not desc:
            QMessageBox.warning(self, "Campi obbligatori", "Inserisci Nome e Descrizione.")
            return

        idx_az = self.combo_azione.currentIndex()
        if idx_az == 0:
            cod_az = "nuova_libreria"
            lib_id = self.edit_nuova_lib_id.text().strip()
            lib_nome = self.edit_nuova_lib_nome.text().strip()
            if not lib_id or not lib_nome:
                QMessageBox.warning(self, "Nuova libreria", "Specifica ID e Nome della nuova libreria.")
                return
            percorso_target = self.cartella_librerie / f"{lib_id}.vlib"
            nomi_occupati = {
                x.nome.strip().casefold()
                for x in self.esercizi_memoria
                if x.libreria_target == str(percorso_target)
            }
            if nome.casefold() in nomi_occupati:
                QMessageBox.critical(self, "Nome duplicato", f"Nome esercizio '{nome}' già presente.")
                return
            es_sost = ""
        elif idx_az == 1:
            cod_az = "aggiungi_esistente"
            percorso_str = self.combo_lib_esistente.currentData()
            if not percorso_str:
                QMessageBox.warning(self, "Libreria mancante", "Seleziona una libreria esistente.")
                return
            percorso_target = Path(percorso_str)
            if nome.casefold() in self._nomi_esercizi_esistenti_in_libreria(percorso_target):
                QMessageBox.critical(self, "Nome duplicato", f"Nome esercizio '{nome}' già esistente.")
                return
            es_sost = ""
            lib_id, lib_nome = percorso_target.stem, percorso_target.stem
        else:
            cod_az = "modifica_esistente"
            percorso_str = self.combo_lib_esistente.currentData()
            if not percorso_str:
                QMessageBox.warning(self, "Libreria mancante", "Seleziona una libreria esistente.")
                return
            percorso_target = Path(percorso_str)
            es_sost = self.edit_es_target.text().strip()
            if not es_sost:
                QMessageBox.warning(self, "Esercizio mancante", "Seleziona l'esercizio da modificare.")
                return
            nomi_es = self._nomi_esercizi_esistenti_in_libreria(percorso_target) - {es_sost.casefold()}
            if nome.casefold() in nomi_es:
                QMessageBox.critical(self, "Nome duplicato", f"Nome esercizio '{nome}' già esistente.")
                return
            lib_id, lib_nome = percorso_target.stem, percorso_target.stem

        # Serializza i conteggi reali e la gerarchia ricorsiva dell'albero AST
        struttura_ast = serializza_struttura_ast(
            self._studio_radice,
            max_den_predefinito=self.MAX_DEN_PREDEFINITO,
        )
        n_termini = (
            len(self._studio_radice.espansione)
            if self._studio_radice and self._studio_radice.espansione
            else (_conta_termini_nodo(self._studio_radice) if self._studio_radice else 4)
        )
        n_moltiplicati = (
            sum(
                1
                for f in self._studio_radice.espansione
                if not f.espansione and isinstance(f.nodo_base, dict) and f.nodo_base.get("tipo") == "prodotto"
            )
            if self._studio_radice and self._studio_radice.espansione
            else (_conta_prodotti_nodo(self._studio_radice) if self._studio_radice else 1)
        )

        item = EsercizioRandomVlib(
            nome=nome,
            descrizione=desc,
            livello_vlib=difficolta,
            tipo_numero=self.tipo_corrente,
            modalita_salvataggio=cod_az,
            libreria_target=str(percorso_target),
            esercizio_da_sostituire=es_sost,
            annidata=True,
            mescola=True,
            max_den=self.MAX_DEN_PREDEFINITO,
            numero_numeri=n_termini,
            numeri_moltiplicati=n_moltiplicati,
            modalita_soluzione=self._modalita_soluzione_attiva(),
            dati_extra={
                "lib_id": lib_id,
                "lib_nome": lib_nome,
                "n_termini": n_termini,
                "n_moltiplicati": n_moltiplicati,
                "struttura_ast": struttura_ast,
            },
            struttura_ast=struttura_ast,
        )
        self.esercizi_memoria.append(item)
        self.lista_memoria.addItem(
            f"[{cod_az}] {nome} ({self.tipo_corrente}, {item.modalita_soluzione}) -> {percorso_target.name}"
        )

    def _aggiungi_in_memoria(self) -> bool:
        """Mette l'esercizio corrente in memoria; True se l'operazione è riuscita."""
        prima = len(self.esercizi_memoria)
        self._aggiungi_in_memoria_impl()
        return len(self.esercizi_memoria) > prima

    def _salva_azione(self, indice_azione: int) -> None:
        """Azione compatta: imposta la destinazione, mette in memoria e salva subito."""
        self.combo_azione.setCurrentIndex(indice_azione)
        if not self._aggiungi_in_memoria():
            return
        self._salva_modifiche()

    def _rimuovi_selezionato(self) -> None:
        row = self.lista_memoria.currentRow()
        if row >= 0:
            self.lista_memoria.takeItem(row)
            self.esercizi_memoria.pop(row)

    def _blocco_esercizio_vlib(self, item: EsercizioRandomVlib) -> str:
        annidata_str = "true" if item.annidata else "false"
        mescola_str = "true" if item.mescola else "false"
        struttura_ast = item.struttura_ast
        if not isinstance(struttura_ast, dict):
            struttura_ast = item.dati_extra.get("struttura_ast")
        if not isinstance(struttura_ast, dict) and self._studio_radice is not None:
            struttura_ast = serializza_struttura_ast(
                self._studio_radice,
                max_den_predefinito=item.max_den,
            )

        if isinstance(struttura_ast, dict) and struttura_ast.get("tipo") == "gruppo":
            n_termini = int(struttura_ast.get("n_termini", len(struttura_ast.get("figli", [])) or 4))
            n_moltiplicati = int(struttura_ast.get("n_prodotti", 0))
        else:
            n_termini = (
                item.dati_extra.get("n_termini", item.numero_numeri)
                if hasattr(item, "numero_numeri")
                else item.dati_extra.get("n_termini", 4)
            )
            n_moltiplicati = (
                item.dati_extra.get("n_moltiplicati", item.numeri_moltiplicati)
                if hasattr(item, "numeri_moltiplicati")
                else item.dati_extra.get("n_moltiplicati", 1)
            )

        riga_struttura = (
            f"struttura_ast = {repr(struttura_ast)}\n"
            if isinstance(struttura_ast, dict)
            else ""
        )
        return (
            f"ESERCIZIO {item.nome}\n"
            f'DESCRIZIONE "{item.descrizione}"\n'
            f"DIFFICOLTA {item.difficolta_vlib}\n"
            f"DATI\n"
            f'tipo_numero = "{item.tipo_numero}"\n'
            f'modalita = "{item.modalita_soluzione}"\n'
            f"annidata = {annidata_str}\n"
            f"mescola = {mescola_str}\n"
            f"max_den = {item.max_den}\n"
            f"numero_numeri = {n_termini}\n"
            f"numeri_moltiplicati = {n_moltiplicati}\n"
            f"{riga_struttura}"
            f"FINE DATI\n"
            f"CODICE\n"
            f"def genera(dati):\n"
            f"    import math\n"
            f"    struttura = dati.get('struttura_ast')\n"
            f"    if isinstance(struttura, dict):\n"
            f"        vettore = genera_espressione_da_struttura(\n"
            f"            struttura,\n"
            f"            tipo_numero=dati['tipo_numero'],\n"
            f"            max_den=dati['max_den'],\n"
            f"            mescola=dati.get('mescola', True),\n"
            f"        )\n"
            f"    elif dati.get('annidata'):\n"
            f"        vettore = genera_annidata(tipo_numero=dati['tipo_numero'], max_den=dati['max_den'])\n"
            f"        if dati.get('mescola'):\n"
            f"            vettore = shuffle_espressione(vettore)\n"
            f"    else:\n"
            f"        vettore = genera_espressione(\n"
            f"            tipo_numero=dati['tipo_numero'],\n"
            f"            numero_numeri=dati['numero_numeri'],\n"
            f"            numeri_moltiplicati=dati['numeri_moltiplicati'],\n"
            f"            max_den=dati['max_den'],\n"
            f"        )\n"
            f"        if dati.get('mescola'):\n"
            f"            vettore = shuffle_espressione(vettore)\n"
            f"    risultato = calcolo_totale(vettore)\n"
            f"    testo = mostra_espressione(vettore)\n"
            f"    modalita = dati.get('modalita', 'livelli')\n"
            f"    if modalita == 'totale':\n"
            f"        soluzione = '<p>Risultato: ' + mat(riga(mn(risultato))) + '</p>'\n"
            f"        return [testo, soluzione, str(risultato)]\n"
            f"    corrente = vettore\n"
            f"    passaggi = ['<p>' + mostra_espressione(corrente) + '</p>']\n"
            f"    passo_fn = solutore_svolgimento(modalita)\n"
            f"    for _ in range(200):\n"
            f"        if len(corrente) == 1 and not corrente[0].get('barrato') and (\n"
            f"            corrente[0].get('tipo') == 'numero'\n"
            f"            or (corrente[0].get('tipo') == 'frac' and int(corrente[0].get('d', 1)) > 1 and math.gcd(abs(int(corrente[0].get('n', 0))), int(corrente[0].get('d', 1))) == 1)\n"
            f"        ):\n"
            f"            break\n"
            f"        nuovo = passo_fn(corrente)\n"
            f"        if nuovo == corrente:\n"
            f"            break\n"
            f"        corrente = nuovo\n"
            f"        passaggi.append('<p>' + mostra_espressione(corrente) + '</p>')\n"
            f"    soluzione = ''.join(passaggi) + '<p>Risultato: ' + mat(riga(mn(risultato))) + '</p>'\n"
            f"    return [testo, soluzione, str(risultato)]\n"
            f"FINE CODICE\n"
            f"FINE ESERCIZIO\n"
        )

    def _integra_metodi_esterni(self, testo: str) -> str:
        """Aggiunge all'intestazione i METODI ESTERNI mancanti usati dagli esercizi."""
        mancanti = [
            dichiarazione
            for dichiarazione in DICHIARAZIONI_METODI_ESERCIZIO
            if dichiarazione not in testo
        ]
        if not mancanti:
            return testo
        if "METODI ESTERNI\n" in testo:
            return testo.replace(
                "METODI ESTERNI\n",
                "METODI ESTERNI\n" + "".join(mancanti),
                1,
            )
        # Libreria senza sezione METODI ESTERNI: la inserisce prima del primo esercizio.
        intestazione = "METODI ESTERNI\n" + "".join(mancanti) + "FINE METODI ESTERNI\n"
        match = re.search(r"^ESERCIZIO\b", testo, flags=re.MULTILINE)
        if match:
            return testo[: match.start()] + intestazione + testo[match.start():]
        fine = testo.rfind("FINE LIBRERIA")
        if fine >= 0:
            return testo[:fine] + intestazione + testo[fine:]
        return testo + "\n" + intestazione

    def _inserisci_blocco_esercizio(self, testo: str, blocco: str) -> str:
        """Inserisce ``blocco`` PRIMA dell'ultima direttiva ``FINE LIBRERIA``.

        Il parser smette di leggere alla prima ``FINE LIBRERIA``: un blocco
        aggiunto in coda al file verrebbe ignorato.
        """
        blocco_normalizzato = blocco.strip() + "\n"
        posizione = testo.rfind("FINE LIBRERIA")
        if posizione >= 0:
            return testo[:posizione] + blocco_normalizzato + testo[posizione:]
        if testo and not testo.endswith("\n"):
            testo += "\n"
        return testo + blocco_normalizzato + "FINE LIBRERIA\n"

    def _salva_modifiche(self) -> None:
        if not self.esercizi_memoria:
            QMessageBox.information(self, "Nulla da salvare", "Non ci sono esercizi in memoria.")
            return

        self.cartella_librerie.mkdir(parents=True, exist_ok=True)
        raggruppati: dict[Path, list[EsercizioRandomVlib]] = {}
        for item in self.esercizi_memoria:
            raggruppati.setdefault(Path(item.libreria_target), []).append(item)

        try:
            for percorso, items in raggruppati.items():
                if not percorso.exists():
                    lib_id = items[0].dati_extra.get("lib_id") or percorso.stem
                    lib_nome = items[0].dati_extra.get("lib_nome") or lib_id
                    blocchi = "\n".join(self._blocco_esercizio_vlib(it) for it in items)
                    contenuto = (
                        f"LIBRERIA {lib_id}\n"
                        f'NOME "{lib_nome}"\n'
                        f'DESCRIZIONE "Libreria con generatori random e svolgimento per passaggi."\n'
                        f"VERSIONE 1\n"
                        f"METODI ESTERNI\n"
                        f"METODO genera_espressione DA metodi.generazione\n"
                        f"METODO genera_espressione_da_struttura DA metodi.generazione\n"
                        f"METODO genera_annidata DA metodi.generazione\n"
                        f"METODO shuffle_espressione DA metodi.generazione\n"
                        f"METODO calcolo_totale DA metodi.calcoli\n"
                        f"METODO svolgimento_passo_passo DA metodi.svolgimento\n"
                        f"METODO svolgimento_stesso_livello DA metodi.svolgimento\n"
                        f"METODO solutore_svolgimento DA metodi.svolgimento\n"
                        f"METODO mostra_espressione DA metodi.visualizzazione\n"
                        f"METODO mat DA metodi.visualizzazione\n"
                        f"METODO riga DA metodi.visualizzazione\n"
                        f"METODO mn DA metodi.visualizzazione\n"
                        f"FINE METODI ESTERNI\n"
                        f"{blocchi}"
                        f"FINE LIBRERIA\n"
                    )
                    percorso.write_text(contenuto, encoding="utf-8")
                else:
                    testo = percorso.read_text(encoding="utf-8")
                    testo = self._integra_metodi_esterni(testo)
                    for it in items:
                        nuovo_blocco = self._blocco_esercizio_vlib(it).strip()
                        if it.modalita_salvataggio == "modifica_esistente" and it.esercizio_da_sostituire:
                            pattern = re.compile(
                                rf"^ESERCIZIO\s+{re.escape(it.esercizio_da_sostituire)}\b.*?^FINE ESERCIZIO\s*$",
                                flags=re.MULTILINE | re.DOTALL,
                            )
                            if pattern.search(testo):
                                # lambda: evita che backslash nel blocco siano
                                # interpretati come escape del template re.sub.
                                testo = pattern.sub(lambda _m: nuovo_blocco, testo, count=1)
                            else:
                                testo = self._inserisci_blocco_esercizio(testo, nuovo_blocco)
                        else:
                            testo = self._inserisci_blocco_esercizio(testo, nuovo_blocco)
                    percorso.write_text(testo, encoding="utf-8")

            QMessageBox.information(
                self,
                "Salvataggio completato",
                f"Salvati {len(self.esercizi_memoria)} algoritmi random su {len(raggruppati)} file .vlib.",
            )
            self.esercizi_memoria.clear()
            self.lista_memoria.clear()
            self._ricarica_librerie_esistenti()
        except Exception as exc:
            QMessageBox.critical(self, "Errore salvataggio", str(exc))


# ---------------------------------------------------------------------------
# Widget/finestra principale
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Scheda Algebra: generazione polinomiale e passaggi didattici
# ---------------------------------------------------------------------------
class DialogoParametriAlgebra(QDialog):
    """Parametri della prima generazione algebrica."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Parametri algebra")
        self.resize(380, 270)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setVerticalSpacing(3)

        self.spin_monomi = QSpinBox()
        self.spin_monomi.setRange(1, 10)
        self.spin_monomi.setValue(2)
        self.spin_visibili = QSpinBox()
        self.spin_visibili.setRange(0, 10)
        self.spin_visibili.setValue(2)
        self.spin_lettere = QSpinBox()
        self.spin_lettere.setRange(1, 5)
        self.spin_lettere.setValue(2)
        self.edit_lettere = QLineEdit()
        self.edit_lettere.setPlaceholderText("vuoto = lettere casuali")
        self.spin_esponente_min = QSpinBox()
        self.spin_esponente_min.setRange(0, 9)
        self.spin_esponente_min.setValue(0)
        self.spin_esponente = QSpinBox()
        self.spin_esponente.setRange(1, 9)
        self.spin_esponente.setValue(5)
        self.chk_zeri = QCheckBox("Mostra gli zeri dentro le parentesi")

        form.addRow("Monomi totali:", self.spin_monomi)
        form.addRow("Monomi visibili:", self.spin_visibili)
        form.addRow("Numero lettere:", self.spin_lettere)
        form.addRow("Lettere fisse:", self.edit_lettere)
        form.addRow("Esponente min:", self.spin_esponente_min)
        form.addRow("Esponente max:", self.spin_esponente)
        form.addRow("", self.chk_zeri)
        layout.addLayout(form)

        pulsanti = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        layout.addWidget(pulsanti)

    def parametri(self) -> dict[str, Any]:
        """Restituisce i parametri scelti, pronti per il generatore."""
        return {
            "n_monomi": self.spin_monomi.value(),
            "n_visibili": self.spin_visibili.value(),
            "n_lettere": self.spin_lettere.value(),
            "lettere": self.edit_lettere.text().strip() or None,
            "esponente_min": self.spin_esponente_min.value(),
            "esponente_max": self.spin_esponente.value(),
            "mostra_zeri": self.chk_zeri.isChecked(),
        }


def _formatta_parti(parti: tuple[tuple[str, int], ...]) -> str:
    """Testo compatto di una parte letterale: ``a²b``."""
    if not parti:
        return "termine noto"
    return "".join(
        lettera if esponente == 1 else f"{lettera}^{esponente}"
        for lettera, esponente in parti
    )


class DialogoGeneraSomma(QDialog):
    """Sceglie quali monomi generare e con quale quantità."""

    def __init__(
        self,
        disponibili: list[tuple[tuple[str, int], ...]],
        bersaglio: tuple[tuple[str, int], ...] | set[tuple[tuple[str, int], ...]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Genera somma")
        self.resize(430, 380)

        if isinstance(bersaglio, (set, frozenset, list)):
            self.bersagli = {tuple(sorted(parti)) for parti in bersaglio}
        else:
            self.bersagli = {tuple(sorted(bersaglio))}

        layout = QVBoxLayout(self)
        info = QLabel(
            "Seleziona i monomi da generare e quante volte. "
            "Per un monomio diverso dai bersagli il minimo è 2 termini."
        )
        info.setWordWrap(True)
        layout.addWidget(info)

        area = QScrollArea()
        area.setWidgetResizable(True)
        contenitore = QWidget()
        form = QFormLayout(contenitore)
        self._righe: dict[tuple[tuple[str, int], ...], tuple[QCheckBox, QSpinBox]] = {}
        for parti in disponibili:
            e_bersaglio = parti in self.bersagli
            casella = QCheckBox(_formatta_parti(parti))
            casella.setChecked(e_bersaglio)
            if e_bersaglio:
                # I monomi bersaglio devono restare selezionati: la somma
                # generata deve conservarne il valore.
                casella.setEnabled(False)
            spin = QSpinBox()
            spin.setRange(1 if e_bersaglio else 2, 8)
            spin.setValue(1 if e_bersaglio else 2)
            riga = QWidget()
            lay = QHBoxLayout(riga)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.addWidget(casella)
            lay.addWidget(spin)
            lay.addStretch()
            form.addRow(riga)
            self._righe[parti] = (casella, spin)
        area.setWidget(contenitore)
        layout.addWidget(area, stretch=1)

        pulsanti = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        layout.addWidget(pulsanti)

    def selezioni(self) -> dict[tuple[tuple[str, int], ...], int]:
        """Monomi selezionati con la loro quantità."""
        return {
            parti: spin.value()
            for parti, (casella, spin) in self._righe.items()
            if casella.isChecked()
        }


class DialogoOperazioneMonomi(QDialog):
    """Sceglie Divisione o Moltiplicazione sui monomi selezionati."""

    def __init__(
        self,
        monomi: list[Any],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Operazione sui monomi")
        self.resize(380, 200)

        layout = QVBoxLayout(self)
        elenco = ", ".join(
            _formatta_parti(m.parti) if m.parti else str(m.coefficiente)
            for m in monomi
        )
        info = QLabel(f"Monomi selezionati: {elenco}")
        info.setWordWrap(True)
        layout.addWidget(info)

        form = QFormLayout()
        self.combo_operazione = QComboBox()
        self.combo_operazione.addItem("Somma", "somma")
        self.combo_operazione.addItem("Divisione", "divisione")
        self.combo_operazione.addItem("Moltiplicazione", "moltiplicazione")
        form.addRow("Operazione:", self.combo_operazione)
        layout.addLayout(form)

        pulsanti = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        pulsanti.accepted.connect(self.accept)
        pulsanti.rejected.connect(self.reject)
        layout.addWidget(pulsanti)

    def operazione(self) -> str:
        return str(self.combo_operazione.currentData())

    def n_fattori(self) -> int:
        return 1


class AlgebraTab(QWidget):
    """Pannello algebra incorporato nella pagina «Lavagna AST».

    La parte numerica segue il tipo scelto nello Studio (interi o frazioni);
    espressioni ed equazioni sono selezionate dal chiamante. Il modello è
    separato da quello aritmetico: nessun impatto sulla lavagna numerica.
    """

    espressione_generata = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.tipo_numero = "interi"
        self.sottotipo = "Espressioni"
        self.espressione = None
        self.vettore_corrente: list[dict] = []
        # Vettore matematico effettivo: contiene le operazioni applicate.
        # La riga a pillole mostra invece il vettore visuale.
        self.vettore_reale: list[dict] = []
        self.mostra_zeri = False
        self.shuffle_attivo = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(5)

        self._selezionati: set[int] = set()
        self._vincolati: dict[int, int] = {}
        self._operazioni_display: list[dict] = []
        self._colori_selezione = [
            QColor("#2563eb"),
            QColor("#059669"),
            QColor("#7c3aed"),
            QColor("#d97706"),
            QColor("#db2777"),
        ]
        self._indice_colore_selezione = 0
        self.colore_selezione = self._colori_selezione[0]

        self.chk_multipla = QCheckBox("Selezione multipla")
        layout.addWidget(self.chk_multipla)

        self.lbl_info = QLabel("Nessuna espressione generata.")
        layout.addWidget(self.lbl_info)

        self.lavagna = LavagnaAlberoWidget(self)
        self.lavagna.termine_cliccato.connect(self._configura_monomio)
        self.lavagna.elimina_sottoalbero_richiesto.connect(self._elimina_riga)
        self.lavagna.rigenera_sottoalbero_richiesto.connect(self._rigenera_riga)
        layout.addWidget(self.lavagna, stretch=1)

        self.btn_unificata = QPushButton()
        self.btn_unificata.hide()
        self.btn_unificata.clicked.connect(self._apri_operazione)
        layout.addWidget(self.btn_unificata)

        self.vista_corrente = VistaFormulaHtml(
            min_h=40, max_h=90, font_size=17, parent=self
        )
        layout.addWidget(self.vista_corrente)

        self.vista_risultato = VistaFormulaHtml(
            min_h=40, max_h=90, font_size=17, parent=self
        )
        layout.addWidget(self.vista_risultato)

        self.imposta_sottotipo("Espressioni")

    def imposta_tipo_numero(self, tipo: str) -> None:
        """Allinea la parte numerica al selettore interi/frazioni dello Studio."""
        self.tipo_numero = tipo if tipo in ("interi", "frazioni") else "interi"

    def imposta_shuffle(self, attivo: bool) -> None:
        """Attiva/disattiva lo shuffle matematico della sola vista/solutore."""
        self.shuffle_attivo = bool(attivo)

    def imposta_sottotipo(self, sottotipo: str) -> None:
        """Abilita i comandi solo per la modalità Espressioni."""
        self.sottotipo = sottotipo
        attivo = sottotipo == "Espressioni"
        self.chk_multipla.setEnabled(attivo)
        self.lavagna.setEnabled(attivo)
        if not attivo:
            self.lbl_info.setText("Modalità Equazioni non ancora disponibile.")

    @staticmethod
    def _e_piano(elemento: Any) -> bool:
        """Vero se l'elemento e' un monomio piano (una singola pillola)."""
        return (
            isinstance(elemento, dict)
            and elemento.get("tipo") in ("monomio", "numero", "frac")
        )

    def _ricava_corrente(self) -> None:
        """Ricava il livello 0 GUI (monomi piani) e il livello 1 (operazioni)
        da ``vettore_reale``. I riferimenti oggetto sono conservati cosi'
        che i confronti ``is`` tra ``vettore_corrente`` e ``nodo_base``
        restino validi."""
        self.vettore_corrente = [
            elemento for elemento in self.vettore_reale if self._e_piano(elemento)
        ]
        self._operazioni_display = [
            elemento
            for elemento in self.vettore_reale
            if isinstance(elemento, dict)
            and elemento.get("tipo") in ("prodotto", "divisione", "gruppo")
            and not self._e_piano(elemento)
        ]

    def _genera(self) -> None:
        try:
            if not callable(_lib_genera_prima_algebrica):
                raise RuntimeError("Motore algebra non disponibile.")
            dialogo = DialogoParametriAlgebra(self)
            if dialogo.exec() != QDialog.Accepted:
                return
            parametri = dialogo.parametri()
            espressione = _lib_genera_prima_algebrica(
                tipo_numero=self.tipo_numero,
                n_monomi=parametri["n_monomi"],
                n_visibili=parametri["n_visibili"],
                n_lettere=parametri["n_lettere"],
                lettere=parametri["lettere"],
                esponente_min=parametri["esponente_min"],
                esponente_max=parametri["esponente_max"],
                num_max=9,
                max_den=33,
            )
            self.espressione = espressione
            self.mostra_zeri = bool(parametri["mostra_zeri"])
            self._operazioni_display = []
            self._selezionati.clear()
            self._vincolati.clear()
            self.vettore_corrente = espressione.a_nodo(mostra_zeri=self.mostra_zeri)
            self.vettore_reale = list(self.vettore_corrente)
            self._mostra("Espressione generata.")
        except Exception as exc:
            QMessageBox.warning(self, "Algebra", str(exc))

    def _mostra(self, messaggio: str) -> None:
        if self.espressione is not None:
            messaggio += (
                f" Monomi: {len(self.espressione.monomi)},"
                f" visibili: {self.espressione.visibili},"
                f" nulli: {self.espressione.invisibili}."
            )
        self.lbl_info.setText(messaggio)
        nodi = [
            NodoTermine(
                profondita=1,
                valore=_valore_nodo_sicuro(elemento),
                nodo_base=elemento,
                parametri={
                    "algebra": True,
                    "tipo_numero": self.tipo_numero,
                    "colore_selezione": (
                        self.colore_selezione.name()
                        if id(elemento) in self._selezionati
                        else None
                    ),
                },
                indice_colore=-1,
            )
            for elemento in self.vettore_corrente
        ]

        operazioni: list[tuple[NodoTermine, str, str, Any]] = []
        for base in self._operazioni_display:
            nodo_display = NodoTermine(
                profondita=1,
                valore=Fraction(0),
                nodo_base=base,
                parametri={
                    "algebra": True,
                    "mostra_elementi": base.get("tipo") in ("divisione", "prodotto"),
                },
            )
            if base.get("tipo") == "prodotto":
                operazioni.append(
                    (nodo_display, "×", "Moltiplicazione:", self._elimina_operazione)
                )
            elif base.get("tipo") == "divisione":
                operazioni.append(
                    (nodo_display, "÷", "Divisione:", self._elimina_operazione)
                )

        self.lavagna.disegna_vettore(
            nodi, etichetta="Espressione:", operazioni=operazioni
        )
        self._aggiorna_pillola_unificata()
        vettore_mostrato = self.vettore_reale
        if self.shuffle_attivo and callable(_lib_shuffle_matematico):
            vettore_mostrato = _lib_shuffle_matematico(self.vettore_reale)
        self.vista_corrente.imposta_contenuto(
            _mostra_espressione_sicura(
                vettore_mostrato or [{"tipo": "numero", "valore": 0}]
            )
        )
        finale = (
            _lib_risolvi_algebrica(vettore_mostrato, tutte=False)
            if vettore_mostrato and callable(_lib_risolvi_algebrica)
            else []
        )
        self.vista_risultato.imposta_contenuto(
            _mostra_espressione_sicura(
                finale or [{"tipo": "numero", "valore": 0}]
            )
        )
        self.espressione_generata.emit(vettore_mostrato)

    def _aggiorna_pillola_unificata(self) -> None:
        """Pillola unica sotto la riga, con il colore della selezione corrente."""
        if not self._selezionati:
            self.btn_unificata.hide()
            return
        testi = [
            self.lavagna._formatta_elemento(elemento)
            for elemento in self.vettore_corrente
            if id(elemento) in self._selezionati
        ]
        self.btn_unificata.setText("  +  ".join(testi))
        colore = self.colore_selezione
        self.btn_unificata.setStyleSheet(
            f"background:{colore.lighter(190).name()};"
            f" border:2px solid {colore.name()};"
            " border-radius:11px; padding:4px 12px; font-weight:bold; color:#111827;"
        )
        self.btn_unificata.show()

    def _configura_monomio(self, nodo: NodoTermine, _modalita: str = "algoritmo") -> None:
        """Seleziona il monomio e apre la finestra delle operazioni."""
        try:
            indice = next(
                (
                    i
                    for i, elemento in enumerate(self.vettore_corrente)
                    if elemento is nodo.nodo_base
                ),
                None,
            )
            if indice is None:
                # Pillola di un'operazione di livello 1 (fattore/operando):
                # e' solo a scopo illustrativo, non e' un monomio selezionabile.
                self.lbl_info.setText(
                    "Questo termine fa parte di un'operazione gia' applicata."
                )
                return
            chiave = id(self.vettore_corrente[indice])
            if chiave in self._vincolati:
                self.lbl_info.setText(
                    "Questo monomio è già stato usato in un'operazione."
                )
                return
            if self.chk_multipla.isChecked():
                if chiave in self._selezionati:
                    self._selezionati.discard(chiave)
                    if not self._selezionati:
                        # Nuova selezione: cambia colore.
                        self._indice_colore_selezione = (
                            self._indice_colore_selezione + 1
                        ) % len(self._colori_selezione)
                        self.colore_selezione = self._colori_selezione[
                            self._indice_colore_selezione
                        ]
                else:
                    if len(self._selezionati) >= 5:
                        self.lbl_info.setText(
                            "Massimo 5 monomi selezionabili insieme."
                        )
                        return
                    if self._selezione_incompatibile(self.vettore_corrente[indice]):
                        self.lbl_info.setText(
                            "Non puoi selezionare due monomi simili."
                        )
                        return
                    self._selezionati.add(chiave)
                self._mostra("Selezione aggiornata.")
                return
            if chiave not in self._selezionati:
                self._selezionati = {chiave}
            self._apri_operazione()
        except Exception as exc:
            QMessageBox.warning(self, "Algebra", str(exc))

    def _cerca_elemento(self, nodo_base: dict) -> bool:
        """Vero se ``nodo_base`` esiste anche annidato dentro il vettore."""

        def _in_lista(lista: list) -> bool:
            for elemento in lista:
                if elemento is nodo_base:
                    return True
                if isinstance(elemento, dict) and _in_nodo(elemento):
                    return True
            return False

        def _in_nodo(elemento: dict) -> bool:
            for chiave in ("elementi", "fattori"):
                if isinstance(elemento.get(chiave), list) and _in_lista(
                    elemento[chiave]
                ):
                    return True
            for chiave in ("dividendo", "divisore", "base", "elemento"):
                valore = elemento.get(chiave)
                if valore is nodo_base:
                    return True
                if isinstance(valore, dict) and _in_nodo(valore):
                    return True
            return False

        if _in_lista(self.vettore_corrente):
            return True
        for operazione in self._operazioni_display:
            if _in_nodo(operazione):
                return True
        return False

    def _sostituisci_elemento(self, vecchio: dict, nuovi: list[dict]) -> bool:
        """Sostituisce ``vecchio`` con ``nuovi`` ovunque nel vettore."""

        def _in_lista(lista: list) -> bool:
            for indice, elemento in enumerate(lista):
                if elemento is vecchio:
                    lista[indice:indice + 1] = nuovi
                    return True
                if isinstance(elemento, dict) and _in_nodo(elemento):
                    return True
            return False

        def _in_nodo(elemento: dict) -> bool:
            for chiave in ("elementi", "fattori"):
                if isinstance(elemento.get(chiave), list) and _in_lista(
                    elemento[chiave]
                ):
                    return True
            for chiave in ("dividendo", "divisore", "base", "elemento"):
                valore = elemento.get(chiave)
                if valore is vecchio:
                    elemento[chiave] = (
                        nuovi[0] if len(nuovi) == 1 else _nodo_gruppo_sicuro(nuovi)
                    )
                    return True
                if isinstance(valore, dict) and _in_nodo(valore):
                    return True
            return False

        if _in_lista(self.vettore_corrente):
            return True
        for operazione in self._operazioni_display:
            if _in_nodo(operazione):
                return True
        return False

    def _apri_operazione_locale(self, elemento: dict) -> None:
        """Operazione su un singolo monomio annidato (es. numeratore divisione)."""
        try:
            if not callable(_lib_valuta_polinomio):
                raise RuntimeError("Valutatore algebrico non disponibile.")
            selezionati = _lib_valuta_polinomio(elemento).termini
            if not selezionati:
                return
            dialogo = DialogoOperazioneMonomi(selezionati, self)
            if dialogo.exec() != QDialog.Accepted:
                return
            operazione = dialogo.operazione()
            if operazione == "divisione":
                if not callable(_lib_genera_divisione_monomi):
                    raise RuntimeError("Motore algebra non disponibile.")
                nodo = _lib_genera_divisione_monomi(
                    selezionati, coefficiente_m=random.randint(1, 9)
                )
                self._operazioni_display.append(nodo)
                self._vincolati[id(elemento)] = id(nodo)
            else:
                if not callable(_lib_genera_somma_selezionati):
                    raise RuntimeError("Motore algebra non disponibile.")
                bersagli = {monomio_alg.parti for monomio_alg in selezionati}
                disponibili = sorted(
                    {
                        monomio_alg.parti
                        for monomio_alg in (
                            self.espressione.monomi
                            if self.espressione is not None
                            else selezionati
                        )
                    }
                    | bersagli
                )
                dialogo_somma = DialogoGeneraSomma(disponibili, bersagli, self)
                if dialogo_somma.exec() != QDialog.Accepted:
                    return
                selezioni = dialogo_somma.selezioni()
                if not selezioni:
                    return
                generati = _lib_genera_somma_selezionati(
                    selezionati,
                    selezioni,
                    esistenti=[],
                    tipo_numero=self.tipo_numero,
                    max_den=33,
                )
                self._sostituisci_elemento(
                    elemento, [monomio_alg.a_nodo() for monomio_alg in generati]
                )
                self._vincolati[id(elemento)] = -1
            self._mostra("Operazione locale applicata.")
        except Exception as exc:
            QMessageBox.warning(self, "Algebra", str(exc))

    def _selezione_incompatibile(self, elemento: dict) -> bool:
        """Vero se ``elemento`` è simile a uno dei monomi già selezionati."""
        if not callable(_lib_valuta_polinomio):
            return False
        try:
            nuovi = _lib_valuta_polinomio(elemento).termini
        except Exception:
            return True
        for altro in self.vettore_corrente:
            if id(altro) not in self._selezionati:
                continue
            try:
                altri = _lib_valuta_polinomio(altro).termini
            except Exception:
                continue
            for nuovo in nuovi:
                for esistente in altri:
                    if nuovo.simile(esistente):
                        return True
        return False

    def _apri_operazione(self) -> None:
        """Apre la scelta Divisione/Moltiplicazione sui monomi selezionati."""
        try:
            if not callable(_lib_valuta_polinomio):
                raise RuntimeError("Valutatore algebrico non disponibile.")
            # Se tutti i monomi selezionati sono vincolati (già usati in un'operazione),
            # non permettere di avviare una nuova operazione.
            tutti_vincolati = all(
                id(self.vettore_corrente[i]) in self._vincolati
                for i in range(len(self.vettore_corrente))
                if id(self.vettore_corrente[i]) in self._selezionati
            )
            if tutti_vincolati and self._selezionati:
                self.lbl_info.setText(
                    "I monomi selezionati sono già stati usati in un'operazione."
                )
                return
            selezionati = []
            for elemento in self.vettore_corrente:
                if id(elemento) in self._selezionati:
                    selezionati.extend(_lib_valuta_polinomio(elemento).termini)
            if not selezionati:
                return
            dialogo = DialogoOperazioneMonomi(selezionati, self)
            if dialogo.exec() != QDialog.Accepted:
                return
            self._applica_operazione(dialogo.operazione(), dialogo.n_fattori())
        except Exception as exc:
            QMessageBox.warning(self, "Algebra", str(exc))

    def _applica_operazione(self, operazione: str, n_fattori: int) -> None:
        """Applica somma, divisione o moltiplicazione mantenendo invariato il totale.

        ``vettore_reale`` e' la memoria passata alle librerie e al risolutore:
        contiene l'espressione completa (monomi piani e, dopo un'operazione,
        nodi prodotto/divisione che il risolutore riduce passo a passo).
        ``vettore_corrente`` e' il livello 0 della GUI: solo i monomi piani di
        ``vettore_reale``, ciascuno in una propria pillola. I due vettori sono
        sempre coerenti: ``vettore_corrente`` e' derivato da ``vettore_reale``.
        """
        if not callable(_lib_MonomioAlgebrico):
            raise RuntimeError("Motore algebra non disponibile.")
        indici = [
            indice
            for indice, elemento in enumerate(self.vettore_corrente)
            if id(elemento) in self._selezionati
        ]
        if not indici:
            return
        if not callable(_lib_valuta_polinomio):
            raise RuntimeError("Valutatore algebrico non disponibile.")
        selezionati = []
        for indice in indici:
            selezionati.extend(
                _lib_valuta_polinomio(self.vettore_corrente[indice]).termini
            )
        if not selezionati:
            return
        # Termini dei monomi piani NON selezionati: restano liberi in memoria.
        esistenti_termi = []
        for indice, elemento in enumerate(self.vettore_corrente):
            if indice in indici:
                continue
            esistenti_termi.extend(_lib_valuta_polinomio(elemento).termini)
        if self.tipo_numero == "interi" and any(
            monomio_alg.coefficiente.denominator != 1
            for monomio_alg in selezionati
        ):
            raise ValueError(
                "In modalità interi non si possono generare frazioni: "
                "seleziona monomi con coefficienti interi."
            )
        if operazione == "somma":
            if not callable(_lib_genera_somma_selezionati):
                raise RuntimeError("Motore algebra non disponibile.")
            bersagli = {monomio_alg.parti for monomio_alg in selezionati}
            disponibili = sorted(
                {
                    monomio_alg.parti
                    for monomio_alg in (
                        self.espressione.monomi
                        if self.espressione is not None
                        else [*selezionati, *esistenti_termi]
                    )
                }
                | bersagli
            )
            dialogo = DialogoGeneraSomma(disponibili, bersagli, self)
            if dialogo.exec() != QDialog.Accepted:
                return
            selezioni = dialogo.selezioni()
            if not selezioni:
                return
            # ``genera_somma_selezionati`` incorpora gia' gli esistenti nel
            # risultato (valore totale conservato): sostituisce l'intera
            # memoria con i monomi generati.
            generati = _lib_genera_somma_selezionati(
                selezionati,
                selezioni,
                esistenti=esistenti_termi,
                tipo_numero=self.tipo_numero,
                max_den=33,
            )
            self.vettore_reale = [
                monomio_alg.a_nodo() for monomio_alg in generati
            ]
            self._ricava_corrente()
            # Non puliamo _selezionati: le pillole mantengono il colore della
            # selezione ma diventano non-cliccabili in quanto "vincolate".
            for chiave in self._selezionati:
                self._vincolati[chiave] = -1
            self._aggiorna_pillola_unificata()
            self._mostra("Somma applicata.")
            return
        if not (
            callable(_lib_genera_divisione_monomi)
            and callable(_lib_genera_moltiplicazione_inversa)
        ):
            raise RuntimeError("Motore algebra non disponibile.")
        if operazione == "divisione":
            nodo = _lib_genera_divisione_monomi(
                selezionati, coefficiente_m=random.randint(1, 9)
            )
            # I monomi selezionati vengono consumati (vincolati) e sostituiti
            # dal nodo di divisione a livello 1; la memoria conserva il valore.
            nuovi_reale = [
                elemento
                for elemento in self.vettore_reale
                if self._e_piano(elemento) and id(elemento) not in self._selezionati
            ]
            nuovi_reale.append(nodo)
            self.vettore_reale = nuovi_reale
            self._ricava_corrente()
            # Non puliamo _selezionati: le pillole mantengono il colore della
            # selezione ma diventano non-cliccabili in quanto "vincolate".
            for chiave in self._selezionati:
                self._vincolati[chiave] = id(nodo)
            self._aggiorna_pillola_unificata()
            self._mostra("Divisione applicata.")
            return
        # moltiplicazione
        if not callable(_lib_genera_moltiplicazione_inversa):
            raise RuntimeError("Motore algebra non disponibile.")
        if len(indici) > 3:
            raise ValueError(
                "Massimo 3 monomi selezionabili per la moltiplicazione."
            )
        mappa_selezionati: dict[tuple, Fraction] = {}
        for monomio_alg in selezionati:
            mappa_selezionati[monomio_alg.parti] = (
                mappa_selezionati.get(monomio_alg.parti, Fraction(0))
                + monomio_alg.coefficiente
            )
        selezionati = [
            _lib_MonomioAlgebrico(coefficiente, parti)
            for parti, coefficiente in mappa_selezionati.items()
            if coefficiente != 0
        ]
        if not selezionati:
            return
        # polinomio_totale = selezionati + esistenti: l'algoritmo genera un
        # prodotto (livello 1) piu' gli esterni, conservando il valore totale.
        polinomio_totale = [*selezionati, *esistenti_termi]
        tipo_eff = (
            "interi"
            if all(m.coefficiente.denominator == 1 for m in polinomio_totale)
            else "frazioni"
        )
        nodo, esterni = _lib_genera_moltiplicazione_inversa(
            polinomio_totale, selezionati, tipo_numero=tipo_eff,
        )
        self.vettore_reale = [nodo] + [
            monomio_alg.a_nodo() for monomio_alg in esterni
        ]
        self._ricava_corrente()
        for chiave in self._selezionati:
            self._vincolati[chiave] = id(nodo)
        # Non puliamo _selezionati: le pillole mantengono il colore della
        # selezione ma diventano non-cliccabili in quanto "vincolate".
        self._aggiorna_pillola_unificata()
        self._mostra("Moltiplicazione applicata.")

    def _elimina_operazione(self, nodo_display: NodoTermine) -> None:
        """Rimuove un passaggio dalla GUI e dal vettore reale."""
        base = nodo_display.nodo_base
        self._operazioni_display = [
            operazione
            for operazione in self._operazioni_display
            if operazione is not base
        ]
        for chiave, operazione_id in list(self._vincolati.items()):
            if operazione_id == id(base):
                del self._vincolati[chiave]
        try:
            if not callable(_lib_valuta_polinomio):
                raise RuntimeError("Valutatore algebrico non disponibile.")
            quoziente = _lib_valuta_polinomio(base).normalizzato()
        except Exception:
            # Non eliminabile in sicurezza: meglio non alterare il totale.
            return
        nuovi = [monomio_alg.a_nodo() for monomio_alg in quoziente.termini] or [
            {"tipo": "numero", "valore": 0}
        ]
        for indice, elemento in enumerate(self.vettore_reale):
            if elemento is base:
                self.vettore_reale[indice:indice + 1] = nuovi
                break
        self._ricava_corrente()
        self._mostra("Passaggio eliminato.")

    def _elimina_riga(self, _nodo: NodoTermine) -> None:
        self.vettore_corrente = []
        self.vettore_reale = []
        self._operazioni_display = []
        self._selezionati.clear()
        self._vincolati.clear()
        self._mostra("Espressione eliminata.")

    def _rigenera_riga(self, nodo: NodoTermine) -> None:
        try:
            if not callable(_lib_MonomioAlgebrico):
                raise RuntimeError("Motore algebra non disponibile.")
            indice = next(
                (
                    i
                    for i, elemento in enumerate(self.vettore_reale)
                    if elemento is nodo.nodo_base
                ),
                None,
            )
            if indice is None:
                self._genera()
                return
            monomio = _lib_MonomioAlgebrico.da_nodo(self.vettore_reale[indice])
            coefficiente = Fraction(
                _intero_random(-9, 9), random.choice([1, 2, 3, 4, 5, 6])
            )
            if coefficiente == 0:
                coefficiente = Fraction(1)
            self.vettore_reale[indice] = _lib_MonomioAlgebrico(
                coefficiente, monomio.parti
            ).a_nodo()
            self._ricava_corrente()
            self._mostra("Monomio rigenerato.")
        except Exception as exc:
            QMessageBox.warning(self, "Algebra", str(exc))


class StudioEspressioniWidget(QWidget):
    """Widget riusabile: contiene lavagna, soluzioni e salvataggio VLIB.

    La logica è la stessa dello studio storico; la differenza è solo il
    contenitore Qt, necessario per integrare lo strumento nella pagina
    «Genera esercizi» senza aprire una seconda applicazione.
    """

    espressione_pronta = Signal(list)
    tipo_cambiato = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)

        self.radice: NodoTermine | None = None
        self.tipo_numero_corrente: str = "frazioni"
        self._contatore_colore: int = 0
        self._modalita_bloccata: bool = False

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        # Altezza aderente al contenuto minimo: evita che la scheda più alta
        # (Librerie) imponga l'altezza anche a Lavagna e Soluzioni.
        politica_tabs = tabs.sizePolicy()
        politica_tabs.setVerticalPolicy(QSizePolicy.Minimum)
        tabs.setSizePolicy(politica_tabs)

        tab_lavagna = QWidget()
        lay_lav = QHBoxLayout(tab_lavagna)
        lay_lav.setContentsMargins(5, 5, 5, 5)
        lay_lav.setSpacing(5)

        splitter = QSplitter(Qt.Horizontal)
        lay_lav.addWidget(splitter)

        sx_widget = QWidget()
        lay_sx = QVBoxLayout(sx_widget)
        lay_sx.setContentsMargins(2, 2, 2, 2)
        lay_sx.setSpacing(4)

        # "Selettore" storico: duplicava soltanto il combo "Tipo" qui sotto.
        # L'oggetto resta disponibile per compatibilita', ma non occupa piu'
        # spazio nella colonna sinistra.
        self.albero_selettori = QTreeWidget()
        self.albero_selettori.setHeaderLabels(["Selettore"])
        self.albero_selettori.setMaximumHeight(125)
        item_esp = QTreeWidgetItem(self.albero_selettori, ["Espressioni"])
        QTreeWidgetItem(item_esp, ["Interi"])
        QTreeWidgetItem(item_esp, ["Frazioni"])
        self.albero_selettori.expandAll()
        self.albero_selettori.itemClicked.connect(self._on_albero_clic)
        self.albero_selettori.hide()

        box_avvio = QGroupBox("Radice (random)")
        form_avvio = QFormLayout(box_avvio)
        form_avvio.setContentsMargins(6, 3, 6, 3)
        form_avvio.setVerticalSpacing(3)

        self.combo_tipo_avvio = QComboBox()
        self.combo_tipo_avvio.addItems(["frazioni", "interi"])

        self.combo_modalita = QComboBox()
        self.combo_modalita.addItems(["Aritmetica", "Algebra"])
        self.combo_sottotipo_algebra = QComboBox()
        self.combo_sottotipo_algebra.addItems(["Espressioni", "Equazioni"])
        self.combo_sottotipo_algebra.hide()

        self.btn_genera_risultato = QPushButton("Prima generazione")
        self.btn_genera_risultato.clicked.connect(self._prima_generazione)

        form_avvio.addRow("Tipo:", self.combo_tipo_avvio)
        form_avvio.addRow("Modalità:", self.combo_modalita)
        form_avvio.addRow("Algebra:", self.combo_sottotipo_algebra)
        form_avvio.addRow("", self.btn_genera_risultato)
        self.chk_blocca = QCheckBox("Blocca espressione")
        form_avvio.addRow("", self.chk_blocca)
        lay_sx.addWidget(box_avvio)
        self.chk_shuffle = QCheckBox("Shuffle generale")
        self.chk_shuffle.setChecked(True)
        lay_sx.addWidget(self.chk_shuffle)
        lay_sx.addStretch()

        splitter.addWidget(sx_widget)

        dx_widget = QWidget()
        lay_dx = QVBoxLayout(dx_widget)
        lay_dx.setContentsMargins(2, 2, 2, 2)
        lay_dx.setSpacing(3)

        self.lbl_risultato_alto = QLabel("Radice — Risultato: —")
        self.lbl_risultato_alto.setStyleSheet(
            "background:#ffffff; color:#111111; border:1px solid #c5c5c5; padding:3px 8px; font-weight:bold;"
        )
        lay_dx.addWidget(self.lbl_risultato_alto)

        self.lavagna_albero = LavagnaAlberoWidget(self)
        self.lavagna_albero.termine_cliccato.connect(self._clic_su_termine)
        self.lavagna_albero.elimina_sottoalbero_richiesto.connect(self._elimina_sottoalbero)
        self.lavagna_albero.rigenera_sottoalbero_richiesto.connect(self._rigenera_sottoalbero)
        lay_dx.addWidget(self.lavagna_albero, stretch=3)

        box_gen = QGroupBox("Espressione generale completa (come su HTML esercizio)")
        lay_gen = QVBoxLayout(box_gen)
        lay_gen.setContentsMargins(6, 3, 6, 3)
        self.vista_espressione_generale = VistaFormulaHtml(min_h=64, max_h=105, font_size=18, parent=self)
        lay_gen.addWidget(self.vista_espressione_generale)
        lay_dx.addWidget(box_gen, stretch=1)
        self.box_gen = box_gen

        box_test = QGroupBox("Testa equazione")
        lay_test = QHBoxLayout(box_test)
        lay_test.setContentsMargins(6, 3, 6, 3)
        self.btn_testa = QPushButton("Testa equazione")
        self.spin_test = QSpinBox()
        self.spin_test.setRange(1, 1000)
        self.spin_test.setValue(100)
        self.spin_range_min = QSpinBox()
        self.spin_range_min.setRange(-999, 0)
        self.spin_range_min.setValue(-10)
        self.spin_range_max = QSpinBox()
        self.spin_range_max.setRange(0, 999)
        self.spin_range_max.setValue(10)
        self.lbl_test = QLabel("—")
        lay_test.addWidget(self.btn_testa)
        lay_test.addWidget(QLabel("Versioni:"))
        lay_test.addWidget(self.spin_test)
        lay_test.addWidget(QLabel("Range:"))
        lay_test.addWidget(self.spin_range_min)
        lay_test.addWidget(self.spin_range_max)
        lay_test.addWidget(self.lbl_test)
        lay_test.addStretch()
        lay_dx.addWidget(box_test)
        self.box_test = box_test

        self.algebra_tab = AlgebraTab(self)
        self.algebra_tab.imposta_shuffle(self.chk_shuffle.isChecked())
        self.algebra_tab.hide()
        lay_dx.addWidget(self.algebra_tab, stretch=3)

        splitter.addWidget(dx_widget)
        splitter.setSizes([240, 900])

        tabs.addTab(tab_lavagna, "Lavagna AST")

        self.pannello_soluzioni = PannelloSoluzioniWidget()
        tabs.addTab(self.pannello_soluzioni, "Soluzioni")

        cartella_lib = self._cartella_librerie_default()
        self.pannello_librerie = PannelloLibrerieVlibWidget(
            cartella_lib,
            studio_radice=self.radice,
            pannello_soluzioni=self.pannello_soluzioni,
        )
        self.pannello_librerie.set_studio_radice(self.radice)
        tabs.addTab(self.pannello_librerie, "Librerie & Salvataggio")

        self.tabs = tabs
        self.espressione_pronta.connect(self.pannello_soluzioni.carica_espressione)
        self.algebra_tab.espressione_generata.connect(
            self.pannello_soluzioni.carica_espressione_algebrica
        )
        self.tipo_cambiato.connect(self.pannello_librerie.imposta_tipo_corrente)
        self.combo_modalita.currentTextChanged.connect(self._cambia_modalita)
        self.combo_sottotipo_algebra.currentTextChanged.connect(
            self._cambia_sottotipo_algebra
        )
        self.combo_tipo_avvio.currentTextChanged.connect(
            self.algebra_tab.imposta_tipo_numero
        )
        self.chk_blocca.stateChanged.connect(self._cambia_blocco)
        self.btn_testa.clicked.connect(self._testa_equazione)
        self.chk_shuffle.stateChanged.connect(self._cambia_shuffle)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(tabs)

    def _cartella_librerie_default(self) -> Path:
        # Percorso di default storico; l'integrazione Verifichissimo può
        # sovrascriverlo tramite imposta_cartella_librerie().
        return Path(__file__).resolve().parent / "Dati" / "Librerie"

    def imposta_cartella_librerie(self, cartella: Path | str) -> None:
        cartella = Path(cartella)
        self.pannello_librerie.cartella_librerie = cartella
        try:
            cartella.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        self.pannello_librerie._ricarica_librerie_esistenti()

    def _on_albero_clic(self, item: QTreeWidgetItem, _col: int) -> None:
        testo = item.text(0).lower()
        if "interi" in testo:
            self.combo_tipo_avvio.setCurrentText("interi")
        elif "frazioni" in testo:
            self.combo_tipo_avvio.setCurrentText("frazioni")

    def _genera_radice_random(self) -> None:
        try:
            tipo = self.combo_tipo_avvio.currentText()
            self.tipo_numero_corrente = tipo
            self.tipo_cambiato.emit(tipo)
            self._contatore_colore = 0

            ris = _estrai_valore_casuale(tipo)
            self.radice = NodoTermine(
                profondita=1,
                valore=ris,
                nodo_base=_nodo_da_fraction(ris),
                parametri={"n_termini": 4, "n_prodotti": 1, "num_max": 10, "max_den": 33, "soglia_segno": 30},
                racchiudi_parentesi=False,
                indice_colore=-1,
            )
            self._ridisegna_lavagna()
        except Exception as exc:
            QMessageBox.critical(self, "Errore generazione radice", f"{exc}\n\n{traceback.format_exc()}")

    def _clic_su_termine(self, nodo: NodoTermine) -> None:
        try:
            if self._modalita_bloccata:
                self._alterna_eliminazione(nodo)
                return
            dlg = DialogoOpzioniTermine(
                valore_bersaglio=nodo.valore,
                tipo_numero=self.tipo_numero_corrente,
                parametri_iniziali=nodo.parametri,
                parent=self,
            )
            if dlg.exec() == QDialog.Accepted and dlg.vettore_anteprima:
                params = dlg.parametri_correnti()
                nodo.parametri = params
                nodo.racchiudi_parentesi = bool(params.get("racchiudi_parentesi", True))
                if nodo.indice_colore < 0:
                    nodo.indice_colore = self._contatore_colore
                    self._contatore_colore += 1
                # Conservazione non distruttiva: la riga genitore resta
                # intatta. L'espansione viene registrata solo come sotto-albero
                # del nodo cliccato (profondita/genitore/figli), senza
                # sincronizzare il gruppo nel nodo_base del padre.
                nodo.espansione = [
                    NodoTermine(
                        profondita=nodo.profondita + 1,
                        valore=_valore_da_nodo_o_fraction(el),
                        nodo_base=el,
                        parametri=dict(params),
                        racchiudi_parentesi=True,
                        indice_colore=-1,
                        genitore=nodo,
                    )
                    for el in dlg.vettore_anteprima
                ]
                self._ridisegna_lavagna()
        except Exception as exc:
            QMessageBox.critical(self, "Errore espansione", f"{exc}\n\n{traceback.format_exc()}")

    def _elimina_sottoalbero(self, nodo: NodoTermine) -> None:
        if self.radice is None:
            return
        if nodo is self.radice:
            self.radice.svuota_sottoalberi()
            self.radice = None
        else:
            nodo.svuota_sottoalberi()
        self._ridisegna_lavagna()

    def _rigenera_sottoalbero(self, nodo: NodoTermine) -> None:
        try:
            if self.radice is None:
                return
            if nodo is self.radice and not nodo.espansione:
                nuovo_n = _estrai_valore_casuale(self.tipo_numero_corrente)
                self.radice.valore = nuovo_n
                self.radice.nodo_base = _nodo_da_fraction(nuovo_n)
            else:
                nodo.rigenera_ricorsivo(self.tipo_numero_corrente)
            self._ridisegna_lavagna()
        except Exception as exc:
            QMessageBox.critical(self, "Errore refresh", f"{exc}\n\n{traceback.format_exc()}")

    # Alias storici deprecati: riguardano la PROFONDITÀ AST, non la DIFFICOLTA.
    _genera_livello_1_random = _genera_radice_random
    _elimina_livello_e_sotto = _elimina_sottoalbero
    _refresh_livello_e_sotto = _rigenera_sottoalbero

    def _ridisegna_lavagna(self) -> None:
        self.pannello_librerie.set_studio_radice(self.radice)
        if not self.radice:
            self.lbl_risultato_alto.setText("Radice — Risultato: —")
            self.lavagna_albero.disegna_albero(None)
            self.vista_espressione_generale.imposta_contenuto("")
            return

        self.lavagna_albero.disegna_albero(self.radice)

        esp_completa = ricostruisci_espressione_completa(self.radice)
        if (
            esp_completa
            and self.chk_shuffle.isChecked()
            and callable(_lib_shuffle_matematico)
        ):
            esp_completa = _lib_shuffle_matematico(esp_completa)
        if esp_completa:
            if self._modalita_bloccata:
                totale = _calcola_totale_sicuro(esp_completa)
                self.lbl_risultato_alto.setText(f"Radice — Risultato: {totale}")
            else:
                self.lbl_risultato_alto.setText(
                    f"Radice — Risultato: {self.radice.valore}"
                )
            mml = _mostra_espressione_sicura(esp_completa)
            self.vista_espressione_generale.imposta_contenuto(mml)
            self.espressione_pronta.emit(esp_completa)
        elif self._modalita_bloccata:
            # Tutti i termini del livello sono stati eliminati: il vettore è
            # vuoto e l'espressione vale zero, ma le pillole restano in GUI.
            self.lbl_risultato_alto.setText("Radice — Risultato: 0")
            self.vista_espressione_generale.imposta_contenuto(
                _mostra_espressione_sicura([{"tipo": "numero", "valore": 0}])
            )
            self.espressione_pronta.emit([])

    def _apri_sezione_salvataggio(self) -> None:
        self.pannello_librerie.set_studio_radice(self.radice)
        self.tipo_cambiato.emit(self.tipo_numero_corrente)
        self.tabs.setCurrentWidget(self.pannello_librerie)

    def _cambia_modalita(self, modalita: str) -> None:
        """Aritmetica = lavagna numerica; Algebra = pannello polinomiale."""
        algebra = modalita == "Algebra"
        self.combo_sottotipo_algebra.setVisible(algebra)
        self.lbl_risultato_alto.setVisible(not algebra)
        self.lavagna_albero.setVisible(not algebra)
        self.box_gen.setVisible(not algebra)
        self.box_test.setVisible(not algebra)
        self.chk_blocca.setVisible(not algebra)
        self.algebra_tab.setVisible(algebra)
        if algebra:
            self.algebra_tab.imposta_tipo_numero(self.combo_tipo_avvio.currentText())
            self._cambia_sottotipo_algebra(
                self.combo_sottotipo_algebra.currentText()
            )

    def _cambia_sottotipo_algebra(self, sottotipo: str) -> None:
        self.algebra_tab.imposta_sottotipo(sottotipo)

    def _prima_generazione(self) -> None:
        """Unico ingresso: smista all'algebra o all'aritmetica secondo il selettore."""
        if self.combo_modalita.currentText() == "Algebra":
            self.algebra_tab._genera()
        else:
            self._genera_radice_random()

    def _cambia_blocco(self, *_args: Any) -> None:
        """Attiva/disattiva la modalità bloccata."""
        self._modalita_bloccata = self.chk_blocca.isChecked()
        self.btn_genera_risultato.setEnabled(not self._modalita_bloccata)
        self.combo_modalita.setEnabled(not self._modalita_bloccata)
        self.combo_tipo_avvio.setEnabled(not self._modalita_bloccata)
        self.lavagna_albero.setToolTip(
            "Modalità bloccata: clicca una pillola del livello più alto per eliminarla o ripristinarla."
            if self._modalita_bloccata
            else ""
        )
        if self.radice is not None:
            self._ridisegna_lavagna()

    def _cambia_shuffle(self, *_args: Any) -> None:
        """Attiva/disattiva lo shuffle matematico della vista e del risolutore."""
        self.algebra_tab.imposta_shuffle(self.chk_shuffle.isChecked())
        if self.radice is not None:
            self._ridisegna_lavagna()

    def _nodi_livello_reale(self) -> list[NodoTermine]:
        """Termini del livello reale più alto (non i livelli grafici annidati)."""
        if self.radice is None:
            return []
        return list(self.radice.espansione) if self.radice.espansione else [self.radice]

    def _alterna_eliminazione(self, nodo: NodoTermine) -> None:
        if not any(figlio is nodo for figlio in self._nodi_livello_reale()):
            QMessageBox.information(
                self,
                "Espressione bloccata",
                "Si possono eliminare o ripristinare solo i termini del livello reale più alto.",
            )
            return
        nodo.eliminato = not nodo.eliminato
        self._ridisegna_lavagna()

    def _verifica_range_svolgimento(
        self, vettore: list[dict], limite_min: int, limite_max: int
    ) -> None:
        """Solleva ValueError se un passaggio esce dal range o vale zero."""
        corrente = vettore
        modalita = self.pannello_soluzioni.modalita_attiva()
        for _ in range(300):
            valore = Fraction(_calcola_totale_sicuro(corrente))
            if valore == 0 or not (limite_min <= valore <= limite_max):
                raise ValueError("Passaggio fuori range.")
            nuovo = _esegui_passo_sicuro(
                corrente,
                per_priorita=(modalita == "livelli"),
                gerarchico=(modalita == "gerarchico_ast"),
            )
            if nuovo == corrente:
                return
            corrente = nuovo
        raise ValueError("Svolgimento non convergente.")

    def _testa_equazione(self) -> None:
        """Genera N versioni e misura la percentuale senza alcun rigetto."""
        tentativi = self.spin_test.value()
        limite_min = self.spin_range_min.value()
        limite_max = self.spin_range_max.value()
        if limite_min >= limite_max:
            QMessageBox.warning(
                self, "Testa equazione", "Il range minimo deve essere minore del massimo."
            )
            return
        tipo = self.tipo_numero_corrente
        max_den = getattr(self.pannello_librerie, "MAX_DEN_PREDEFINITO", 40)
        schema = (
            serializza_struttura_ast(self.radice)
            if self.radice is not None
            else None
        )
        successi = 0
        for _ in range(tentativi):
            try:
                if schema is not None and callable(_lib_genera_espressione_da_struttura):
                    vettore = _lib_genera_espressione_da_struttura(
                        schema, tipo_numero=tipo, max_den=max_den
                    )
                elif callable(_lib_genera_espressione):
                    vettore = _lib_genera_espressione(
                        tipo_numero=tipo, max_den=max_den
                    )
                else:
                    raise RuntimeError("Generatore non disponibile.")
                self._verifica_range_svolgimento(vettore, limite_min, limite_max)
                successi += 1
            except Exception:
                # Ogni rigetto interrompe la prova: si passa alla successiva.
                continue
        percentuale = 100.0 * successi / tentativi if tentativi else 0.0
        self._aggiorna_percentuale(percentuale)

    @staticmethod
    def _colore_percentuale(percentuale: float) -> QColor:
        """Gradiente rosso (0%) → giallo/arancio (50%) → verde (100%)."""
        rosso = QColor(220, 38, 38)
        arancio = QColor(245, 158, 11)
        verde = QColor(22, 163, 74)
        if percentuale <= 50.0:
            t = max(0.0, percentuale) / 50.0
            inizio, fine = rosso, arancio
        else:
            t = min(100.0, percentuale - 50.0) / 50.0
            inizio, fine = arancio, verde
        return QColor(
            round(inizio.red() + (fine.red() - inizio.red()) * t),
            round(inizio.green() + (fine.green() - inizio.green()) * t),
            round(inizio.blue() + (fine.blue() - inizio.blue()) * t),
        )

    def _aggiorna_percentuale(self, percentuale: float) -> None:
        colore = self._colore_percentuale(percentuale)
        self.lbl_test.setText(f"{percentuale:.0f}%")
        self.lbl_test.setStyleSheet(
            f"color: rgb({colore.red()}, {colore.green()}, {colore.blue()}); "
            "font-weight: bold; font-size: 14pt;"
        )


class StudioEspressioniWindow(QMainWindow):
    """Compatibilità standalone: ospita il widget riusabile in una finestra."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Crea Esercizi — Riquadri a Colori")
        self.resize(1160, 740)
        self.widget = StudioEspressioniWidget(self)
        self.setCentralWidget(self.widget)
        # Compatibilità con i segnali usati dal widget storico.
        self.espressione_pronta = self.widget.espressione_pronta
        self.tipo_cambiato = self.widget.tipo_cambiato


def main() -> int:
    app = QApplication(sys.argv)
    finestra = StudioEspressioniWindow()
    finestra.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())