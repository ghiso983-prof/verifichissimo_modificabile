"""API pubbliche dei quattro moduli matematici condivisi."""

from .calcoli import (
    calcolo_totale,
    frazione_nodo,
    gruppo,
    monomio,
    numero,
    polinomio,
    prodotto,
    valore_elemento,
)
from .generazione import (
    casuale_intero,
    crea_esercizio,
    denominatori_ammessi,
    genera_annidata,
    genera_denominatore,
    genera_espressione,
    genera_espressione_da_struttura,
    genera_frazione,
    genera_intero,
    genera_monomio,
    genera_polinomio,
    genera_prodotto_frazioni,
    genera_prodotto_interi,
    shuffle_espressione,
)
from .svolgimento import (
    SOLUTORI_SVOLGIMENTO,
    da_dizionario_a_nodo,
    da_dizionario_a_polinomio,
    da_nodo_a_dizionario,
    da_polinomio_a_dizionario,
    solutore_svolgimento,
    svolgimento_gerarchico_ast,
    svolgimento_passo_passo,
    svolgimento_per_priorita,
    svolgimento_stesso_livello,
)
from .visualizzazione import (
    barrato,
    frazione,
    mat,
    mn,
    mo,
    mostra_espressione,
    normalizza_matematica_html,
    parentesi,
    riga,
)

__all__ = [
    "numero", "frazione_nodo", "prodotto", "gruppo", "monomio", "polinomio",
    "valore_elemento", "calcolo_totale",
    "casuale_intero", "denominatori_ammessi", "genera_denominatore",
    "genera_frazione", "genera_prodotto_frazioni",
    "genera_intero", "genera_prodotto_interi",
    "genera_monomio", "genera_polinomio",
    "genera_espressione", "genera_espressione_da_struttura", "genera_annidata", "crea_esercizio",
    "shuffle_espressione",
    "svolgimento_passo_passo", "svolgimento_per_priorita",
    "svolgimento_stesso_livello", "svolgimento_gerarchico_ast",
    "solutore_svolgimento", "SOLUTORI_SVOLGIMENTO",
    "da_dizionario_a_nodo", "da_nodo_a_dizionario",
    "da_dizionario_a_polinomio", "da_polinomio_a_dizionario",
    "mn", "mo", "mat", "riga", "parentesi", "frazione", "barrato",
    "normalizza_matematica_html", "mostra_espressione",
]
