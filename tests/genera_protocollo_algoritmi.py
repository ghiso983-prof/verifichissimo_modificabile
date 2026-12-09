"""Genera il protocollo TXT di algoritmi e modello vettoriale per il controllo AI."""

from __future__ import annotations

import inspect
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import metodi.algebra as algebra  # noqa: E402
import metodi.generazione as generazione  # noqa: E402
import metodi.svolgimento as svolgimento  # noqa: E402
import metodi.visualizzazione as visualizzazione  # noqa: E402


def _desktop() -> Path:
    for candidato in (
        Path.home() / "Desktop",
        Path.home() / "OneDrive" / "Desktop",
        Path.home() / "Scrivania",
        Path.home() / "OneDrive" / "Scrivania",
    ):
        if candidato.is_dir():
            return candidato
    return Path.home()


DESCRIZIONE = """PROTOCOLLO ALGORITMI VERIFICHISSIMO
Data: {data}
Scopo: controllo incrociato indipendente con altre AI.

======================================================================
1. MODELLO VETTORIALE ARITMETICO (pacchetto metodi)
======================================================================
Un'espressione è una LISTA di dizionari, es. [numero(2), prodotto(...)].

Nodi:
- numero   {{"tipo": "numero", "valore": int|Fraction}}
- frac     {{"tipo": "frac", "n": int, "d": int, "segno": 1|-1, "barrato"?: bool}}
           n e d non ridotti, d > 0. Il segno è separato.
- monomio  {{"tipo": "monomio", "coefficiente": int|Fraction,
             "variabile": str, "grado": int, "parti"?: {{lettera: esponente}}}}
           variabile/grado sono alias della prima lettera.
- prodotto {{"tipo": "prodotto", "fattori": [nodo, ...]}}
- gruppo   {{"tipo": "gruppo", "segno": 1|-1, "elementi": [nodo, ...]}}
- divisione{{"tipo": "divisione", "dividendo": nodo, "divisore": nodo}}
           binaria e ORDINATA.
- potenza  {{"tipo": "potenza", "base": nodo, "esponente": int}}
- segnato  {{"tipo": "segnato", "segno": 1|-1, "elemento": nodo}}
- polinomio{{"tipo": "polinomio", "variabile": str, "termini": [nodo, ...]}}

Valutazione: valore_elemento(nodo) esatta con Fraction.
Somma di una lista: calcolo_totale(vettore).

REGOLA DI SISTEMA: non si genera mai zero come operando, divisore,
termine sommato, base o coefficiente. Lo zero può comparire solo come
risultato esplicito di un annullamento.

======================================================================
2. MODELLO ALGEBRICO
======================================================================
MonomioAlgebrico:
  coefficiente: Fraction
  parti: tuple ordinata di (lettera, esponente), esponenti interi > 0.
  Due monomi sono SIMILI se hanno gli stessi "parti" (dopo aver eliminato
  gli esponenti nulli e ordinato le lettere). a^2*b^3 è simile a
  a^2*b^3*c^0 perché c^0 non conta.

PolinomioAlgebrico:
  termini: lista NON normalizzata (serve ai passaggi didattici).
  normalizzato(): fonde i simili e scarta i coefficienti nulli.
  L'uguaglianza è matematica: stessi monomi e coefficienti, ordine libero.

EspressioneAlgebrica:
  monomi: lista di T monomi con parti letterali tutte distinte;
  visibili: i primi V hanno coefficiente non nullo, gli altri T-V
  hanno coefficiente zero e non contribuiscono.
  a_nodo(mostra_zeri): i nulli si mostrano solo come gruppi (0).

Nella GUI Algebra esistono due vettori:
- vettore_corrente: rappresentazione visuale (pillole);
- vettore_reale: espressione matematica effettiva, con le operazioni
  applicate. È quello passato al risolutore, a Soluzioni e alla libreria.

======================================================================
3. SOLUTORI
======================================================================
Aritmetica (metodi.svolgimento):
- passo:            svolgimento_passo_passo (una operazione atomica)
- livelli:          svolgimento_per_priorita (tutte le operazioni di pari priorità)
- gerarchico_ast:   svolgimento_gerarchico_ast (sotto-espressioni bottom-up)

Algebra (metodi.algebra.passo_espressione_algebrica):
- tutte=False: un solo micro-passo;
- tutte=True: tutte le operazioni dello stesso livello.
Priorità per chiamata:
  1. distribuzione segni dei gruppi;
  2. rimozione parentesi additive;
  3. prodotti e divisioni (un micro-passo per nodo);
  4. rimozione monomi nulli;
  5. fusione monomi simili.
La divisione non è commutativa: prima dividendo, poi divisore.

======================================================================
4. CODICI DEGLI ALGORITMI
======================================================================
"""


FUNZIONI = [
    ("metodi.visualizzazione", visualizzazione, "mostra_espressione"),
    ("metodi.generazione", generazione, "genera_espressione"),
    ("metodi.generazione", generazione, "genera_espressione_da_struttura"),
    ("metodi.generazione", generazione, "genera_divisione_interi"),
    ("metodi.generazione", generazione, "genera_divisione_frazioni"),
    ("metodi.generazione", generazione, "genera_somma_da_obiettivo"),
    ("metodi.generazione", generazione, "genera_prodotto_da_obiettivo"),
    ("metodi.generazione", generazione, "genera_potenza_interi"),
    ("metodi.generazione", generazione, "genera_potenza_frazioni"),
    ("metodi.generazione", generazione, "shuffle_matematico"),
    ("metodi.algebra", algebra, "MonomioAlgebrico"),
    ("metodi.algebra", algebra, "PolinomioAlgebrico"),
    ("metodi.algebra", algebra, "EspressioneAlgebrica"),
    ("metodi.algebra", algebra, "valuta_polinomio"),
    ("metodi.algebra", algebra, "passo_espressione_algebrica"),
    ("metodi.algebra", algebra, "_semplifica_prodotto"),
    ("metodi.algebra", algebra, "_semplifica_divisione"),
    ("metodi.algebra", algebra, "genera_somma_monomi"),
    ("metodi.algebra", algebra, "genera_somma_selezionati"),
    ("metodi.algebra", algebra, "genera_divisione_monomi"),
    ("metodi.algebra", algebra, "genera_moltiplicazione_inversa"),
    ("metodi.svolgimento", svolgimento, "svolgimento_passo_passo"),
    ("metodi.svolgimento", svolgimento, "svolgimento_per_priorita"),
    ("metodi.svolgimento", svolgimento, "svolgimento_gerarchico_ast"),
    ("metodi.svolgimento", svolgimento, "solutore_svolgimento"),
]


def main() -> int:
    righe = [DESCRIZIONE.format(data=datetime.now().strftime("%Y-%m-%d %H:%M"))]
    for modulo_nome, modulo, nome in FUNZIONI:
        oggetto = getattr(modulo, nome)
        righe.append("\n" + "-" * 70)
        righe.append(f"FILE: {modulo_nome}::{nome}")
        righe.append("-" * 70)
        try:
            righe.append(inspect.getsource(oggetto))
        except (OSError, TypeError) as errore:
            righe.append(f"[sorgente non disponibile: {errore}]")
    destinazione = _desktop() / "PROTOCOLLO_ALGORITMI_VERIFICHISSIMO.txt"
    destinazione.write_text("\n".join(righe), encoding="utf-8")
    print(destinazione)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
