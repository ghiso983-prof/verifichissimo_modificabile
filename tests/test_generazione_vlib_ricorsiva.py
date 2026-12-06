"""Test comportamentale reale per la serializzazione ed esecuzione ricorsiva `.vlib`.

Verifica l'intera catena:
1. Albero ``NodoTermine`` con conteggi asimmetrici (es. Sottonodo A = 6 termini,
   Sottonodo B = 4 termini, sia interi sia frazioni con annidamento AST).
2. Salvataggio tramite ``PannelloLibrerieVlibWidget._blocco_esercizio_vlib`` (e
   ``StudioEspressioniWidget`` -> ``serializza_struttura_ast``).
3. Caricamento ed esecuzione per 10 generazioni consecutive tramite
   ``carica_libreria_vlib`` ed ``EsecutoreLibrerieVlb``.
4. Ispezione indipendente del MathML/AST generato: conteggio esatto dei
   termini in ogni sottonodo (10/10) e valutazione aritmetica esatta con
   ``fractions.Fraction``.

Eseguire con::

    python -B tests/test_generazione_vlib_ricorsiva.py
"""

from __future__ import annotations

import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication  # noqa: E402

_APP = QApplication.instance() or QApplication([])

from Configurazione.librerie_vlib import (  # noqa: E402
    EsecutoreLibrerieVlb,
    analizza_file,
    carica_libreria_vlib,
)
from metodi.calcoli import numero, prodotto  # noqa: E402
from metodi.generazione import genera_espressione_da_struttura  # noqa: E402
from studio_espressioni import (  # noqa: E402
    EsercizioRandomVlib,
    NodoTermine,
    PannelloLibrerieVlibWidget,
    StudioEspressioniWidget,
    serializza_struttura_ast,
)


# ---------------------------------------------------------------------------
# Parser/valutatore MathML indipendente (nessun riuso di metodi.calcoli)
# ---------------------------------------------------------------------------
def _estrai_nodo_math(html_testo: str) -> ET.Element:
    match = re.search(r"<math\b[^>]*>.*?</math>", html_testo, flags=re.DOTALL)
    assert match is not None, f"Tag <math> assente nell'output: {html_testo!r}"
    return ET.fromstring(match.group(0))


def _token_da_mrow(mrow: ET.Element) -> list:
    """Converte i figli di un ``<mrow>`` in token strutturati.

    Ogni elemento restituito è:
    - ``("num", Fraction)``
    - ``("op", "+")`` / ``("op", "-")`` / ``("op", "*")``
    - ``("paren", lista_termini_additivi)``
    """
    figli = list(mrow)
    idx = 0
    tokens: list = []

    def _leggi_atomo(el: ET.Element) -> tuple[str, object]:
        tag = el.tag.split("}")[-1]
        if tag == "mn":
            return ("num", Fraction(int((el.text or "").strip()), 1))
        if tag == "mfrac":
            sub = list(el)
            assert len(sub) == 2, f"mfrac malformato: {ET.tostring(el, encoding='unicode')}"
            _, n_val = _leggi_atomo(sub[0])
            _, d_val = _leggi_atomo(sub[1])
            assert isinstance(n_val, Fraction) and isinstance(d_val, Fraction)
            return ("num", n_val / d_val)
        if tag == "mrow":
            return ("paren", _parsa_somma_da_tokens(_token_da_mrow(el)))
        if tag == "mo":
            simbolo = (el.text or "").strip()
            if simbolo in ("−", "-", "&minus;"):
                return ("op", "-")
            if simbolo in ("+",):
                return ("op", "+")
            if simbolo in ("⋅", "·", "*", "&middot;"):
                return ("op", "*")
            return ("mo", simbolo)
        raise AssertionError(f"Tag MathML inatteso: <{tag}>")

    while idx < len(figli):
        el = figli[idx]
        tag = el.tag.split("}")[-1]
        if tag == "mo" and (el.text or "").strip() == "(":
            # Trova la parentesi chiusa corrispondente
            profondita_par = 1
            interno: list = []
            idx += 1
            while idx < len(figli) and profondita_par > 0:
                cor = figli[idx]
                c_tag = cor.tag.split("}")[-1]
                c_txt = (cor.text or "").strip() if c_tag == "mo" else ""
                if c_tag == "mo" and c_txt == "(":
                    profondita_par += 1
                    interno.append(("mo", "("))
                elif c_tag == "mo" and c_txt == ")":
                    profondita_par -= 1
                    if profondita_par > 0:
                        interno.append(("mo", ")"))
                elif profondita_par == 1 and c_tag == "mrow":
                    tokens_interni = _token_da_mrow(cor)
                    # Un mrow dentro parentesi contiene l'intera sotto-espressione
                    if len(figli) > idx + 1 and (figli[idx + 1].text or "").strip() == ")":
                        pass
                    interno.extend(tokens_interni)
                else:
                    tok = _leggi_atomo(cor)
                    interno.append(tok)
                idx += 1
            assert profondita_par == 0, "Parentesi '(' non bilanciata nel MathML"
            tokens.append(("paren", _parsa_somma_da_tokens(interno)))
            continue
        tokens.append(_leggi_atomo(el))
        idx += 1
    return tokens


