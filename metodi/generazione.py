"""Generatori casuali atomici e costruzione delle espressioni intere e frazionarie."""

from __future__ import annotations

import copy
import math
import random
from fractions import Fraction

from .calcoli import (
    _copia_elemento,
    calcolo_totale,
    frazione_nodo,
    gruppo,
    monomio,
    numero,
    polinomio,
    prodotto,
    valore_elemento,
)
from .visualizzazione import mn, mat, riga, mostra_espressione


# Primi di base usati per costruire denominatori didattici: potenze e prodotti
# di due primi. Il limite effettivo resta sempre ``max_den``.
PRIMI_DENOMINATORI = (2, 3, 5, 7)


def denominatori_ammessi(max_den: int = 60) -> list[int]:
    """Restituisce i denominatori generabili entro il limite indicato.

    I denominatori sono potenze di un primo oppure prodotti di due primi
    distinti, costruiti sui primi di base ``2, 3, 5, 7``. Il valore ``1`` non
    compare: le frazioni generate restano frazioni proprie o improprie, non
    interi camuffati.

    Parametri:
        max_den: int - Denominatore massimo consentito.

    Restituisce:
        list[int] - Denominatori ammessi, ordinati e senza duplicati.

    Esempio:
        denominatori_ammessi(12) restituisce [2, 3, 4, 5, 6, 7, 8, 9, 10]
    """
    if isinstance(max_den, bool) or not isinstance(max_den, int) or max_den <= 0:
        raise ValueError("max_den deve essere un intero positivo.")
    candidati: set[int] = set()
    for primo in PRIMI_DENOMINATORI:
        potenza = primo
        while potenza <= max_den:
            candidati.add(potenza)
            potenza *= primo
    for indice, primo in enumerate(PRIMI_DENOMINATORI):
        for secondo in PRIMI_DENOMINATORI[indice + 1:]:
            prodotto_primi = primo * secondo
            if prodotto_primi <= max_den:
                candidati.add(prodotto_primi)
    if not candidati:
        raise ValueError("max_den è troppo piccolo per generare un denominatore.")
    return sorted(candidati)


def genera_denominatore(max_den: int = 60, mcm_corrente: int = 1,
                        includi_interi: bool = False) -> int:
    """Estrae un denominatore ammesso rispettando il minimo comune multiplo.

    Parametri:
        max_den: int - Denominatore massimo consentito.
        mcm_corrente: int - MCM già raggiunto dall'espressione.
        includi_interi: bool - Se vero ammette anche il denominatore ``1``.

    Restituisce:
        int - Denominatore casuale compatibile con i limiti.

    Esempio:
        genera_denominatore(20, mcm_corrente=4)
    """
    if isinstance(mcm_corrente, bool) or not isinstance(mcm_corrente, int) or mcm_corrente <= 0:
        raise ValueError("mcm_corrente deve essere un intero positivo.")
    if isinstance(max_den, bool) or not isinstance(max_den, int) or max_den <= 0:
        raise ValueError("max_den deve essere un intero positivo.")
    if max_den == 1:
        if includi_interi and mcm_corrente == 1:
            return 1
        raise ValueError("max_den è troppo piccolo per generare un denominatore.")
    candidati = denominatori_ammessi(max_den)
    if includi_interi:
        candidati = [1] + candidati
    compatibili = [
        denominatore
        for denominatore in candidati
        if math.lcm(mcm_corrente, denominatore) <= max_den
    ]
    if not compatibili:
        raise ValueError("Nessun denominatore compatibile con max_den e l'MCM corrente.")
    return random.choice(compatibili)


def genera_frazione(max_den: int = 60, min_num: int = -9, max_num: int = 9,
                    escludi_zero: bool = True, includi_interi: bool = False,
                    mcm_corrente: int = 1) -> dict:
    """Genera un nodo frazione non ridotto con denominatori controllati.

    Il numeratore viene estratto con ``casuale_intero`` nell'intervallo
    richiesto e non può annullare la frazione trasformandola in un intero.
    Il denominatore proviene da ``genera_denominatore``: è una potenza di un
    primo oppure il prodotto di due primi, entro ``max_den``. Il nodo conserva
    numeratore e denominatore originali, così la semplificazione può essere
    mostrata come passaggio separato.

    Parametri:
        max_den: int - Denominatore massimo consentito.
        min_num: int - Numeratore minimo incluso.
        max_num: int - Numeratore massimo incluso.
        escludi_zero: bool - Se vero, evita il numeratore nullo.
        includi_interi: bool - Se vero, ammette anche denominatori unitari.
        mcm_corrente: int - MCM già raggiunto dall'espressione.

    Restituisce:
        dict - Nodo ``numero`` oppure ``frac`` pronto per un'espressione.

    Esempio:
        genera_frazione(max_den=20) restituisce un nodo con ``n``, ``d`` e ``segno``.
    """
    if isinstance(min_num, bool) or not isinstance(min_num, int):
        raise ValueError("min_num deve essere un intero.")
    if isinstance(max_num, bool) or not isinstance(max_num, int):
        raise ValueError("max_num deve essere un intero.")
    if min_num > max_num:
        raise ValueError("Intervallo dei numeratori non valido.")
    for _ in range(600):
        denominatore = genera_denominatore(max_den, mcm_corrente, includi_interi)
        numeratore = casuale_intero(min_num, max_num, escludi_zero)
        if denominatore == 1:
            if includi_interi:
                return numero(numeratore)
            continue
        if numeratore % denominatore == 0:
            continue
        return frazione_nodo(numeratore, denominatore)
    raise ValueError("Nessuna frazione compatibile con i limiti richiesti.")


