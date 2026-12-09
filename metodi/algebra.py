"""Algebra letterale esatta: monomi multi-lettera, polinomi e passaggi didattici.

Il modulo è il nucleo della nuova parte algebrica di ``metodi``:

- ``MonomioAlgebrico``: coefficiente razionale esatto e parti letterali
  (es. ``3·x²·y``) memorizzate come coppie ordinate ``(lettera, esponente)``.
- ``PolinomioAlgebrico``: elenco di monomi **non combinati automaticamente**,
  così i passaggi didattici restano visibili.
- ``passo_somma_algebrica`` / ``svolgimento_algebrico``: un passo o un intero
  livello alla volta, senza usare SymPy (che risolverebbe tutto in un colpo).
- ``genera_espressione_algebrica``: generatore parametrico con polinomi
  visibili e coppie transienti destinate ad annullarsi.

Le potenze sono sempre intere e positive. Lo zero non viene mai generato come
monomio o coefficiente; le uniche somme nulle ammesse sono quelle prodotte
dall'annullamento esplicito di termini opposti durante lo svolgimento.
"""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterable

from .calcoli import (
    _copia_elemento,
    divisione,
    gruppo,
    monomio,
    numero,
    prodotto,
)


def _frazione(valore: int | Fraction) -> Fraction:
    return valore if isinstance(valore, Fraction) else Fraction(int(valore))


@dataclass(frozen=True)
class MonomioAlgebrico:
    """Monomio esatto a più lettere: coefficiente · prodotto di potenze."""

    coefficiente: Fraction = Fraction(0)
    parti: tuple[tuple[str, int], ...] = ()

    def __post_init__(self) -> None:
        accumulo: dict[str, int] = {}
        for lettera, esponente in self.parti:
            nome = str(lettera)
            esponente_int = int(esponente)
            if esponente_int:
                accumulo[nome] = accumulo.get(nome, 0) + esponente_int
        parti = tuple(
            sorted((nome, esp) for nome, esp in accumulo.items() if esp > 0)
        )
        object.__setattr__(self, "coefficiente", _frazione(self.coefficiente))
        object.__setattr__(self, "parti", parti)

    @property
    def parti_dict(self) -> dict[str, int]:
        return dict(self.parti)

    @property
    def is_zero(self) -> bool:
        return self.coefficiente == 0

    @property
    def grado_totale(self) -> int:
        return sum(esponente for _lettera, esponente in self.parti)

    def grado_lettera(self, lettera: str) -> int:
        return self.parti_dict.get(str(lettera), 0)

    def simile(self, altro: "MonomioAlgebrico") -> bool:
        """Vero se le parti letterali coincidono (somma possibile)."""
        return self.parti == altro.parti

    def opposto(self) -> "MonomioAlgebrico":
        return MonomioAlgebrico(-self.coefficiente, self.parti)

    def moltiplica(self, altro: "MonomioAlgebrico") -> "MonomioAlgebrico":
        parti = self.parti_dict
        for lettera, esponente in altro.parti:
            parti[lettera] = parti.get(lettera, 0) + esponente
        return MonomioAlgebrico(
            self.coefficiente * altro.coefficiente, tuple(parti.items())
        )

    def dividi(self, altro: "MonomioAlgebrico") -> "MonomioAlgebrico | None":
        """Divisione esatta per un monomio; ``None`` se restano esponenti negativi."""
        if altro.coefficiente == 0:
            raise ZeroDivisionError("Divisione per un monomio nullo.")
        parti = self.parti_dict
        for lettera, esponente in altro.parti:
            resto = parti.get(lettera, 0) - esponente
            if resto < 0:
                return None
            if resto:
                parti[lettera] = resto
            else:
                parti.pop(lettera, None)
        return MonomioAlgebrico(
            self.coefficiente / altro.coefficiente, tuple(parti.items())
        )

    def parte_letterale(self) -> str:
        return "".join(
            lettera if esponente == 1 else f"{lettera}^{esponente}"
            for lettera, esponente in self.parti
        )

    def a_nodo(self) -> dict:
        """Converte nel nodo dizionario ``metodi`` (monomio o numero)."""
        if not self.parti:
            return numero(self.coefficiente)
        lettere = [lettera for lettera, _esp in self.parti]
        esponenti = [esp for _lettera, esp in self.parti]
        if len(self.parti) == 1:
            return monomio(self.coefficiente, lettere[0], esponenti[0])
        return monomio(
            self.coefficiente,
            lettere[0],
            esponenti[0],
            parti=dict(self.parti),
        )

    @classmethod
    def da_nodo(cls, nodo: dict) -> "MonomioAlgebrico":
        """Converte un nodo ``metodi`` in monomio algebrico."""
        if not isinstance(nodo, dict):
            raise ValueError("Atteso un nodo dizionario.")
        tipo = nodo.get("tipo")
        if tipo == "monomio":
            parti = nodo.get("parti")
            if parti:
                return cls(
                    _frazione(nodo.get("coefficiente", 0)),
                    tuple(
                        sorted(
                            (str(k), int(v))
                            for k, v in dict(parti).items()
                            if int(v) > 0
                        )
                    ),
                )
            grado = int(nodo.get("grado", 0))
            parti_legacy = (
                ((str(nodo.get("variabile", "x")), grado),) if grado else ()
            )
            return cls(_frazione(nodo.get("coefficiente", 0)), parti_legacy)
        if tipo == "numero":
            return cls(_frazione(nodo.get("valore", 0)))
        if tipo == "frac":
            return cls(
                Fraction(
                    int(nodo.get("segno", 1)) * int(nodo.get("n", 0)),
                    int(nodo.get("d", 1)),
                )
            )
        raise ValueError("Nodo non convertibile in monomio algebrico: " + str(tipo))

    def __str__(self) -> str:
        coefficiente = self.coefficiente
        lettere = self.parte_letterale()
        if not lettere:
            return str(coefficiente)
        if coefficiente == 1:
            return lettere
        if coefficiente == -1:
            return "−" + lettere
        return f"{coefficiente}{lettere}"


