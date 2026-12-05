"""Risolutore Gerarchico AST: risoluzione bottom-up dell'albero della lavagna.

Il modulo implementa un algoritmo di risoluzione **indipendente e selezionabile**
rispetto a quello storico. Lavora sempre su una copia profonda dell'albero
``NodoTermine``: la riga GUI originaria non viene mai mutata.

Nomenclatura ufficiale (Regola 1 Anti-Ambiguita'):
- **PROFONDITA' AST**: annidamento dei sotto-livelli dell'albero
  (``NodoTermine.profondita`` / ``NodoTermine.espansione``);
- **PRIORITA' ALGEBRICA**: ordine di svolgimento delle operazioni di una riga
  (prodotti e gruppi prima delle somme);
- **DIFFICOLTA'**: metadato didattico dei file ``.vlib``, non usato qui.

Logica bottom-up:
1. ogni sotto-livello (``NodoTermine.espansione``) e' trattato come una
   sub-espressione autonoma (una variabile temporanea);
2. la sub-espressione piu' profonda viene risolta per prima;
3. il valore ottenuto sostituisce il fattore/operando originario nella riga
   genitore;
4. la riga genitore viene svolta rispettando la priorita' algebrica fino al
   risultato finale.

Selezione del risolutore (la GUI resta invariata al 100%)::

    # storico (predefinito, retro-compatibile)
    $env:VERIFICHISSIMO_RISOLUTORE = "storico"

    # nuovo Risolutore Gerarchico AST
    $env:VERIFICHISSIMO_RISOLUTORE = "gerarchico_ast"

In alternativa, in Python::

    from risolutore_gerarchico_ast import risolvi, seleziona_risolutore

    seleziona_risolutore("gerarchico_ast")
    esito = risolvi(radice)                       # usa la selezione corrente
    esito = risolvi(radice, risolutore="storico") # selezione esplicita

Ingresso funzionale diretto al solo Risolutore Gerarchico AST::

    from risolutore_gerarchico_ast import risolvi_albero_gerarchico

    esito = risolvi_albero_gerarchico(radice)     # sempre gerarchico AST

Confronto rapido da riga di comando::

    python risolutore_gerarchico_ast.py --confronta
"""

from __future__ import annotations

import argparse
import copy
import math
import os
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Protocol, Sequence, runtime_checkable

from metodi.calcoli import calcolo_totale, numero, valore_elemento
from metodi.svolgimento import svolgimento_per_priorita


# ---------------------------------------------------------------------------
# Nomi e selezione del risolutore
# ---------------------------------------------------------------------------

NOME_RISOLUTORE_STORICO = "storico"
NOME_RISOLUTORE_GERARCHICO_AST = "gerarchico_ast"
VARIABILE_AMBIENTE_RISOLUTORE = "VERIFICHISSIMO_RISOLUTORE"
RISOLUTORI_DISPONIBILI = (
    NOME_RISOLUTORE_STORICO,
    NOME_RISOLUTORE_GERARCHICO_AST,
)

_ALIAS_RISOLUTORI = {
    "storico": NOME_RISOLUTORE_STORICO,
    "storico_piatto": NOME_RISOLUTORE_STORICO,
    "priorita": NOME_RISOLUTORE_STORICO,
    "ast": NOME_RISOLUTORE_GERARCHICO_AST,
    "gerarchico": NOME_RISOLUTORE_GERARCHICO_AST,
    "gerarchico_ast": NOME_RISOLUTORE_GERARCHICO_AST,
    "gerarchico-ast": NOME_RISOLUTORE_GERARCHICO_AST,
}


@runtime_checkable
class NodoAlberoAST(Protocol):
    """Contratto minimo di un nodo dell'albero (es. ``NodoTermine``)."""

    nodo_base: dict
    espansione: list[Any]

    @property
    def profondita(self) -> int: ...


# ---------------------------------------------------------------------------
# Esiti e passi
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PassoGerarchico:
    """Un passo bottom-up del Risolutore Gerarchico AST."""

    profondita_ast: int
    percorso: tuple[str, ...]
    tipo: str
    variabile_temporanea: str
    descrizione: str
    riga: tuple[dict, ...]
    valore: Fraction


