"""Passaggi didattici per espressioni intere e frazionarie.

La gerarchia delle operazioni è comune alle due modalità:

1. semplificazione delle frazioni;
2. cancellazione dei termini opposti, prima barrati e poi rimossi;
3. prodotti;
4. somme algebriche.

La modalità ``passo`` esegue una sola operazione per volta, la modalità
``livelli`` (chiave storica della PRIORITÀ ALGEBRICA) esegue tutte le
operazioni dello stesso tipo in un unico passaggio.
La modalità ``gerarchico_ast`` risolve prima la sotto-espressione più profonda
(PROFONDITÀ AST del modello a dizionari), ne sostituisce il valore nella riga
genitore e prosegue risalendo fino alla PRIORITÀ ALGEBRICA finale.

Nota per le librerie VLB storiche: quando lo svolgimento arriva a un'unica
frazione già ridotta, la converte in un nodo ``numero`` che conserva il valore
esatto ``Fraction``. In questo modo anche i cicli che attendono un solo nodo
``numero`` terminano, mentre il rendering resta una frazione ``mfrac``.
"""

from __future__ import annotations

import math
from fractions import Fraction
from typing import Any

from .calcoli import (
    _copia_elemento,
    _numero_esatto,
    divisione,
    gruppo,
    monomio,
    numero,
    polinomio,
    potenza,
    segnato,
    valore_elemento,
)
from .visualizzazione import mostra_espressione


def _nodo_numerico(valore: int | Fraction) -> dict:
    """Converte un valore esatto in un nodo numero o frazione."""
    return numero(valore)


def _nega_elemento(x: dict) -> dict:
    """Restituisce una copia dell'elemento con il segno invertito."""
    n = _copia_elemento(x)
    tipo = n["tipo"]
    if tipo == "numero":
        n["valore"] = -n["valore"]
    elif tipo == "frac":
        n["segno"] = -int(n.get("segno", 1))
    elif tipo == "prodotto" and n["fattori"]:
        n["fattori"][0] = _nega_elemento(n["fattori"][0])
    elif tipo == "divisione":
        n["dividendo"] = _nega_elemento(n["dividendo"])
    elif tipo == "potenza":
        n = segnato(-1, n)
    elif tipo == "segnato":
        n["segno"] = -int(n.get("segno", 1))
    elif tipo == "gruppo":
        n["segno"] = -int(n.get("segno", 1))
    return n


def _normalizza_vuoti(v: list[dict]) -> list[dict]:
    """Sostituisce le righe vuote con uno zero e ricostruisce i gruppi."""
    nuovo: list[dict] = []
    for x in v:
        if x.get("tipo") == "gruppo":
            copia = _copia_elemento(x)
            copia["elementi"] = _normalizza_vuoti(x["elementi"])
            nuovo.append(copia)
        else:
            nuovo.append(x)
    return nuovo if nuovo else [numero(0)]


# ---------------------------------------------------------------------------
# 0. Rimozione dei termini già barrati
# ---------------------------------------------------------------------------


def _rimuovi_barrati(v: list[dict]) -> tuple[list[dict], bool]:
    """Rimuove i nodi barrati, ricorsivamente, da una riga."""
    nuovo: list[dict] = []
    cambiato = False
    for x in v:
        if x.get("barrato"):
            cambiato = True
            continue
        if x.get("tipo") == "gruppo":
            interno, modificato = _rimuovi_barrati(x["elementi"])
            if modificato:
                copia = _copia_elemento(x)
                copia["elementi"] = interno
                x = copia
                cambiato = True
        nuovo.append(x)
    if cambiato:
        nuovo = _normalizza_vuoti(nuovo)
    return nuovo, cambiato


# ---------------------------------------------------------------------------
# 1. Distribuzione dei segni negativi dei gruppi
# ---------------------------------------------------------------------------


def _distribuisci_negazioni_priorita(v: list[dict],
                                    tutte: bool) -> tuple[list[dict], bool]:
    """Distribuisce i segni negativi dei gruppi additivi."""
    nuovo: list[dict] = []
    cambiato = False
    indice = 0
    while indice < len(v):
        x = v[indice]
        if x.get("tipo") == "gruppo" and int(x.get("segno", 1)) < 0:
            cambiato = True
            nuovo.extend(_nega_elemento(y) for y in x["elementi"])
            indice += 1
            if not tutte:
                nuovo.extend(_copia_elemento(y) for y in v[indice:])
                return _normalizza_vuoti(nuovo), True
            continue
        if x.get("tipo") == "gruppo":
            interno, modificato = _distribuisci_negazioni_priorita(
                x["elementi"], tutte
            )
            copia = _copia_elemento(x)
            copia["elementi"] = interno
            nuovo.append(copia)
            indice += 1
            if modificato:
                cambiato = True
                if not tutte:
                    nuovo.extend(_copia_elemento(y) for y in v[indice:])
                    return _normalizza_vuoti(nuovo), True
            continue
        nuovo.append(_copia_elemento(x))
        indice += 1
    if cambiato:
        nuovo = _normalizza_vuoti(nuovo)
    return nuovo, cambiato


# ---------------------------------------------------------------------------
# 2. Semplificazione delle frazioni
# ---------------------------------------------------------------------------


def _frazione_semplificabile(x: dict) -> bool:
    """Vero se una frazione ha un fattore comune o un denominatore unitario."""
    if x.get("tipo") != "frac":
        return False
    numeratore = abs(int(x.get("n", 0)))
    denominatore = int(x.get("d", 1))
    if denominatore <= 1:
        return True
    return math.gcd(numeratore, denominatore) > 1


def _semplifica_frazione(x: dict) -> dict:
    """Riduce una frazione con ``Fraction``, conservando il segno esatto."""
    valore = Fraction(
        int(x.get("segno", 1)) * int(x.get("n", 0)),
        int(x.get("d", 1)),
    )
    return numero(valore)