@dataclass(eq=False)
class PolinomioAlgebrico:
    """Polinomio come elenco ordinato di monomi, senza fusione automatica."""

    termini: list[MonomioAlgebrico] = field(default_factory=list)

    def _mappa(self) -> dict[tuple[tuple[str, int], ...], Fraction]:
        mappa: dict[tuple[tuple[str, int], ...], Fraction] = {}
        for termine in self.termini:
            mappa[termine.parti] = (
                mappa.get(termine.parti, Fraction(0)) + termine.coefficiente
            )
        return {k: v for k, v in mappa.items() if v != 0}

    def __eq__(self, altro: object) -> bool:
        """Uguaglianza matematica: stessi monomi, stesso coefficiente, ordine libero."""
        if not isinstance(altro, PolinomioAlgebrico):
            return NotImplemented
        return self._mappa() == altro._mappa()

    __hash__ = None

    @property
    def is_zero(self) -> bool:
        return all(termine.is_zero for termine in self.termini)

    @property
    def grado(self) -> int:
        return max((t.grado_totale for t in self.termini), default=0)

    def lettere(self) -> set[str]:
        return {lettera for t in self.termini for lettera, _esp in t.parti}

    def somma(self, altro: "PolinomioAlgebrico") -> "PolinomioAlgebrico":
        return PolinomioAlgebrico([*self.termini, *altro.termini])

    def opposto(self) -> "PolinomioAlgebrico":
        return PolinomioAlgebrico([t.opposto() for t in self.termini])

    def prodotto(self, altro: "PolinomioAlgebrico") -> "PolinomioAlgebrico":
        return PolinomioAlgebrico(
            [
                a.moltiplica(b)
                for a in self.termini
                for b in altro.termini
            ]
        )

    def normalizzato(self) -> "PolinomioAlgebrico":
        """Fonde i monomi simili mantenendo l'ordine di prima comparsa."""
        ordine: list[tuple[tuple[str, int], ...]] = []
        coefficienti: dict[tuple[tuple[str, int], ...], Fraction] = {}
        for termine in self.termini:
            chiave = termine.parti
            if chiave not in coefficienti:
                ordine.append(chiave)
                coefficienti[chiave] = Fraction(0)
            coefficienti[chiave] += termine.coefficiente
        return PolinomioAlgebrico(
            [
                MonomioAlgebrico(coefficienti[chiave], chiave)
                for chiave in ordine
                if coefficienti[chiave] != 0
            ]
        )

    def a_nodo(self) -> list[dict]:
        return [termine.a_nodo() for termine in self.termini]

    def a_gruppo(self) -> dict:
        """Rappresenta il polinomio come gruppo (o singolo monomio)."""
        nodi = self.a_nodo()
        if len(nodi) == 1:
            return nodi[0]
        return gruppo(nodi)

    @classmethod
    def da_nodo(cls, nodo: dict) -> "PolinomioAlgebrico":
        tipo = nodo.get("tipo") if isinstance(nodo, dict) else None
        if tipo == "gruppo":
            termini = [
                MonomioAlgebrico.da_nodo(figlio)
                for figlio in nodo.get("elementi", [])
            ]
            if int(nodo.get("segno", 1)) < 0:
                termini = [t.opposto() for t in termini]
            return cls(termini)
        return cls([MonomioAlgebrico.da_nodo(nodo)])

    def __str__(self) -> str:
        if not self.termini:
            return "0"
        parti: list[str] = []
        for indice, termine in enumerate(self.termini):
            if indice == 0:
                parti.append(str(termine))
            elif termine.coefficiente < 0:
                parti.append(" − " + str(termine.opposto()))
            else:
                parti.append(" + " + str(termine))
        return "".join(parti)


# ---------------------------------------------------------------------------
# Passaggi didattici su vettori di nodi metodi
# ---------------------------------------------------------------------------


def valuta_polinomio(nodo: dict) -> PolinomioAlgebrico:
    """Valuta un nodo ``metodi`` come polinomio esatto in forma normale.

    Supporta numeri, frazioni, monomi, gruppi, prodotti, divisioni per un
    monomio, segni espliciti e potenze di un monomio con esponente intero non
    negativo (o negativo solo se il risultato resta un monomio).
    """
    if not isinstance(nodo, dict):
        raise ValueError("Atteso un nodo dizionario.")
    tipo = nodo.get("tipo")
    if tipo in ("numero", "frac", "monomio"):
        return PolinomioAlgebrico([MonomioAlgebrico.da_nodo(nodo)])
    if tipo == "gruppo":
        totale = PolinomioAlgebrico()
        for figlio in nodo.get("elementi", []):
            totale = totale.somma(valuta_polinomio(figlio))
        if int(nodo.get("segno", 1)) < 0:
            totale = totale.opposto()
        return totale.normalizzato()
    if tipo == "prodotto":
        totale = PolinomioAlgebrico([MonomioAlgebrico(Fraction(1))])
        for fattore in nodo.get("fattori", []):
            totale = totale.prodotto(valuta_polinomio(fattore))
        return totale.normalizzato()
    if tipo == "divisione":
        numeratore = valuta_polinomio(nodo.get("dividendo", {}))
        denominatore = valuta_polinomio(nodo.get("divisore", {})).normalizzato()
        if len(denominatore.termini) != 1:
            raise ValueError(
                "Divisione per un polinomio non supportata dalla valutazione."
            )
        divisore = denominatore.termini[0]
        quozienti: list[MonomioAlgebrico] = []
        for termine in numeratore.termini:
            quoziente = termine.dividi(divisore)
            if quoziente is None:
                raise ValueError("Divisione non esatta nella valutazione.")
            quozienti.append(quoziente)
        return PolinomioAlgebrico(quozienti).normalizzato()
    if tipo == "segnato":
        interno = valuta_polinomio(nodo.get("elemento", {}))
        return interno if int(nodo.get("segno", 1)) > 0 else interno.opposto()
    if tipo == "potenza":
        base = valuta_polinomio(nodo.get("base", {})).normalizzato()
        esponente = int(nodo.get("esponente", 1))
        if len(base.termini) != 1:
            raise ValueError("Potenza di un polinomio non supportata.")
        monomio_base = base.termini[0]
        if esponente < 0 and monomio_base.coefficiente == 0:
            raise ZeroDivisionError("Potenza di zero con esponente negativo.")
        parti: dict[str, int] = {}
        for lettera, esp in monomio_base.parti:
            nuovo = esp * esponente
            if nuovo < 0:
                raise ValueError("Esponente letterale negativo non rappresentabile.")
            if nuovo:
                parti[lettera] = nuovo
        coefficiente = (
            monomio_base.coefficiente ** esponente
            if esponente >= 0
            else Fraction(1) / (monomio_base.coefficiente ** (-esponente))
        )
        return PolinomioAlgebrico(
            [MonomioAlgebrico(coefficiente, tuple(parti.items()))]
        )
    raise ValueError("Nodo non valutabile come polinomio: " + str(tipo))


def _nega_elemento_algebrico(elemento: dict) -> dict:
    """Negazione strutturale di un nodo per distribuire un gruppo con segno −."""
    tipo = elemento.get("tipo")
    if tipo == "monomio":
        return MonomioAlgebrico.da_nodo(elemento).opposto().a_nodo()
    if tipo == "numero":
        return numero(-_frazione(elemento.get("valore", 0)))
    if tipo == "frac":
        copia = _copia_elemento(elemento)
        copia["segno"] = -int(copia.get("segno", 1))
        return copia
    if tipo == "gruppo":
        copia = _copia_elemento(elemento)
        copia["segno"] = -int(copia.get("segno", 1))
        return copia
    if tipo == "prodotto":
        copia = _copia_elemento(elemento)
        fattori = list(copia.get("fattori", []))
        if fattori:
            fattori[0] = _nega_elemento_algebrico(fattori[0])
            copia["fattori"] = fattori
        return copia
    if tipo == "divisione":
        copia = _copia_elemento(elemento)
        copia["dividendo"] = _nega_elemento_algebrico(copia.get("dividendo", {}))
        return copia
    raise ValueError("Nodo non negabile: " + str(tipo))


def _distribuisci_segno_gruppo(v: list[dict]) -> tuple[list[dict], bool]:
    """Distribuisce il segno meno del primo gruppo negativo incontrato."""
    for indice, elemento in enumerate(v):
        if elemento.get("tipo") != "gruppo" or int(elemento.get("segno", 1)) >= 0:
            continue
        negati = [
            _nega_elemento_algebrico(figlio)
            for figlio in elemento.get("elementi", [])
        ]
        nuovo = [*v[:indice], *negati, *v[indice + 1:]]
        return nuovo, True
    return v, False


