# CONTRATTO DI ARCHITETTURA E REGOLE DI IMMUTABILITÀ
**Progetto Verifichissimo - Guida per Assistenti AI (Copilot, OpenCode, Cursor, Gemini)**

---

## 1. Principi Fondamentali di Architettura

Il progetto segue una **Architettura a Strati Separati (Layered Architecture)**. 

### La Regola d'Oro:
> **La UI importa il Core, ma il Core non conosce la UI e non deve MAI essere modificato per esigenze visive.**

```
+-------------------------------------------------------+
|                     INTERFACCIA (ui/)                 |
|  PySide6, MainWindow, LavagnaAlberoWidget, QSS        |
+-------------------------------------------------------+
                           |  (importa & invoca)
                           v
+-------------------------------------------------------+
|                    MOTORE CORE (core/)                 |
|  metodi.py, NodoTermine, Motore Verifica, .vlib       |
+-------------------------------------------------------+
```

---

## 2. Classificazione dei Moduli

### A. MODULI IMMUTABILI (DIVIETO DI MODIFICA GRAFICA)
I seguenti moduli costituiscono la logica algebrica e di calcolo condivisa da tutte le librerie `.vlib` e dalla generazione di verifiche PDF:
- `core/metodi.py` (o `Configurazione/metodi.py`)
- `NodoTermine` (modello matematico AST)
- `ricostruisci_espressione_completa()`
- `genera_livello_da_obiettivo()`
- `core/motore_esercizi.py` / `core/motore_verifica.py`

**Regola**: Nessuna modifica richiesta per bug grafici, layout, pulsanti o clic della UI può toccare questi file.

### B. MODULI UI E VISTE (AMBITO MODIFICABILE PER LA GRAFICA)
I seguenti moduli gestiscono l'interazione visiva, la resa grafica dei token e i layout:
- `ui/main_window.py` / `ui/exercises_tab.py`
- `generatore grafico librerie.py` / `studio_espressioni.py`
- `ui/styles/stile_moderno.qss`

---

## 3. Direttive Operative per l'AI

Quando un utente chiede un intervento nel codice:

1. **Separazione delle Responsabilità**:
   - Se il problema è visivo (es. layout, spaziatura, token, risposte al clic), intervieni **esclusivamente** sui gestori di eventi della UI.
   - Non modificare il modello matematico dei dati per risolvere un problema di visualizzazione.

2. **Principio di Immutabilità dei Dati (Deep Copy)**:
   - Prima di trasformare un'espressione algebrica in seguito a un'interazione utente, crea sempre una copia profonda immutabile dell'albero (`copy.deepcopy()`).
   - Non mutare mai in-loco la struttura del livello precedente.

3. **Verifica Obbligatoria**:
   - Dopo ogni modifica, esegui sempre il comando di collaudo:
     `python verifichissimo.py --check`

---

## 4. Stato della Migrazione dei Motori (COMPLETATO)

- **Migrazione in `core/` COMPLETATA**: `motore_esercizi.py` e `motore_verifica.py` risiedono in `core/` e sono importati come `core.motore_esercizi` / `core.motore_verifica` dalla UI e dai servizi.
- **Collaudo superato**: `python verifichissimo.py --check` → **0 errori** (dipendenze OK, tutti i moduli caricati, nessun avviso).
- **Radice immutabile**: la cartella `metodi/`, `studio_espressioni.py` e `generatore grafico librerie.py` restano nella radice del progetto; non vanno spostati né rinominati.

---

## 5. DISAMBIGUAZIONE TASSATIVA DEL TERMINE 'LIVELLO'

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