def _semplifica_frazioni_priorita(v: list[dict],
                                 tutte: bool) -> tuple[list[dict], bool]:
    """Riduce le frazioni della riga, una sola oppure tutte."""
    nuovo: list[dict] = []
    cambiato = False
    indice = 0
    while indice < len(v):
        x = v[indice]
        if x.get("tipo") == "frac" and _frazione_semplificabile(x):
            nuovo.append(_semplifica_frazione(x))
            cambiato = True
            indice += 1
            if not tutte:
                nuovo.extend(_copia_elemento(y) for y in v[indice:])
                return _normalizza_vuoti(nuovo), True
            continue
        if x.get("tipo") == "prodotto":
            fattori: list[dict] = []
            modificato = False
            j = 0
            while j < len(x["fattori"]):
                fattore = x["fattori"][j]
                if (
                    fattore.get("tipo") == "frac"
                    and _frazione_semplificabile(fattore)
                ):
                    fattori.append(_semplifica_frazione(fattore))
                    modificato = True
                    j += 1
                    if not tutte:
                        fattori.extend(
                            _copia_elemento(y) for y in x["fattori"][j:]
                        )
                        break
                    continue
                fattori.append(_copia_elemento(fattore))
                j += 1
            if modificato:
                nuovo.append({"tipo": "prodotto", "fattori": fattori})
                cambiato = True
                indice += 1
                if not tutte:
                    nuovo.extend(_copia_elemento(y) for y in v[indice:])
                    return _normalizza_vuoti(nuovo), True
                continue
            nuovo.append(_copia_elemento(x))
            indice += 1
            continue
        if x.get("tipo") == "gruppo":
            interno, modificato = _semplifica_frazioni_priorita(
                x["elementi"], tutte
            )
            copia = _copia_elemento(x)
            copia["elementi"] = interno
            nuovo.append(copia)
            indice += 1
            if modificato:
                cambiato = True
                if not tutte:
                    nuovo.extend(_copia_elemento(y) for y in v[indice:])
                    return _normalizza_vuoti(nuovo), True
            continue
        nuovo.append(_copia_elemento(x))
        indice += 1
    if cambiato:
        nuovo = _normalizza_vuoti(nuovo)
    return nuovo, cambiato


# ---------------------------------------------------------------------------
# 3. Termini opposti: prima barratura, poi rimozione
# ---------------------------------------------------------------------------


def _valore_opponibile(x: dict) -> Fraction | None:
    """Restituisce il valore esatto di un termine semplice non barrato."""
    if x.get("barrato"):
        return None
    if x.get("tipo") not in ("numero", "frac"):
        return None
    valore = Fraction(valore_elemento(x))
    return None if valore == 0 else valore


def _trova_coppia_opposti(v: list[dict]) -> tuple[int, int] | None:
    """Trova la prima coppia di termini con valori opposti nella stessa riga."""
    positivi: dict[Fraction, list[int]] = {}
    negativi: dict[Fraction, list[int]] = {}
    for indice, x in enumerate(v):
        valore = _valore_opponibile(x)
        if valore is None:
            continue
        if valore > 0:
            positivi.setdefault(valore, []).append(indice)
        else:
            negativi.setdefault(-valore, []).append(indice)
    for valore, indici_positivi in positivi.items():
        indici_negativi = negativi.get(valore)
        if indici_negativi:
            return indici_positivi[0], indici_negativi[0]
    return None


def _marca_coppia(v: list[dict], primo: int, secondo: int) -> list[dict]:
    """Restituisce una copia della riga con la coppia barrata."""
    nuovo = [_copia_elemento(x) for x in v]
    nuovo[primo]["barrato"] = True
    nuovo[secondo]["barrato"] = True
    return nuovo


def _marca_opposti_priorita(v: list[dict],
                           tutte: bool) -> tuple[list[dict], bool]:
    """Barra una o tutte le coppie di termini opposti della riga."""
    if tutte:
        copia = [_copia_elemento(x) for x in v]
        positivi: dict[Fraction, list[int]] = {}
        negativi: dict[Fraction, list[int]] = {}
        for indice, x in enumerate(copia):
            valore = _valore_opponibile(x)
            if valore is None:
                continue
            if valore > 0:
                positivi.setdefault(valore, []).append(indice)
            else:
                negativi.setdefault(-valore, []).append(indice)
        cambiato = False
        for valore, indici_positivi in positivi.items():
            for primo, secondo in zip(indici_positivi, negativi.get(valore, [])):
                copia[primo]["barrato"] = True
                copia[secondo]["barrato"] = True
                cambiato = True
        for indice, x in enumerate(copia):
            if x.get("tipo") == "gruppo":
                interno, modificato = _marca_opposti_priorita(
                    x["elementi"], tutte=True
                )
                if modificato:
                    copia[indice]["elementi"] = interno
                    cambiato = True
        return (copia if cambiato else v), cambiato
    coppia = _trova_coppia_opposti(v)
    if coppia is not None:
        return _marca_coppia(v, coppia[0], coppia[1]), True
    nuovo = [_copia_elemento(x) for x in v]
    for indice, x in enumerate(nuovo):
        if x.get("tipo") == "gruppo":
            interno, modificato = _marca_opposti_priorita(x["elementi"], False)
            if modificato:
                nuovo[indice]["elementi"] = interno
                return nuovo, True
    return v, False


# ---------------------------------------------------------------------------
# 4. Prodotti
# ---------------------------------------------------------------------------


def _risolvi_prodotti_priorita(v: list[dict],
                              tutte: bool) -> tuple[list[dict], bool]:
    """Risolve un prodotto/divisione oppure tutti quelli della riga.

    Prodotto e divisione hanno la stessa priorità algebrica. La divisione è
    sempre risolta in ordine: prima il dividendo, poi il divisore.
    """
    nuovo: list[dict] = []
    cambiato = False
    indice = 0
    while indice < len(v):
        x = v[indice]
        if x.get("tipo") == "prodotto":
            # Riduzione progressiva: una sola moltiplicazione per passaggio,
            # anche quando il prodotto contiene fattori annidati.
            nuovo.append(_prossimo_passo_prodotto(x))
            cambiato = True
            indice += 1
            if not tutte:
                nuovo.extend(_copia_elemento(y) for y in v[indice:])
                return _normalizza_vuoti(nuovo), True
            continue
        if x.get("tipo") == "divisione":
            nuovo.append(_prossimo_passo_divisione(x))
            cambiato = True
            indice += 1
            if not tutte:
                nuovo.extend(_copia_elemento(y) for y in v[indice:])
                return _normalizza_vuoti(nuovo), True
            continue
        if x.get("tipo") == "gruppo":
            interno, modificato = _risolvi_prodotti_priorita(
                x["elementi"], tutte
            )
            copia = _copia_elemento(x)
            copia["elementi"] = interno
            nuovo.append(copia)
            indice += 1
            if modificato:
                cambiato = True
                if not tutte:
                    nuovo.extend(_copia_elemento(y) for y in v[indice:])
                    return _normalizza_vuoti(nuovo), True
            continue
        nuovo.append(_copia_elemento(x))
        indice += 1
    if cambiato:
        nuovo = _normalizza_vuoti(nuovo)
    return nuovo, cambiato


