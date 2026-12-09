"""Costruttori di nodi e valutazione esatta di espressioni intere e frazionarie."""

from __future__ import annotations

from fractions import Fraction


def numero(valore: int | Fraction) -> dict:
    """Crea un nodo numerico intero oppure un nodo frazionario esatto.

    Quando il valore e' una ``Fraction`` con denominatore diverso da uno, il
    nodo conserva numeratore, denominatore e segno in forma non ridotta, cosi'
    la frazione puo' essere mostrata prima della semplificazione e ridotta in
    un passaggio dedicato.

    Parametri:
        valore: int | Fraction - Numero intero oppure frazione esatta.

    Restituisce:
        dict - Nodo ``numero`` per gli interi, nodo ``frac`` per le frazioni.

    Esempio:
        numero(Fraction(6, 4)) restituisce {"tipo": "frac", "n": 6, "d": 4, "segno": 1}
    """
    if isinstance(valore, Fraction):
        if valore.denominator == 1:
            return {"tipo": "numero", "valore": int(valore.numerator)}
        segno = -1 if valore.numerator < 0 else 1
        return frazione_nodo(abs(int(valore.numerator)), int(valore.denominator), segno)
    if isinstance(valore, bool) or not isinstance(valore, int):
        raise TypeError("Il valore di un nodo numerico deve essere int o Fraction.")
    return {"tipo": "numero", "valore": int(valore)}


def _numero_esatto(valore: int | Fraction) -> dict:
    """Crea un nodo ``numero`` che conserva anche un valore frazionario.

    Serve alla compatibilità con le librerie VLB storiche che considerano
    concluso uno svolgimento solo quando il vettore contiene un nodo
    ``numero``. Il rendering continua a usare ``mfrac`` grazie al valore
    ``Fraction`` conservato nel nodo.
    """
    if isinstance(valore, Fraction):
        if valore.denominator == 1:
            return numero(int(valore))
        return {"tipo": "numero", "valore": valore}
    return numero(valore)


def frazione_nodo(numeratore: int, denominatore: int, segno: int = 1,
                  barrato: bool = False) -> dict:
    """Crea un nodo frazione senza ridurre numeratore e denominatore.

    Il nodo conserva i termini originali: la riduzione avviene soltanto nello
    svolgimento didattico. Il denominatore resta sempre positivo e il segno
    della frazione e' memorizzato separatamente.

    Parametri:
        numeratore: int - Numeratore non negativo della frazione.
        denominatore: int - Denominatore positivo della frazione.
        segno: int - Segno della frazione, positivo o negativo.
        barrato: bool - Se vero il nodo e' gia' destinato alla barratura.

    Restituisce:
        dict - Nodo del tipo ``frac`` con chiavi ``n``, ``d`` e ``segno``.

    Esempio:
        frazione_nodo(6, 8) restituisce {"tipo": "frac", "n": 6, "d": 8, "segno": 1}
    """
    if isinstance(numeratore, bool) or not isinstance(numeratore, int):
        raise TypeError("Il numeratore deve essere un intero.")
    if isinstance(denominatore, bool) or not isinstance(denominatore, int):
        raise TypeError("Il denominatore deve essere un intero.")
    if denominatore == 0:
        raise ZeroDivisionError("Il denominatore di una frazione non puo' essere zero.")
    if numeratore < 0:
        numeratore = -numeratore
        segno = -segno
    if denominatore < 0:
        denominatore = -denominatore
        segno = -segno
    nodo = {
        "tipo": "frac",
        "n": int(numeratore),
        "d": int(denominatore),
        "segno": 1 if segno >= 0 else -1,
    }
    if numeratore == 0:
        nodo["segno"] = 1
    if barrato:
        nodo["barrato"] = True
    return nodo


def prodotto(*fattori: dict) -> dict:
    """Crea un nodo prodotto a partire dai fattori.

    Parametri:
        *fattori: dict - Nodi numerici o composti da moltiplicare.

    Restituisce:
        dict - Dizionario del tipo ``prodotto``.

    Esempio:
        prodotto(numero(2), numero(-3))
    """
    return {"tipo": "prodotto", "fattori": [_copia_elemento(x) for x in fattori]}