@dataclass(frozen=True)
class EsitoGerarchico:
    """Esito del Risolutore Gerarchico AST."""

    valore: Fraction
    passi: tuple[PassoGerarchico, ...]
    profondita_ast_massima: int


@dataclass(frozen=True)
class EsitoStorico:
    """Esito del risolutore storico (priorita' algebrica su riga piatta)."""

    valore: Fraction
    passi: int
    completato: bool
    vettore_finale: tuple[dict, ...] = field(default=(), compare=False)


@dataclass(frozen=True)
class ConfrontoRisolutori:
    """Confronto fra Risolutore Gerarchico AST e risolutore storico."""

    valore_gerarchico_ast: Fraction
    valore_storico: Fraction
    passi_gerarchico_ast: int
    passi_storico: int
    storico_completato: bool
    coincidono: bool


# ---------------------------------------------------------------------------
# Conversioni e valutazione di una riga
# ---------------------------------------------------------------------------


def _componi_figlio(nodo: Any) -> dict:
    """Compone un figlio dell'albero nel modello dizionari di ``metodi``.

    Precedenza di ricomposizione: ``espansione`` (gruppo), poi ``fattori``
    (prodotto), infine ``nodo_base``. Così un fattore espanso viene ricostruito
    come gruppo dentro il prodotto della riga genitore.
    """
    espansione = list(getattr(nodo, "espansione", ()) or ())
    if espansione:
        figli = [_componi_figlio(figlio) for figlio in espansione]
        if len(figli) == 1 and not getattr(nodo, "racchiudi_parentesi", True):
            return figli[0]
        return {"tipo": "gruppo", "segno": 1, "elementi": figli}
    fattori = list(getattr(nodo, "fattori", ()) or ())
    if fattori:
        return {
            "tipo": "prodotto",
            "fattori": [_componi_figlio(fattore) for fattore in fattori],
        }
    return copy.deepcopy(nodo.nodo_base)


def vettore_da_albero(radice: Any) -> list[dict]:
    """Converte l'albero completo nel vettore dizionari usato da ``metodi``.

    Equivale a ``ricostruisci_espressione_completa`` ma e' implementato in modo
    autonomo per non dipendere dalla GUI.
    """
    if radice is None:
        return []
    espansione = list(getattr(radice, "espansione", ()) or ())
    if espansione:
        return [_componi_figlio(figlio) for figlio in espansione]
    return [_componi_figlio(radice)]


def _valuta_riga(riga: Sequence[dict]) -> Fraction:
    """Valuta esattamente una riga rispettando la priorita' algebrica.

    ``valore_elemento`` risolve prima prodotti e gruppi e solo dopo la somma
    della riga: e' la stessa precedenza matematica del motore ``metodi``.
    """
    totale = Fraction(0)
    for elemento in riga:
        totale += Fraction(valore_elemento(elemento))
    return totale


def _vettore_completo(vettore: Sequence[dict]) -> bool:
    """Vero solo per un intero o una frazione gia' ridotta."""
    if len(vettore) != 1:
        return False
    elemento = vettore[0]
    if elemento.get("barrato"):
        return False
    tipo = elemento.get("tipo")
    if tipo == "numero":
        return True
    if tipo == "frac":
        denominatore = int(elemento.get("d", 1))
        return (
            denominatore > 1
            and math.gcd(abs(int(elemento.get("n", 0))), denominatore) == 1
        )
    return False


def _come_vettore(soggetto: Any) -> list[dict]:
    """Accetta un albero oppure un vettore gia' nel modello ``metodi``."""
    if isinstance(soggetto, list):
        return [copy.deepcopy(elemento) for elemento in soggetto]
    return vettore_da_albero(soggetto)


# ---------------------------------------------------------------------------
# Risolutore Gerarchico AST
# ---------------------------------------------------------------------------