def genera_prodotto_frazioni(max_den: int = 60, min_num: int = -9,
                             max_num: int = 9, escludi_zero: bool = True,
                             includi_interi: bool = False,
                             mcm_corrente: int = 1) -> dict:
    """Genera il prodotto di due frazioni con denominatori controllati.

    Entrambi i fattori rispettano ``max_den``. Il prodotto viene calcolato in
    modo esatto con ``Fraction`` e accettato solo se il denominatore ridotto
    del risultato e l'MCM complessivo restano entro ``max_den``. Inoltre il
    risultato non deve diventare un intero, salvo richiesta esplicita.

    Parametri:
        max_den: int - Limite per i denominatori dei fattori e del prodotto.
        min_num: int - Numeratore minimo dei fattori.
        max_num: int - Numeratore massimo dei fattori.
        escludi_zero: bool - Se vero, evita fattori e prodotti nulli.
        includi_interi: bool - Se vero, ammette un prodotto intero.
        mcm_corrente: int - MCM già raggiunto dall'espressione.

    Restituisce:
        dict - Nodo ``prodotto`` con due fattori frazionari.

    Esempio:
        genera_prodotto_frazioni(max_den=20) restituisce un nodo ``prodotto``.
    """
    if isinstance(mcm_corrente, bool) or not isinstance(mcm_corrente, int) or mcm_corrente <= 0:
        raise ValueError("mcm_corrente deve essere un intero positivo.")
    for _ in range(3000):
        primo = genera_frazione(
            max_den=max_den,
            min_num=min_num,
            max_num=max_num,
            escludi_zero=escludi_zero,
            includi_interi=False,
        )
        secondo = genera_frazione(
            max_den=max_den,
            min_num=min_num,
            max_num=max_num,
            escludi_zero=escludi_zero,
            includi_interi=False,
        )
        valore = Fraction(valore_elemento(primo)) * Fraction(valore_elemento(secondo))
        if escludi_zero and valore == 0:
            continue
        if valore.denominator == 1 and not includi_interi:
            continue
        if valore.denominator > max_den:
            continue
        if math.lcm(mcm_corrente, valore.denominator) > max_den:
            continue
        return prodotto(primo, secondo)
    raise ValueError(
        "Nessun prodotto di frazioni con denominatore controllato rispetta i limiti."
    )


def casuale_intero(minimo: int = -10, massimo: int = 10,
                   escludi_zero: bool = True) -> int:
    """Estrae un intero casuale nell'intervallo richiesto.

    Parametri:
        minimo: int - Limite inferiore dell'intervallo.
        massimo: int - Limite superiore dell'intervallo.
        escludi_zero: bool - Se vero, evita il valore zero.

    Restituisce:
        int - Numero casuale compreso tra minimo e massimo.

    Esempio:
        casuale_intero(-5, 5, True)
    """
    minimo, massimo = int(minimo), int(massimo)
    if minimo > massimo:
        raise ValueError("Intervallo casuale non valido.")
    if escludi_zero and minimo <= 0 <= massimo:
        candidati = [n for n in range(minimo, massimo + 1) if n != 0]
        if not candidati:
            raise ValueError("Nessun intero disponibile nell'intervallo richiesto.")
        return random.choice(candidati)
    return random.randint(minimo, massimo)


def genera_intero(minimo: int = -10, massimo: int = 10,
                  escludi_zero: bool = True) -> dict:
    """Genera un nodo numero intero casuale.

    Parametri:
        minimo: int - Limite inferiore.
        massimo: int - Limite superiore.
        escludi_zero: bool - Se vero, evita lo zero.

    Restituisce:
        dict - Nodo ``numero`` pronto per un'espressione.

    Esempio:
        genera_intero(-5, 5, True)
    """
    return numero(casuale_intero(minimo, massimo, escludi_zero))


def genera_prodotto_interi(minimo: int = -10, massimo: int = 10,
                           escludi_zero: bool = True) -> dict:
    """Genera un prodotto di due nodi interi casuali.

    Parametri:
        minimo: int - Limite inferiore dei fattori.
        massimo: int - Limite superiore dei fattori.
        escludi_zero: bool - Se vero, evita fattori nulli.

    Restituisce:
        dict - Nodo ``prodotto`` con due fattori casuali.

    Esempio:
        genera_prodotto_interi(-10, 10, True)
    """
    return prodotto(
        genera_intero(minimo, massimo, escludi_zero),
        genera_intero(minimo, massimo, escludi_zero),
    )


def genera_monomio(variabile: str = "x", max_grado: int = 3,
                   max_coeff: int = 9) -> dict:
    """Genera un monomio letterale casuale a coefficiente non nullo.

    Parametri:
        variabile: str - Lettera del monomio.
        max_grado: int - Esponente massimo incluso (0 ammesso).
        max_coeff: int - Valore assoluto massimo del coefficiente.

    Restituisce:
        dict - Nodo ``monomio`` pronto per un'espressione letterale.

    Esempio:
        genera_monomio("x", max_grado=3, max_coeff=9)
    """
    if not isinstance(variabile, str) or not variabile:
        raise ValueError("variabile deve essere una stringa non vuota.")
    if isinstance(max_grado, bool) or not isinstance(max_grado, int) or max_grado < 0:
        raise ValueError("max_grado deve essere un intero non negativo.")
    if isinstance(max_coeff, bool) or not isinstance(max_coeff, int) or max_coeff <= 0:
        raise ValueError("max_coeff deve essere un intero positivo.")
    grado = random.randint(0, max_grado)
    coefficiente = casuale_intero(-max_coeff, max_coeff, escludi_zero=True)
    return monomio(coefficiente, variabile, grado)


def genera_polinomio(variabile: str = "x", numero_termini: int = 2,
                     max_grado: int = 2) -> dict:
    """Genera un polinomio casuale con termini di gradi distinti.

    I gradi vengono estratti senza ripetizione da ``0..max_grado`` e ordinati
    dal più alto al più basso; ogni termine ha coefficiente non nullo in
    ``[-9, 9]``. Il numero di termini non può superare ``max_grado + 1``.

    Parametri:
        variabile: str - Lettera del polinomio.
        numero_termini: int - Numero di termini da generare.
        max_grado: int - Grado massimo incluso.

    Restituisce:
        dict - Nodo ``polinomio`` con termini monomiali distinti.

    Esempio:
        genera_polinomio("x", numero_termini=2, max_grado=2)
    """
    if not isinstance(variabile, str) or not variabile:
        raise ValueError("variabile deve essere una stringa non vuota.")
    if isinstance(max_grado, bool) or not isinstance(max_grado, int) or max_grado < 0:
        raise ValueError("max_grado deve essere un intero non negativo.")
    if isinstance(numero_termini, bool) or not isinstance(numero_termini, int):
        raise ValueError("numero_termini deve essere un intero.")
    if numero_termini < 1:
        raise ValueError("numero_termini deve essere almeno 1.")
    if numero_termini > max_grado + 1:
        raise ValueError(
            "numero_termini non può superare max_grado + 1 senza gradi ripetuti."
        )
    gradi = sorted(random.sample(range(max_grado + 1), numero_termini), reverse=True)
    termini = [
        monomio(casuale_intero(-9, 9, escludi_zero=True), variabile, grado)
        for grado in gradi
    ]
    return polinomio(termini, variabile)


