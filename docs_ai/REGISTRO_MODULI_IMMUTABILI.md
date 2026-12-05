# REGISTRO DEI MODULI E DELLE FUNZIONI IMMUTABILI (CORE MATEMATICO)

Questo documento definisce i moduli, le classi e le funzioni del motore matematico di **Verifichissimo** che sono considerati **IMMUTABILI**.

> ⚠️ **REGOLA TASSATIVA PER QUALSIASI AGENTE AI (Copilot, OpenCode, Cursor, Gemini)**:
> Nessun agente AI ha l'autorizzazione di modificare i file elencati in questo registro durante interventi sulla grafica (UI), sui layout PySide6 o sulla lavagna interattiva. Se un bug visivo sembra derivare da uno di questi moduli, l'AI DEVE intervenire esclusivamente nello strato visivo (UI/Controller) creando copie immutabili (`copy.deepcopy()`) delle strutture dati.

---

## 1. Moduli Core del Motore Algebrico e Simbolico

### `metodi.py` (o `core/metodi.py`)
- **Descrizione**: Contiene l'intero motore algebrico per la risoluzione, scomposizione, semplificazione e generazione di espressioni, frazioni, disequazioni ed equazioni.
- **Funzioni critiche immutabili**:
  - `analizza_testo()` / `analizza_espressione()`
  - `svolgimento_stesso_livello()`
  - `calcola_risultato()`
  - Funzioni di scomposizione polinomiale e manipolazione frazioni.
- **Vincolo**: Vietata qualsiasi alterazione delle firme o dei valori di ritorno dei dizionari AST.

---

## 2. Modello Dati dell'Albero Matematico

### Classi `NodoTermine` e Strutture AST
- **Descrizione**: Rappresentano la struttura ad albero delle espressioni algebriche (prodotti, somme, fattori, frazioni).
- **Metodi critici immutabili**:
  - `NodoTermine.assicura_fattori()`
  - `NodoTermine.sincronizza_antenati()`
  - `ricostruisci_espressione_completa()`
- **Vincolo**: Il modello `NodoTermine` viene condiviso sia dal generatore di verifiche PDF sia dalla lavagna interattiva. Non aggiungere mai attributi visivi specifici della GUI direttamente nell'oggetto `NodoTermine`.

---

## 3. Motori di Generazione Esercizi e Verifiche

### `motore_esercizi.py` e `motore_verifica.py`
- **Descrizione**: Gestiscono la generazione casuale dei parametri, la creazione delle trame svolte passo-passo e l'impaginazione HTML/PDF.
- **Funzioni critiche immutabili**:
  - `genera_livello_da_obiettivo()`
  - `prepara_html_esercizio()`
  - `EsercizioRandomVlib`
- **Vincolo**: I motori non devono mai dipendere da widget PySide6 o da oggetti grafici della lavagna.

---

## 4. Parser e Motore delle Librerie `.vlib`

### `Configurazione/librerie_vlib.py` e Gestore Librerie
- **Descrizione**: Esegue il parsing dinamico e la valutazione in sicurezza delle librerie matematiche e fisiche `.vlib`.
- **Vincolo**: Vietato modificare la sandbox di esecuzione o l'allowlist delle funzioni matematiche autorizzate nelle librerie.

---

## 5. Immutabilità della Radice del Progetto (RICONFERMATA)

I seguenti elementi devono restare nella radice del progetto, con percorso e nome invariati:

- `metodi/` (pacchetto: `__init__.py`, `calcoli.py`, `generazione.py`, `svolgimento.py`, `visualizzazione.py`)
- `studio_espressioni.py`
- `generatore grafico librerie.py`

**Vincolo**: vietato spostare, rinominare o eliminare questi elementi. Eventuali refactor devono essere realizzati senza cambiarne la posizione nella radice.

---

## 6. Protocollo di Modifica in Caso di Necessità Estrema
Se un bug richiede tassativamente la modifica di una funzione in questo registro:
1. Creare una funzione wrapper dedicata nella UI (`ui/helpers.py`) invece di toccare il Core.
2. Eseguire sempre il test suite automatico:
   ```bash
   python verifichissimo.py --check
   python tests/verifica_D2_disequazioni_fratte.py
   ```

---

## 7. DISAMBIGUAZIONE TASSATIVA DEL TERMINE 'LIVELLO'

Nel progetto il termine **«livello»** ha tre significati distinti e non interscambiabili. Gli agenti AI non devono mai confonderli né sovrapporli.

| Ambito | Significato | Dove vive |
|---|---|---|
| **LIVELLO VLIB** | Etichetta di difficoltà dell'esercizio/libreria (`livellobase`, `intermedio`, `avanzato`; storico anche `livello1`). È un metadato descrittivo per il compositore e per i docenti: non modifica l'algebra. | Campo `livello` in `Configurazione/modelli.py`; `edit_livello_vlib` e direttiva `LIVELLO ...` in `generatore grafico librerie.py`. |
| **SVOLGIMENTO PER LIVELLI** | Priorità algebrica durante la semplificazione: in un passaggio vengono applicate tutte le operazioni dello stesso tipo sul vettore di nodi corrente (barrati, segni dei gruppi, frazioni, opposti, prodotti, gruppi, somme). Non è difficoltà. | `metodi/svolgimento.py` (`svolgimento_stesso_livello`, `_passo`). |
| **LIVELLO LAVAGNA / AST** | Profondità gerarchica di righe e nodi nell'albero mostrato nella lavagna di StudioEspressioni: la radice è il livello 1, i figli sono `nodo.livello + 1`. Governa visualizzazione, eliminazione e rigenerazione dei sotto-livelli. | `generatore grafico librerie.py` (`NodoTermine.livello`, lavagna ad albero). |

**Regole tassative:**
1. Non usare il LIVELLO VLIB per decidere l'ordine dello svolgimento algebrico.
2. Non usare il LIVELLO LAVAGNA / AST come indicatore di difficoltà o come priorità di calcolo.
3. Non alterare `NodoTermine.livello` per scopi di classificazione didattica.
4. In codice, commenti e messaggi qualificare sempre il termine: «livello VLIB», «livello di svolgimento», «livello lavagna/AST».