class RisolutoreGerarchicoAST:
    """Risolve un albero di espressioni dal sotto-livello piu' profondo alla radice."""

    def __init__(self) -> None:
        self._passi: list[PassoGerarchico] = []
        self._profondita_massima = 0

    def risolvi(self, radice: Any) -> EsitoGerarchico:
        """Risolve l'albero su una copia profonda, senza toccare l'originale."""
        if radice is None:
            raise ValueError("Nodo radice mancante: impossibile risolvere l'albero.")
        albero = copy.deepcopy(radice)
        self._passi = []
        self._profondita_massima = 0
        valore = self._risolvi_nodo(albero, percorso=(), profondita_traversata=0)
        return EsitoGerarchico(
            valore=valore,
            passi=tuple(self._passi),
            profondita_ast_massima=self._profondita_massima,
        )

    def risolvi_vettore(self, vettore: Sequence[dict]) -> EsitoGerarchico:
        """Risolve un vettore piatto come unica riga (senza gerarchia)."""
        self._passi = []
        self._profondita_massima = 0
        riga = [copy.deepcopy(elemento) for elemento in vettore]
        valore = _valuta_riga(riga)
        self._passi.append(
            PassoGerarchico(
                profondita_ast=0,
                percorso=(),
                tipo="riga",
                variabile_temporanea="",
                descrizione=(
                    "Risolta la riga rispettando la priorita' algebrica "
                    "(prodotti e gruppi prima delle somme)."
                ),
                riga=tuple(copy.deepcopy(riga)),
                valore=valore,
            )
        )
        return EsitoGerarchico(
            valore=valore,
            passi=tuple(self._passi),
            profondita_ast_massima=self._profondita_massima,
        )

    # -- interno -----------------------------------------------------------

    def _risolvi_nodo(
        self,
        nodo: Any,
        *,
        percorso: tuple[str, ...],
        profondita_traversata: int,
    ) -> Fraction:
        """Risolve un nodo bottom-up e restituisce il suo valore esatto."""
        profondita = int(getattr(nodo, "profondita", profondita_traversata))
        self._profondita_massima = max(self._profondita_massima, profondita)

        espansione = list(getattr(nodo, "espansione", ()) or ())
        if espansione:
            riga: list[dict] = []
            for indice, figlio in enumerate(espansione):
                valore_figlio = self._risolvi_nodo(
                    figlio,
                    percorso=percorso + (f"espansione[{indice}]",),
                    profondita_traversata=profondita_traversata + 1,
                )
                riga.append(numero(valore_figlio))
            valore = _valuta_riga(riga)
            self._registra(
                profondita=profondita,
                percorso=percorso,
                tipo="sub-espressione",
                variabile_temporanea=f"SUB{len(self._passi) + 1}",
                descrizione=(
                    "Sub-espressione autonoma risolta: il valore sostituisce "
                    "il fattore originario nella riga genitore."
                ),
                riga=riga,
                valore=valore,
            )
            return valore

        fattori = list(getattr(nodo, "fattori", ()) or ())
        nodo_base_corrente = getattr(nodo, "nodo_base", None)
        if fattori:
            # I fattori cliccabili devono rispecchiare il prodotto del
            # nodo_base: se la struttura e' stantia prevale il modello
            # matematico, evitando conteggi parziali.
            fattori_base = (
                list(nodo_base_corrente.get("fattori", ()) or ())
                if isinstance(nodo_base_corrente, dict)
                and nodo_base_corrente.get("tipo") == "prodotto"
                else []
            )
            if len(fattori) != len(fattori_base):
                fattori = []
        if fattori:
            fattori_risolti: list[dict] = []
            for indice, fattore in enumerate(fattori):
                valore_fattore = self._risolvi_nodo(
                    fattore,
                    percorso=percorso + (f"fattore[{indice}]",),
                    profondita_traversata=profondita_traversata + 1,
                )
                fattori_risolti.append(numero(valore_fattore))
            riga = [{"tipo": "prodotto", "fattori": fattori_risolti}]
            valore = _valuta_riga(riga)
            self._registra(
                profondita=profondita,
                percorso=percorso,
                tipo="prodotto",
                variabile_temporanea="",
                descrizione=(
                    "Fattori risolti e sostituiti: prodotto svolto prima "
                    "delle somme della riga genitore."
                ),
                riga=riga,
                valore=valore,
            )
            return valore

        nodo_base = getattr(nodo, "nodo_base", None)
        if not isinstance(nodo_base, dict):
            raise TypeError(
                "Nodo senza 'nodo_base' valido: atteso un dizionario del modello metodi."
            )
        riga = [copy.deepcopy(nodo_base)]
        valore = _valuta_riga(riga)
        self._registra(
            profondita=profondita,
            percorso=percorso,
            tipo="foglia",
            variabile_temporanea="",
            descrizione="Foglia risolta (numero, frazione, gruppo o prodotto).",
            riga=riga,
            valore=valore,
        )
        return valore

    def _registra(
        self,
        *,
        profondita: int,
        percorso: tuple[str, ...],
        tipo: str,
        variabile_temporanea: str,
        descrizione: str,
        riga: Sequence[dict],
        valore: Fraction,
    ) -> None:
        self._passi.append(
            PassoGerarchico(
                profondita_ast=profondita,
                percorso=percorso,
                tipo=tipo,
                variabile_temporanea=variabile_temporanea,
                descrizione=descrizione,
                riga=tuple(copy.deepcopy(list(riga))),
                valore=valore,
            )
        )