def _genera_espressione_frazioni(nmin: int, nmax: int, numero_numeri: int,
                                 numeri_moltiplicati: int, escludi_zero: bool,
                                 max_den: int,
                                 risultato: int | Fraction | None) -> list[dict]:
    """Costruisce un'espressione di frazioni senza il termine mancante intero."""
    minimo = max(-9, min(9, nmin))
    massimo = min(9, max(-9, nmax))
    if minimo > massimo:
        minimo, massimo = -9, 9
    quantita_numeri = numero_numeri - numeri_moltiplicati
    if risultato is not None:
        quantita_numeri -= 1
    if quantita_numeri < 0:
        raise ValueError("Numero di termini insufficiente per il risultato richiesto.")
    for _ in range(3000):
        termini: list[dict] = []
        mcm_corrente = 1
        for _ in range(numeri_moltiplicati):
            termine = genera_prodotto_frazioni(
                max_den=max_den,
                min_num=minimo,
                max_num=massimo,
                escludi_zero=escludi_zero,
                mcm_corrente=mcm_corrente,
            )
            termini.append(termine)
            mcm_corrente = math.lcm(
                mcm_corrente,
                Fraction(valore_elemento(termine)).denominator,
            )
        for _ in range(quantita_numeri):
            termine = genera_frazione(
                max_den=max_den,
                min_num=minimo,
                max_num=massimo,
                escludi_zero=escludi_zero,
                mcm_corrente=mcm_corrente,
            )
            termini.append(termine)
            mcm_corrente = math.lcm(mcm_corrente, int(termine["d"]))
        parziale = Fraction(calcolo_totale(termini))
        if risultato is None:
            if escludi_zero and parziale == 0:
                continue
            random.shuffle(termini)
            return termini
        mancante = Fraction(risultato) - parziale
        if mancante == 0 and escludi_zero:
            continue
        if mancante.denominator > max_den:
            continue
        if math.lcm(mcm_corrente, mancante.denominator) > max_den:
            continue
        if not (minimo <= mancante.numerator <= massimo):
            continue
        termini.append(numero(mancante))
        random.shuffle(termini)
        return termini
    raise ValueError("Nessuna espressione frazionaria valida per i limiti richiesti.")


def genera_espressione(rmin: int = -20, rmax: int = 20,
                       nmin: int = -10, nmax: int = 10,
                       numero_numeri: int = 4,
                       numeri_moltiplicati: int = 1,
                       escludi_zero: bool = True,
                       risultato: int | Fraction | None = None,
                       tipo_numero: str = "interi",
                       max_den: int = 60) -> list[dict]:
    """Genera una somma di interi o frazioni con risultati controllati.

    Con ``tipo_numero="interi"`` conserva il generatore storico basato sul
    termine mancante. Con ``tipo_numero="frazioni"`` usa ``genera_frazione`` e
    ``genera_prodotto_frazioni`` per i termini casuali; l'eventuale termine di
    chiusura richiesto da ``risultato`` è calcolato con ``Fraction``. Ogni
    denominatore rispetta ``max_den`` e l'MCM dell'espressione resta entro il
    limite.

    Parametri:
        rmin: int - Limite inferiore del risultato obiettivo intero.
        rmax: int - Limite superiore del risultato obiettivo intero.
        nmin: int - Limite inferiore dei termini casuali.
        nmax: int - Limite superiore dei termini casuali.
        numero_numeri: int - Numero complessivo dei termini.
        numeri_moltiplicati: int - Numero dei prodotti nell'espressione.
        escludi_zero: bool - Se vero, evita termini e risultati pari a zero.
        risultato: int | Fraction | None - Risultato desiderato, se impostato.
        tipo_numero: str - Tipo dei termini: ``interi`` oppure ``frazioni``.
        max_den: int - Denominatore massimo per la modalità frazioni.

    Restituisce:
        list[dict] - Elenco di nodi che forma l'espressione.

    Esempio:
        genera_espressione(numero_numeri=4, numeri_moltiplicati=1)
    """
    valori = (rmin, rmax, nmin, nmax, numero_numeri, numeri_moltiplicati)
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in valori):
        raise ValueError("I parametri della generazione devono essere interi.")
    if rmin > rmax or nmin > nmax:
        raise ValueError("Intervalli non validi.")
    if numero_numeri < 2 or numeri_moltiplicati < 0 or numeri_moltiplicati >= numero_numeri:
        raise ValueError("Numero di termini o di prodotti non valido.")
    if tipo_numero not in ("interi", "frazioni"):
        raise ValueError("Il tipo di numero deve essere 'interi' o 'frazioni'.")
    if isinstance(max_den, bool) or not isinstance(max_den, int) or max_den <= 0:
        raise ValueError("max_den deve essere un intero positivo.")
    if risultato is not None:
        if isinstance(risultato, bool) or not isinstance(risultato, (int, Fraction)):
            raise ValueError("Il risultato deve essere un intero o una Fraction.")
        risultato_esatto = Fraction(risultato)
        if tipo_numero == "interi" and risultato_esatto.denominator != 1:
            raise ValueError("In modalità interi il risultato deve essere intero.")
        if tipo_numero == "frazioni" and risultato_esatto.denominator > max_den:
            raise ValueError("Il risultato richiesto supera max_den.")
    if tipo_numero == "frazioni":
        return _genera_espressione_frazioni(
            nmin=nmin,
            nmax=nmax,
            numero_numeri=numero_numeri,
            numeri_moltiplicati=numeri_moltiplicati,
            escludi_zero=escludi_zero,
            max_den=max_den,
            risultato=risultato,
        )
    obiettivo = (
        casuale_intero(rmin, rmax, escludi_zero)
        if risultato is None
        else int(risultato)
    )
    quantita_numeri = numero_numeri - numeri_moltiplicati - 1
    for _ in range(6000):
        termini = []
        parziale = 0
        for _ in range(numeri_moltiplicati):
            p = genera_prodotto_interi(nmin, nmax, escludi_zero)
            termini.append(p)
            parziale += valore_elemento(p)
        for _ in range(quantita_numeri):
            n = genera_intero(nmin, nmax, escludi_zero)
            termini.append(n)
            parziale += n["valore"]
        mancante = obiettivo - parziale
        if (
            (not escludi_zero or mancante != 0)
            and nmin <= mancante <= nmax
        ):
            termini.append(numero(mancante))
            random.shuffle(termini)
            return termini
    raise ValueError("Nessuna combinazione valida per il risultato richiesto.")