def _combina_una_coppia(v: list[dict]) -> bool:
    """Fonde in loco la prima coppia di monomi simili; True se ha agito."""
    visti: dict[tuple[tuple[str, int], ...], int] = {}
    for indice, elemento in enumerate(v):
        if elemento.get("tipo") not in ("monomio", "numero", "frac"):
            continue
        monomio_corrente = MonomioAlgebrico.da_nodo(elemento)
        precedente = visti.get(monomio_corrente.parti)
        if precedente is None:
            visti[monomio_corrente.parti] = indice
            continue
        coefficiente = (
            MonomioAlgebrico.da_nodo(v[precedente]).coefficiente
            + monomio_corrente.coefficiente
        )
        del v[indice]
        if coefficiente == 0:
            # I termini opposti si annullano: la riga non mostra uno zero.
            del v[precedente]
        else:
            v[precedente] = MonomioAlgebrico(
                coefficiente, monomio_corrente.parti
            ).a_nodo()
        return True
    return False


def passo_somma_algebrica(
    v: list[dict], *, tutte: bool = False
) -> tuple[list[dict], bool]:
    """Esegue un passo di semplificazione algebrica su un vettore.

    Con ``tutte=False`` esegue una sola trasformazione: la distribuzione del
    segno di un gruppo oppure la fusione di una coppia di monomi simili. Con
    ``tutte=True`` esegue tutte le trasformazioni dello stesso livello.
    """
    copia = [_copia_elemento(x) for x in v]
    cambiato = False

    # 1. Prima i gruppi annidati (PROFONDITÀ AST), poi la riga corrente.
    for indice, elemento in enumerate(copia):
        if elemento.get("tipo") != "gruppo":
            continue
        interno, modificato = passo_somma_algebrica(
            list(elemento.get("elementi", [])), tutte=tutte
        )
        if modificato:
            copia[indice] = {**elemento, "elementi": interno}
            cambiato = True
            if not tutte:
                return copia, True

    # 2. Distribuzione del segno di un gruppo negativo.
    copia, distribuito = _distribuisci_segno_gruppo(copia)
    if distribuito:
        cambiato = True
        if not tutte:
            return copia, True

    # 3. Fusione dei monomi simili: una coppia oppure tutte.
    if _combina_una_coppia(copia):
        cambiato = True
        if tutte:
            while _combina_una_coppia(copia):
                pass
    return copia, cambiato


def svolgimento_algebrico(
    v: list[dict], modalita: str = "passo"
) -> list[dict]:
    """Restituisce il vettore dopo un passo della modalità richiesta.

    ``passo`` esegue una sola trasformazione, ``livelli`` tutte quelle dello
    stesso tipo. La modalità ``gerarchico`` usa la stessa regola di ``passo``
    ma privilegia prima i gruppi annidati.
    """
    if modalita not in ("passo", "livelli", "gerarchico"):
        raise ValueError("Modalità algebrica non riconosciuta.")
    tutte = modalita == "livelli"
    nuovo, _cambiato = passo_somma_algebrica(v, tutte=tutte)
    return nuovo


def risolvi_algebrico(v: list[dict], modalita: str = "passo") -> list[dict]:
    """Itera lo svolgimento fino alla forma stabile (utile per i collaudi)."""
    corrente = [_copia_elemento(x) for x in v]
    for _ in range(500):
        nuovo = svolgimento_algebrico(corrente, modalita)
        if nuovo == corrente:
            return corrente
        corrente = nuovo
    raise RuntimeError("Lo svolgimento algebrico non converge.")


# ---------------------------------------------------------------------------
# Generazione parametrica
# ---------------------------------------------------------------------------


def _coefficiente_casuale(
    tipo_numero: str, num_max: int, max_den: int
) -> Fraction:
    """Coefficiente non nullo: intero oppure frazione esatta."""
    numeratore = random.choice(
        [n for n in range(-num_max, num_max + 1) if n != 0]
    )
    if tipo_numero == "interi":
        return Fraction(numeratore)
    denominatore = random.randint(2, max(2, max_den))
    return Fraction(numeratore, denominatore)


def _monomio_casuale(
    lettere: list[str],
    *,
    tipo_numero: str,
    num_max: int,
    max_den: int,
    esponente_max: int,
    lettere_casuali: bool,
) -> MonomioAlgebrico:
    if lettere_casuali:
        quante = random.randint(1, len(lettere))
        scelte = random.sample(lettere, quante)
    else:
        scelte = list(lettere)
    parti = {
        lettera: random.randint(1, max(1, esponente_max))
        for lettera in scelte
    }
    return MonomioAlgebrico(
        _coefficiente_casuale(tipo_numero, num_max, max_den),
        tuple(parti.items()),
    )


def _polinomio_casuale(
    lettere: list[str],
    *,
    tipo_numero: str,
    num_max: int,
    max_den: int,
    esponente_max: int,
    termini: int,
    lettere_casuali: bool,
) -> PolinomioAlgebrico:
    return PolinomioAlgebrico(
        [
            _monomio_casuale(
                lettere,
                tipo_numero=tipo_numero,
                num_max=num_max,
                max_den=max_den,
                esponente_max=esponente_max,
                lettere_casuali=lettere_casuali,
            )
            for _ in range(termini)
        ]
    )


def genera_espressione_algebrica(
    tipo_numero: str = "interi",
    n_polinomi: int = 2,
    n_lettere: int = 1,
    lettere: str | Iterable[str] | None = None,
    esponente_max: int = 3,
    termini_per_polinomio: int = 2,
    n_transienti: int = 0,
    num_max: int = 9,
    max_den: int = 60,
    lettere_casuali: bool = True,
    mescola: bool = True,
) -> list[dict]:
    """Genera un'espressione algebrica come vettore di nodi ``metodi``.

    Ogni polinomio visibile è un gruppo di monomi (o un monomio singolo).
    ``n_transienti`` coppie di polinomi opposti vengono aggiunte e si
    annulleranno nei passaggi: restano disponibili durante i calcoli ma non
    nel risultato.

    Parametri:
        tipo_numero: str - ``interi`` oppure ``frazioni`` per i coefficienti.
        n_polinomi: int - Polinomi visibili nel risultato.
        n_lettere: int - Lettere distinte estratte quando ``lettere`` è None.
        lettere: str | Iterable[str] | None - Alfabeto fisso delle lettere.
        esponente_max: int - Esponente massimo, sempre intero positivo.
        termini_per_polinomio: int - Monomi per ogni polinomio.
        n_transienti: int - Coppie di polinomi opposti che si annullano.
        num_max: int - Valore assoluto massimo dei coefficienti/numeratori.
        max_den: int - Denominatore massimo per la parte frazionaria.
        lettere_casuali: bool - Se vero ogni monomio usa un sottoinsieme
            casuale delle lettere; se falso usa sempre tutte le lettere
            variando solo gli esponenti.
        mescola: bool - Se vero mescola i blocchi generati.

    Restituisce:
        list[dict] - Vettore di gruppi/monomi pronto per lo svolgimento.

    Esempio:
        genera_espressione_algebrica(n_polinomi=2, n_lettere=2,
                                     n_transienti=1)
    """
    if tipo_numero not in ("interi", "frazioni"):
        raise ValueError("Il tipo di numero deve essere 'interi' o 'frazioni'.")
    if isinstance(n_polinomi, bool) or not isinstance(n_polinomi, int) or n_polinomi < 1:
        raise ValueError("n_polinomi deve essere un intero positivo.")
    if isinstance(n_lettere, bool) or not isinstance(n_lettere, int) or n_lettere < 1:
        raise ValueError("n_lettere deve essere un intero positivo.")
    if isinstance(esponente_max, bool) or not isinstance(esponente_max, int) or esponente_max < 1:
        raise ValueError("esponente_max deve essere un intero positivo.")
    if isinstance(termini_per_polinomio, bool) or not isinstance(termini_per_polinomio, int) or termini_per_polinomio < 1:
        raise ValueError("termini_per_polinomio deve essere un intero positivo.")
    if isinstance(n_transienti, bool) or not isinstance(n_transienti, int) or n_transienti < 0:
        raise ValueError("n_transienti deve essere un intero non negativo.")
    if isinstance(num_max, bool) or not isinstance(num_max, int) or num_max < 1:
        raise ValueError("num_max deve essere un intero positivo.")
    if isinstance(max_den, bool) or not isinstance(max_den, int) or max_den < 2:
        raise ValueError("max_den deve essere un intero almeno 2.")

    if lettere is None:
        alfabeto = list("abcdefghijklmnopqrstuvwxyz")
        pool = sorted(random.sample(alfabeto, min(n_lettere, len(alfabeto))))
    else:
        pool = sorted({str(lettera) for lettera in lettere})
        if not pool:
            raise ValueError("lettere non può essere vuoto.")

    blocchi: list[dict] = []
    for _ in range(n_polinomi):
        poli = _polinomio_casuale(
            pool,
            tipo_numero=tipo_numero,
            num_max=num_max,
            max_den=max_den,
            esponente_max=esponente_max,
            termini=termini_per_polinomio,
            lettere_casuali=lettere_casuali,
        )
        blocchi.append(poli.a_gruppo())

    for _ in range(n_transienti):
        poli = _polinomio_casuale(
            pool,
            tipo_numero=tipo_numero,
            num_max=num_max,
            max_den=max_den,
            esponente_max=esponente_max + 1,
            termini=termini_per_polinomio,
            lettere_casuali=lettere_casuali,
        )
        blocchi.append(poli.a_gruppo())
        blocchi.append(poli.opposto().a_gruppo())

    if mescola:
        random.shuffle(blocchi)
    return blocchi