def divisione(dividendo: dict, divisore: dict) -> dict:
    """Crea un nodo divisione binaria ordinata ``dividendo ÷ divisore``.

    A differenza di prodotto e gruppo la divisione non è commutativa: il
    dividendo e il divisore restano in posizioni fisse e lo svolgimento deve
    risolverli nell'ordine corretto.

    Parametri:
        dividendo: dict - Nodo numerico o composto da dividere.
        divisore: dict - Nodo numerico o composto per cui dividere.

    Restituisce:
        dict - Dizionario del tipo ``divisione``.

    Esempio:
        divisione(numero(12), numero(3)) restituisce 12 ÷ 3
    """
    return {
        "tipo": "divisione",
        "dividendo": _copia_elemento(dividendo),
        "divisore": _copia_elemento(divisore),
    }


def segnato(segno: int, elemento: dict) -> dict:
    """Avvolge un nodo con un segno esterno esplicito.

    Distingue ``(-3)^2`` da ``-3^2``: nel primo caso il segno sta dentro la
    base della potenza, nel secondo fuori.

    Parametri:
        segno: int - Segno esterno, positivo o negativo.
        elemento: dict - Nodo a cui applicare il segno.

    Restituisce:
        dict - Nodo del tipo ``segnato``.
    """
    return {
        "tipo": "segnato",
        "segno": 1 if int(segno) >= 0 else -1,
        "elemento": _copia_elemento(elemento),
    }


def potenza(base: dict, esponente: int) -> dict:
    """Crea un nodo potenza ``base^esponente``.

    L'esponente è un intero: positivo, oppure negativo quando la base è una
    frazione (reciproco). Lo zero come esponente non è usato dai generatori.

    Parametri:
        base: dict - Nodo della base.
        esponente: int - Esponente intero.

    Restituisce:
        dict - Nodo del tipo ``potenza``.
    """
    if isinstance(esponente, bool) or not isinstance(esponente, int):
        raise TypeError("L'esponente della potenza deve essere un intero.")
    return {
        "tipo": "potenza",
        "base": _copia_elemento(base),
        "esponente": esponente,
    }


def gruppo(elementi: list[dict], segno: int = 1) -> dict:
    """Crea un gruppo di elementi con un segno esterno.

    Parametri:
        elementi: list[dict] - Nodi contenuti nel gruppo.
        segno: int - Segno positivo o negativo del gruppo.

    Restituisce:
        dict - Dizionario del tipo ``gruppo``.

    Esempio:
        gruppo([numero(2), numero(3)], segno=-1)
    """
    return {
        "tipo": "gruppo",
        "segno": 1 if segno >= 0 else -1,
        "elementi": [_copia_elemento(x) for x in elementi],
    }


def monomio(coefficiente: int | Fraction, variabile: str = "x",
            grado: int = 1, parti: dict[str, int] | None = None) -> dict:
    """Crea un nodo monomio letterale con coefficiente esatto.

    Il coefficiente resta un intero quando il denominatore è uno, altrimenti
    viene conservato come ``Fraction``; la parte letterale è descritta da
    ``variabile`` e da ``grado`` (esponente intero non negativo). Il parametro
    opzionale ``parti`` consente monomi a più lettere, es. ``{"x": 2, "y": 1}``:
    in quel caso ``variabile``/``grado`` restano come alias della prima lettera
    per la retrocompatibilità, mentre la forma completa vive in ``parti``.

    Parametri:
        coefficiente: int | Fraction - Coefficiente numerico del monomio.
        variabile: str - Lettera del monomio (predefinita ``x``).
        grado: int - Esponente intero non negativo della lettera.
        parti: dict[str, int] | None - Parti letterali complete; ``None``
            conserva il formato storico a una sola lettera.

    Restituisce:
        dict - Nodo del tipo ``monomio`` con ``coefficiente``, ``variabile`` e
        ``grado`` (più ``parti`` quando richiesto).

    Esempio:
        monomio(3, "x", 2) restituisce il monomio 3x².
        monomio(2, parti={"x": 2, "y": 1}) restituisce 2x²y.
    """
    if isinstance(coefficiente, bool) or not isinstance(coefficiente, (int, Fraction)):
        raise TypeError("Il coefficiente del monomio deve essere int o Fraction.")
    if not isinstance(variabile, str) or not variabile:
        raise ValueError("La variabile del monomio deve essere una stringa non vuota.")
    if isinstance(grado, bool) or not isinstance(grado, int) or grado < 0:
        raise ValueError("Il grado del monomio deve essere un intero non negativo.")
    valore = Fraction(coefficiente)
    nodo = {
        "tipo": "monomio",
        "coefficiente": int(valore) if valore.denominator == 1 else valore,
        "variabile": variabile,
        "grado": grado,
    }
    if parti is not None:
        if not isinstance(parti, dict):
            raise TypeError("parti deve essere un dizionario lettera -> esponente.")
        pulite = {
            str(lettera): int(esponente)
            for lettera, esponente in parti.items()
            if int(esponente) > 0
        }
        if pulite:
            nodo["parti"] = dict(sorted(pulite.items()))
            prima = sorted(pulite)[0]
            nodo["variabile"] = prima
            nodo["grado"] = pulite[prima]
    return nodo