def genera_annidata(escludi_zero: bool = True, tipo_numero: str = "interi",
                    max_den: int = 60) -> list[dict]:
    """Genera un'espressione con una parentesi interna valida.

    In modalità frazioni la parentesi contiene una nuova espressione
    frazionaria casuale, sempre con denominatori entro ``max_den``.

    Parametri:
        escludi_zero: bool - Se vero, evita termini e risultati pari a zero.
        tipo_numero: str - Tipo dei termini: ``interi`` oppure ``frazioni``.
        max_den: int - Denominatore massimo per la modalità frazioni.

    Restituisce:
        list[dict] - Espressione annidata pronta per lo svolgimento.

    Esempio:
        genera_annidata()
    """
    if tipo_numero not in ("interi", "frazioni"):
        raise ValueError("Il tipo di numero deve essere 'interi' o 'frazioni'.")
    if tipo_numero == "frazioni":
        for _ in range(120):
            esterna = genera_espressione(
                tipo_numero="frazioni",
                max_den=max_den,
                escludi_zero=escludi_zero,
            )
            indici = [
                i for i, x in enumerate(esterna)
                if x.get("tipo") in ("numero", "frac")
            ]
            random.shuffle(indici)
            for indice in indici:
                try:
                    interna = genera_espressione(
                        nmin=-9,
                        nmax=9,
                        numero_numeri=3,
                        numeri_moltiplicati=1,
                        escludi_zero=escludi_zero,
                        tipo_numero="frazioni",
                        max_den=max_den,
                    )
                except ValueError:
                    continue
                valore_interno = calcolo_totale(interna)
                if escludi_zero and valore_interno == 0:
                    continue
                termine_originale = esterna[indice]
                esterna[indice] = gruppo(interna)
                valore_totale = Fraction(calcolo_totale(esterna))
                if (
                    valore_totale.denominator <= max_den
                    and (not escludi_zero or valore_totale != 0)
                ):
                    return esterna
                esterna[indice] = termine_originale
        raise ValueError("Non è stato possibile generare una parentesi frazionaria valida.")
    for _ in range(120):
        esterna = genera_espressione(escludi_zero=escludi_zero)
        indici = [i for i, x in enumerate(esterna) if x["tipo"] == "numero"]
        random.shuffle(indici)
        for i in indici:
            obiettivo = esterna[i]["valore"]
            try:
                interna = genera_espressione(
                    nmin=-10, nmax=10,
                    numero_numeri=3, numeri_moltiplicati=1,
                    escludi_zero=escludi_zero,
                    risultato=obiettivo,
                )
            except ValueError:
                continue
            esterna[i] = gruppo(interna)
            return esterna
    raise ValueError("Non è stato possibile generare una parentesi valida.")


def shuffle_espressione(vettore: list[dict], ricorsivo: bool = True,
                        mescola_prodotti: bool = True) -> list[dict]:
    """Restituisce una copia dell'espressione con ordine casuale dei termini.

    I termini principali vengono mescolati, così come gli elementi dei nodi
    ``gruppo`` e, se richiesto, i fattori dei nodi ``prodotto``. Ogni nodo
    viene copiato per non modificare l'originale.

    Parametri:
        vettore: list[dict] - Sequenza di nodi da mescolare.
        ricorsivo: bool - Se vero, mescola anche i nodi annidati.
        mescola_prodotti: bool - Se vero, mescola i fattori dei prodotti.

    Restituisce:
        list[dict] - Nuova sequenza con gli stessi valori ma ordine casuale.

    Esempio:
        shuffle_espressione([numero(2), numero(3)], ricorsivo=False)
    """

    def _mescola_nodo(elemento: dict) -> dict:
        copia = _copia_elemento(elemento)
        if copia["tipo"] == "gruppo":
            if ricorsivo:
                copia["elementi"] = [
                    _mescola_nodo(figlio) for figlio in copia["elementi"]
                ]
            random.shuffle(copia["elementi"])
        elif copia["tipo"] == "prodotto" and mescola_prodotti:
            if ricorsivo:
                copia["fattori"] = [
                    _mescola_nodo(figlio) for figlio in copia["fattori"]
                ]
            random.shuffle(copia["fattori"])
        return copia

    nodi = [_mescola_nodo(elemento) for elemento in vettore]
    random.shuffle(nodi)
    return nodi


def crea_esercizio(annidata: bool = False, modalita: str = "totale",
                   tipo_numero: str = "interi", mescola: bool = False,
                   max_den: int = 60) -> list[str]:
    """Crea testo, svolgimento e risultato per un esercizio.

    Parametri:
        annidata: bool - Se vero genera un'espressione con parentesi.
        modalita: str - Una tra ``totale``, ``livelli``, ``passo`` o
            ``gerarchico_ast``.
        tipo_numero: str - Tipo dei termini: ``interi`` oppure ``frazioni``.
        mescola: bool - Se vero mescola ricorsivamente i termini generati.
        max_den: int - Denominatore massimo per la modalità frazioni.

    Restituisce:
        list[str] - Lista con testo, soluzione e risultato testuale.

    Esempio:
        crea_esercizio(False, "totale")
    """
    if modalita not in ("totale", "livelli", "passo", "gerarchico_ast"):
        raise ValueError("Modalità di svolgimento non riconosciuta.")
    if tipo_numero not in ("interi", "frazioni"):
        raise ValueError("Il tipo di numero deve essere 'interi' o 'frazioni'.")
    from .svolgimento import _soluzione_passaggi
    vettore = (
        genera_annidata(
            tipo_numero=tipo_numero,
            max_den=max_den,
        )
        if annidata
        else genera_espressione(
            tipo_numero=tipo_numero,
            max_den=max_den,
        )
    )
    if mescola:
        vettore = shuffle_espressione(vettore)
    risultato = calcolo_totale(vettore)
    testo = "<p>Calcola: " + mostra_espressione(vettore) + "</p>"
    if modalita == "totale":
        soluzione = "<p>Risultato: " + mat(riga(mn(risultato))) + "</p>"
    else:
        soluzione = _soluzione_passaggi(vettore, modalita)
        soluzione += "<p>Risultato: " + mat(riga(mn(risultato))) + "</p>"
    return [testo, soluzione, str(risultato)]


# ---------------------------------------------------------------------------
# Generazione ricorsiva guidata da struttura AST (PROFONDITA AST arbitraria)
# ---------------------------------------------------------------------------