# ---------------------------------------------------------------------------
# Ingresso funzionale al Risolutore Gerarchico AST
# ---------------------------------------------------------------------------


def risolvi_albero_gerarchico(nodo_radice: Any) -> EsitoGerarchico:
    """Risolve bottom-up le sotto-espressioni dell'albero indicato.

    È l'ingresso funzionale del Risolutore Gerarchico AST: risolve per prima
    la sub-espressione più profonda (**PROFONDITÀ AST**), ne sostituisce il
    valore nella riga genitore e risale fino alla radice applicando lo
    svolgimento riga per riga secondo la **PRIORITÀ ALGEBRICA**. L'albero
    ricevuto non viene mai mutato: la risoluzione lavora su una copia profonda.

    Parametri:
        nodo_radice: Any - Radice ``NodoTermine`` della lavagna oppure vettore
            già nel modello dizionari di ``metodi``.

    Restituisce:
        EsitoGerarchico - Valore esatto, passi bottom-up e profondità AST
        massima raggiunta.

    Esempio:
        risolvi_albero_gerarchico(radice)
    """
    motore = RisolutoreGerarchicoAST()
    if isinstance(nodo_radice, list):
        return motore.risolvi_vettore(nodo_radice)
    return motore.risolvi(nodo_radice)


# ---------------------------------------------------------------------------
# Risolutore storico (riferimento per il confronto)
# ---------------------------------------------------------------------------


def risolvi_con_storico(soggetto: Any) -> EsitoStorico:
    """Risolve con l'algoritmo storico fino al risultato finale.

    Accetta sia un albero ``NodoTermine`` sia un vettore di dizionari. Il
    vettore viene prima ricostruito dall'albero, poi semplificato con
    ``svolgimento_per_priorita`` fino a un intero o una frazione ridotta.
    """
    corrente = _come_vettore(soggetto)
    passi = 0
    for _ in range(500):
        if _vettore_completo(corrente):
            break
        nuovo = svolgimento_per_priorita(corrente)
        if nuovo == corrente:
            break
        corrente = nuovo
        passi += 1
    completato = _vettore_completo(corrente)
    if completato:
        valore = Fraction(valore_elemento(corrente[0]))
    else:
        valore = Fraction(calcolo_totale(corrente))
    return EsitoStorico(
        valore=valore,
        passi=passi,
        completato=completato,
        vettore_finale=tuple(copy.deepcopy(corrente)),
    )


def confronta_risolutori(soggetto: Any) -> ConfrontoRisolutori:
    """Confronta il Risolutore Gerarchico AST con il risolutore storico."""
    risolutore = RisolutoreGerarchicoAST()
    if isinstance(soggetto, list):
        esito_ast = risolutore.risolvi_vettore(soggetto)
    else:
        esito_ast = risolutore.risolvi(soggetto)
    esito_storico = risolvi_con_storico(soggetto)
    return ConfrontoRisolutori(
        valore_gerarchico_ast=esito_ast.valore,
        valore_storico=esito_storico.valore,
        passi_gerarchico_ast=len(esito_ast.passi),
        passi_storico=esito_storico.passi,
        storico_completato=esito_storico.completato,
        coincidono=esito_ast.valore == esito_storico.valore,
    )