def _riduci_operando_operazione(nodo: dict) -> dict | None:
    """Riduce di un passo un operando composto (prodotto, divisione, gruppo)."""
    tipo = nodo.get("tipo")
    if tipo == "prodotto":
        return _prossimo_passo_prodotto(nodo)
    if tipo == "divisione":
        return _prossimo_passo_divisione(nodo)
    if tipo == "gruppo":
        interno = nodo.get("elementi", [])
        passo = _passo([_copia_elemento(x) for x in interno], tutte=False)
        if passo != interno:
            return {**nodo, "elementi": passo}
    return None


def _prossimo_passo_divisione(nodo: dict) -> dict:
    """Riduce una divisione di un passo rispettando l'ordine degli operandi.

    Il dividendo viene ridotto prima del divisore: la divisione non è
    commutativa. Quando entrambi gli operandi sono ridotti al valore numerico
    il nodo diventa il numero esatto del quoziente.
    """
    dividendo = _copia_elemento(nodo.get("dividendo", numero(1)))
    divisore = _copia_elemento(nodo.get("divisore", numero(1)))

    ridotto = _riduci_operando_operazione(dividendo)
    if ridotto is not None:
        return {"tipo": "divisione", "dividendo": ridotto, "divisore": divisore}

    ridotto = _riduci_operando_operazione(divisore)
    if ridotto is not None:
        return {"tipo": "divisione", "dividendo": dividendo, "divisore": ridotto}

    return _nodo_numerico(
        valore_elemento(
            {"tipo": "divisione", "dividendo": dividendo, "divisore": divisore}
        )
    )


def _prossimo_passo_segnato(nodo: dict) -> dict:
    """Riduce un nodo ``segnato``: prima il contenuto, poi il segno."""
    elemento = _copia_elemento(nodo.get("elemento", numero(1)))
    segno = int(nodo.get("segno", 1))
    ridotto = _riduci_potenza_in_nodo(elemento)
    if ridotto is not None and ridotto != elemento:
        return segnato(segno, ridotto)
    if elemento.get("tipo") in ("numero", "frac"):
        return _nodo_numerico(valore_elemento(nodo))
    return nodo


def _prossimo_passo_potenza(nodo: dict) -> dict:
    """Riduce una potenza di un passo: prima la base, poi il valore esatto."""
    base = _copia_elemento(nodo.get("base", numero(1)))
    esponente = int(nodo.get("esponente", 1))
    ridotto = _riduci_potenza_in_nodo(base)
    if ridotto is not None and ridotto != base:
        return {"tipo": "potenza", "base": ridotto, "esponente": esponente}
    return _nodo_numerico(
        valore_elemento(
            {"tipo": "potenza", "base": base, "esponente": esponente}
        )
    )


def _riduci_potenza_in_nodo(nodo: dict) -> dict | None:
    """Riduce la prima potenza/segnato contenuta in ``nodo``, se presente."""
    tipo = nodo.get("tipo")
    if tipo == "potenza":
        return _prossimo_passo_potenza(nodo)
    if tipo == "segnato":
        elemento = nodo.get("elemento", {})
        ridotto = _riduci_potenza_in_nodo(elemento)
        if ridotto is not None and ridotto != elemento:
            return segnato(int(nodo.get("segno", 1)), ridotto)
        if elemento.get("tipo") in ("numero", "frac"):
            return _nodo_numerico(valore_elemento(nodo))
        return None
    if tipo == "gruppo":
        interno, modificato = _risolvi_potenze_priorita(
            list(nodo.get("elementi", [])), tutte=False
        )
        if modificato:
            return {**nodo, "elementi": interno}
        return None
    if tipo == "prodotto":
        fattori = list(nodo.get("fattori", []))
        for indice, fattore in enumerate(fattori):
            ridotto = _riduci_potenza_in_nodo(fattore)
            if ridotto is not None and ridotto != fattore:
                fattori[indice] = ridotto
                return {"tipo": "prodotto", "fattori": fattori}
        return None
    if tipo == "divisione":
        dividendo = nodo.get("dividendo", numero(1))
        divisore = nodo.get("divisore", numero(1))
        ridotto = _riduci_potenza_in_nodo(dividendo)
        if ridotto is not None and ridotto != dividendo:
            return divisione(ridotto, divisore)
        ridotto = _riduci_potenza_in_nodo(divisore)
        if ridotto is not None and ridotto != divisore:
            return divisione(dividendo, ridotto)
    return None


def _risolvi_potenze_priorita(
    v: list[dict], tutte: bool
) -> tuple[list[dict], bool]:
    """Risolve una potenza oppure tutte le potenze della riga."""
    copia = [_copia_elemento(x) for x in v]
    cambiato = False
    while True:
        trovato = False
        for indice, elemento in enumerate(copia):
            ridotto = _riduci_potenza_in_nodo(elemento)
            if ridotto is None or ridotto == elemento:
                continue
            copia[indice] = ridotto
            cambiato = True
            trovato = True
            break
        if not trovato or not tutte:
            break
    return copia, cambiato


# ---------------------------------------------------------------------------
# 5. Chiusura dei gruppi e somme algebriche
# ---------------------------------------------------------------------------


def _collassa_gruppi_priorita(v: list[dict],
                             tutte: bool) -> tuple[list[dict], bool]:
    """Sostituisce un gruppo con il suo unico elemento numerico."""
    nuovo: list[dict] = []
    cambiato = False
    indice = 0
    while indice < len(v):
        x = v[indice]
        if x.get("tipo") == "gruppo":
            interno, modificato = _collassa_gruppi_priorita(
                x["elementi"], tutte
            )
            copia = _copia_elemento(x)
            copia["elementi"] = interno
            if modificato:
                cambiato = True
            if len(interno) == 1 and interno[0].get("tipo") in ("numero", "frac"):
                elemento = _copia_elemento(interno[0])
                if int(copia.get("segno", 1)) < 0:
                    elemento = _nega_elemento(elemento)
                nuovo.append(elemento)
                cambiato = True
                indice += 1
                if not tutte:
                    nuovo.extend(_copia_elemento(y) for y in v[indice:])
                    return _normalizza_vuoti(nuovo), True
                continue
            nuovo.append(copia)
            indice += 1
            if modificato and not tutte:
                nuovo.extend(_copia_elemento(y) for y in v[indice:])
                return _normalizza_vuoti(nuovo), True
            continue
        nuovo.append(_copia_elemento(x))
        indice += 1
    if cambiato:
        nuovo = _normalizza_vuoti(nuovo)
    return nuovo, cambiato