def _parametri_struttura(schema: dict, max_den_globale: int) -> dict:
    """Estrae e normalizza i parametri numerici associati a un nodo AST."""
    grezzi = schema.get("parametri")
    p = dict(grezzi) if isinstance(grezzi, dict) else {}
    return {
        "num_max": max(2, int(p.get("num_max", 10))),
        "max_den": max(2, int(p.get("max_den", max_den_globale))),
        "soglia_segno": max(5, int(p.get("soglia_segno", 30))),
        "tetto_num_prod": max(5, int(p.get("tetto_num_prod", 35))),
        "tetto_num_ult": max(5, int(p.get("tetto_num_ult", 75))),
        "applica_shuffle": bool(p.get("applica_shuffle", True)),
    }


def _figli_gruppo_da_struttura(schema: dict) -> list[dict]:
    """Restituisce la lista ordinata dei descrittori figlio di un nodo gruppo."""
    figli = schema.get("figli")
    if isinstance(figli, list) and figli:
        return [f for f in figli if isinstance(f, dict)]
    n_termini = max(1, int(schema.get("n_termini", 1)))
    n_prodotti = max(0, min(int(schema.get("n_prodotti", 0)), n_termini))
    risultato: list[dict] = [
        {"tipo": "prodotto", "fattori": [{"tipo": "termine"}, {"tipo": "termine"}]}
        for _ in range(n_prodotti)
    ]
    for _ in range(n_termini - n_prodotti):
        risultato.append({"tipo": "termine"})
    return risultato


def _contiene_gruppi(schema: dict) -> bool:
    """Indica se uno schema contiene almeno un nodo ``gruppo``."""
    tipo = schema.get("tipo")
    if tipo == "gruppo":
        return True
    if tipo == "prodotto":
        return any(_contiene_gruppi(f) for f in schema.get("fattori", []) if isinstance(f, dict))
    return False


def _denominatori_compatibili(
    max_den: int,
    mcm_corrente: int,
    *,
    includi_interi: bool = False,
    preferisci_semplici: bool = False,
) -> list[int]:
    """Restituisce denominatori ammessi compatibili con ``mcm_corrente`` e ``max_den``."""
    limite = max(2, int(max_den), int(mcm_corrente))
    candidati = denominatori_ammessi(limite)
    compatibili = [d for d in candidati if math.lcm(mcm_corrente, d) <= limite]
    if not compatibili:
        compatibili = [d for d in range(2, mcm_corrente + 1) if mcm_corrente % d == 0]
    if preferisci_semplici:
        semplici = [d for d in compatibili if d <= min(12, limite)]
        if semplici:
            compatibili = semplici
    if includi_interi or not compatibili:
        compatibili = [1] + [d for d in compatibili if d != 1]
    return compatibili


def _estrai_valore_frazionario(
    max_den: int,
    num_max: int,
    mcm_corrente: int,
    *,
    escludi_zero: bool,
    preferisci_semplici: bool = False,
    includi_interi: bool = False,
) -> Fraction:
    """Estrae una Fraction esatta compatibile con MCM e limiti numerici."""
    limite_num = max(2, min(9, int(num_max)))
    compatibili = _denominatori_compatibili(
        max_den,
        mcm_corrente,
        includi_interi=includi_interi,
        preferisci_semplici=preferisci_semplici,
    )
    for _ in range(60):
        den = random.choice(compatibili)
        num = casuale_intero(-limite_num, limite_num, escludi_zero=escludi_zero)
        if den > 1 and num % den == 0:
            continue
        return Fraction(num, den)
    den = compatibili[0]
    num = 1 if den == 1 else (1 if random.random() < 0.5 else -1)
    return Fraction(num, den)


def _fattorizza_valore(
    obiettivo_val: Fraction,
    num_fattori: int,
    tipo_effettivo: str,
    num_max: int,
    max_den: int,
) -> list[Fraction]:
    """Scompone ``obiettivo_val`` in ``num_fattori`` fattori esatti."""
    if num_fattori <= 1:
        return [obiettivo_val]
    if obiettivo_val == 0:
        return [Fraction(0, 1)] + [Fraction(1, 1) for _ in range(num_fattori - 1)]

    if tipo_effettivo == "interi" and obiettivo_val.denominator == 1:
        val_int = int(obiettivo_val.numerator)
        abs_v = abs(val_int)
        limite = max(2, int(num_max))
        divisori = [
            d for d in range(2, min(abs_v, limite) + 1)
            if abs_v % d == 0 and abs_v // d <= limite * 3
        ]
        if divisori:
            d = random.choice(divisori)
            if random.random() < 0.5:
                d = -d
            primo = Fraction(d, 1)
            resto = obiettivo_val / primo
            return [primo] + _fattorizza_valore(resto, num_fattori - 1, "interi", num_max, max_den)
        fattori = [Fraction(val_int, 1)] + [Fraction(1, 1) for _ in range(num_fattori - 1)]
        random.shuffle(fattori)
        return fattori

    # Modalità frazionaria (o quoziente frazionario): distribuisci denominatori se possibile
    den_tot = obiettivo_val.denominator
    num_tot = obiettivo_val.numerator
    fattori_den = [d for d in range(2, min(den_tot, max_den) + 1) if den_tot % d == 0]
    if fattori_den:
        d1 = random.choice(fattori_den)
        n1_cand = [d for d in range(2, min(abs(num_tot), 9) + 1) if num_tot % d == 0]
        n1 = random.choice(n1_cand) if n1_cand else 1
        if random.random() < 0.5:
            n1 = -n1
        primo = Fraction(n1, d1)
        resto = obiettivo_val / primo
        return [primo] + _fattorizza_valore(resto, num_fattori - 1, "frazioni", num_max, max_den)

    compatibili = _denominatori_compatibili(max_den, 1, includi_interi=True, preferisci_semplici=True)
    for d1 in compatibili:
        if d1 == 1:
            continue
        primo = Fraction(random.choice((-1, 1)), d1)
        resto = obiettivo_val / primo
        if resto.denominator <= max_den and abs(resto.numerator) <= max(20, max_den * 3):
            return [primo] + _fattorizza_valore(resto, num_fattori - 1, "frazioni", num_max, max_den)

    fattori = [obiettivo_val] + [Fraction(1, 1) for _ in range(num_fattori - 1)]
    random.shuffle(fattori)
    return fattori