# ---------------------------------------------------------------------------
# Selezione del risolutore
# ---------------------------------------------------------------------------


def normalizza_nome_risolutore(nome: str | None) -> str:
    """Converte un nome o alias nel nome canonico del risolutore."""
    if nome is None or not str(nome).strip():
        return NOME_RISOLUTORE_STORICO
    chiave = str(nome).strip().lower().replace(" ", "_")
    try:
        return _ALIAS_RISOLUTORI[chiave]
    except KeyError as exc:
        disponibili = ", ".join(RISOLUTORI_DISPONIBILI)
        raise ValueError(
            f"Risolutore sconosciuto: {nome!r}. Disponibili: {disponibili}."
        ) from exc


def risolutore_selezionato() -> str:
    """Restituisce il risolutore attivo (variabile d'ambiente o storico)."""
    return normalizza_nome_risolutore(
        os.environ.get(VARIABILE_AMBIENTE_RISOLUTORE, NOME_RISOLUTORE_STORICO)
    )


def seleziona_risolutore(nome: str) -> str:
    """Seleziona il risolutore per il processo corrente.

    Imposta ``VERIFICHISSIMO_RISOLUTORE`` e restituisce il nome canonico.
    Non tocca la GUI: la selezione vale per il codice che usa ``risolvi``.
    """
    canonico = normalizza_nome_risolutore(nome)
    os.environ[VARIABILE_AMBIENTE_RISOLUTORE] = canonico
    return canonico


# Registro centrale dei risolutori: unica sorgente di verità per la selezione.
REGISTRO_RISOLUTORI = {
    NOME_RISOLUTORE_STORICO: risolvi_con_storico,
    NOME_RISOLUTORE_GERARCHICO_AST: risolvi_albero_gerarchico,
}


def risolutore_registrato(nome: str) -> Any:
    """Restituisce la funzione registrata per il nome o alias indicato.

    Parametri:
        nome: str - Nome canonico o alias (es. ``gerarchico_ast``).

    Restituisce:
        Callable - Funzione ``(soggetto) -> Esito`` registrata.

    Esempio:
        risolutore_registrato("gerarchico_ast")
    """
    return REGISTRO_RISOLUTORI[normalizza_nome_risolutore(nome)]


def risolvi(
    soggetto: Any,
    risolutore: str | None = None,
) -> EsitoGerarchico | EsitoStorico:
    """Risolve con il risolutore selezionato.

    Parametri:
        soggetto: albero ``NodoTermine`` oppure vettore di dizionari.
        risolutore: nome esplicito; se assente usa la selezione corrente.

    Restituisce:
        EsitoGerarchico oppure EsitoStorico secondo il risolutore attivo.
    """
    nome = (
        normalizza_nome_risolutore(risolutore)
        if risolutore is not None
        else risolutore_selezionato()
    )
    return REGISTRO_RISOLUTORI[nome](soggetto)


# ---------------------------------------------------------------------------
# Demo / confronto da riga di comando
# ---------------------------------------------------------------------------


@dataclass
class _NodoDimostrativo:
    """Nodo minimo con lo stesso contratto di ``NodoTermine`` (fallback CLI)."""

    nodo_base: dict
    profondita: int = 0
    espansione: list[Any] = field(default_factory=list)
    fattori: list[Any] = field(default_factory=list)
    racchiudi_parentesi: bool = True


def _come_nodo(valore: Any, profondita: int) -> Any:
    """Converte un dizionario del modello metodi in un nodo dell'albero."""
    if isinstance(valore, dict):
        return _nodo_dimostrativo(valore, profondita=profondita)
    return valore