def _parsa_somma_da_tokens(tokens: list) -> list[dict]:
    """Raggruppa una sequenza piatta di token in termini additivi e fattori."""
    termini: list[dict] = []
    segno_corrente = 1
    fattori_correnti: list[dict] = []
    attesa_fattore = False

    def _chiudi_termine() -> None:
        nonlocal fattori_correnti, segno_corrente, attesa_fattore
        if not fattori_correnti:
            return
        if len(fattori_correnti) == 1:
            nodo = dict(fattori_correnti[0])
            nodo["segno"] = nodo.get("segno", 1) * segno_corrente
            termini.append(nodo)
        else:
            termini.append({
                "tipo": "prodotto",
                "segno": segno_corrente,
                "fattori": list(fattori_correnti),
            })
        fattori_correnti = []
        segno_corrente = 1
        attesa_fattore = False

    i = 0
    while i < len(tokens):
        tipo, val = tokens[i]
        if tipo == "op" and val == "*":
            attesa_fattore = True
            i += 1
            continue
        if tipo == "op" and val in ("+", "-"):
            if attesa_fattore or not fattori_correnti:
                if val == "-":
                    segno_corrente *= -1
            else:
                _chiudi_termine()
                if val == "-":
                    segno_corrente = -1
            i += 1
            continue
        if tipo == "num":
            fattori_correnti.append({"tipo": "num", "valore": val})
            attesa_fattore = False
            i += 1
            continue
        if tipo == "paren":
            fattori_correnti.append({"tipo": "gruppo", "elementi": val})
            attesa_fattore = False
            i += 1
            continue
        if tipo == "mo" and val == "(":
            prof = 1
            sub: list = []
            i += 1
            while i < len(tokens) and prof > 0:
                if tokens[i] == ("mo", "("):
                    prof += 1
                    sub.append(tokens[i])
                elif tokens[i] == ("mo", ")"):
                    prof -= 1
                    if prof > 0:
                        sub.append(tokens[i])
                else:
                    sub.append(tokens[i])
                i += 1
            fattori_correnti.append({"tipo": "gruppo", "elementi": _parsa_somma_da_tokens(sub)})
            attesa_fattore = False
            continue
        raise AssertionError(f"Token inatteso nel parser MathML: {(tipo, val)!r}")

    _chiudi_termine()
    return termini


def parsa_espressione_mathml(html_testo: str) -> list[dict]:
    """Parsa ``testo`` HTML/MathML in una lista di termini additivi indipendente."""
    radice_math = _estrai_nodo_math(html_testo)
    figli = list(radice_math)
    assert len(figli) == 1 and figli[0].tag.split("}")[-1] == "mrow"
    return _parsa_somma_da_tokens(_token_da_mrow(figli[0]))


def valuta_albero_mathml(termini: list[dict]) -> Fraction:
    """Calcola il valore esatto di un AST parsato dal MathML usando solo Fraction."""
    def _val_nodo(n: dict) -> Fraction:
        t = n["tipo"]
        s = n.get("segno", 1)
        if t == "num":
            return s * n["valore"]
        if t == "prodotto":
            acc = Fraction(s, 1)
            for f in n["fattori"]:
                acc *= _val_nodo(f)
            return acc
        if t == "gruppo":
            return s * valuta_albero_mathml(n["elementi"])
        raise AssertionError(f"Tipo AST sconosciuto: {t}")

    return sum((_val_nodo(t) for t in termini), Fraction(0, 1))