def _somma_priorita(v: list[dict], tutte: bool) -> tuple[list[dict], bool]:
    """Somma i termini numerici di una riga, dopo le operazioni prioritarie."""
    v = [_copia_elemento(x) for x in v]
    cambiato = False
    for indice, x in enumerate(v):
        if x.get("tipo") == "gruppo":
            interno, modificato = _somma_priorita(x["elementi"], tutte)
            if modificato:
                v[indice]["elementi"] = interno
                cambiato = True
                if not tutte:
                    return _normalizza_vuoti(v), True
    indici = [
        indice for indice, x in enumerate(v)
        if x.get("tipo") in ("numero", "frac")
    ]
    if tutte:
        if len(indici) < 2:
            return (v if cambiato else v), cambiato
        totale = Fraction(0)
        for indice in indici:
            totale += Fraction(valore_elemento(v[indice]))
        primo = indici[0]
        v[primo] = _nodo_numerico(totale)
        for indice in reversed(indici[1:]):
            del v[indice]
        return _normalizza_vuoti(v), True
    if len(indici) >= 2:
        primo, secondo = indici[0], indici[1]
        totale = (
            Fraction(valore_elemento(v[primo]))
            + Fraction(valore_elemento(v[secondo]))
        )
        v[primo] = _nodo_numerico(totale)
        del v[secondo]
        return _normalizza_vuoti(v), True
    return (v if cambiato else v), cambiato


# ---------------------------------------------------------------------------
# 6. Supporto polinomiale: conversioni esplicite e passi didattici
# ---------------------------------------------------------------------------


def _contiene_letterali(valore: object) -> bool:
    """Vero se la struttura contiene almeno un nodo ``monomio`` o ``polinomio``."""
    if isinstance(valore, dict):
        if valore.get("tipo") in ("monomio", "polinomio"):
            return True
        return any(_contiene_letterali(figlio) for figlio in valore.values())
    if isinstance(valore, (list, tuple)):
        return any(_contiene_letterali(figlio) for figlio in valore)
    return False


def da_dizionario_a_nodo(elemento: dict) -> Any:
    """Converte un nodo del modello ``metodi`` nell'AST simbolico ``Motore``.

    È la conversione esplicita richiesta dal contratto di architettura: nessuna
    struttura dati passa da un motore all'altro senza questa funzione. Supporta
    ``numero``, ``frac``, ``monomio``, ``polinomio``, ``gruppo`` e ``prodotto``.

    Parametri:
        elemento: dict - Nodo del modello a dizionari di ``metodi``.

    Restituisce:
        Any - Nodo AST di ``Motore.nodi`` (``Numero``, ``Variabile``,
        ``Operazione`` oppure ``Gruppo``).

    Esempio:
        da_dizionario_a_nodo(monomio(2, "x", 1))
    """
    from Motore.nodi import Gruppo, Numero, Operazione, Variabile

    if not isinstance(elemento, dict):
        raise TypeError("Atteso un nodo del modello metodi.")
    tipo = elemento.get("tipo")
    if tipo == "numero":
        return Numero(Fraction(elemento.get("valore", 0)))
    if tipo == "frac":
        return Numero(
            Fraction(
                int(elemento.get("segno", 1)) * int(elemento.get("n", 0)),
                int(elemento.get("d", 1)),
            )
        )
    if tipo == "monomio":
        coefficiente = Fraction(elemento.get("coefficiente", 0))
        grado = int(elemento.get("grado", 0))
        variabile = str(elemento.get("variabile", "x"))
        if grado == 0:
            return Numero(coefficiente)
        if grado == 1:
            base: Any = Variabile(variabile)
        else:
            base = Operazione("^", (Variabile(variabile), Numero(grado)))
        if coefficiente == 1:
            return base
        if coefficiente == -1:
            return Operazione("-", (base,), unario=True)
        return Operazione("*", (Numero(coefficiente), base))
    if tipo == "polinomio":
        termini = [
            da_dizionario_a_nodo(termine)
            for termine in elemento.get("termini", [])
        ]
        if not termini:
            return Numero(0)
        if len(termini) == 1:
            return termini[0]
        return Operazione("+", tuple(termini))
    if tipo == "gruppo":
        figli = [
            da_dizionario_a_nodo(figlio)
            for figlio in elemento.get("elementi", [])
        ]
        if not figli:
            interno: Any = Numero(0)
        elif len(figli) == 1:
            interno = figli[0]
        else:
            interno = Operazione("+", tuple(figli))
        if int(elemento.get("segno", 1)) < 0:
            interno = Operazione("-", (interno,), unario=True)
        return Gruppo(interno)
    if tipo == "prodotto":
        fattori = [
            da_dizionario_a_nodo(fattore)
            for fattore in elemento.get("fattori", [])
        ]
        if not fattori:
            return Numero(1)
        if len(fattori) == 1:
            return fattori[0]
        return Operazione("*", tuple(fattori))
    if tipo == "divisione":
        dividendo = da_dizionario_a_nodo(elemento.get("dividendo", numero(1)))
        divisore = da_dizionario_a_nodo(elemento.get("divisore", numero(1)))
        return Operazione("/", (dividendo, divisore))
    if tipo == "potenza":
        base = da_dizionario_a_nodo(elemento.get("base", numero(1)))
        esponente = int(elemento.get("esponente", 1))
        return Operazione("^", (base, Numero(esponente)))
    if tipo == "segnato":
        interno = da_dizionario_a_nodo(elemento.get("elemento", numero(1)))
        if int(elemento.get("segno", 1)) < 0:
            return Operazione("-", (interno,), unario=True)
        return interno
    raise ValueError("Tipo di elemento non convertibile in AST Motore: " + str(tipo))


def da_polinomio_a_dizionario(pol: Any) -> dict:
    """Converte un ``Polinomio`` di ``Frazioni`` in nodo del modello ``metodi``.

    Parametri:
        pol: Polinomio - Polinomio esatto di ``Frazioni.polynomial``.

    Restituisce:
        dict - Nodo ``numero``, ``monomio`` oppure ``polinomio`` equivalente.

    Esempio:
        da_polinomio_a_dizionario(Polinomio((Fraction(3), Fraction(2))))
    """
    from Frazioni.polynomial import Polinomio

    if not isinstance(pol, Polinomio):
        raise TypeError("Atteso un Polinomio di Frazioni.polynomial.")
    termini: list[dict] = []
    for grado, coefficiente in pol.termini():
        if coefficiente == 0:
            continue
        if grado == 0:
            termini.append(numero(coefficiente))
        else:
            termini.append(monomio(coefficiente, pol.variabile, grado))
    if not termini:
        return numero(0)
    if len(termini) == 1:
        return termini[0]
    return polinomio(termini, pol.variabile)


