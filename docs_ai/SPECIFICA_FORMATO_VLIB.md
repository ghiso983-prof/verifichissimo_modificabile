# SPECIFICA E GRAMMATICA DEL FORMATO LIBRERIE `.vlib`

Questo documento definisce lo standard ufficiale e la sintassi per i file di libreria **`.vlib`** utilizzati in Verifichissimo.
Tutte le AI (Copilot, OpenCode, Cursor, Gemini) che generano, modificano o analizzano file `.vlib` DEVONO attenersi a questa specifica.

---

## 1. Struttura Generale del File `.vlib`

Un file `.vlib` è un documento di testo strutturato contenente metadati della libreria, dichiarazioni di dipendenze esterne e blocchi di esercizi parametrici in Python.

```text
LIBRERIA <id_libreria>
  NOME "<Nome della Libreria>"
  DESCRIZIONE "<Descrizione estesa dello scopo della libreria>"
  VERSIONE <numero_versione>

  METODI ESTERNI
    METODO genera_espressione DA metodi.generazione
    METODO genera_espressione_da_struttura DA metodi.generazione
    METODO crea_esercizio DA metodi.generazione
  FINE METODI ESTERNI

  ESERCIZIO <Nome Esercizio 1>
    DESCRIZIONE "<Descrizione del singolo esercizio>"
    DIFFICOLTA <livellobase | livello1 | livello2 | ... | livello7>
    DATI
      parametro_1 = valore_1
      parametro_2 = "stringa"
      parametro_3 = [1, 2, 3]
      struttura_ast = {'tipo': 'gruppo', ...}
    FINE DATI
    CODICE
def genera(dati):
    # Codice Python di generazione dell'esercizio
    return crea_esercizio(
        dati["parametro_1"],
        dati["parametro_2"]
    )
FINE CODICE
  FINE ESERCIZIO

FINE LIBRERIA
```

---

## 2. Direttive e Sezioni Dettagliate

### 2.1 Intestazione Libreria
* **`LIBRERIA <id_libreria>`**: Identificatore univoco in snake_case (es. `somme_prodotti_frazioni`).
* **`NOME "<stringa>"`**: Titolo leggibile visibile nell'interfaccia utente (es. `"Somme e prodotti di frazioni"`).
* **`DESCRIZIONE "<stringa>"`**: Breve sommario del contenuto.
* **`VERSIONE <int>`**: Numero intero progressivo di versione (es. `1`).

### 2.2 Blocco METODI ESTERNI
Consente di importare funzioni dai motori matematici interni (`metodi.py`, `motore_esercizi.py`, ecc.) senza doverne duplicare il codice nel file `.vlib`.

* **Sintassi**: `METODO <nome_funzione> DA <percorso_modulo>`
* **Esempio**:
  ```text
  METODI ESTERNI
    METODO genera_espressione DA metodi.generazione
    METODO crea_esercizio DA metodi.generazione
  FINE METODI ESTERNI
  ```
* **REGOLE DI SICUREZZA**: È vietato importare moduli di sistema non autorizzati (`os`, `sys`, `subprocess`). Il parser `EsecutoreLibrerieVlb` esegue il codice in un ambiente sandbox sicuro.
* **UNIFICAZIONE IN APPEND**: quando si aggiunge un esercizio a una libreria esistente, le dichiarazioni richieste dal nuovo codice (`DICHIARAZIONI_METODI_ESERCIZIO`) vengono inserite nell'intestazione iniziale **senza duplicati** (vedi §2.5): `_integra_metodi_esterni()` aggiunge solo i `METODO ... DA ...` assenti.

### 2.3 Blocco ESERCIZIO
Ogni file `.vlib` può contenere uno o più esercizi parametrici.

* **`ESERCIZIO <Titolo>`**: Nome della variante di esercizio.
* **`DESCRIZIONE "<stringa>"`**: Istruzioni o dettagli specifici.
* **`DIFFICOLTA <valore>` / `LIVELLO <valore>`**: difficoltà didattica dell'esercizio. La forma canonica emessa dal pannello Librerie è `DIFFICOLTA`; il parser (`analizza_testo`) accetta anche l'alias storico `LIVELLO`. I valori ufficiali sono otto:

  | Valore | Etichetta UI |
  | :--- | :--- |
  | `livellobase` | Base |
  | `livello1` | 1 |
  | `livello2` | 2 |
  | `livello3` | 3 |
  | `livello4` | 4 |
  | `livello5` | 5 |
  | `livello6` | 6 |
  | `livello7` | 7 |

  `carica_libreria_vlib()` raggruppa gli esercizi in base a questo valore (`difficolta.lower()`), etichettando il gruppo base come «Livello Base» e gli altri come «Livello <valore>».