def risultato_algebrico(v: list[dict]) -> list[dict]:
    """Riduce il vettore fino alla forma normale algebrica."""
    return risolvi_algebrico(v, modalita="livelli")


# ---------------------------------------------------------------------------
# Espressione algebrica strutturata: blocchi polinomiali e passaggi
# ---------------------------------------------------------------------------


@dataclass
class EspressioneAlgebrica:
    """Polinomio generato con monomi visibili e monomi nulli di struttura.

    I primi ``visibili`` monomi hanno coefficiente non nullo e formano il
    risultato; i restanti hanno coefficiente zero, non contribuiscono alla
    somma e possono essere mostrati come ``0`` solo dentro un gruppo. Tutti i
    monomi hanno parti letterali distinte (mai simili tra loro).
    """

    monomi: list[MonomioAlgebrico] = field(default_factory=list)
    visibili: int = 0

    @property
    def invisibili(self) -> int:
        return max(0, len(self.monomi) - self.visibili)

    def monomi_visibili(self) -> list[MonomioAlgebrico]:
        return [m for m in self.monomi[: self.visibili] if not m.is_zero]

    def risultato(self) -> PolinomioAlgebrico:
        """Somma normalizzata dei soli monomi visibili."""
        return PolinomioAlgebrico(self.monomi_visibili()).normalizzato()

    def somma_invisibili(self) -> PolinomioAlgebrico:
        """Somma normalizzata dei monomi nulli (sempre zero)."""
        return PolinomioAlgebrico(self.monomi[self.visibili:]).normalizzato()

    def a_nodo(self, mostra_zeri: bool = False) -> list[dict]:
        """Vettore dei monomi visibili; opzionalmente i nulli come gruppi ``(0)``."""
        nodi = [monomio.a_nodo() for monomio in self.monomi[: self.visibili]]
        if mostra_zeri:
            nodi.extend(
                gruppo([monomio.a_nodo()])
                for monomio in self.monomi[self.visibili:]
            )
        return nodi

    def a_nodo_visibile(self) -> list[dict]:
        """Vettore dei soli monomi visibili."""
        return [monomio.a_nodo() for monomio in self.monomi_visibili()]


def _rimuovi_monomi_nulli(v: list[dict]) -> bool:
    """Rimuove i monomi nulli dalla somma piatta; True se ha agito.

    Dentro un gruppo lo zero resta: la regola chiede di mostrarlo come ``0``
    solo quando è forzato da una parentesi, un prodotto o una divisione.
    """
    cambiato = False
    for indice in range(len(v) - 1, -1, -1):
        elemento = v[indice]
        if elemento.get("tipo") not in ("monomio", "numero", "frac"):
            continue
        try:
            monomio_corrente = MonomioAlgebrico.da_nodo(elemento)
        except ValueError:
            continue
        if monomio_corrente.is_zero:
            del v[indice]
            cambiato = True
    return cambiato


def _semplifica_divisione(nodo: dict) -> dict:
    """Un passo di semplificazione di una divisione algebrica.

    Cancella il fattore monomiale comune tra tutti i termini del numeratore e
    il divisore e porta il coefficiente del divisore a 1. Se il divisore si
    esaurisce restituisce il polinomio quoziente, altrimenti una divisione
    normalizzata (es. ``3x² ÷ 2y → (3/2)x² ÷ y``).
    """
    dividendo = nodo.get("dividendo", {})
    divisore = nodo.get("divisore", {})

    # Prima riduci gli operandi composti, un passo alla volta: così non si
    # salta direttamente al risultato della divisione interna.
    if isinstance(divisore, dict) and divisore.get("tipo") == "gruppo":
        interno, cambiato = passo_espressione_algebrica(
            list(divisore.get("elementi", [])), tutte=False
        )
        if cambiato:
            return divisione(
                dividendo,
                gruppo(interno, segno=int(divisore.get("segno", 1))),
            )
    if isinstance(dividendo, dict) and dividendo.get("tipo") == "gruppo":
        interno, cambiato = passo_espressione_algebrica(
            list(dividendo.get("elementi", [])), tutte=False
        )
        if cambiato:
            return divisione(
                gruppo(interno, segno=int(dividendo.get("segno", 1))),
                divisore,
            )

    try:
        pol_divisore = valuta_polinomio(divisore).normalizzato()
        pol_dividendo = valuta_polinomio(dividendo).normalizzato()
    except Exception:
        return nodo
    if len(pol_divisore.termini) != 1:
        return nodo
    d = pol_divisore.termini[0]
    if d.coefficiente == 0 or not pol_dividendo.termini:
        return nodo

    comune: dict[str, int] = {}
    for lettera, esponente in d.parti:
        minimo = esponente
        for termine in pol_dividendo.termini:
            minimo = min(minimo, dict(termine.parti).get(lettera, 0))
        if minimo > 0:
            comune[lettera] = minimo

    if not comune and d.coefficiente == 1:
        return nodo

    nuovi_numeratori: list[MonomioAlgebrico] = []
    for termine in pol_dividendo.termini:
        parti = dict(termine.parti)
        for lettera, esponente in comune.items():
            resto = parti.get(lettera, 0) - esponente
            if resto:
                parti[lettera] = resto
            else:
                parti.pop(lettera, None)
        nuovi_numeratori.append(
            MonomioAlgebrico(
                termine.coefficiente / d.coefficiente, tuple(parti.items())
            )
        )

    parti_den = dict(d.parti)
    for lettera, esponente in comune.items():
        resto = parti_den.get(lettera, 0) - esponente
        if resto:
            parti_den[lettera] = resto
        else:
            parti_den.pop(lettera, None)

    if not parti_den:
        if len(nuovi_numeratori) == 1:
            return nuovi_numeratori[0].a_nodo()
        return gruppo([m.a_nodo() for m in nuovi_numeratori])
    numeratore = (
        gruppo([m.a_nodo() for m in nuovi_numeratori])
        if len(nuovi_numeratori) > 1
        else nuovi_numeratori[0].a_nodo()
    )
    return divisione(
        numeratore,
        MonomioAlgebrico(Fraction(1), tuple(parti_den.items())).a_nodo(),
    )