def polinomio(termini: list[dict], variabile: str = "x") -> dict:
    """Crea un nodo polinomio a partire dai suoi termini additivi.

    I termini restano nell'ordine ricevuto: la somma dei simili e la
    barratura degli opposti sono passaggi didattici dello svolgimento, non
    della costruzione del nodo.

    Parametri:
        termini: list[dict] - Nodi ``monomio`` oppure ``numero``.
        variabile: str - Lettera principale del polinomio (predefinita ``x``).

    Restituisce:
        dict - Nodo del tipo ``polinomio`` con la lista dei termini.

    Esempio:
        polinomio([monomio(2, "x", 1), numero(3)]) restituisce 2x + 3.
    """
    if not isinstance(termini, list):
        raise TypeError("I termini del polinomio devono essere una lista.")
    if not isinstance(variabile, str) or not variabile:
        raise ValueError("La variabile del polinomio deve essere una stringa non vuota.")
    copiati: list[dict] = []
    for termine in termini:
        if not isinstance(termine, dict):
            raise TypeError("Ogni termine del polinomio deve essere un dizionario.")
        if termine.get("tipo") not in ("monomio", "numero", "frac"):
            raise ValueError(
                "Un polinomio accetta solo termini monomio, numero o frac, non "
                + str(termine.get("tipo"))
            )
        copiati.append(_copia_elemento(termine))
    return {"tipo": "polinomio", "variabile": variabile, "termini": copiati}


def _copia_elemento(x: dict) -> dict:
    tipo = x["tipo"]
    if tipo == "numero":
        copia = _numero_esatto(x["valore"])
    elif tipo == "frac":
        copia = frazione_nodo(
            int(x.get("n", 0)),
            int(x.get("d", 1)),
            int(x.get("segno", 1)),
            bool(x.get("barrato", False)),
        )
    elif tipo == "prodotto":
        copia = prodotto(*x["fattori"])
    elif tipo == "divisione":
        copia = divisione(x["dividendo"], x["divisore"])
    elif tipo == "potenza":
        copia = potenza(x["base"], int(x.get("esponente", 1)))
    elif tipo == "segnato":
        copia = segnato(int(x.get("segno", 1)), x["elemento"])
    elif tipo == "gruppo":
        copia = gruppo(x["elementi"], x.get("segno", 1))
    elif tipo == "monomio":
        copia = monomio(
            x.get("coefficiente", 0),
            x.get("variabile", "x"),
            int(x.get("grado", 0)),
            parti=x.get("parti"),
        )
    elif tipo == "polinomio":
        copia = polinomio(x.get("termini", []), x.get("variabile", "x"))
    else:
        raise ValueError("Tipo di elemento non riconosciuto: " + str(tipo))
    if x.get("barrato"):
        copia["barrato"] = True
    return copia


def _semplifica_gruppo(gruppo_nodo: dict) -> dict:
    elementi = [_copia_elemento(x) for x in gruppo_nodo["elementi"]]
    if len(elementi) == 1:
        valore = valore_elemento(elementi[0])
        if gruppo_nodo.get("segno", 1) < 0:
            valore = -valore
        return numero(valore)
    return gruppo(elementi, gruppo_nodo.get("segno", 1))