def _genera_prodotto_libero(
    schema_prod: dict,
    tipo_effettivo: str,
    parametri: dict,
    max_den_globale: int,
    mcm_corrente: int,
    *,
    mescola: bool,
    escludi_zero: bool,
    permissivo: bool,
) -> tuple[dict, Fraction] | None:
    """Genera un nodo prodotto con i suoi fattori casuali rispettando lo schema."""
    fattori_schema = [
        f for f in schema_prod.get("fattori", []) if isinstance(f, dict)
    ] or [{"tipo": "termine"}, {"tipo": "termine"}]
    num_max = parametri["num_max"]
    max_den_nodo = max(2, parametri["max_den"], mcm_corrente)
    tetto_prod = parametri["tetto_num_prod"] * (3 if permissivo else 1)

    nodi_fattori: list[dict] = []
    valore_acc = Fraction(1, 1)

    for f_schema in fattori_schema:
        ha_gruppo = _contiene_gruppi(f_schema)
        if tipo_effettivo == "interi":
            val_f = Fraction(casuale_intero(-num_max, num_max, escludi_zero=escludi_zero), 1)
        else:
            val_f = _estrai_valore_frazionario(
                max_den_nodo,
                num_max,
                1,
                escludi_zero=escludi_zero,
                preferisci_semplici=ha_gruppo or len(fattori_schema) > 2,
                includi_interi=permissivo,
            )
        valore_acc *= val_f
        if abs(valore_acc.numerator) > tetto_prod:
            return None
        if tipo_effettivo == "frazioni":
            if valore_acc.denominator > max_den_nodo:
                return None
            if math.lcm(mcm_corrente, valore_acc.denominator) > max_den_nodo:
                return None

        nodo_f = _genera_singolo_nodo_da_struttura(
            f_schema,
            val_f,
            tipo_effettivo,
            max_den_globale,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )
        nodi_fattori.append(nodo_f)

    if escludi_zero and valore_acc == 0:
        return None
    return prodotto(*nodi_fattori), valore_acc


def _genera_prodotto_da_obiettivo(
    schema_prod: dict,
    obiettivo_val: Fraction,
    tipo_effettivo: str,
    parametri: dict,
    max_den_globale: int,
    *,
    mescola: bool,
    escludi_zero: bool,
) -> dict:
    """Costruisce un nodo prodotto il cui valore esatto coincide con ``obiettivo_val``."""
    fattori_schema = [
        f for f in schema_prod.get("fattori", []) if isinstance(f, dict)
    ] or [{"tipo": "termine"}, {"tipo": "termine"}]
    valori = _fattorizza_valore(
        obiettivo_val,
        len(fattori_schema),
        tipo_effettivo,
        parametri["num_max"],
        max(2, parametri["max_den"], obiettivo_val.denominator),
    )
    nodi_fattori = [
        _genera_singolo_nodo_da_struttura(
            f_schema,
            val_f,
            tipo_effettivo,
            max_den_globale,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )
        for f_schema, val_f in zip(fattori_schema, valori)
    ]
    return prodotto(*nodi_fattori)


def _genera_gruppo_fallback(
    figli: list[dict],
    obiettivo_val: Fraction,
    tipo_effettivo: str,
    parametri: dict,
    max_den_globale: int,
    *,
    mescola: bool,
    escludi_zero: bool,
) -> list[dict]:
    """Costruttore deterministico di riserva: preserva sempre tutti i figli richiesti."""
    k = len(figli)
    if k == 1:
        return [
            _genera_singolo_nodo_da_struttura(
                figli[0],
                obiettivo_val,
                tipo_effettivo,
                max_den_globale,
                mescola=mescola,
                escludi_zero=escludi_zero,
            )
        ]

    indici_prod = [i for i, f in enumerate(figli) if f.get("tipo") == "prodotto"]
    indici_non_prod = [i for i, f in enumerate(figli) if f.get("tipo") != "prodotto"]

    step_den = obiettivo_val.denominator if tipo_effettivo == "frazioni" else 1
    step = Fraction(1, step_den)
    somma = Fraction(0, 1)
    assegnati: dict[int, dict | Fraction] = {}

    if indici_non_prod:
        for idx_p in indici_prod:
            fattori_s = [f for f in figli[idx_p].get("fattori", []) if isinstance(f, dict)] or [
                {"tipo": "termine"}, {"tipo": "termine"}
            ]
            # Alterna segno per mantenere somma prossima a zero
            val_p = step if len(assegnati) % 2 == 0 else -step
            assegnati[idx_p] = _genera_prodotto_da_obiettivo(
                figli[idx_p],
                val_p,
                tipo_effettivo,
                parametri,
                max_den_globale,
                mescola=mescola,
                escludi_zero=escludi_zero,
            )
            somma += val_p

        for pos, idx_np in enumerate(indici_non_prod[:-1]):
            val_i = step if (pos % 2 == 0) else -step
            if pos == len(indici_non_prod) - 2 and obiettivo_val - (somma + val_i) == 0 and escludi_zero:
                val_i += step
            assegnati[idx_np] = val_i
            somma += val_i

        ultimo_idx = indici_non_prod[-1]
        mancante = obiettivo_val - somma
        if escludi_zero and mancante == 0:
            if len(indici_non_prod) >= 2:
                primo_np = indici_non_prod[0]
                nuovo_np = Fraction(assegnati[primo_np]) + step  # type: ignore[arg-type]
                if nuovo_np == 0:
                    nuovo_np += step
                    mancante -= 2 * step
                else:
                    mancante -= step
                assegnati[primo_np] = nuovo_np
            elif indici_prod:
                primo_p = indici_prod[0]
                nuovo_p = step * 2
                assegnati[primo_p] = _genera_prodotto_da_obiettivo(
                    figli[primo_p],
                    nuovo_p,
                    tipo_effettivo,
                    parametri,
                    max_den_globale,
                    mescola=mescola,
                    escludi_zero=escludi_zero,
                )
                mancante -= step
        assegnati[ultimo_idx] = mancante
    else:
        for pos, idx_p in enumerate(indici_prod[:-1]):
            val_p = step if pos % 2 == 0 else -step
            assegnati[idx_p] = _genera_prodotto_da_obiettivo(
                figli[idx_p],
                val_p,
                tipo_effettivo,
                parametri,
                max_den_globale,
                mescola=mescola,
                escludi_zero=escludi_zero,
            )
            somma += val_p
        ultimo_p = indici_prod[-1]
        mancante = obiettivo_val - somma
        if escludi_zero and mancante == 0 and len(indici_prod) >= 2:
            primo_p = indici_prod[0]
            nuovo_p = step * 2
            assegnati[primo_p] = _genera_prodotto_da_obiettivo(
                figli[primo_p],
                nuovo_p,
                tipo_effettivo,
                parametri,
                max_den_globale,
                mescola=mescola,
                escludi_zero=escludi_zero,
            )
            somma += step
            mancante = obiettivo_val - somma
        assegnati[ultimo_p] = _genera_prodotto_da_obiettivo(
            figli[ultimo_p],
            mancante,
            tipo_effettivo,
            parametri,
            max_den_globale,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )

    vettore: list[dict] = []
    for i in range(k):
        item = assegnati[i]
        if isinstance(item, dict):
            vettore.append(item)
        else:
            vettore.append(
                _genera_singolo_nodo_da_struttura(
                    figli[i],
                    item,
                    tipo_effettivo,
                    max_den_globale,
                    mescola=mescola,
                    escludi_zero=escludi_zero,
                )
            )
    return vettore