def _nodo_dimostrativo(
    nodo_base: dict,
    *,
    profondita: int = 0,
    espansione: list[Any] | None = None,
    fattori: list[Any] | None = None,
    racchiudi_parentesi: bool = True,
) -> Any:
    """Costruisce un nodo reale (``NodoTermine``) se disponibile."""
    espansione = [_come_nodo(x, profondita + 1) for x in (espansione or [])]
    fattori = [_come_nodo(x, profondita + 1) for x in (fattori or [])]
    try:
        from studio_espressioni import NodoTermine

        return NodoTermine(
            profondita=profondita,
            valore=Fraction(_valuta_riga([nodo_base])),
            nodo_base=nodo_base,
            espansione=espansione,
            fattori=fattori,
            racchiudi_parentesi=racchiudi_parentesi,
        )
    except Exception:
        return _NodoDimostrativo(
            nodo_base=nodo_base,
            profondita=profondita,
            espansione=espansione,
            fattori=fattori,
            racchiudi_parentesi=racchiudi_parentesi,
        )


def _casi_dimostrativi() -> list[tuple[str, Any]]:
    """Casi che esercitano riga piatta, annidamento e fattori di prodotto."""
    riga_piatta = _nodo_dimostrativo(
        {
            "tipo": "gruppo",
            "segno": 1,
            "elementi": [
                numero(2),
                {"tipo": "prodotto", "fattori": [numero(3), numero(4)]},
                numero(-5),
            ],
        }
    )
    sotto_espressione = _nodo_dimostrativo(
        numero(10),
        espansione=[numero(4), numero(6)],
    )
    annidato = _nodo_dimostrativo(
        numero(10),
        espansione=[
            _nodo_dimostrativo(
                numero(7),
                profondita=1,
                espansione=[numero(2), numero(5)],
            ),
            numero(3),
        ],
    )
    fattore_espanso = _nodo_dimostrativo(
        {"tipo": "prodotto", "fattori": [numero(-3), numero(2)]},
        fattori=[
            _nodo_dimostrativo(
                numero(-3),
                espansione=[numero(-1), numero(-2)],
            ),
            _nodo_dimostrativo(numero(2)),
        ],
    )
    return [
        ("riga piatta (priorita' algebrica)", riga_piatta),
        ("sotto-espressione (10 = 4 + 6)", sotto_espressione),
        ("annidamento (10 = (2 + 5) + 3)", annidato),
        ("fattore di prodotto espanso (-3 -> -1 + -2)", fattore_espanso),
    ]


def _stampa_confronto(nome: str, soggetto: Any) -> None:
    esito_ast = RisolutoreGerarchicoAST()
    if isinstance(soggetto, list):
        ast = esito_ast.risolvi_vettore(soggetto)
    else:
        ast = esito_ast.risolvi(soggetto)
    storico = risolvi_con_storico(soggetto)
    stato = "si" if ast.valore == storico.valore else "NO"
    print(f"Caso: {nome}")
    print(f"  Gerarchico AST : {ast.valore}  ({len(ast.passi)} passi)")
    print(
        f"  Storico        : {storico.valore}  "
        f"({storico.passi} passi, completato: {'si' if storico.completato else 'NO'})"
    )
    print(f"  Coincidono     : {stato}")
    for passo in ast.passi:
        rientro = "  " * max(0, passo.profondita_ast)
        variabile = f" [{passo.variabile_temporanea}]" if passo.variabile_temporanea else ""
        print(f"    {rientro}- {passo.tipo}{variabile} -> {passo.valore}")
    print()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Risolutore Gerarchico AST: confronto con il risolutore storico."
    )
    parser.add_argument(
        "--risolutore",
        choices=RISOLUTORI_DISPONIBILI,
        default=None,
        help="Seleziona il risolutore per questo processo (predefinito: storico).",
    )
    parser.add_argument(
        "--confronta",
        action="store_true",
        help="Esegue i casi dimostrativi e confronta i due risolutori.",
    )
    args = parser.parse_args(argv)

    if args.risolutore:
        seleziona_risolutore(args.risolutore)
    print(f"Risolutore selezionato: {risolutore_selezionato()}")
    if not args.confronta:
        return 0
    for nome, soggetto in _casi_dimostrativi():
        _stampa_confronto(nome, soggetto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
