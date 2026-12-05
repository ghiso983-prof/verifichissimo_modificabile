"""Collaudo del Risolutore Gerarchico AST.

Verifica:
- risoluzione bottom-up delle sub-espressioni (PROFONDITA' AST);
- sostituzione del valore nel fattore originario della riga genitore;
- priorita' algebrica delle righe;
- indipendenza dalla riga GUI (copia profonda, originale invariato);
- selezione del risolutore (API e variabile d'ambiente);
- confronto con il risolutore storico.

Eseguibile con::

    python -B tests/verifica_risolutore_gerarchico_ast.py
"""

from __future__ import annotations

from fractions import Fraction
import os
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from metodi.calcoli import calcolo_totale, gruppo, numero, prodotto  # noqa: E402
from metodi.generazione import genera_espressione  # noqa: E402
from studio_espressioni import NodoTermine, ricostruisci_espressione_completa  # noqa: E402

from risolutore_gerarchico_ast import (  # noqa: E402
    EsitoGerarchico,
    EsitoStorico,
    NOME_RISOLUTORE_GERARCHICO_AST,
    NOME_RISOLUTORE_STORICO,
    VARIABILE_AMBIENTE_RISOLUTORE,
    confronta_risolutori,
    normalizza_nome_risolutore,
    risolvi,
    risolvi_albero_gerarchico,
    risolvi_con_storico,
    risolutore_selezionato,
    seleziona_risolutore,
    vettore_da_albero,
    RisolutoreGerarchicoAST,
)

ERRORI: list[str] = []
CONTROLLI = 0


def controlla(condizione: bool, messaggio: str) -> None:
    global CONTROLLI
    CONTROLLI += 1
    if not condizione:
        ERRORI.append(messaggio)


def nodo(
    nodo_base: dict,
    *,
    profondita: int = 1,
    espansione: list[NodoTermine] | None = None,
    fattori: list[NodoTermine] | None = None,
    racchiudi_parentesi: bool = True,
) -> NodoTermine:
    """Costruisce un NodoTermine reale con valore coerente al nodo base."""
    return NodoTermine(
        profondita=profondita,
        valore=Fraction(calcolo_totale([nodo_base])),
        nodo_base=nodo_base,
        espansione=list(espansione or []),
        fattori=list(fattori or []),
        racchiudi_parentesi=racchiudi_parentesi,
    )


def impronta(radice: NodoTermine) -> tuple:
    """Fotografia strutturale dell'albero, per verificare la non-mutazione."""
    return (
        radice.profondita,
        repr(radice.nodo_base),
        tuple(impronta(figlio) for figlio in radice.espansione),
        tuple(impronta(fattore) for fattore in radice.fattori),
    )


# ---------------------------------------------------------------------------
# 1. Riga piatta: priorita' algebrica
# ---------------------------------------------------------------------------
vettore_piatto = [numero(2), prodotto(numero(3), numero(4)), numero(-5)]
esito_piatto = RisolutoreGerarchicoAST().risolvi_vettore(vettore_piatto)
controlla(esito_piatto.valore == Fraction(9), "riga piatta: atteso 9")
controlla(
    risolvi_con_storico(vettore_piatto).valore == Fraction(9),
    "riga piatta storica: atteso 9",
)

# ---------------------------------------------------------------------------
# 2. Sotto-espressione: 10 = 4 + 6
# ---------------------------------------------------------------------------
albero_semplice = nodo(numero(10), espansione=[nodo(numero(4), profondita=2), nodo(numero(6), profondita=2)])
esito_semplice = RisolutoreGerarchicoAST().risolvi(albero_semplice)
controlla(esito_semplice.valore == Fraction(10), "sotto-espressione: atteso 10")
controlla(
    any(passo.tipo == "sub-espressione" for passo in esito_semplice.passi),
    "sotto-espressione: passo dedicato mancante",
)

# ---------------------------------------------------------------------------
# 3. Annidamento: 10 = (2 + 5) + 3
# ---------------------------------------------------------------------------
figlio_annidato = nodo(
    numero(7),
    profondita=2,
    espansione=[nodo(numero(2), profondita=3), nodo(numero(5), profondita=3)],
)
albero_annidato = nodo(
    numero(10),
    espansione=[figlio_annidato, nodo(numero(3), profondita=2)],
)
esito_annidato = RisolutoreGerarchicoAST().risolvi(albero_annidato)
controlla(esito_annidato.valore == Fraction(10), "annidato: atteso 10")
controlla(esito_annidato.profondita_ast_massima >= 3, "annidato: profondita' AST non registrata")
valori_passi = [passo.valore for passo in esito_annidato.passi]
controlla(valori_passi[-1] == Fraction(10), "annidato: la radice deve chiudere per ultima")
controlla(valori_passi[:2] == [Fraction(2), Fraction(5)], "annidato: atteso prima il sotto-livello piu' profondo")
controlla(Fraction(7) in valori_passi, "annidato: sub-espressione intermedia non risolta")

