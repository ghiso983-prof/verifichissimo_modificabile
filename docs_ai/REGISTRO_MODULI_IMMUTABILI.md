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
- **Estensioni additive (2026-12-05)**: `svolgimento_gerarchico_ast()` (riduzione progressiva di gruppi e prodotti, un passo alla volta), `solutore_svolgimento()` e il registro `SOLUTORI_SVOLGIMENTO` (chiavi `passo`, `livelli`, `gerarchico_ast`). Le funzioni e le firme preesistenti, inclusi `svolgimento_stesso_livello` e `_soluzione_passaggi`, restano invariate per le modalità storiche.

---

## 2. Modello Dati dell'Albero Matematico

### Classi `NodoTermine` e Strutture AST
- **Descrizione**: Rappresentano la struttura ad albero delle espressioni algebriche (prodotti, somme, fattori, frazioni).
- **Metodi critici immutabili**:
  - `NodoTermine.assicura_fattori()`
  - `NodoTermine.sincronizza_antenati()`
  - `ricostruisci_espressione_completa()`
- **Vincolo**: Il modello `NodoTermine` viene condiviso sia dal generatore di verifiche PDF sia dalla lavagna interattiva. Non aggiungere mai attributi visivi specifici della GUI direttamente nell'oggetto `NodoTermine`.
- **Proprietà derivata**: `NodoTermine.figli` (sola lettura) è l'unione dinamica di `espansione` e `fattori`; non introduce nuovo stato nel modello. L'espansione di un termine registra i figli in `espansione` senza riscrivere il `nodo_base` del genitore: `sincronizza_antenati` resta disponibile per gli usi esistenti ma non viene invocata dall'espansione interattiva.
- **Ricostruzione completa**: `ricostruisci_espressione_completa()` ricompone con precedenza `espansione` (gruppo) → `fattori` (prodotto) → `nodo_base`; firma e tipo di ritorno restano invariati.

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

La nomenclatura ufficiale definitiva dei tre ambiti è la seguente. Il termine **«livello»**, usato da solo, è ambiguo e non va più impiegato.

| Ambito | Concetto Univoco | Nome nel Codice / Direttiva | Descrizione |
| :--- | :--- | :--- | :--- |
| **1. Difficoltà Esercizio** | **DIFFICOLTA** | Direttiva `DIFFICOLTA Base`, `DIFFICOLTA 1`, `DIFFICOLTA 2` nei `.vlib`; campo `difficolta` in `modelli.py` e `services/livelli.py` | Metadato per docenti e compositore. Non influisce sul calcolo. |
| **2. Priorità Operazioni** | **PRIORITÀ ALGEBRICA** | Funzione `svolgimento_per_priorita(v)` in `metodi/svolgimento.py` | Semplificazione algebrica a blocchi di pari precedenza matematica. |
| **3. Albero Lavagna GUI** | **PROFONDITÀ AST** | Proprietà `NodoTermine.profondita`, `profondita_riga` in `studio_espressioni.py` e funzione `risolvi_albero_gerarchico()` in `risolutore_gerarchico_ast.py` | Gerarchia di annidamento delle righe nella lavagna interattiva, risolta bottom-up. |

**Regola tassativa:** È tassativamente vietato usare il termine ambiguo 'livello' senza qualificarlo o usare i vecchi nomi deprecati.

Gli alias storici (`livello`, `svolgimento_stesso_livello`) restano esclusivamente per retro-compatibilità e non vanno usati in codice nuovo.

Nota di verifica: `NodoTermine.profondita` è il simbolo effettivo; la profondità di riga è il parametro `profondita` della lavagna in `generatore grafico librerie.py`, mentre `studio_espressioni.py` riesporta `NodoTermine`.

---

## 8. REGOLE SUI MODELLI DATI MATEMATICI ED ISOLAMENTO COMPONENTI

Ogni componente usa esclusivamente il proprio modello dati; le strutture non si scambiano mai direttamente.