def _monomio_semplice(nodo: dict) -> bool:
    """Vero se il nodo è già un monomio numerico senza struttura."""
    return nodo.get("tipo") in ("monomio", "numero", "frac")


def _semplifica_prodotto(nodo: dict) -> dict:
    """Un passo di semplificazione di un prodotto algebrico.

    Distribuisce un gruppo su fattori monomiali oppure moltiplica i monomi
    quando non restano gruppi. Mai più di una trasformazione per chiamata.
    """
    fattori = list(nodo.get("fattori", []))
    if not fattori:
        return nodo
    for indice, fattore in enumerate(fattori):
        if fattore.get("tipo") != "gruppo":
            continue
        altri = [f for i, f in enumerate(fattori) if i != indice]
        if not altri or not all(_monomio_semplice(f) for f in altri):
            return nodo
        valori = [MonomioAlgebrico.da_nodo(f) for f in altri]
        nuovi: list[dict] = []
        for elemento in fattore.get("elementi", []):
            monomio_alg = MonomioAlgebrico.da_nodo(elemento)
            for valore in valori:
                monomio_alg = monomio_alg.moltiplica(valore)
            nuovi.append(monomio_alg.a_nodo())
        return gruppo(nuovi, segno=int(fattore.get("segno", 1)))
    if all(_monomio_semplice(f) for f in fattori):
        monomio_alg = MonomioAlgebrico(Fraction(1))
        for fattore in fattori:
            monomio_alg = monomio_alg.moltiplica(
                MonomioAlgebrico.da_nodo(fattore)
            )
        return monomio_alg.a_nodo()
    return nodo


def passo_espressione_algebrica(
    v: list[dict], *, tutte: bool = False
) -> tuple[list[dict], bool]:
    """Un passo di semplificazione: segno, parentesi oppure fusione.

    Con ``tutte=False`` esegue una sola trasformazione. Con ``tutte=True``
    completa in ordine le tre fasi: distribuzione di tutti i segni negativi,
    rimozione di tutte le parentesi e fusione di tutti i monomi simili.
    """
    copia = [_copia_elemento(x) for x in v]

    # 1. Distribuzione dei segni dei gruppi.
    fase = False
    while True:
        copia, distribuito = _distribuisci_segno_gruppo(copia)
        if not distribuito:
            break
        fase = True
        if not tutte:
            return copia, True
    if fase:
        return copia, True

    # 2. Rimozione delle parentesi additive.
    fase = False
    while True:
        indice_gruppo = next(
            (i for i, x in enumerate(copia) if x.get("tipo") == "gruppo"),
            None,
        )
        if indice_gruppo is None:
            break
        elementi = list(copia[indice_gruppo].get("elementi", []))
        copia[indice_gruppo:indice_gruppo + 1] = elementi
        fase = True
        if not tutte:
            return copia, True
    if fase:
        return copia, True

    # 3. Prodotti e divisioni (stessa priorità, prima delle somme).
    fase = False
    for indice, elemento in enumerate(copia):
        tipo = elemento.get("tipo")
        if tipo == "prodotto":
            nuovo = _semplifica_prodotto(elemento)
        elif tipo == "divisione":
            nuovo = _semplifica_divisione(elemento)
        else:
            continue
        if nuovo != elemento:
            copia[indice] = nuovo
            fase = True
            if not tutte:
                return copia, True
    if fase:
        return copia, True

    # 4. Monomi nulli rimossi dalla somma.
    if _rimuovi_monomi_nulli(copia):
        return copia, True

    # 5. Fusione dei monomi simili.
    if _combina_una_coppia(copia):
        if tutte:
            while _combina_una_coppia(copia):
                pass
        return copia, True
    return copia, False


def risolvi_espressione_algebrica(
    v: list[dict], *, tutte: bool = False, max_passi: int = 500
) -> list[dict]:
    """Itera i passi fino alla forma stabile dell'espressione."""
    corrente = [_copia_elemento(x) for x in v]
    for _ in range(max_passi):
        nuovo, cambiato = passo_espressione_algebrica(corrente, tutte=tutte)
        if not cambiato or nuovo == corrente:
            return corrente
        corrente = nuovo
    raise RuntimeError("Lo svolgimento algebrico non converge.")


def _coefficienti_somma(
    obiettivo: Fraction,
    quantita: int,
    *,
    tipo_numero: str,
    num_max: int,
    max_den: int,
    primi_consentiti: tuple[int, ...] | None = None,
    max_tentativi: int = 3000,
) -> list[Fraction]:
    """Genera ``quantita`` coefficienti non nulli che sommano a ``obiettivo``.

    ``obiettivo = 0`` richiede almeno due termini. I denominatori rispettano
    ``max_den`` e, se indicato, il seed ``primi_consentiti``.
    """
    from .generazione import primi_fattori

    if isinstance(quantita, bool) or not isinstance(quantita, int) or quantita < 1:
        raise ValueError("quantita deve essere un intero positivo.")
    if obiettivo == 0 and quantita < 2:
        raise ValueError("Un solo termine non può annullarsi.")
    if quantita == 1:
        return [obiettivo]

    def _valido(valore: Fraction) -> bool:
        if valore == 0 or valore.denominator > max_den:
            return False
        if primi_consentiti is not None:
            if not set(primi_fattori(valore.denominator)).issubset(
                set(primi_consentiti)
            ):
                return False
        return True

    for _ in range(max_tentativi):
        valori: list[Fraction] = []
        parziale = Fraction(0)
        for _ in range(quantita - 1):
            for _tentativo in range(40):
                valore = _coefficiente_casuale(tipo_numero, num_max, max_den)
                if _valido(valore):
                    break
            else:
                break
            valori.append(valore)
            parziale += valore
        else:
            ultimo = obiettivo - parziale
            if ultimo == 0 or not _valido(ultimo):
                continue
            valori.append(ultimo)
            return valori
    raise ValueError("Nessuna serie di coefficienti valida per i limiti richiesti.")