def da_nodo_a_dizionario(nodo: Any, variabile: str = "x") -> dict:
    """Converte un AST ``Motore`` in nodo ``metodi`` tramite ``Frazioni``.

    Parametri:
        nodo: Any - AST simbolico di ``Motore.nodi``.
        variabile: str - Variabile rispetto a cui leggere il polinomio.

    Restituisce:
        dict - Nodo ``numero``, ``monomio`` oppure ``polinomio``.

    Esempio:
        da_nodo_a_dizionario(parse("2x+3"))
    """
    from Frazioni.polynomial import da_nodo as _polinomio_da_nodo

    pol = _polinomio_da_nodo(nodo, variabile)
    if pol is None:
        raise ValueError(
            "Il nodo non è un polinomio nella variabile " + variabile + "."
        )
    return da_polinomio_a_dizionario(pol)


def da_dizionario_a_polinomio(elemento: dict, variabile: str = "x") -> Any:
    """Converte un nodo ``metodi`` in ``Polinomio`` passando per l'AST Motore.

    Parametri:
        elemento: dict - Nodo del modello a dizionari di ``metodi``.
        variabile: str - Variabile rispetto a cui leggere il polinomio.

    Restituisce:
        Polinomio - Polinomio esatto di ``Frazioni.polynomial``.

    Esempio:
        da_dizionario_a_polinomio(polinomio([monomio(2, "x", 1), numero(3)]))
    """
    from Frazioni.polynomial import da_nodo as _polinomio_da_nodo

    pol = _polinomio_da_nodo(da_dizionario_a_nodo(elemento), variabile)
    if pol is None:
        raise ValueError(
            "Il nodo non è un polinomio nella variabile " + variabile + "."
        )
    return pol


def _variabili_letterali(valore: object) -> set[str]:
    """Insieme delle variabili usate dai nodi letterali della struttura."""
    if isinstance(valore, dict):
        risultato: set[str] = set()
        if valore.get("tipo") in ("monomio", "polinomio"):
            risultato.add(str(valore.get("variabile", "x")))
        for figlio in valore.values():
            risultato |= _variabili_letterali(figlio)
        return risultato
    if isinstance(valore, (list, tuple)):
        risultato = set()
        for figlio in valore:
            risultato |= _variabili_letterali(figlio)
        return risultato
    return set()


def _chiave_termine(x: dict) -> tuple[str, int] | None:
    """Chiave (variabile, grado) di un termine semplice, se combinabile."""
    tipo = x.get("tipo")
    if tipo in ("numero", "frac"):
        return ("", 0)
    if tipo == "monomio":
        grado = int(x.get("grado", 0))
        if grado == 0:
            return ("", 0)
        return (str(x.get("variabile", "x")), grado)
    return None


def _coefficiente_termine(x: dict) -> Fraction | None:
    """Coefficiente esatto di un termine semplice."""
    tipo = x.get("tipo")
    if tipo == "numero":
        return Fraction(x.get("valore", 0))
    if tipo == "frac":
        return Fraction(
            int(x.get("segno", 1)) * int(x.get("n", 0)),
            int(x.get("d", 1)),
        )
    if tipo == "monomio":
        return Fraction(x.get("coefficiente", 0))
    return None


def _termine_da_coefficiente(coefficiente: Fraction,
                             chiave: tuple[str, int]) -> dict:
    """Ricostruisce un termine semplice dalla chiave e dal coefficiente."""
    variabile, grado = chiave
    if grado == 0 or not variabile:
        return numero(coefficiente)
    return monomio(coefficiente, variabile, grado)


def _nega_termine(x: dict) -> dict:
    """Restituisce una copia del nodo con il segno algebrico invertito."""
    tipo = x.get("tipo")
    if tipo == "numero":
        return numero(-Fraction(x.get("valore", 0)))
    if tipo == "frac":
        copia = _copia_elemento(x)
        copia["segno"] = -int(copia.get("segno", 1))
        return copia
    if tipo == "monomio":
        return monomio(
            -Fraction(x.get("coefficiente", 0)),
            x.get("variabile", "x"),
            int(x.get("grado", 0)),
        )
    if tipo == "gruppo":
        return {**x, "segno": -int(x.get("segno", 1))}
    if tipo == "polinomio":
        return {
            **x,
            "termini": [_nega_termine(t) for t in x.get("termini", [])],
        }
    if tipo == "prodotto":
        fattori = [_copia_elemento(f) for f in x.get("fattori", [])]
        if fattori:
            fattori[0] = _nega_termine(fattori[0])
        return {"tipo": "prodotto", "fattori": fattori}
    if tipo == "divisione":
        return divisione(
            _nega_termine(x.get("dividendo", numero(1))),
            x.get("divisore", numero(1)),
        )
    if tipo == "potenza":
        return segnato(-1, x)
    if tipo == "segnato":
        copia = _copia_elemento(x)
        copia["segno"] = -int(copia.get("segno", 1))
        return copia
    return _copia_elemento(x)


def _moltiplica_semplici(fattori: list[dict]) -> dict | None:
    """Moltiplica fattori numerici e monomiali in un unico termine."""
    coefficiente = Fraction(1)
    variabile: str | None = None
    grado = 0
    for fattore in fattori:
        tipo = fattore.get("tipo")
        if tipo == "numero":
            coefficiente *= Fraction(fattore.get("valore", 0))
        elif tipo == "frac":
            coefficiente *= Fraction(
                int(fattore.get("segno", 1)) * int(fattore.get("n", 0)),
                int(fattore.get("d", 1)),
            )
        elif tipo == "monomio":
            coefficiente *= Fraction(fattore.get("coefficiente", 0))
            grado_fattore = int(fattore.get("grado", 0))
            if grado_fattore:
                nome = str(fattore.get("variabile", "x"))
                if variabile is None:
                    variabile = nome
                elif variabile != nome:
                    return None
                grado += grado_fattore
        else:
            return None
    if variabile is None or grado == 0:
        return numero(coefficiente)
    return monomio(coefficiente, variabile, grado)