* **`DATI ... FINE DATI`**: Modello di parametri in formato `chiave = valore`. Supporta interi, float, boolean (`true`/`false`), stringhe, liste e dizionari Python annidati (anche su più righe con parentesi `{`, `[`, `(` bilanciate), valutati dal parser tramite `ast.literal_eval`.
* **`CODICE ... FINE CODICE`**: Definizione obbligatoria della funzione Python `def genera(dati):`.

### 2.4 Blocco `DATI` Gerarchico e Ricorsivo (`struttura_ast`)
Per gli esercizi composti sulla Lavagna ad albero (`StudioEspressioniWidget`), `_blocco_esercizio_vlib` serializza nel blocco `DATI` l'intera gerarchia dei nodi `NodoTermine` mediante la chiave `struttura_ast` (generata da `serializza_struttura_ast()`), affiancata ai parametri scalari di riepilogo (`tipo_numero`, `modalita`, `annidata`, `mescola`, `max_den`, `numero_numeri`, `numeri_moltiplicati`).

Schema ricorsivo dei nodi in `struttura_ast`:
- **Nodo `"gruppo"`** (sotto-espressione con propria lista di addendi/sotto-alberi):
  ```python
  {
      "tipo": "gruppo",
      "racchiudi_parentesi": True,  # False alla radice principale
      "n_termini": 6,               # Conteggio reale dei figli del nodo
      "n_prodotti": 1,              # Numero di figli diretti di tipo "prodotto"
      "parametri": {
          "num_max": 10,
          "max_den": 33,
          "soglia_segno": 30,
          "tetto_num_prod": 35,
          "tetto_num_ult": 75,
          "applica_shuffle": True,
      },
      "figli": [ ... ],             # Elenco ordinato ricorsivo dei nodi figlio
  }
  ```
- **Nodo `"prodotto"`**:
  ```python
  {
      "tipo": "prodotto",
      "fattori": [ ... ],           # Ogni fattore può essere "termine", "gruppo" o "prodotto"
      "parametri": { ... },
  }
  ```
- **Nodo `"divisione"`** (divisione binaria ordinata, priorità pari al prodotto):
  ```python
  {
      "tipo": "divisione",
      "dividendo": { ... },        # Schema del primo operando
      "divisore": { ... },         # Schema del secondo operando (mai zero)
      "parametri": { ... },
  }
  ```
- **Nodo `"termine"`**:
  ```python
  {"tipo": "termine"}
  ```

Nel blocco `CODICE`, quando `dati.get("struttura_ast")` è presente, `genera(dati)` invoca:
```python
vettore = genera_espressione_da_struttura(
    struttura,
    tipo_numero=dati["tipo_numero"],
    max_den=dati["max_den"],
    mescola=dati.get("mescola", True),
)
```
Importando `METODO genera_espressione_da_struttura DA metodi.generazione` nei `METODI ESTERNI`. Ogni nuova esecuzione casuale rispetta esattamente il numero di termini, i prodotti e i sotto-gruppi di ciascun nodo dell'albero, mantenendo invariate le posizioni dei sottonodi strutturati. Se `struttura_ast` è assente (librerie legacy o senza struttura ad albero), resta attivo il fallback su `genera_annidata` / `genera_espressione`.

L'albero può essere **asimmetrico**: ogni nodo `gruppo` porta i propri conteggi reali (`n_termini`, `n_prodotti`) e i propri `parametri`, indipendenti da quelli dei fratelli (es. sottonodo A = 6 termini, sottonodo B = 4 termini, sottonodo C annidato = 3). La generazione preserva il numero esatto di figli per ogni sottonodo e la posizione dei sottonodi strutturati; il mescolamento delle posizioni dei nodi avviene solo quando il gruppo non contiene sotto-gruppi, mentre i valori delle foglie possono essere mescolati secondo `applica_shuffle`.

`genera_espressione_da_struttura()` tratta lo schema come **di sola lettura**: opera su una copia locale profonda e usa esclusivamente nuovi oggetti `Fraction` per coefficienti e frazioni, quindi `struttura_ast` resta invariata dopo ogni generazione. Anche `EsecutoreLibrerieVlb` passa una `copy.deepcopy()` di `esercizio.dati` a ogni singola chiamata di `genera(dati)`, garantendo l'isolamento tra generazioni consecutive.

### 2.5 Modalità Append («Aggiungi a libreria esistente»)
Quando il pannello Librerie salva su un file `.vlib` già esistente:

* i nuovi blocchi `ESERCIZIO ... FINE ESERCIZIO` vengono inseriti **immediatamente prima dell'ultima riga `FINE LIBRERIA`** (`_inserisci_blocco_esercizio()` usa `rfind`). Il parser si ferma alla prima `FINE LIBRERIA`: un blocco aggiunto in coda al file verrebbe ignorato.
* I `METODI ESTERNI` richiesti dal nuovo esercizio (`DICHIARAZIONI_METODI_ESERCIZIO`) vengono unificati nell'intestazione iniziale **senza duplicati**: `_integra_metodi_esterni()` aggiunge solo le dichiarazioni assenti, subito dopo la riga `METODI ESTERNI` (o crea la sezione se manca).
* Nella modalità «Sovrascrivi intera libreria», se l'esercizio target esiste il suo blocco `ESERCIZIO ... FINE ESERCIZIO` viene sostituito; altrimenti il nuovo blocco viene inserito prima di `FINE LIBRERIA`.

### 2.6 Modalità di svolgimento (`modalita` nei `DATI`)
La chiave `modalita` del blocco `DATI` determina lo svolgimento salvato con l'esercizio. È **ereditata dal pannello Soluzioni attivo** nello Studio (`PannelloSoluzioniWidget.modalita_attiva()`, valori `PannelloSoluzioniWidget.MODALITA_ALGORITMI`). I valori ufficiali sono:

| `modalita` | Solutore (`metodi/svolgimento.py`) | Significato |
| :--- | :--- | :--- |
| `passo` | `svolgimento_passo_passo` | Singola operazione atomica. |
| `livelli` | `svolgimento_per_priorita` | PRIORITÀ ALGEBRICA: operazioni di pari precedenza. |
| `gerarchico_ast` | `svolgimento_gerarchico_ast` | PROFONDITÀ AST: sotto-espressioni risolte bottom-up, poi priorità algebrica. |

Il codice generato usa `solutore_svolgimento(modalita)`; in assenza della chiave il default è `livelli`. La modalità legacy `totale` (solo risultato finale) resta gestita dal codice generato per retro-compatibilità.

---

## 3. Contratto della Funzione `def genera(dati)`

La funzione `genera(dati)` riceve il dizionario `dati` definito nel blocco `DATI` e **DEVE restituire** un oggetto esercizio contenente i seguenti campi minimi:

```python
def genera(dati):
    # Esempio di utilizzo dei metodi esterni importati
    return crea_esercizio(
        dati["annidata"],
        dati["modalita"],
        tipo_numero=dati["tipo_numero"],
        mescola=dati["mescola"],
        max_den=dati["max_den"],
    )
```

L'oggetto restituito da `crea_esercizio` (o un dizionario formattato) deve comprendere:
- `testo`: Il testo dell'esercizio (in LaTeX o MathML/HTML per lo studente).
- `soluzione`: Lo svolgimento passo-passo o la trama di soluzione per il docente.
- `risultato`: Il risultato finale verificabile.

---

## 4. Regole per le AI durante la creazione/modifica di file `.vlib`

1. **Non inventare sintassi non riconosciute dal parser**: Attenersi rigorosamente ai tag identificatori (`LIBRERIA`, `METODI ESTERNI`, `FINE METODI ESTERNI`, `ESERCIZIO`, `DATI`, `FINE DATI`, `CODICE`, `FINE CODICE`, `FINE LIBRERIA`).
2. **Preservare l'indentazione Python**: Il blocco tra `CODICE` e `FINE CODICE` viene estratto e compilato da Python. L'indentazione (4 spazi per livello) deve essere sintatticamente valida.
3. **Validazione automatica**: Dopo ogni creazione o modifica di un file `.vlib`, l'AI deve eseguire il comando di check per accertarsi che il parser carichi la libreria senza syntax error:
   ```bash
   python verifichissimo.py --check
   ```

---

## 5. Nota di allineamento (2026-12-06)

La finestra modale di anteprima (`ui/dialogo_anteprima.py`) è un livello di sola interfaccia: non introduce nuove direttive, non modifica la grammatica `.vlib` e non altera il contratto di `def genera(dati)`. Gli esercizi mostrati nell'anteprima vengono eseguiti con lo stesso `EsecutoreLibrerieVlb` descritto in questo documento.

### 5.1 Opzioni di impaginazione e intestazione (solo resa HTML)

Le opzioni sono applicate esclusivamente all'HTML già generato da `Impaginazione/opzioni_anteprima.py`, mai al codice delle librerie o ai loro `DATI`:

| Opzione | Valori | Effetto |
| :--- | :--- | :--- |
| Tipo impaginazione | `normale`, `centrata`, `ottimizzata` | «Ottimizzata» usa due colonne solo se ogni esercizio sta entro mezza pagina; altrimenti fallback automatico a una colonna. Nelle batterie il selettore è nascosto e vale sempre `normale`. |
| Formato pagina | `A4`, `A3`, `Letter`, `Legal` | Dimensione della pagina per anteprima e stampa PDF. |
| Dimensione font | 8-72 | Dimensione del testo dell'esercizio. |
| Tipo font | Segoe UI, Arial, Times New Roman, Calibri | Famiglia tipografica del testo. |
| Mescola esercizi | sì/no | Ordine casuale delle posizioni nella verifica (non nelle batterie). |
| Intestazione verifica | `Verifica N. n` oppure nome alunno | Il numero compare in modalità numerazione; con classe e assegnazione «per nome» compare l'alunno. Nessun titolo generico. |
| Numerazione esercizi | `1)`, `2)`, ... | Il numero resta sulla stessa riga del quesito (`white-space: nowrap`). |
| Riga esercizio | Flexbox | Numero, espressione e punteggio sulla stessa riga (`align-items: baseline`); i `<p>` interni al testo diventano inline. |
| Auto-fit font | nessuno | Il font è esclusivamente quello scelto dall'utente (8-72): non viene mai ridotto automaticamente. In «Ottimizzata» lo script decide solo 2 colonne / 1 colonna in base alla larghezza minima degli esercizi. |
| Riempimento pagina | automatico | Le verifiche brevi condividono il foglio (spaziatura minima tra verifiche); una verifica che non entra viene spostata intera. Solo se una verifica supera da sola una pagina intera i suoi esercizi scorrono sulle pagine successive sempre interi, mai spezzati, e la verifica dopo riparte da una pagina nuova. |
| Fedeltà anteprima/PDF | stesso CSS | Anteprima e stampa condividono `_inizio_html`, la spaziatura `margin-bottom: 12px`, il font scelto nella UI e la riga Flexbox `.es-riga`/`.quesito-row`; l'anteprima è generata da `_costruisci_html_unico_pdf()` come il PDF. |
| Foglio di anteprima | A4/A3/Letter/Legal | Fogli bianchi centrati su sfondo grigio `#e5e7eb`, con ombra reale e proporzioni del formato; ogni foglio è separato dal successivo. |
| Anteprima | tutte le verifiche | La finestra mostra l'intero documento generato, una scheda per verifica, non solo la prima. |
| Svolgimenti | «SVOLGIMENTI E SOLUZIONI» | Sempre su riga/sezione dedicata, separata dagli esercizi. |
| Salvataggio | in-memory → Output | L'anteprima si genera interamente in memoria (nessun file in `Output/`). I file PDF/HTML vengono scritti solo al clic su «CONFERMA E GENERA PDF FINALE». |
| Segnali reattivi | PySide6 | `textChanged`, `valueChanged`, `currentIndexChanged`, `stateChanged` di tutti i controlli e dei selettori nominativi (`sorgente`, `classe`, `assegnazione`) rigenerano l'anteprima con debounce di 120 ms. |
| Batterie: soluzioni | nuova pagina | La sezione «SVOLGIMENTI E SOLUZIONI» delle batterie inizia su una pagina dedicata (`page-break-before: always`), separata dagli esercizi. |

---

## 6. Modelli dati dei motori e conversioni (2026-12-07)

Ogni componente usa esclusivamente il proprio modello dati; le strutture non si scambiano mai direttamente.

- `metodi/`: usa ESCLUSIVAMENTE vettori di dizionari `[{"tipo": "numero", ...}]` per la resa didattica e i passaggi intermedi. È il modello usato dalle funzioni dichiarabili in `METODI ESTERNI`.
- `Motore/`: usa ESCLUSIVAMENTE nodi AST simbolici Python (`Numero`, `Operazione`, `Gruppo`, `Variabile`) per la risoluzione e l'interfaccia con SymPy.
- `Frazioni/`: usa ESCLUSIVAMENTE oggetti algebrici (`Polinomio`, `FrazioneAlgebrica`) per scomposizioni e studio dei segni.

**Regola tassativa di traduzione:** è vietato passare direttamente la struttura dati di un modulo a un altro senza una funzione di conversione esplicita (`da_dizionario_a_nodo()`, `da_nodo_a_polinomio()`, `da_dizionario_a_sympy()`). Quando in futuro si aggiungeranno le equazioni, vale lo stesso principio: un nuovo modello dati entra solo con le proprie funzioni di conversione.

Riferimento completo: `docs_ai/CONTRATTO_ARCHITETTURA.md` §6.
