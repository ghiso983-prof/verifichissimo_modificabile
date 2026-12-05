"""Collaudo della modalità ``gerarchico_ast`` nel motore soluzioni e nei .vlib.

Verifica:
- registro centrale dei solutori e dei risolutori;
- svolgimento bottom-up delle sotto-espressioni;
- retro-compatibilità di ``passo`` e ``livelli``;
- composizione delle soluzioni in ``crea_esercizio``;
- esecuzione end-to-end attraverso il parser/sandbox dei file ``.vlib``.

Eseguibile con::

    python -B tests/verifica_modalita_gerarchico_ast.py
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))

from Configurazione.librerie_vlib import EsecutoreLibrerieVlb, analizza_testo  # noqa: E402
from metodi.calcoli import gruppo, numero, prodotto  # noqa: E402
from metodi.generazione import crea_esercizio  # noqa: E402
from metodi.svolgimento import (  # noqa: E402
    SOLUTORI_SVOLGIMENTO,
    _soluzione_passaggi,
    solutore_svolgimento,
    svolgimento_gerarchico_ast,
    svolgimento_passo_passo,
    svolgimento_per_priorita,
)
from risolutore_gerarchico_ast import (  # noqa: E402
    REGISTRO_RISOLUTORI,
    risolvi_albero_gerarchico,
)

ERRORI: list[str] = []
CONTROLLI = 0


def controlla(condizione: bool, messaggio: str) -> None:
    global CONTROLLI
    CONTROLLI += 1
    if not condizione:
        ERRORI.append(messaggio)


# ---------------------------------------------------------------------------
# 1. Registro centrale
# ---------------------------------------------------------------------------
controlla(
    SOLUTORI_SVOLGIMENTO["gerarchico_ast"] is svolgimento_gerarchico_ast,
    "registro solutori: chiave gerarchico_ast non collegata",
)
controlla(
    solutore_svolgimento("gerarchico_ast") is svolgimento_gerarchico_ast,
    "solutore_svolgimento: gerarchico_ast non restituito",
)
controlla(
    solutore_svolgimento("livelli") is svolgimento_per_priorita,
    "solutore_svolgimento: livelli non retro-compatibile",
)
controlla(
    solutore_svolgimento("passo") is svolgimento_passo_passo,
    "solutore_svolgimento: passo non retro-compatibile",
)
try:
    solutore_svolgimento("inesistente")
    controlla(False, "solutore sconosciuto: atteso ValueError")
except ValueError:
    controlla(True, "")
controlla(
    REGISTRO_RISOLUTORI["gerarchico_ast"] is risolvi_albero_gerarchico,
    "registro risolutori: gerarchico_ast non collegato a risolvi_albero_gerarchico",
)

# ---------------------------------------------------------------------------
# 2. Svolgimento bottom-up generico (nessuna forma cablata)
# ---------------------------------------------------------------------------
vettore = [numero(2), gruppo([numero(3), prodotto(numero(4), numero(5))]), numero(-1)]
attesi = [
    [numero(2), gruppo([numero(3), numero(20)]), numero(-1)],
    [numero(2), numero(23), numero(-1)],
    [numero(24)],
]
corrente = vettore
for indice, atteso in enumerate(attesi):
    corrente = svolgimento_gerarchico_ast(corrente)
    controlla(corrente == atteso, f"bottom-up passo {indice}: vettore inatteso")
controlla(
    svolgimento_gerarchico_ast(corrente) == corrente,
    "bottom-up: un vettore completo non deve cambiare",
)

# Annidamento arbitrario: il livello più profondo viene risolto per primo.
annidato = [gruppo([gruppo([numero(1), numero(2)]), numero(3)]), numero(4)]
primo = svolgimento_gerarchico_ast(annidato)
controlla(
    primo == [gruppo([numero(3), numero(3)]), numero(4)],
    "bottom-up annidato: atteso prima il gruppo interno",
)

# Prodotto con più fattori: riduzione progressiva, un prodotto per passo.
multiplo = [prodotto(numero(2), numero(3), numero(4), numero(5))]
catena_prodotto = []
corrente = multiplo
for _ in range(10):
    corrente = svolgimento_gerarchico_ast(corrente)
    catena_prodotto.append(corrente)
    if len(corrente) == 1 and corrente[0].get("tipo") == "numero":
        break
controlla(
    catena_prodotto[0] == [prodotto(numero(6), numero(4), numero(5))],
    "prodotto multiplo: attesa la prima moltiplicazione 2*3",
)
controlla(
    len(catena_prodotto) == 3,
    f"prodotto multiplo: attesi 3 passaggi, trovati {len(catena_prodotto)}",
)
controlla(
    len({repr(passo) for passo in catena_prodotto}) == len(catena_prodotto),
    "prodotto multiplo: passaggi non distinti",
)
controlla(catena_prodotto[-1] == [numero(120)], "prodotto multiplo: risultato errato")

# Tre livelli di moltiplicazione annidati: ogni livello genera un passo.
triplo = [prodotto(numero(2), prodotto(numero(3), prodotto(numero(4), numero(5))))]
catena_tripla = []
corrente = triplo
for _ in range(10):
    corrente = svolgimento_gerarchico_ast(corrente)
    catena_tripla.append(corrente)
    if len(corrente) == 1 and corrente[0].get("tipo") == "numero":
        break
controlla(
    len(catena_tripla) == 3,
    f"3 livelli di moltiplicazione: attesi 3 passaggi, trovati {len(catena_tripla)}",
)
controlla(
    len({repr(passo) for passo in catena_tripla}) == len(catena_tripla),
    "3 livelli di moltiplicazione: passaggi non distinti",
)
controlla(
    catena_tripla[-1] == [numero(120)],
    "3 livelli di moltiplicazione: risultato errato",
)

# La catena HTML mostra tutti i passaggi intermedi del prodotto.
html_prodotto = _soluzione_passaggi(multiplo, "gerarchico_ast")
controlla(
    html_prodotto.count("<p>") == 4,
    f"soluzione HTML prodotto: attesi 4 passaggi, trovati {html_prodotto.count('<p>')}",
)

# ---------------------------------------------------------------------------
# 3. Composizione delle soluzioni
# ---------------------------------------------------------------------------
for modalita in ("passo", "livelli", "gerarchico_ast"):
    esercizio = crea_esercizio(False, modalita)
    controlla(
        isinstance(esercizio, list) and len(esercizio) == 3,
        f"crea_esercizio({modalita}): attesa tripla [testo, soluzione, risultato]",
    )
    controlla(
        "Risultato:" in esercizio[1] and esercizio[1].count("<p>") >= 2,
        f"crea_esercizio({modalita}): soluzione incompleta",
    )

soluzione_gerarchica = _soluzione_passaggi(vettore, "gerarchico_ast")
soluzione_livelli = _soluzione_passaggi(vettore, "livelli")
ultimo_gerarchico = soluzione_gerarchica.split("<p>")[-1]
ultimo_livelli = soluzione_livelli.split("<p>")[-1]
controlla(
    ultimo_gerarchico == ultimo_livelli,
    "soluzione finale: gerarchico_ast e livelli devono convergere allo stesso risultato",
)
controlla(
    soluzione_gerarchica.count("<p>") >= 4,
    "soluzione gerarchica: attesi passaggi bottom-up multipli",
)

# ---------------------------------------------------------------------------
# 4. End-to-end tramite parser/sandbox .vlib
# ---------------------------------------------------------------------------
CODICE_VLIB = '''def genera(dati):
    vettore = [numero(2), gruppo([numero(3), prodotto(numero(4), numero(5))]), numero(-1)]
    risultato = calcolo_totale(vettore)
    passo_fn = solutore_svolgimento(dati.get('modalita', 'livelli'))
    corrente = vettore
    passaggi = ['<p>' + mostra_espressione(corrente) + '</p>']
    for _ in range(50):
        if len(corrente) == 1 and corrente[0].get('tipo') in ('numero', 'frac'):
            break
        nuovo = passo_fn(corrente)
        if nuovo == corrente:
            break
        corrente = nuovo
        passaggi.append('<p>' + mostra_espressione(corrente) + '</p>')
    return [mostra_espressione(vettore), ''.join(passaggi), str(risultato)]
'''

testo_vlib = f'''LIBRERIA collaudo_gerarchico
NOME "Collaudo gerarchico"
DESCRIZIONE "Collaudo della modalita gerarchico_ast."
VERSIONE 1
METODI ESTERNI
METODO numero DA metodi.calcoli
METODO gruppo DA metodi.calcoli
METODO prodotto DA metodi.calcoli
METODO calcolo_totale DA metodi.calcoli
METODO solutore_svolgimento DA metodi.svolgimento
METODO mostra_espressione DA metodi.visualizzazione
FINE METODI ESTERNI
ESERCIZIO gerarchico
DESCRIZIONE "Svolgi in modo gerarchico."
LIVELLO livellobase
DATI
modalita = "gerarchico_ast"
FINE DATI
CODICE
{CODICE_VLIB}FINE CODICE
FINE ESERCIZIO
FINE LIBRERIA
'''

libreria = analizza_testo(testo_vlib, Path("collaudo_gerarchico.vlib"))
esecutore = EsecutoreLibrerieVlb()
genera = esecutore.funzione(libreria, libreria.esercizi[0])
testo, soluzione, risultato = genera()
controlla(risultato == "24", f"vlib gerarchico: risultato atteso 24, ottenuto {risultato}")
controlla(
    soluzione.count("<p>") == 4,
    f"vlib gerarchico: attesi 4 passaggi, trovati {soluzione.count('<p>')}",
)
controlla("<mn>24</mn>" in soluzione, "vlib gerarchico: risultato finale assente")

# La stessa libreria con modalita storica resta valida.
libreria_storica = analizza_testo(
    testo_vlib.replace('modalita = "gerarchico_ast"', 'modalita = "livelli"'),
    Path("collaudo_storico.vlib"),
)
genera_storico = EsecutoreLibrerieVlb().funzione(libreria_storica, libreria_storica.esercizi[0])
_esito_storico = genera_storico()
controlla(_esito_storico[2] == "24", "vlib livelli: retro-compatibilita' rotta")

# ---------------------------------------------------------------------------
# Riepilogo
# ---------------------------------------------------------------------------
if ERRORI:
    for errore in ERRORI:
        print(f"ERRORE: {errore}")
    print(f"FALLITO: {len(ERRORI)} errori su {CONTROLLI} controlli")
    raise SystemExit(1)

print(f"PASS: {CONTROLLI} controlli, 0 errori")