def _prodotto_da_fattori(fattori: list[dict]) -> dict:
    """Ricompone un prodotto riducendo i fattori semplici quando possibile."""
    if not fattori:
        return numero(1)
    semplici = [
        f for f in fattori if f.get("tipo") in ("numero", "frac", "monomio")
    ]
    composti = [
        f for f in fattori if f.get("tipo") not in ("numero", "frac", "monomio")
    ]
    parti: list[dict] = []
    if semplici:
        termine = _moltiplica_semplici(semplici)
        if termine is None:
            parti.extend(semplici)
        elif not (
            termine.get("tipo") == "numero"
            and termine.get("valore") == 1
            and composti
        ):
            parti.append(termine)
    parti.extend(composti)
    if not parti:
        return numero(1)
    if len(parti) == 1:
        return parti[0]
    return {"tipo": "prodotto", "fattori": parti}


def _termini_somma(x: dict) -> list[dict] | None:
    """Espanse un nodo in termini additivi semplici, se possibile."""
    tipo = x.get("tipo")
    if tipo in ("numero", "frac", "monomio"):
        return [_copia_elemento(x)]
    if tipo == "gruppo":
        termini: list[dict] = []
        segno = int(x.get("segno", 1))
        for figlio in x.get("elementi", []):
            parte = _termini_somma(figlio)
            if parte is None:
                return None
            if segno < 0:
                parte = [_nega_termine(t) for t in parte]
            termini.extend(parte)
        return termini
    if tipo == "polinomio":
        return [_copia_elemento(t) for t in x.get("termini", [])]
    if tipo == "prodotto":
        termine = _moltiplica_semplici(x.get("fattori", []))
        return [termine] if termine is not None else None
    if tipo == "divisione":
        return [_copia_elemento(x)]
    if tipo in ("potenza", "segnato"):
        return [_copia_elemento(x)]
    return None


def _forma_normale_polinomiale(elementi: list[dict]) -> list[dict] | None:
    """Normalizza un contenitore additivo usando le conversioni esplicite.

    Converte ogni termine in AST ``Motore``, poi in ``Polinomio`` di
    ``Frazioni``, somma i simili e torna al modello ``metodi``. Restituisce
    ``None`` quando il contenitore non è un polinomio in una sola variabile.
    """
    variabili = _variabili_letterali(elementi)
    if len(variabili) > 1:
        return None
    variabile = next(iter(variabili), "x")
    from Frazioni.polynomial import Polinomio

    totale = Polinomio((Fraction(0),), variabile)
    for elemento in elementi:
        if elemento.get("barrato"):
            return None
        try:
            pol = da_dizionario_a_polinomio(elemento, variabile)
        except (TypeError, ValueError):
            return None
        if pol is None:
            return None
        totale = totale.somma(pol)
    risultato = da_polinomio_a_dizionario(totale)
    if risultato.get("tipo") == "polinomio":
        return list(risultato["termini"])
    return [risultato]


def _passo_elemento(x: dict) -> tuple[dict, bool]:
    """Riduce di un passo un singolo nodo composto (gruppo, polinomio, prodotto)."""
    tipo = x.get("tipo")
    if tipo == "gruppo":
        nuovi, cambiato = _passo_lista(list(x.get("elementi", [])), True)
        if not nuovi:
            return numero(0), True
        if len(nuovi) == 1:
            figlio = _copia_elemento(nuovi[0])
            if int(x.get("segno", 1)) < 0:
                figlio = _nega_termine(figlio)
            return figlio, True
        if cambiato:
            return {**x, "elementi": nuovi}, True
        return x, False
    if tipo == "polinomio":
        nuovi, cambiato = _passo_lista(list(x.get("termini", [])), True)
        if not nuovi:
            return numero(0), True
        if len(nuovi) == 1:
            return _copia_elemento(nuovi[0]), True
        if cambiato:
            return {**x, "termini": nuovi}, True
        return x, False
    if tipo == "prodotto":
        nuovi, cambiato = _passo_lista(list(x.get("fattori", [])), False)
        if not nuovi:
            return numero(1), True
        if len(nuovi) == 1:
            return _copia_elemento(nuovi[0]), True
        if cambiato:
            return {**x, "fattori": nuovi}, True
        return x, False
    if tipo == "divisione":
        nuovo = _prossimo_passo_divisione(x)
        return nuovo, nuovo != x
    if tipo == "potenza":
        nuovo = _prossimo_passo_potenza(x)
        return nuovo, nuovo != x
    if tipo == "segnato":
        nuovo = _prossimo_passo_segnato(x)
        return nuovo, nuovo != x
    return x, False


def _passo_lista(elementi: list[dict], additiva: bool) -> tuple[list[dict], bool]:
    """Riduce di un passo una lista additiva (riga, gruppo, polinomio) o moltiplicativa."""
    elementi = [_copia_elemento(x) for x in elementi]

    # 1. Discesa bottom-up: il primo figlio modificabile determina il passo.
    for indice, elemento in enumerate(elementi):
        nuovo, cambiato = _passo_elemento(elemento)
        if cambiato:
            elementi[indice] = nuovo
            return elementi, True

    if additiva:
        # 2. Rimozione dei termini già barrati.
        filtrati = [x for x in elementi if not x.get("barrato")]
        if len(filtrati) != len(elementi):
            return (filtrati or [numero(0)]), True

        # 3. Barratura di una coppia di monomi opposti.
        for i in range(len(elementi)):
            chiave_i = _chiave_termine(elementi[i])
            if chiave_i is None or elementi[i].get("barrato"):
                continue
            for j in range(i + 1, len(elementi)):
                if _chiave_termine(elementi[j]) != chiave_i:
                    continue
                if elementi[j].get("barrato"):
                    continue
                if (
                    _coefficiente_termine(elementi[i])
                    + _coefficiente_termine(elementi[j])
                    == 0
                ):
                    nuovi = list(elementi)
                    nuovi[i] = {**elementi[i], "barrato": True}
                    nuovi[j] = {**elementi[j], "barrato": True}
                    return nuovi, True

        # 4. Somma di due termini simili.
        for i in range(len(elementi)):
            chiave_i = _chiave_termine(elementi[i])
            if chiave_i is None or elementi[i].get("barrato"):
                continue
            for j in range(i + 1, len(elementi)):
                if _chiave_termine(elementi[j]) != chiave_i:
                    continue
                if elementi[j].get("barrato"):
                    continue
                somma = (
                    _coefficiente_termine(elementi[i])
                    + _coefficiente_termine(elementi[j])
                )
                nuovi = list(elementi)
                if somma == 0:
                    nuovi[i] = {**elementi[i], "barrato": True}
                    nuovi[j] = {**elementi[j], "barrato": True}
                else:
                    nuovi[i] = _termine_da_coefficiente(somma, chiave_i)
                    del nuovi[j]
                return nuovi, True

        # 5. Scioglimento di una parentesi additiva nel contenitore.
        for indice, elemento in enumerate(elementi):
            tipo = elemento.get("tipo")
            if tipo == "gruppo":
                figli = [
                    _copia_elemento(f) for f in elemento.get("elementi", [])
                ]
                if int(elemento.get("segno", 1)) < 0:
                    figli = [_nega_termine(f) for f in figli]
                return elementi[:indice] + figli + elementi[indice + 1:], True
            if tipo == "polinomio":
                return (
                    elementi[:indice]
                    + [_copia_elemento(t) for t in elemento.get("termini", [])]
                    + elementi[indice + 1:],
                    True,
                )

        # 6. Forma normale tramite le conversioni esplicite Motore/Frazioni.
        canonica = _forma_normale_polinomiale(elementi)
        if canonica is not None and canonica != elementi:
            return canonica, True
        return elementi, False

    # Contenitore moltiplicativo: prima la distribuzione di un fattore composto.
    for indice, fattore in enumerate(elementi):
        termini = _termini_somma(fattore)
        if termini is None or len(termini) <= 1:
            continue
        altri = [x for j, x in enumerate(elementi) if j != indice]
        espansi: list[dict] = []
        for termine in termini:
            fattori = altri[:indice] + [termine] + altri[indice:]
            espansi.append(_prodotto_da_fattori(fattori))
        if len(espansi) == 1:
            return espansi, True
        return [gruppo(espansi)], True

    # Poi la moltiplicazione dei fattori semplici.
    if len(elementi) >= 2:
        termine = _moltiplica_semplici(elementi)
        if termine is not None:
            return [termine], True
    return elementi, False