def genera_somma_selezionati(
    selezionati: list[MonomioAlgebrico],
    selezioni: dict[tuple[tuple[str, int], ...], int],
    *,
    esistenti: list[MonomioAlgebrico] | None = None,
    tipo_numero: str = "interi",
    num_max: int = 9,
    max_den: int = 60,
) -> list[MonomioAlgebrico]:
    """Genera la somma per uno o più monomi bersaglio.

    Per ogni parte selezionata i coefficienti sommano al totale dei monomi
    bersaglio con quella parte (zero, con minimo 2 termini, per le altre).
    ``esistenti`` vengono assorbiti nei termini generati con la regola
    concordata: segno opposto massimo, altrimenti segno uguale minimo.
    """
    if not selezionati:
        raise ValueError("Serve almeno un monomio selezionato.")
    if not selezioni:
        raise ValueError("Serve almeno una selezione di monomi.")
    bersagli: dict[tuple[tuple[str, int], ...], Fraction] = {}
    for monomio_sel in selezionati:
        bersagli[monomio_sel.parti] = (
            bersagli.get(monomio_sel.parti, Fraction(0)) + monomio_sel.coefficiente
        )

    seed: tuple[int, ...] | None = None
    if tipo_numero == "frazioni":
        from .generazione import primi_fattori

        primi: set[int] = set()
        for coefficiente in bersagli.values():
            if coefficiente.denominator > 1:
                primi |= set(primi_fattori(coefficiente.denominator))
        if primi:
            seed = tuple(sorted(primi))

    generati: list[MonomioAlgebrico] = []
    for parti, quantita in selezioni.items():
        parti_norm = tuple(
            sorted((str(k), int(v)) for k, v in parti if int(v) > 0)
        )
        obiettivo = bersagli.get(parti_norm, Fraction(0))
        quantita = int(quantita)
        if obiettivo == 0:
            quantita = max(2, quantita)
        elif quantita < 1:
            quantita = 1
        coefficienti = _coefficienti_somma(
            obiettivo,
            quantita,
            tipo_numero=tipo_numero,
            num_max=num_max,
            max_den=max_den,
            primi_consentiti=seed,
        )
        generati.extend(
            MonomioAlgebrico(coefficiente, parti_norm)
            for coefficiente in coefficienti
        )

    return incorpora_compensazioni(list(esistenti or []), generati)


def genera_somma_monomi(
    bersaglio: MonomioAlgebrico,
    selezioni: dict[tuple[tuple[str, int], ...], int],
    *,
    esistenti: list[MonomioAlgebrico] | None = None,
    tipo_numero: str = "interi",
    num_max: int = 9,
    max_den: int = 60,
) -> list[MonomioAlgebrico]:
    """Genera la somma algebrica che sostituisce il monomio cliccato.

    ``selezioni`` associa ogni parte letterale disponibile al numero di termini
    da generare. Per la parte del bersaglio i coefficienti sommano al suo
    coefficiente; per le altre parti sommano a zero (minimo 2 termini).

    ``esistenti`` sono gli altri monomi già presenti nello stesso livello
    (escluso il bersaglio). Ognuno viene assorbito in un termine generato della
    stessa parte: prima in quello di segno opposto con coefficiente massimo,
    altrimenti in quello di segno uguale con coefficiente minimo.
    """
    return genera_somma_selezionati(
        [bersaglio],
        selezioni,
        esistenti=esistenti,
        tipo_numero=tipo_numero,
        num_max=num_max,
        max_den=max_den,
    )


def genera_prima_espressione_algebrica(
    tipo_numero: str = "interi",
    n_monomi: int = 2,
    n_visibili: int = 2,
    n_lettere: int = 2,
    lettere: str | Iterable[str] | None = None,
    esponente_min: int = 0,
    esponente_max: int = 5,
    num_max: int = 9,
    max_den: int = 60,
    max_tentativi: int = 4000,
) -> EspressioneAlgebrica:
    """Genera la prima espressione algebrica: un polinomio di T monomi.

    I T monomi hanno parti letterali tutte diverse (mai simili tra loro).
    ``n_visibili`` di essi, scelti a caso, hanno coefficiente non nullo e
    formano il risultato; i restanti hanno coefficiente zero e non
    contribuiscono alla somma. Le lettere sono scelte una volta per esercizio
    e condivise; ogni esponente va da 0 (lettera omessa) a ``esponente_max``.

    Parametri:
        tipo_numero: str - ``interi`` oppure ``frazioni`` per i coefficienti.
        n_monomi: int - Numero totale di monomi del polinomio.
        n_visibili: int - Monomi a coefficiente non nullo (0 ammesso).
        n_lettere: int - Lettere distinte quando ``lettere`` è None.
        lettere: str | Iterable[str] | None - Lettere fisse dell'esercizio.
        esponente_min: int - Esponente minimo per lettera (0 = lettera omessa).
        esponente_max: int - Esponente massimo (default 5).
        num_max: int - Valore assoluto massimo dei coefficienti/numeratori.
        max_den: int - Denominatore massimo per la parte frazionaria.
        max_tentativi: int - Tentativi massimi prima dell'errore.

    Restituisce:
        EspressioneAlgebrica - Monomi generati e conteggio dei visibili.

    Esempio:
        genera_prima_espressione_algebrica(n_monomi=4, n_visibili=2)
    """
    if tipo_numero not in ("interi", "frazioni"):
        raise ValueError("Il tipo di numero deve essere 'interi' o 'frazioni'.")
    if isinstance(n_monomi, bool) or not isinstance(n_monomi, int) or n_monomi < 1:
        raise ValueError("n_monomi deve essere un intero positivo.")
    if isinstance(n_visibili, bool) or not isinstance(n_visibili, int) or not (
        0 <= n_visibili <= n_monomi
    ):
        raise ValueError("n_visibili deve essere compreso tra 0 e n_monomi.")
    if isinstance(n_lettere, bool) or not isinstance(n_lettere, int) or n_lettere < 1:
        raise ValueError("n_lettere deve essere un intero positivo.")
    if isinstance(esponente_max, bool) or not isinstance(esponente_max, int) or esponente_max < 1:
        raise ValueError("esponente_max deve essere un intero positivo.")
    if (
        isinstance(esponente_min, bool)
        or not isinstance(esponente_min, int)
        or esponente_min < 0
        or esponente_min > esponente_max
    ):
        raise ValueError("esponente_min deve essere tra 0 ed esponente_max.")
    if isinstance(num_max, bool) or not isinstance(num_max, int) or num_max < 1:
        raise ValueError("num_max deve essere un intero positivo.")
    if isinstance(max_den, bool) or not isinstance(max_den, int) or max_den < 2:
        raise ValueError("max_den deve essere un intero almeno 2.")
    if isinstance(max_tentativi, bool) or not isinstance(max_tentativi, int) or max_tentativi < 1:
        raise ValueError("max_tentativi deve essere un intero positivo.")

    if lettere is None:
        alfabeto = list("abcdefghijklmnopqrstuvwxyz")
        pool = sorted(random.sample(alfabeto, min(n_lettere, len(alfabeto))))
    else:
        pool = sorted({str(lettera) for lettera in lettere})
        if not pool:
            raise ValueError("lettere non può essere vuoto.")

    combinazioni = list(
        itertools.product(range(esponente_min, esponente_max + 1), repeat=len(pool))
    )
    if n_monomi > len(combinazioni):
        raise ValueError(
            "Troppi monomi per le lettere e gli esponenti disponibili."
        )

    for _ in range(max_tentativi):
        scelte = random.sample(combinazioni, n_monomi)
        parti = [
            tuple(
                (lettera, esponente)
                for lettera, esponente in zip(pool, combinazione)
                if esponente
            )
            for combinazione in scelte
        ]
        if n_monomi > 1 and not any(parti):
            continue
        ordine = list(range(n_monomi))
        random.shuffle(ordine)
        ordine = ordine[:n_visibili] + ordine[n_visibili:]
        monomi: list[MonomioAlgebrico] = []
        for posizione, indice in enumerate(ordine):
            coefficiente = (
                _coefficiente_casuale(tipo_numero, num_max, max_den)
                if posizione < n_visibili
                else Fraction(0)
            )
            monomi.append(MonomioAlgebrico(coefficiente, parti[indice]))
        return EspressioneAlgebrica(monomi, n_visibili)

    raise ValueError("Nessuna espressione algebrica valida per i limiti richiesti.")


# ---------------------------------------------------------------------------
# Operazioni guidate sui monomi selezionati
# ---------------------------------------------------------------------------