# ---------------------------------------------------------------------------
# 4. Fattore di prodotto espanso: -3 -> (-1 + -2), poi -3 * 2 = -6
# ---------------------------------------------------------------------------
albero_prodotto = nodo(
    prodotto(numero(-3), numero(2)),
    fattori=[
        nodo(numero(-3), profondita=2, espansione=[nodo(numero(-1), profondita=3), nodo(numero(-2), profondita=3)]),
        nodo(numero(2), profondita=2),
    ],
)
esito_prodotto = RisolutoreGerarchicoAST().risolvi(albero_prodotto)
controlla(esito_prodotto.valore == Fraction(-6), "prodotto: atteso -6")
controlla(
    any(passo.tipo == "prodotto" for passo in esito_prodotto.passi),
    "prodotto: passo di prodotto mancante",
)

# ---------------------------------------------------------------------------
# 4b. Fattore sincronizzato dalla lavagna: nodo_base aggiornato con il gruppo
# ---------------------------------------------------------------------------
albero_sincronizzato = nodo(prodotto(numero(-3), numero(2)))
fattori_sincronizzati = albero_sincronizzato.assicura_fattori()
fattori_sincronizzati[0].espansione = [
    nodo(numero(-1), profondita=3),
    nodo(numero(-2), profondita=3),
]
fattori_sincronizzati[0].sincronizza_antenati()
esito_sincronizzato = RisolutoreGerarchicoAST().risolvi(albero_sincronizzato)
controlla(esito_sincronizzato.valore == Fraction(-6), "prodotto sincronizzato: atteso -6")
controlla(
    albero_sincronizzato.nodo_base["fattori"][0].get("tipo") == "gruppo",
    "sincronizza_antenati: il fattore espanso deve diventare un gruppo",
)

# ---------------------------------------------------------------------------
# 4c. Ingresso funzionale risolvi_albero_gerarchico
# ---------------------------------------------------------------------------
esito_funzione = risolvi_albero_gerarchico(albero_annidato)
controlla(
    isinstance(esito_funzione, EsitoGerarchico),
    "risolvi_albero_gerarchico: atteso EsitoGerarchico",
)
controlla(esito_funzione.valore == Fraction(10), "risolvi_albero_gerarchico: atteso 10")
esito_funzione_vettore = risolvi_albero_gerarchico(vettore_piatto)
controlla(
    esito_funzione_vettore.valore == Fraction(9),
    "risolvi_albero_gerarchico su vettore: atteso 9",
)
prima_funzione = impronta(albero_annidato)
risolvi_albero_gerarchico(albero_annidato)
controlla(
    prima_funzione == impronta(albero_annidato),
    "risolvi_albero_gerarchico: l'albero originale e' stato mutato",
)

# ---------------------------------------------------------------------------
# 4d. Ricostruzione di un prodotto con un fattore espanso: 3 * 4 -> (1 + 2) * 4
# ---------------------------------------------------------------------------
albero_fattore_espanso = nodo(prodotto(numero(3), numero(4)))
fattori_espansi = albero_fattore_espanso.assicura_fattori()
fattori_espansi[0].espansione = [
    nodo(numero(1), profondita=2),
    nodo(numero(2), profondita=2),
]
for figlio_espanso in fattori_espansi[0].espansione:
    figlio_espanso.genitore = fattori_espansi[0]
vettore_ricostruito = vettore_da_albero(albero_fattore_espanso)
controlla(
    vettore_ricostruito == [prodotto(gruppo([numero(1), numero(2)]), numero(4))],
    "ricostruzione prodotto: atteso (1 + 2) * 4",
)
controlla(
    vettore_ricostruito == ricostruisci_espressione_completa(albero_fattore_espanso),
    "ricostruzione prodotto: vettore_da_albero non equivale a ricostruisci_espressione_completa",
)
controlla(
    Fraction(calcolo_totale(vettore_ricostruito)) == Fraction(12),
    "ricostruzione prodotto: il valore deve restare invariato",
)

# ---------------------------------------------------------------------------
# 5. Disaccoppiamento dalla riga GUI: l'originale non cambia
# ---------------------------------------------------------------------------
prima = impronta(albero_annidato)
RisolutoreGerarchicoAST().risolvi(albero_annidato)
dopo = impronta(albero_annidato)
controlla(prima == dopo, "l'albero originale e' stato mutato dalla risoluzione")

# ---------------------------------------------------------------------------
# 6. Conversione equivalente alla ricostruzione ufficiale
# ---------------------------------------------------------------------------
controlla(
    vettore_da_albero(albero_annidato) == ricostruisci_espressione_completa(albero_annidato),
    "vettore_da_albero non equivale a ricostruisci_espressione_completa",
)
controlla(
    vettore_da_albero(albero_semplice) == ricostruisci_espressione_completa(albero_semplice),
    "vettore_da_albero non equivale alla ricostruzione per l'albero semplice",
)