def _passo_polinomiale(v: list[dict]) -> list[dict]:
    """Esegue un passo didattico polinomiale: distribuzione, barratura, somma."""
    corrente = [_copia_elemento(x) for x in v]
    nuovo, _cambiato = _passo_lista(corrente, True)
    return nuovo


# ---------------------------------------------------------------------------
# Orchestrazione
# ---------------------------------------------------------------------------


def _passo(v: list[dict], tutte: bool) -> list[dict]:
    """Applica la prima trasformazione prioritaria disponibile."""
    if _contiene_letterali(v):
        return _passo_polinomiale(v)
    if _completo(v) and v[0].get("tipo") == "frac":
        # Compatibilità con le VLB storiche che attendono un nodo ``numero``:
        # la frazione resta esatta e viene resa ancora come ``mfrac``.
        return [_numero_esatto(valore_elemento(v[0]))]
    nuovo = [_copia_elemento(x) for x in v]
    nuovo, cambiato = _rimuovi_barrati(nuovo)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _distribuisci_negazioni_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _semplifica_frazioni_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _marca_opposti_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _risolvi_potenze_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _risolvi_prodotti_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _collassa_gruppi_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    nuovo, cambiato = _somma_priorita(nuovo, tutte)
    if cambiato:
        return _normalizza_vuoti(nuovo)
    return _normalizza_vuoti(nuovo)


def svolgimento_passo_passo(v: list[dict]) -> list[dict]:
    """Effettua una sola trasformazione didattica alla volta.

    L'ordine è: rimozione dei barrati, segni dei gruppi, semplificazione di una
    frazione, barratura di una coppia di opposti, un prodotto, chiusura di un
    gruppo, somma di due termini.

    Parametri:
        v: list[dict] - Vettore corrente dell'espressione.

    Restituisce:
        list[dict] - Nuovo vettore dopo un unico passaggio.

    Esempio:
        svolgimento_passo_passo([numero(2), numero(3)])
    """
    return _passo(v, tutte=False)


def svolgimento_per_priorita(v: list[dict]) -> list[dict]:
    """Applica in un passaggio tutte le operazioni dello stesso tipo.

    Segue la priorità delle operazioni: le frazioni vengono semplificate tutte
    insieme, gli opposti vengono prima barrati tutti e poi rimossi nel passaggio
    successivo, i prodotti vengono risolti tutti e solo alla fine si eseguono le
    somme.

    Parametri:
        v: list[dict] - Vettore corrente dell'espressione.

    Restituisce:
        list[dict] - Nuovo vettore semplificato secondo la priorità algebrica.

    Esempio:
        svolgimento_per_priorita([numero(2), numero(3)])
    """
    return _passo(v, tutte=True)


def _completo(v: list[dict]) -> bool:
    """Vero per un intero/frazione ridotta o per una forma polinomiale stabile."""
    if _contiene_letterali(v):
        return _passo_polinomiale(v) == v
    if len(v) != 1:
        return False
    x = v[0]
    if x.get("barrato"):
        return False
    tipo = x.get("tipo")
    if tipo == "numero":
        return True
    if tipo == "frac":
        denominatore = int(x.get("d", 1))
        return (
            denominatore > 1
            and math.gcd(abs(int(x.get("n", 0))), denominatore) == 1
        )
    return False


# ---------------------------------------------------------------------------
# Svolgimento gerarchico: sotto-espressioni risolte bottom-up
# ---------------------------------------------------------------------------


def _sottoespressioni(nodi: list[dict], profondita: int = 1):
    """Genera le sotto-espressioni composte in ordine di annidamento.

    Ogni elemento generato è ``(profondita, contenitore, indice, nodo)``:
    ``contenitore[indice]`` è il riferimento su cui sostituire il valore.
    """
    for indice, nodo in enumerate(nodi):
        if not isinstance(nodo, dict):
            continue
        tipo = nodo.get("tipo")
        if tipo == "gruppo":
            yield profondita, nodi, indice, nodo
            yield from _sottoespressioni(nodo.get("elementi", []), profondita + 1)
        elif tipo == "prodotto":
            yield profondita, nodi, indice, nodo
            yield from _sottoespressioni(nodo.get("fattori", []), profondita + 1)
        elif tipo == "divisione":
            # La divisione è binaria e ordinata: la riduzione interna è gestita
            # da _prossimo_passo_divisione (prima dividendo, poi divisore).
            yield profondita, nodi, indice, nodo
        elif tipo in ("potenza", "segnato"):
            yield profondita, nodi, indice, nodo


def _trova_sottoespressione_piu_profonda(
    nodi: list[dict],
) -> tuple[int, list[dict], int, dict] | None:
    """Restituisce la sotto-espressione più profonda; a pari profondità la prima."""
    migliore = None
    for candidato in _sottoespressioni(nodi):
        if migliore is None or candidato[0] > migliore[0]:
            migliore = candidato
    return migliore