def _genera_gruppo_da_struttura(
    schema: dict,
    obiettivo_val: Fraction,
    tipo_numero: str,
    max_den_globale: int,
    *,
    mescola: bool,
    escludi_zero: bool,
) -> list[dict]:
    """Genera i nodi figli di un gruppo rispettando esattamente struttura e somma."""
    figli = _figli_gruppo_da_struttura(schema)
    k = len(figli)
    parametri = _parametri_struttura(schema, max_den_globale)
    tipo_effettivo = (
        "frazioni" if (tipo_numero == "frazioni" or obiettivo_val.denominator != 1) else "interi"
    )

    if k == 1:
        return [
            _genera_singolo_nodo_da_struttura(
                figli[0],
                obiettivo_val,
                tipo_effettivo,
                max_den_globale,
                mescola=mescola,
                escludi_zero=escludi_zero,
            )
        ]

    num_max = parametri["num_max"]
    max_den_nodo = max(2, parametri["max_den"], obiettivo_val.denominator)
    applica_shuffle = parametri["applica_shuffle"] and bool(mescola)
    contiene_sotto_gruppi = any(_contiene_gruppi(f) for f in figli)

    indici_prod = [i for i, f in enumerate(figli) if f.get("tipo") == "prodotto"]
    indici_non_prod = [i for i, f in enumerate(figli) if f.get("tipo") != "prodotto"]

    for permissivo in (False, True):
        tentativi = 350 if permissivo else 250
        t_ult_num = parametri["tetto_num_ult"] * (3 if permissivo else 1)
        t_ult_den = max_den_nodo * (2 if permissivo else 1)
        soglia = parametri["soglia_segno"] * (2 if permissivo else 1)

        for _ in range(tentativi):
            prodotti_generati: dict[int, dict] = {}
            somma_corrente = Fraction(0, 1)
            mcm_corrente = max(1, obiettivo_val.denominator)
            fallito = False

            if indici_non_prod:
                for idx_p in indici_prod:
                    esito = _genera_prodotto_libero(
                        figli[idx_p],
                        tipo_effettivo,
                        parametri,
                        max_den_globale,
                        mcm_corrente,
                        mescola=mescola,
                        escludi_zero=escludi_zero,
                        permissivo=permissivo,
                    )
                    if esito is None:
                        fallito = True
                        break
                    nodo_p, val_p = esito
                    prodotti_generati[idx_p] = nodo_p
                    somma_corrente += val_p
                    mcm_corrente = math.lcm(mcm_corrente, val_p.denominator)
                if fallito:
                    continue

                valori_non_prod: list[Fraction] = []
                for idx_np in indici_non_prod[:-1]:
                    ha_gruppo = figli[idx_np].get("tipo") == "gruppo"
                    if tipo_effettivo == "interi":
                        val_i = Fraction(
                            casuale_intero(-num_max, num_max, escludi_zero=escludi_zero),
                            1,
                        )
                    else:
                        val_i = _estrai_valore_frazionario(
                            max_den_nodo,
                            num_max,
                            mcm_corrente,
                            escludi_zero=escludi_zero,
                            preferisci_semplici=ha_gruppo,
                            includi_interi=permissivo,
                        )
                    if abs(somma_corrente.numerator) > soglia:
                        segno_voluto = -1 if somma_corrente.numerator > 0 else 1
                        if (val_i > 0 and segno_voluto < 0) or (val_i < 0 and segno_voluto > 0):
                            val_i = -val_i
                    if tipo_effettivo == "frazioni" and math.lcm(mcm_corrente, val_i.denominator) > max_den_nodo:
                        fallito = True
                        break
                    valori_non_prod.append(val_i)
                    somma_corrente += val_i
                    mcm_corrente = math.lcm(mcm_corrente, val_i.denominator)

                if fallito:
                    continue

                mancante = obiettivo_val - somma_corrente
                if escludi_zero and mancante == 0:
                    continue
                if tipo_effettivo == "interi":
                    if mancante.denominator != 1:
                        continue
                    if abs(mancante.numerator) > t_ult_num:
                        continue
                else:
                    if abs(mancante.numerator) > t_ult_num or mancante.denominator > t_ult_den:
                        continue

                valori_non_prod.append(mancante)
                if applica_shuffle and len(valori_non_prod) > 1:
                    random.shuffle(valori_non_prod)

                mappa_non_prod = dict(zip(indici_non_prod, valori_non_prod))
                vettore: list[dict] = []
                for idx in range(k):
                    if idx in prodotti_generati:
                        vettore.append(prodotti_generati[idx])
                    else:
                        vettore.append(
                            _genera_singolo_nodo_da_struttura(
                                figli[idx],
                                mappa_non_prod[idx],
                                tipo_effettivo,
                                max_den_globale,
                                mescola=mescola,
                                escludi_zero=escludi_zero,
                            )
                        )
                # Mescola le posizioni dei nodi solo quando non esistono sotto-gruppi
                # strutturati da mantenere nella posizione definita dall'albero.
                if applica_shuffle and not contiene_sotto_gruppi:
                    random.shuffle(vettore)
                return vettore
            else:
                for idx_p in indici_prod[:-1]:
                    esito = _genera_prodotto_libero(
                        figli[idx_p],
                        tipo_effettivo,
                        parametri,
                        max_den_globale,
                        mcm_corrente,
                        mescola=mescola,
                        escludi_zero=escludi_zero,
                        permissivo=permissivo,
                    )
                    if esito is None:
                        fallito = True
                        break
                    nodo_p, val_p = esito
                    prodotti_generati[idx_p] = nodo_p
                    somma_corrente += val_p
                    mcm_corrente = math.lcm(mcm_corrente, val_p.denominator)
                if fallito:
                    continue

                mancante = obiettivo_val - somma_corrente
                if escludi_zero and mancante == 0:
                    continue
                if abs(mancante.numerator) > t_ult_num or mancante.denominator > t_ult_den:
                    continue

                ultimo_idx = indici_prod[-1]
                prodotti_generati[ultimo_idx] = _genera_prodotto_da_obiettivo(
                    figli[ultimo_idx],
                    mancante,
                    tipo_effettivo,
                    parametri,
                    max_den_globale,
                    mescola=mescola,
                    escludi_zero=escludi_zero,
                )
                vettore = [prodotti_generati[idx] for idx in range(k)]
                if applica_shuffle and not contiene_sotto_gruppi:
                    random.shuffle(vettore)
                return vettore

    return _genera_gruppo_fallback(
        figli,
        obiettivo_val,
        tipo_effettivo,
        parametri,
        max_den_globale,
        mescola=mescola,
        escludi_zero=escludi_zero,
    )