# ---------------------------------------------------------------------------
# Costruttori di alberi NodoTermine asimmetrici
# ---------------------------------------------------------------------------
def _nodo_foglia(val: int | Fraction, profondita: int, genitore: NodoTermine | None = None) -> NodoTermine:
    f = Fraction(val)
    return NodoTermine(
        profondita=profondita,
        valore=f,
        nodo_base=numero(f),
        genitore=genitore,
    )


def _nodo_prodotto_semplice(a: int, b: int, profondita: int, genitore: NodoTermine | None = None) -> NodoTermine:
    p = NodoTermine(
        profondita=profondita,
        valore=Fraction(a * b, 1),
        nodo_base=prodotto(numero(a), numero(b)),
        genitore=genitore,
    )
    p.assicura_fattori()
    return p


def costruisci_albero_asimmetrico_interi() -> NodoTermine:
    """Albero NodoTermine con Sottonodo A = 6 termini e Sottonodo B = 4 termini."""
    radice = NodoTermine(
        profondita=1,
        valore=Fraction(15, 1),
        nodo_base=numero(15),
        parametri={"n_termini": 2, "n_prodotti": 0, "num_max": 9, "applica_shuffle": True},
        racchiudi_parentesi=False,
    )
    nodo_a = NodoTermine(
        profondita=2,
        valore=Fraction(9, 1),
        nodo_base=numero(9),
        parametri={"n_termini": 6, "n_prodotti": 1, "num_max": 9, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=radice,
    )
    nodo_a.espansione = [
        _nodo_prodotto_semplice(2, 3, 3, nodo_a),
        _nodo_foglia(1, 3, nodo_a),
        _nodo_foglia(-2, 3, nodo_a),
        _nodo_foglia(3, 3, nodo_a),
        _nodo_foglia(-1, 3, nodo_a),
        _nodo_foglia(2, 3, nodo_a),
    ]

    nodo_b = NodoTermine(
        profondita=2,
        valore=Fraction(6, 1),
        nodo_base=numero(6),
        parametri={"n_termini": 4, "n_prodotti": 1, "num_max": 9, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=radice,
    )
    nodo_b.espansione = [
        _nodo_prodotto_semplice(1, 4, 3, nodo_b),
        _nodo_foglia(3, 3, nodo_b),
        _nodo_foglia(-2, 3, nodo_b),
        _nodo_foglia(1, 3, nodo_b),
    ]

    radice.espansione = [nodo_a, nodo_b]
    return radice


def costruisci_albero_asimmetrico_frazioni_3_profondita() -> NodoTermine:
    """Albero frazionario: A = 6 termini, B = 4 termini (uno espanso a 3 termini)."""
    radice = NodoTermine(
        profondita=1,
        valore=Fraction(1, 2),
        nodo_base=numero(Fraction(1, 2)),
        parametri={"n_termini": 2, "n_prodotti": 0, "num_max": 8, "max_den": 36, "applica_shuffle": True},
        racchiudi_parentesi=False,
    )
    nodo_a = NodoTermine(
        profondita=2,
        valore=Fraction(1, 4),
        nodo_base=numero(Fraction(1, 4)),
        parametri={"n_termini": 6, "n_prodotti": 1, "num_max": 8, "max_den": 36, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=radice,
    )
    nodo_a.espansione = [
        _nodo_prodotto_semplice(1, 1, 3, nodo_a),
        _nodo_foglia(Fraction(1, 2), 3, nodo_a),
        _nodo_foglia(Fraction(-1, 2), 3, nodo_a),
        _nodo_foglia(Fraction(1, 4), 3, nodo_a),
        _nodo_foglia(Fraction(-1, 4), 3, nodo_a),
        _nodo_foglia(Fraction(-3, 4), 3, nodo_a),
    ]

    nodo_b = NodoTermine(
        profondita=2,
        valore=Fraction(1, 4),
        nodo_base=numero(Fraction(1, 4)),
        parametri={"n_termini": 4, "n_prodotti": 0, "num_max": 8, "max_den": 36, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=radice,
    )
    sotto_c = NodoTermine(
        profondita=3,
        valore=Fraction(1, 2),
        nodo_base=numero(Fraction(1, 2)),
        parametri={"n_termini": 3, "n_prodotti": 1, "num_max": 8, "max_den": 36, "applica_shuffle": True},
        racchiudi_parentesi=True,
        genitore=nodo_b,
    )
    sotto_c.espansione = [
        _nodo_prodotto_semplice(1, 1, 4, sotto_c),
        _nodo_foglia(Fraction(-1, 2), 4, sotto_c),
        _nodo_foglia(Fraction(0, 1), 4, sotto_c),
    ]
    nodo_b.espansione = [
        sotto_c,
        _nodo_foglia(Fraction(1, 4), 3, nodo_b),
        _nodo_foglia(Fraction(-1, 4), 3, nodo_b),
        _nodo_foglia(Fraction(-1, 4), 3, nodo_b),
    ]

    radice.espansione = [nodo_a, nodo_b]
    return radice


def _scrivi_libreria_da_blocco(cartella: Path, lib_id: str, blocco_es: str) -> Path:
    percorso = cartella / f"{lib_id}.vlib"
    contenuto = (
        f"LIBRERIA {lib_id}\n"
        f'NOME "Collaudo Ricorsivo {lib_id}"\n'
        f'DESCRIZIONE "Libreria generata per test comportamentale AST ricorsivo."\n'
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
        f"{blocco_es}"
        f"FINE LIBRERIA\n"
    )
    percorso.write_text(contenuto, encoding="utf-8")
    return percorso


# ---------------------------------------------------------------------------
# Esecuzione test comportamentali
# ---------------------------------------------------------------------------
def test_asimmetrico_interi_10_generazioni() -> None:
    radice = costruisci_albero_asimmetrico_interi()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        studio = StudioEspressioniWidget()
        studio.imposta_cartella_librerie(tmp_dir)
        studio.radice = radice
        studio.tipo_numero_corrente = "interi"
        studio.pannello_librerie.imposta_tipo_corrente("interi")
        studio._apri_sezione_salvataggio()
        assert studio.pannello_librerie._studio_radice is radice, (
            "StudioEspressioniWidget._apri_sezione_salvataggio non ha aggiornato _studio_radice"
        )

        item = EsercizioRandomVlib(
            nome="Asimmetrico_6_4_interi",
            descrizione="Sottonodo A da 6 termini e Sottonodo B da 4 termini.",
            livello_vlib="livellobase",
            tipo_numero="interi",
            modalita_salvataggio="nuova_libreria",
            libreria_target=str(tmp_dir / "collaudo_interi.vlib"),
            annidata=True,
            mescola=True,
            max_den=40,
            modalita_soluzione="gerarchico_ast",
        )
        blocco = studio.pannello_librerie._blocco_esercizio_vlib(item)
        assert "struttura_ast =" in blocco, "Il blocco .vlib non serializza struttura_ast"
        assert "DIFFICOLTA livellobase" in blocco, "Manca la direttiva DIFFICOLTA univoca"

        percorso_vlib = _scrivi_libreria_da_blocco(tmp_dir, "collaudo_interi", blocco)
        info_lib = carica_libreria_vlib("Matematica", percorso_vlib, None, radici=(tmp_dir,))
        lib_parsata = analizza_file(percorso_vlib)
        esecutore = EsecutoreLibrerieVlb()
        gen_esecutore = esecutore.funzione(lib_parsata, lib_parsata.esercizi[0])
        gen_loader = info_lib.livelli["livellobase"][0].funzione

        testi_generati: set[str] = set()
        struttura_salvata = lib_parsata.esercizi[0].dati["struttura_ast"]

        for giro in range(10):
            fn = gen_loader if giro % 2 == 0 else gen_esecutore
            testo, soluzione, risultato = fn()
            testi_generati.add(testo)

            # Ispezione diretta del vettore AST da struttura salvata
            vettore_ast = genera_espressione_da_struttura(
                struttura_salvata,
                tipo_numero="interi",
                max_den=40,
                mescola=True,
            )
            assert len(vettore_ast) == 2, f"Attesi 2 sottonodi radice AST, trovati {len(vettore_ast)}"
            assert len(vettore_ast[0]["elementi"]) == 6, (
                f"Vettore AST giro {giro + 1}: sottonodo A atteso 6, trovato {len(vettore_ast[0]['elementi'])}"
            )
            assert len(vettore_ast[1]["elementi"]) == 4, (
                f"Vettore AST giro {giro + 1}: sottonodo B atteso 4, trovato {len(vettore_ast[1]['elementi'])}"
            )

            # Ispezione reale dell'output MathML prodotto dall'esecutore .vlib
            termini_radice = parsa_espressione_mathml(testo)
            assert len(termini_radice) == 2, (
                f"Giro {giro + 1}: attesi 2 sottonodi top-level nel MathML, trovati {len(termini_radice)}"
            )
            gruppo_a, gruppo_b = termini_radice[0], termini_radice[1]
            assert gruppo_a["tipo"] == "gruppo" and gruppo_b["tipo"] == "gruppo"
            assert len(gruppo_a["elementi"]) == 6, (
                f"Giro {giro + 1}: Sottonodo A MathML ha {len(gruppo_a['elementi'])} termini invece di 6"
            )
            assert len(gruppo_b["elementi"]) == 4, (
                f"Giro {giro + 1}: Sottonodo B MathML ha {len(gruppo_b['elementi'])} termini invece di 4"
            )
            assert any(t["tipo"] == "prodotto" for t in gruppo_a["elementi"]), (
                f"Giro {giro + 1}: Sottonodo A deve contenere almeno 1 prodotto"
            )
            assert any(t["tipo"] == "prodotto" for t in gruppo_b["elementi"]), (
                f"Giro {giro + 1}: Sottonodo B deve contenere almeno 1 prodotto"
            )

            valore_reale = valuta_albero_mathml(termini_radice)
            assert valore_reale == Fraction(risultato), (
                f"Giro {giro + 1}: valutazione indipendente {valore_reale} != risultato {risultato}"
            )
            assert "<mn>" in soluzione and "Risultato:" in soluzione

        assert len(testi_generati) >= 5, (
            f"Le 10 generazioni sembrano troppo ripetitive: solo {len(testi_generati)} espressioni distinte"
        )
    print("PASS Scenario 1 (Interi, 10/10 generazioni: A=6 termini, B=4 termini)")


def test_asimmetrico_frazioni_3_profondita_10_generazioni() -> None:
    radice = costruisci_albero_asimmetrico_frazioni_3_profondita()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        pannello = PannelloLibrerieVlibWidget(tmp_dir, studio_radice=radice)
        item = EsercizioRandomVlib(
            nome="Asimmetrico_frazioni_annidato",
            descrizione="A=6 termini, B=4 termini con sotto-gruppo da 3 termini.",
            livello_vlib="livello1",
            tipo_numero="frazioni",
            modalita_salvataggio="nuova_libreria",
            libreria_target=str(tmp_dir / "collaudo_frazioni.vlib"),
            annidata=True,
            mescola=True,
            max_den=36,
            modalita_soluzione="livelli",
        )
        blocco = pannello._blocco_esercizio_vlib(item)
        percorso_vlib = _scrivi_libreria_da_blocco(tmp_dir, "collaudo_frazioni", blocco)
        info_lib = carica_libreria_vlib("Matematica", percorso_vlib, None, radici=(tmp_dir,))
        gen_fn = info_lib.livelli["livello1"][0].funzione

        for giro in range(10):
            testo, _soluzione, risultato = gen_fn()
            termini_radice = parsa_espressione_mathml(testo)
            assert len(termini_radice) == 2
            gruppo_a, gruppo_b = termini_radice
            assert gruppo_a["tipo"] == "gruppo" and len(gruppo_a["elementi"]) == 6, (
                f"Frazioni giro {giro + 1}: Sottonodo A ha {len(gruppo_a['elementi'])} termini invece di 6"
            )
            assert gruppo_b["tipo"] == "gruppo" and len(gruppo_b["elementi"]) == 4, (
                f"Frazioni giro {giro + 1}: Sottonodo B ha {len(gruppo_b['elementi'])} termini invece di 4"
            )
            primo_di_b = gruppo_b["elementi"][0]
            assert primo_di_b["tipo"] == "gruppo" and len(primo_di_b["elementi"]) == 3, (
                f"Frazioni giro {giro + 1}: Sottonodo C dentro B atteso 3 termini, trovato {primo_di_b}"
            )
            valore_reale = valuta_albero_mathml(termini_radice)
            assert valore_reale == Fraction(risultato), (
                f"Frazioni giro {giro + 1}: valore indipendente {valore_reale} != risultato {risultato}"
            )
    print("PASS Scenario 2 (Frazioni 3 profondità AST, 10/10 generazioni: A=6, B=4 con C=3)")


def test_fattore_prodotto_espanso_ricorsivo() -> None:
    """Verifica che anche un fattore espanso dentro un prodotto mantenga la struttura."""
    radice = NodoTermine(
        profondita=1,
        valore=Fraction(10, 1),
        nodo_base=numero(10),
        racchiudi_parentesi=False,
    )
    prod = _nodo_prodotto_semplice(2, 3, 2, radice)
    prod.fattori[0].espansione = [
        _nodo_foglia(1, 3, prod.fattori[0]),
        _nodo_foglia(1, 3, prod.fattori[0]),
        _nodo_foglia(0, 3, prod.fattori[0]),
    ]
    radice.espansione = [prod, _nodo_foglia(4, 2, radice)]

    schema = serializza_struttura_ast(radice)
    assert schema is not None
    for _ in range(10):
        vec = genera_espressione_da_struttura(schema, tipo_numero="interi")
        assert len(vec) == 2
        assert vec[0]["tipo"] == "prodotto" and len(vec[0]["fattori"]) == 2
        assert vec[0]["fattori"][0]["tipo"] == "gruppo"
        assert len(vec[0]["fattori"][0]["elementi"]) == 3
    print("PASS Scenario 3 (Prodotto con fattore espanso a 3 termini, 10/10)")


def test_aggiungi_in_memoria_e_salvataggio_su_file() -> None:
    """Verifica l'intero flusso UI: _aggiungi_in_memoria -> _salva_modifiche -> carica_libreria_vlib."""
    from PySide6.QtWidgets import QMessageBox

    radice = costruisci_albero_asimmetrico_interi()
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        pannello = PannelloLibrerieVlibWidget(tmp_dir, studio_radice=radice)
        pannello.imposta_tipo_corrente("interi")
        pannello.edit_nome_es.setText("Flusso Completo 6 4")
        pannello.edit_desc_es.setText("Verifica salvataggio completo da albero reale.")
        pannello.edit_nuova_lib_id.setText("flusso_completo")
        pannello.edit_nuova_lib_nome.setText("Flusso Completo")
        pannello.combo_modalita_sol.setCurrentText("passo")

        pannello._aggiungi_in_memoria()
        assert len(pannello.esercizi_memoria) == 1
        assert pannello.esercizi_memoria[0].struttura_ast is not None

        orig_info = QMessageBox.information
        orig_crit = QMessageBox.critical
        QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)  # type: ignore[assignment]
        QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.Ok)  # type: ignore[assignment]
        try:
            pannello._salva_modifiche()
        finally:
            QMessageBox.information = orig_info
            QMessageBox.critical = orig_crit

        percorso_salvato = tmp_dir / "flusso_completo.vlib"
        assert percorso_salvato.is_file(), "File .vlib non creato da _salva_modifiche"
        info_lib = carica_libreria_vlib("Matematica", percorso_salvato, None, radici=(tmp_dir,))
        gen_fn = info_lib.livelli["livellobase"][0].funzione
        for giro in range(10):
            testo, _sol, ris = gen_fn()
            termini = parsa_espressione_mathml(testo)
            assert len(termini) == 2
            assert len(termini[0]["elementi"]) == 6, f"Flusso giro {giro + 1}: A != 6"
            assert len(termini[1]["elementi"]) == 4, f"Flusso giro {giro + 1}: B != 4"
            assert valuta_albero_mathml(termini) == Fraction(ris)
    print("PASS Scenario 4 (Flusso completo _aggiungi_in_memoria -> _salva_modifiche, 10/10)")


if __name__ == "__main__":
    test_asimmetrico_interi_10_generazioni()
    test_asimmetrico_frazioni_3_profondita_10_generazioni()
    test_fattore_prodotto_espanso_ricorsivo()
    test_aggiungi_in_memoria_e_salvataggio_su_file()
    print("\nTUTTI I TEST COMPORTAMENTALI VLIB RICORSIVI SUPERATI (100% PASS)")