def _prossimo_passo_prodotto(nodo: dict) -> dict:
    """Riduce un prodotto di un solo passo, conservando i fattori restanti.

    Prima risolve un eventuale fattore annidato (prodotto o gruppo contenente
    prodotti), poi esegue una sola moltiplicazione fra i primi due fattori.
    Con uno o due fattori numericamente liberi chiude il prodotto. In questo
    modo ``2 * (3 * 4)`` passa da ``2 * 12`` a ``24`` e ``2 * 3 * 4`` da
    ``6 * 4`` a ``24``, senza collassare direttamente al risultato finale.
    """
    fattori = [_copia_elemento(f) for f in nodo.get("fattori", [])]
    for indice, fattore in enumerate(fattori):
        tipo = fattore.get("tipo")
        if tipo == "prodotto":
            fattori[indice] = _prossimo_passo_prodotto(fattore)
            return {"tipo": "prodotto", "fattori": fattori}
        if tipo == "divisione":
            fattori[indice] = _prossimo_passo_divisione(fattore)
            return {"tipo": "prodotto", "fattori": fattori}
        if tipo in ("potenza", "segnato"):
            ridotto = _riduci_potenza_in_nodo(fattore)
            if ridotto is not None and ridotto != fattore:
                fattori[indice] = ridotto
                return {"tipo": "prodotto", "fattori": fattori}
        if tipo == "gruppo":
            interno, modificato = _risolvi_prodotti_priorita(
                fattore.get("elementi", []), tutte=False
            )
            if modificato:
                fattori[indice] = {**fattore, "elementi": interno}
                return {"tipo": "prodotto", "fattori": fattori}
    if len(fattori) <= 2:
        return _nodo_numerico(
            valore_elemento({"tipo": "prodotto", "fattori": fattori})
        )
    parziale = Fraction(valore_elemento(fattori[0])) * Fraction(
        valore_elemento(fattori[1])
    )
    return {
        "tipo": "prodotto",
        "fattori": [_nodo_numerico(parziale), *fattori[2:]],
    }


def svolgimento_gerarchico_ast(v: list[dict]) -> list[dict]:
    """Esegue un passo di svolgimento gerarchico bottom-up.

    Cerca la sotto-espressione più profonda dell'albero (gruppi e prodotti
    annidati a qualsiasi profondità) e la riduce di un solo passo: un prodotto con
    più fattori viene moltiplicato progressivamente, conservando i fattori
    restanti, invece di essere collassato in un colpo solo. Il valore ottenuto
    sostituisce il fattore originario nella riga genitore. Quando non restano
    sotto-espressioni applica la PRIORITÀ ALGEBRICA alla riga corrente. Non
    presuppone alcuna forma specifica di espressione.

    Parametri:
        v: list[dict] - Vettore corrente dell'espressione.

    Restituisce:
        list[dict] - Nuovo vettore dopo un unico passo bottom-up.

    Esempio:
        svolgimento_gerarchico_ast([gruppo([numero(2), numero(3)])])
    """
    corrente = [_copia_elemento(x) for x in v]
    if _contiene_letterali(corrente):
        return _passo_polinomiale(corrente)
    trovato = _trova_sottoespressione_piu_profonda(corrente)
    if trovato is not None:
        _profondita, contenitore, indice, nodo = trovato
        if nodo.get("tipo") == "prodotto":
            contenitore[indice] = _prossimo_passo_prodotto(nodo)
        elif nodo.get("tipo") == "divisione":
            contenitore[indice] = _prossimo_passo_divisione(nodo)
        elif nodo.get("tipo") == "potenza":
            contenitore[indice] = _prossimo_passo_potenza(nodo)
        elif nodo.get("tipo") == "segnato":
            contenitore[indice] = _prossimo_passo_segnato(nodo)
        else:
            contenitore[indice] = _nodo_numerico(valore_elemento(nodo))
        return _normalizza_vuoti(corrente)
    return _passo(corrente, tutte=True)


# Registro centrale dei solutori didattici: unica sorgente di verità per la
# modalità dichiarata nei DATI dei file .vlib e per il pannello delle soluzioni.
# La chiave storica "livelli" identifica la PRIORITÀ ALGEBRICA
# (svolgimento_per_priorita): non è la DIFFICOLTA né la PROFONDITÀ AST.
SOLUTORI_SVOLGIMENTO = {
    "passo": svolgimento_passo_passo,
    "livelli": svolgimento_per_priorita,
    "gerarchico_ast": svolgimento_gerarchico_ast,
}


def solutore_svolgimento(modalita: str):
    """Restituisce il solutore registrato per la modalità richiesta.

    Parametri:
        modalita: str - Una tra ``passo``, ``livelli`` (PRIORITÀ ALGEBRICA)
            o ``gerarchico_ast`` (PROFONDITÀ AST).

    Restituisce:
        Callable - Funzione ``list[dict] -> list[dict]`` registrata.

    Esempio:
        solutore_svolgimento("gerarchico_ast")
    """
    chiave = str(modalita or "").strip().lower()
    try:
        return SOLUTORI_SVOLGIMENTO[chiave]
    except KeyError as exc:
        disponibili = ", ".join(sorted(SOLUTORI_SVOLGIMENTO))
        raise ValueError(
            f"Modalita' di svolgimento non riconosciuta: {modalita!r}. "
            f"Disponibili: {disponibili}."
        ) from exc


def _soluzione_passaggi(v: list[dict], modalita: str) -> str:
    """Costruisce tutti i passaggi HTML dell'espressione."""
    passo_fn = solutore_svolgimento(modalita)
    corrente = [_copia_elemento(x) for x in v]
    parti = ["<p>" + mostra_espressione(corrente) + "</p>"]
    for _ in range(500):
        if _completo(corrente):
            break
        precedente = corrente
        corrente = passo_fn(corrente)
        if corrente == precedente:
            raise RuntimeError("Lo svolgimento non ha prodotto un nuovo passaggio.")
        parti.append("<p>" + mostra_espressione(corrente) + "</p>")
    if not _completo(corrente):
        raise RuntimeError("Numero massimo di passaggi superato.")
    return "".join(parti)


# Alias di retro-compatibilità: il nome storico resta valido per le .vlib
# esistenti, ma non va usato in codice nuovo. Indica la PRIORITÀ ALGEBRICA.
svolgimento_stesso_livello = svolgimento_per_priorita