def _genera_singolo_nodo_da_struttura(
    schema: dict,
    obiettivo_val: Fraction,
    tipo_numero: str,
    max_den_globale: int,
    *,
    mescola: bool,
    escludi_zero: bool,
) -> dict:
    """Costruisce un singolo nodo AST di ``metodi`` conforme allo schema ricorsivo."""
    tipo = schema.get("tipo", "termine")
    if tipo == "gruppo":
        segno = -1 if int(schema.get("segno", 1)) < 0 else 1
        obiettivo_interno = -obiettivo_val if segno < 0 else obiettivo_val
        elementi = _genera_gruppo_da_struttura(
            schema,
            obiettivo_interno,
            tipo_numero,
            max_den_globale,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )
        if schema.get("racchiudi_parentesi", True) is False and len(elementi) == 1 and segno > 0:
            return elementi[0]
        return gruppo(elementi, segno=segno)
    if tipo == "prodotto":
        parametri = _parametri_struttura(schema, max_den_globale)
        tipo_eff = (
            "frazioni" if (tipo_numero == "frazioni" or obiettivo_val.denominator != 1) else "interi"
        )
        return _genera_prodotto_da_obiettivo(
            schema,
            obiettivo_val,
            tipo_eff,
            parametri,
            max_den_globale,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )
    return numero(obiettivo_val)


def genera_espressione_da_struttura(
    struttura: dict,
    tipo_numero: str = "interi",
    max_den: int = 60,
    mescola: bool = True,
    obiettivo: int | Fraction | None = None,
    escludi_zero: bool = True,
) -> list[dict]:
    """Genera un'espressione rispettando ricorsivamente una struttura AST ad albero.

    Ogni nodo ``gruppo`` nello schema produce esattamente il numero di figli e
    la struttura di prodotti/sottogruppi dichiarati nell'albero, mantenendo
    invariata la posizione dei sottonodi strutturati e garantendo che la somma
    algebrica esatta coincida con l'obiettivo estratto o richiesto.

    Parametri:
        struttura: dict - Schema ricorsivo serializzato da ``NodoTermine``.
        tipo_numero: str - ``interi`` oppure ``frazioni``.
        max_den: int - Denominatore massimo predefinito per le frazioni.
        mescola: bool - Abilita il mescolamento dei termini foglia/valori.
        obiettivo: int | Fraction | None - Risultato complessivo fissato, opzionale.
        escludi_zero: bool - Se vero evita termini e obiettivi nulli.

    Restituisce:
        list[dict] - Vettore di nodi compatibile con ``metodi.calcoli`` e ``svolgimento``.
    """
    if not isinstance(struttura, dict) or struttura.get("tipo") not in ("gruppo", "prodotto", "termine"):
        raise ValueError("struttura AST non valida per la generazione.")
    if tipo_numero not in ("interi", "frazioni"):
        raise ValueError("Il tipo di numero deve essere 'interi' o 'frazioni'.")
    if isinstance(max_den, bool) or not isinstance(max_den, int) or max_den <= 1:
        raise ValueError("max_den deve essere un intero maggiore di 1.")

    # Lo schema AST è trattato come di sola lettura: la generazione lavora su
    # una copia locale profonda. Coefficienti e frazioni casuali sono sempre
    # nuovi oggetti ``Fraction`` (immutabili), mai modifiche ai nodi originali.
    struttura = copy.deepcopy(struttura)

    parametri_radice = _parametri_struttura(struttura, max_den)
    max_den_eff = max(2, parametri_radice["max_den"], max_den)

    if obiettivo is None:
        if tipo_numero == "interi":
            obiettivo_val = Fraction(casuale_intero(-12, 12, escludi_zero=escludi_zero), 1)
        else:
            obiettivo_val = _estrai_valore_frazionario(
                min(max_den_eff, 16) if _contiene_gruppi(struttura) else max_den_eff,
                parametri_radice["num_max"],
                1,
                escludi_zero=escludi_zero,
                preferisci_semplici=True,
                includi_interi=False,
            )
    else:
        if isinstance(obiettivo, bool) or not isinstance(obiettivo, (int, Fraction)):
            raise ValueError("obiettivo deve essere un intero o una Fraction.")
        obiettivo_val = Fraction(obiettivo)
        if tipo_numero == "interi" and obiettivo_val.denominator != 1:
            raise ValueError("In modalità interi l'obiettivo deve essere intero.")

    tipo_radice = struttura.get("tipo")
    if tipo_radice == "gruppo":
        if struttura.get("racchiudi_parentesi", False):
            return [
                _genera_singolo_nodo_da_struttura(
                    struttura,
                    obiettivo_val,
                    tipo_numero,
                    max_den_eff,
                    mescola=mescola,
                    escludi_zero=escludi_zero,
                )
            ]
        return _genera_gruppo_da_struttura(
            struttura,
            obiettivo_val,
            tipo_numero,
            max_den_eff,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )
    return [
        _genera_singolo_nodo_da_struttura(
            struttura,
            obiettivo_val,
            tipo_numero,
            max_den_eff,
            mescola=mescola,
            escludi_zero=escludi_zero,
        )
    ]