# ---------------------------------------------------------------------------
# 7. Confronto con il risolutore storico
# ---------------------------------------------------------------------------
for nome, albero, atteso in (
    ("semplice", albero_semplice, Fraction(10)),
    ("annidato", albero_annidato, Fraction(10)),
    ("prodotto", albero_prodotto, Fraction(-6)),
):
    confronto = confronta_risolutori(albero)
    controlla(confronto.coincidono, f"confronto {nome}: i risolutori non coincidono")
    controlla(confronto.valore_gerarchico_ast == atteso, f"confronto {nome}: valore AST inatteso")
    controlla(confronto.valore_storico == atteso, f"confronto {nome}: valore storico inatteso")
    controlla(confronto.storico_completato, f"confronto {nome}: storico non completato")

# ---------------------------------------------------------------------------
# 8. Selezione del risolutore (API e variabile d'ambiente)
# ---------------------------------------------------------------------------
precedente = os.environ.get(VARIABILE_AMBIENTE_RISOLUTORE)
try:
    os.environ.pop(VARIABILE_AMBIENTE_RISOLUTORE, None)
    controlla(risolutore_selezionato() == NOME_RISOLUTORE_STORICO, "selezione predefinita: atteso storico")
    controlla(seleziona_risolutore("ast") == NOME_RISOLUTORE_GERARCHICO_AST, "alias 'ast' non normalizzato")
    controlla(risolutore_selezionato() == NOME_RISOLUTORE_GERARCHICO_AST, "selezione via ambiente non attiva")
    controlla(isinstance(risolvi(albero_annidato), EsitoGerarchico), "risolvi() non usa il risolutore selezionato")
    controlla(
        isinstance(risolvi(albero_annidato, risolutore="storico"), EsitoStorico),
        "risolvi(risolutore='storico') non usa il risolutore storico",
    )
    controlla(
        normalizza_nome_risolutore("Gerarchico AST") == NOME_RISOLUTORE_GERARCHICO_AST,
        "normalizzazione nome 'Gerarchico AST' fallita",
    )
    try:
        normalizza_nome_risolutore("inesistente")
        controlla(False, "nome risolutore sconosciuto: atteso ValueError")
    except ValueError:
        controlla(True, "")
finally:
    if precedente is None:
        os.environ.pop(VARIABILE_AMBIENTE_RISOLUTORE, None)
    else:
        os.environ[VARIABILE_AMBIENTE_RISOLUTORE] = precedente

# ---------------------------------------------------------------------------
# 9. Espressioni casuali: AST e storico devono dare il totale esatto
# ---------------------------------------------------------------------------
random.seed(20261205)
for tipo in ("interi", "frazioni"):
    for indice in range(12):
        vettore = genera_espressione(
            numero_numeri=4,
            numeri_moltiplicati=1,
            tipo_numero=tipo,
            max_den=20,
        )
        atteso = Fraction(calcolo_totale(vettore))
        esito_ast = RisolutoreGerarchicoAST().risolvi_vettore(vettore)
        esito_storico = risolvi_con_storico(vettore)
        controlla(
            esito_ast.valore == atteso,
            f"casuale {tipo} #{indice}: AST {esito_ast.valore} != {atteso}",
        )
        controlla(
            esito_storico.valore == atteso,
            f"casuale {tipo} #{indice}: storico {esito_storico.valore} != {atteso}",
        )
        controlla(
            esito_storico.completato,
            f"casuale {tipo} #{indice}: storico non completato",
        )

# ---------------------------------------------------------------------------
# 10. Gerarchia casuale: un termine del vettore viene espanso in due parti
# ---------------------------------------------------------------------------
random.seed(20261205)
for indice in range(8):
    vettore = genera_espressione(
        numero_numeri=4,
        numeri_moltiplicati=1,
        tipo_numero="interi" if indice % 2 == 0 else "frazioni",
        max_den=20,
    )
    totale = Fraction(calcolo_totale(vettore))
    posizione = next(
        i for i, elemento in enumerate(vettore)
        if elemento.get("tipo") in ("numero", "frac")
    )
    valore_termine = Fraction(calcolo_totale([vettore[posizione]]))
    figlio_espanso = nodo(
        vettore[posizione],
        profondita=2,
        espansione=[
            nodo(numero(valore_termine - 1), profondita=3),
            nodo(numero(1), profondita=3),
        ],
    )
    altri = [
        nodo(elemento, profondita=2)
        for i, elemento in enumerate(vettore)
        if i != posizione
    ]
    radice = nodo(
        numero(totale),
        espansione=altri[:posizione] + [figlio_espanso] + altri[posizione:],
    )
    esito = RisolutoreGerarchicoAST().risolvi(radice)
    controlla(esito.valore == totale, f"gerarchia casuale #{indice}: valore AST inatteso")
    confronto = confronta_risolutori(radice)
    controlla(confronto.coincidono, f"gerarchia casuale #{indice}: storico discordante")

# ---------------------------------------------------------------------------
# Riepilogo
# ---------------------------------------------------------------------------
if ERRORI:
    for errore in ERRORI:
        print(f"ERRORE: {errore}")
    print(f"FALLITO: {len(ERRORI)} errori su {CONTROLLI} controlli")
    raise SystemExit(1)

print(f"PASS: {CONTROLLI} controlli, 0 errori")