def _somma_monomi(monomi: list[MonomioAlgebrico]) -> PolinomioAlgebrico:
    return PolinomioAlgebrico(monomi).normalizzato()


def genera_divisione_monomi(
    monomi: list[MonomioAlgebrico], coefficiente_m: int = 1
) -> dict:
    """Costruisce ``(Σ a_i·m) ÷ m``: il valore resta ``Σ a_i``.

    ``m`` usa tutte le lettere dei monomi selezionati con l'esponente massimo
    osservato; il coefficiente è arbitrario e non nullo.
    """
    if not monomi:
        raise ValueError("Serve almeno un monomio selezionato.")
    if _somma_monomi(monomi).is_zero:
        raise ValueError("La somma dei monomi selezionati è zero.")
    parti: dict[str, int] = {}
    for monomio_sel in monomi:
        for lettera, esponente in monomio_sel.parti:
            parti[lettera] = max(parti.get(lettera, 0), esponente)
    coefficiente = int(coefficiente_m) or 1
    m = MonomioAlgebrico(Fraction(coefficiente), tuple(parti.items()))
    numeratore = [monomio_sel.moltiplica(m).a_nodo() for monomio_sel in monomi]
    return divisione(gruppo(numeratore), m.a_nodo())


def genera_moltiplicazione_monomi(
    selezionati: list[MonomioAlgebrico],
    disponibili: list[MonomioAlgebrico],
    n_fattori: int = 1,
    tipo_numero: str = "interi",
) -> tuple[dict, list[MonomioAlgebrico]]:
    """Costruisce ``(Σ a_i/f_i)·(Π fattori)`` e la compensazione esatta.

    Restituisce ``(nodo_prodotto, compensazioni)``: il valore del prodotto più
    le compensazioni è esattamente ``Σ a_i``. I fattori sono presi dai monomi
    disponibili non simili ai selezionati, preferendo quelli che dividono
    almeno un selezionato.
    """
    if not selezionati:
        raise ValueError("Serve almeno un monomio selezionato.")
    if n_fattori not in (1, 2):
        raise ValueError("n_fattori deve essere 1 oppure 2.")
    somma_selezionati = _somma_monomi(selezionati)
    if somma_selezionati.is_zero:
        raise ValueError("La somma dei monomi selezionati è zero.")

    visti: set[tuple[tuple[str, int], ...]] = set()
    candidati: list[MonomioAlgebrico] = []
    for monomio_disp in disponibili:
        if monomio_disp.coefficiente == 0:
            continue
        if any(monomio_disp.simile(sel) for sel in selezionati):
            continue
        if monomio_disp.parti in visti:
            continue
        visti.add(monomio_disp.parti)
        candidati.append(MonomioAlgebrico(Fraction(1), monomio_disp.parti))

    non_vuoti = [c for c in candidati if c.parti]
    if non_vuoti:
        candidati = non_vuoti
    if not candidati:
        lettere = sorted({l for sel in selezionati for l, _e in sel.parti}) or ["x"]
        candidati = [
            MonomioAlgebrico(Fraction(1), ((random.choice(lettere), 1),))
            for _ in range(n_fattori)
        ]

    while len({c.parti for c in candidati}) < n_fattori:
        lettere = sorted({l for sel in selezionati for l, _e in sel.parti}) or ["x"]
        nuovo = MonomioAlgebrico(Fraction(1), ((random.choice(lettere), 1),))
        if nuovo.parti in {c.parti for c in candidati}:
            break
        candidati.append(nuovo)

    for _tentativo in range(300):
        fattori: list[MonomioAlgebrico] = []
        for _ in range(n_fattori):
            divisori = [
                c
                for c in candidati
                if any(sel.dividi(c) is not None for sel in selezionati)
            ]
            disponibili = [
                c for c in (divisori or candidati) if c not in fattori
            ]
            scelta = random.choice(disponibili or (divisori or candidati))
            fattori.append(scelta)
            if not divisori:
                candidati = [
                    c for c in candidati if c.parti != scelta.parti
                ] or [scelta]

        primi: list[MonomioAlgebrico] = []
        for sel in selezionati:
            assegnato = next(
                (f for f in fattori if sel.dividi(f) is not None), fattori[0]
            )
            quoziente = sel.dividi(assegnato)
            if quoziente is not None and (
                tipo_numero != "interi"
                or quoziente.coefficiente.denominator == 1
            ):
                primi.append(quoziente)
            else:
                primi.append(sel)

        # Nessun monomio simile dentro la stessa parentesi.
        if len({m.parti for m in fattori}) == len(fattori) and len(
            {m.parti for m in primi}
        ) == len(primi):
            break
    else:
        raise ValueError(
            "Impossibile evitare monomi simili nella stessa parentesi."
        )

    espansi: list[MonomioAlgebrico] = []
    for termine in primi:
        for fattore in fattori:
            espansi.append(termine.moltiplica(fattore))
    espansione = _somma_monomi(espansi)
    differenza = somma_selezionati.somma(espansione.opposto()).normalizzato()

    nodo = prodotto(
        gruppo([termine.a_nodo() for termine in primi]),
        gruppo([fattore.a_nodo() for fattore in fattori]),
    )
    return nodo, differenza.termini


def incorpora_compensazioni(
    compensazioni: list[MonomioAlgebrico],
    esistenti: list[MonomioAlgebrico],
) -> list[MonomioAlgebrico]:
    """Fonde le compensazioni nei termini esistenti secondo la regola concordata.

    Per ogni compensazione: se esiste un termine simile di segno opposto si
    somma a quello con valore assoluto maggiore; altrimenti a quello di segno
    uguale con valore assoluto minore; se non esiste un simile si aggiunge.
    """
    risultato = [termine for termine in esistenti if termine.coefficiente != 0]
    for compensazione in compensazioni:
        if compensazione.coefficiente == 0:
            continue
        candidati = [
            indice
            for indice, termine in enumerate(risultato)
            if termine.parti == compensazione.parti
        ]
        if not candidati:
            risultato.append(compensazione)
            continue
        opposti = [
            indice
            for indice in candidati
            if risultato[indice].coefficiente * compensazione.coefficiente < 0
        ]
        if opposti:
            indice = max(opposti, key=lambda i: abs(risultato[i].coefficiente))
        else:
            indice = min(candidati, key=lambda i: abs(risultato[i].coefficiente))
        nuovo = risultato[indice].coefficiente + compensazione.coefficiente
        if nuovo == 0:
            del risultato[indice]
        else:
            risultato[indice] = MonomioAlgebrico(nuovo, compensazione.parti)
    return risultato


# ---------------------------------------------------------------------------
# Generazione inversa della moltiplicazione (specifica istruzioni.txt)
# ---------------------------------------------------------------------------