def _semplifica_prodotto(prodotto_nodo: dict) -> dict:
    fattori = [_copia_elemento(x) for x in prodotto_nodo["fattori"]]
    if all(
        isinstance(fattore, dict) and fattore.get("tipo") in ("numero", "frac")
        for fattore in fattori
    ):
        return numero(valore_elemento(prodotto_nodo))
    return prodotto(*fattori)


def _valore_intero_elemento(x: object) -> int | Fraction:
    if isinstance(x, Fraction):
        valore = x
    elif isinstance(x, dict):
        tipo = x.get("tipo")
        if tipo == "numero":
            contenuto = x.get("valore", 0)
            valore = (
                contenuto
                if isinstance(contenuto, Fraction)
                else Fraction(int(contenuto), 1)
            )
        elif tipo == "frac":
            valore = Fraction(
                int(x.get("segno", 1)) * int(x.get("n", 0)),
                int(x.get("d", 1)),
            )
        elif tipo == "prodotto":
            valore = Fraction(1)
            for fattore in x["fattori"]:
                valore = valore * _valore_intero_elemento(fattore)
        elif tipo == "divisione":
            dividendo = Fraction(_valore_intero_elemento(x["dividendo"]))
            divisore = Fraction(_valore_intero_elemento(x["divisore"]))
            if divisore == 0:
                raise ZeroDivisionError("Divisione per zero.")
            valore = dividendo / divisore
        elif tipo == "potenza":
            base = Fraction(_valore_intero_elemento(x["base"]))
            esponente = int(x.get("esponente", 1))
            if base == 0 and esponente < 0:
                raise ZeroDivisionError("Potenza con base zero ed esponente negativo.")
            valore = base ** esponente
        elif tipo == "segnato":
            valore = Fraction(int(x.get("segno", 1))) * Fraction(
                _valore_intero_elemento(x["elemento"])
            )
        elif tipo == "gruppo":
            valore = calcolo_totale(x["elementi"])
            if x.get("segno", 1) < 0:
                valore = -valore
        elif tipo == "monomio":
            if int(x.get("grado", 0)) != 0:
                raise TypeError(
                    "Il monomio è letterale: serve un valore per la variabile."
                )
            valore = Fraction(x.get("coefficiente", 0))
        elif tipo == "polinomio":
            raise TypeError(
                "Il polinomio è letterale: serve un valore per la variabile."
            )
        else:
            raise TypeError("Elemento non appartenente al generatore corrente.")
    elif isinstance(x, int) and not isinstance(x, bool):
        valore = Fraction(int(x), 1)
    elif isinstance(x, Fraction):
        valore = x
    else:
        raise TypeError("Elemento non appartenente al generatore corrente.")
    if not isinstance(valore, Fraction):
        valore = Fraction(valore)
    return int(valore) if valore.denominator == 1 else valore


def valore_elemento(elemento: int | Fraction | dict) -> int | Fraction:
    """Valuta un nodo numerico intero o frazionario in modo esatto.

    Tutte le operazioni interne usano ``fractions.Fraction``. Il risultato
    torna a essere un intero soltanto quando il denominatore finale vale uno.

    Parametri:
        elemento: int | Fraction | dict - Valore o nodo ``numero``, ``frac``,
            ``prodotto`` oppure ``gruppo``.

    Restituisce:
        int | Fraction - Valore esatto dell'elemento.

    Esempio:
        valore_elemento(frazione_nodo(3, 4)) restituisce Fraction(3, 4)
    """
    if isinstance(elemento, (dict, Fraction)):
        return _valore_intero_elemento(elemento)
    if isinstance(elemento, int) and not isinstance(elemento, bool):
        return int(elemento)
    raise TypeError("Elemento non appartenente al generatore corrente.")


def calcolo_totale(vettore: list[int | Fraction | dict]) -> int | Fraction:
    """Somma i valori esatti di una sequenza di nodi.

    Parametri:
        vettore: list[int | Fraction | dict] - Sequenza di nodi da sommare.

    Restituisce:
        int | Fraction - Somma esatta; intero se il denominatore finale e' uno.

    Esempio:
        calcolo_totale([numero(2), frazione_nodo(1, 2)]) restituisce Fraction(5, 2)
    """
    totale = Fraction(0)
    for elemento in vettore:
        totale += Fraction(valore_elemento(elemento))
    return int(totale) if totale.denominator == 1 else totale