- `metodi/`: usa ESCLUSIVAMENTE vettori di dizionari `[{"tipo": "numero", ...}]` per la resa didattica e i passaggi intermedi.
- `Motore/`: usa ESCLUSIVAMENTE nodi AST simbolici Python (`Numero`, `Operazione`, `Gruppo`, `Variabile`) per la risoluzione e l'interfaccia con SymPy.
- `Frazioni/`: usa ESCLUSIVAMENTE oggetti algebrici (`Polinomio`, `FrazioneAlgebrica`) per scomposizioni e studio dei segni.

**REGOLA TASSATIVA DI TRADUZIONE:**

- È vietato passare direttamente la struttura dati di un modulo a un altro senza utilizzare una funzione di conversione esplicita (es. `da_dizionario_a_nodo()`, `da_nodo_a_polinomio()`, `da_dizionario_a_sympy()`).
- SymPy viene impiegato come motore di validazione e calcolo simbolico pesante, mantenendo `metodi/` come registro della sequenza didattica e grafica (preservando parentesi didattiche e passaggi non ancora semplificati).

---

### 🛡️ REGOLE TASSATIVE ANTI-AMBIGUITÀ DI DOMINIO PER GLI AGENTI AI

1. TERMINOLOGIA "LIVELLO" (COMPLETATO & UNIVOCO):
   - `DIFFICOLTA`: Metadato didattico (`Base`, `1`, `2`, ...) nei file .vlib e per i docenti.
   - `PRIORITÀ ALGEBRICA` (`svolgimento_per_priorita`): Semplificazione didattica in `metodi/svolgimento.py`.
   - `PROFONDITÀ AST` (`NodoTermine.profondita`): Gerarchia ad albero nella lavagna interattiva `studio_espressioni.py`.
   - Vietato usare il termine ambiguo "livello" da solo.

2. ISOLAMENTO DEI 3 MODELLI DATI MATEMATICI:
   - `metodi/`: usa ESCLUSIVAMENTE vettori di dizionari `[{"tipo": "numero", ...}]` per la resa didattica.
   - `Motore/`: usa ESCLUSIVAMENTE nodi AST simbolici Python (`Numero`, `Operazione`, `Gruppo`, `Variabile`) per SymPy e la risoluzione.
   - `Frazioni/`: usa ESCLUSIVAMENTE oggetti algebrici (`Polinomio`, `FrazioneAlgebrica`) per scomposizioni e studio dei segni.
   - Vietato passare dati tra questi tre moduli senza una funzione di conversione esplicita (es. `da_dizionario_a_nodo()`, `da_nodo_a_polinomio()`).

3. MOTORI DI IMPAGINAZIONE HTML/PDF:
   - `core/motore_verifica.py`: dedicato ESCLUSIVAMENTE alle verifiche scolastiche (file, versioni, intestazione alunno).
   - `core/motore_esercizi.py`: dedicato ESCLUSIVAMENTE alle raccolte/esercitazioni di esercizi singoli.

4. MOTORI GRAFICI SVG:
   - `Grafica/`: UNICO modulo integrato per figure SVG nelle verifiche (fisica e matematica).
   - Gli editor grafici autonomi (`editor_grafico/`, `editor_grafico_parametrico/`) sono stati rimossi dal progetto il 2026-12-07 (backup esterno). Non vanno reimportati nel core.

5. MODALITÀ DI SVOLGIMENTO NEI FILE .VLIB:
   - `modalita = "passo"`: invoca `svolgimento_passo_passo` (singola operazione atomica).
   - `modalita = "livelli"`: invoca `svolgimento_per_priorita` (operazioni di pari precedenza).
   - `modalita = "gerarchico_ast"`: invoca `svolgimento_gerarchico_ast` (sotto-espressioni risolte bottom-up, poi priorità algebrica).
   - Vietato confondere la stringa `modalita = "livelli"` con la difficoltà dell'esercizio o con l'AST.