def _scomponi_monomio(
    monomio: MonomioAlgebrico, tentativi: int = 48, *, solo_interi: bool = False
) -> list[tuple[MonomioAlgebrico, MonomioAlgebrico]]:
    """Coppie ``(f1, f2)`` con ``f1·f2 = monomio``, entrambi non nulli."""
    if monomio.coefficiente == 0:
        raise ValueError("Il monomio da scomporre non può essere nullo.")

    def _divisori(n: int) -> list[int]:
        return [d for d in range(1, abs(n) + 1) if n % d == 0]

    visti = set()
    coppie: list[tuple[MonomioAlgebrico, MonomioAlgebrico]] = []
    for _ in range(tentativi):
        numero = abs(monomio.coefficiente.numerator)
        denominatore = monomio.coefficiente.denominator
        d1 = random.choice(_divisori(numero))
        dd1 = random.choice(_divisori(denominatore))
        c1 = Fraction(d1, dd1)
        if monomio.coefficiente < 0 and random.random() < 0.5:
            c1 = -c1
        c2 = monomio.coefficiente / c1
        p1: dict[str, int] = {}
        p2: dict[str, int] = {}
        for lettera, esponente in monomio.parti:
            e1 = random.randint(0, esponente)
            if e1:
                p1[lettera] = e1
            if esponente - e1:
                p2[lettera] = esponente - e1
        f1 = MonomioAlgebrico(c1, tuple(p1.items()))
        f2 = MonomioAlgebrico(c2, tuple(p2.items()))
        if f1.coefficiente == 0 or f2.coefficiente == 0:
            continue
        if solo_interi and (
            f1.coefficiente.denominator != 1 or f2.coefficiente.denominator != 1
        ):
            continue
        chiave = (f1, f2)
        if chiave in visti:
            continue
        visti.add(chiave)
        coppie.append((f1, f2))
    return coppie or [(MonomioAlgebrico(Fraction(1)), monomio)]


def _somma_polinomio(termini: list[MonomioAlgebrico]) -> PolinomioAlgebrico:
    return PolinomioAlgebrico(termini).normalizzato()


def _rimuovi_un_esemplare(
    termini: list[MonomioAlgebrico], da_rimuovere: list[MonomioAlgebrico]
) -> list[MonomioAlgebrico]:
    restanti = list(termini)
    for tolto in da_rimuovere:
        for indice, termine in enumerate(restanti):
            if (
                termine.parti == tolto.parti
                and termine.coefficiente == tolto.coefficiente
            ):
                del restanti[indice]
                break
    return restanti


def _abbina_incroci(
    incroci: list[MonomioAlgebrico],
    candidati: list[MonomioAlgebrico],
) -> tuple[list[MonomioAlgebrico], int, list[MonomioAlgebrico]]:
    """Assegna i prodotti incrociati ai monomi non selezionati.

    Priorità: segno opposto con valore assoluto massimo, poi segno uguale con
    valore assoluto minimo. Ogni candidato è usato al più una volta.
    Restituisce ``(correzioni, abbinati, candidati_liberi)``.
    """
    liberi = list(candidati)
    correzioni: list[MonomioAlgebrico] = []
    abbinati = 0
    for incrocio in sorted(
        incroci, key=lambda m: (-abs(m.coefficiente), m.parti)
    ):
        simili = [c for c in liberi if c.parti == incrocio.parti]
        scelto = None
        if simili:
            opposti = [
                c for c in simili if c.coefficiente * incrocio.coefficiente < 0
            ]
            if opposti:
                scelto = max(opposti, key=lambda c: abs(c.coefficiente))
            else:
                scelto = min(simili, key=lambda c: abs(c.coefficiente))
        if scelto is None:
            correzioni.append(incrocio.opposto())
        else:
            liberi.remove(scelto)
            correzioni.append(
                MonomioAlgebrico(
                    scelto.coefficiente - incrocio.coefficiente, incrocio.parti
                )
            )
            abbinati += 1
    return correzioni, abbinati, liberi


def genera_moltiplicazione_inversa(
    polinomio: list[MonomioAlgebrico],
    selezionati: list[MonomioAlgebrico],
    *,
    tipo_numero: str = "interi",
    max_tentativi: int = 400,
) -> tuple[dict, list[MonomioAlgebrico]]:
    """Genera una moltiplicazione tra parentesi equivalente al polinomio.

    Segue la specifica ``istruzioni.txt``: i monomi selezionati diventano
    prodotti diretti, i prodotti incrociati vengono assorbiti dai monomi non
    selezionati secondo le due priorità, il resto è compensato.

    Restituisce ``(nodo_prodotto, termini_esterni)``: la loro somma algebrica
    restituisce esattamente il polinomio originale.
    """
    if not polinomio:
        raise ValueError("Polinomio vuoto.")
    if not 1 <= len(selezionati) <= 3:
        raise ValueError("Si possono selezionare da 1 a 3 monomi.")
    for indice, primo in enumerate(selezionati):
        for secondo in selezionati[indice + 1:]:
            if primo.simile(secondo):
                raise ValueError("I monomi selezionati non devono essere simili.")
    originale = _somma_polinomio(polinomio)
    if tipo_numero == "interi" and any(
        termine.coefficiente.denominator != 1 for termine in originale.termini
    ):
        raise ValueError("In modalità interi il polinomio contiene frazioni.")
    non_selezionati = originale.somma(
        _somma_polinomio(selezionati).opposto()
    ).normalizzato().termini

    migliore: tuple[int, int, dict, list[MonomioAlgebrico]] | None = None
    for _ in range(int(max_tentativi)):
        coppie = [
            _scomponi_monomio(s, solo_interi=(tipo_numero == "interi"))
            for s in selezionati
        ]
        scelte = [random.choice(c) for c in coppie]

        if len(selezionati) == 1:
            f1, f2 = scelte[0]
            candidati_h = []
            for esistente in non_selezionati:
                h = esistente.dividi(f2)
                if h is not None:
                    candidati_h.append(h)
            if tipo_numero == "interi":
                candidati_h = [
                    h for h in candidati_h if h.coefficiente.denominator == 1
                ]
            if not candidati_h:
                lettere = sorted(
                    {l for l, _e in selezionati[0].parti}
                ) or ["x"]
                candidati_h = [
                    MonomioAlgebrico(
                        Fraction(1), ((random.choice(lettere), 1),)
                    )
                ]
            h = random.choice(candidati_h)
            primo = [f1, h]
            secondo = [f2]
        elif len(selezionati) == 2:
            primo = [scelte[0][0], scelte[1][0]]
            secondo = [scelte[0][1], scelte[1][1]]
        else:
            assegnazione = random.choice(((0, 1, 0), (0, 1, 1), (0, 0, 1)))
            secondo = [scelte[0][1], scelte[1][1]]
            primo = []
            valido = True
            for selezionato, indice_secondo in zip(selezionati, assegnazione):
                quoziente = selezionato.dividi(secondo[indice_secondo])
                if quoziente is None:
                    valido = False
                    break
                if (
                    tipo_numero == "interi"
                    and quoziente.coefficiente.denominator != 1
                ):
                    valido = False
                    break
                primo.append(quoziente)
            if not valido:
                continue

        prodotti = [a.moltiplica(b) for a in primo for b in secondo]
        espansione = _somma_polinomio(prodotti)
        incroci = espansione.somma(
            _somma_polinomio(selezionati).opposto()
        ).normalizzato().termini
        correzioni, abbinati, liberi = _abbina_incroci(incroci, non_selezionati)
        esterni = [
            m for m in [*correzioni, *liberi] if m.coefficiente != 0
        ]
        dist = len({m.parti for m in esterni})
        punteggio = (abbinati, -dist)
        if migliore is None or punteggio > migliore[:2]:
            nodo = prodotto(
                gruppo([t.a_nodo() for t in primo]),
                gruppo([t.a_nodo() for t in secondo]),
            )
            migliore = (abbinati, -dist, nodo, esterni)

    if migliore is None:
        raise ValueError("Nessuna scomposizione valida trovata.")
    _abbinati, _dist, nodo, esterni = migliore
    totale = valuta_polinomio(nodo).somma(PolinomioAlgebrico(esterni))
    if totale.normalizzato() != originale:
        raise AssertionError("La generazione inversa non conserva il polinomio.")
    return nodo, esterni
