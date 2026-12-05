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

La nomenclatura ufficiale definitiva dei tre ambiti è la seguente. Il termine **«livello»**, usato da solo, è ambiguo e non va più impiegato.

| Ambito | Concetto Univoco | Nome nel Codice / Direttiva | Descrizione |
| :--- | :--- | :--- | :--- |
| **1. Difficoltà Esercizio** | **DIFFICOLTA** | Direttiva `DIFFICOLTA Base`, `DIFFICOLTA 1`, `DIFFICOLTA 2` nei `.vlib`; campo `difficolta` in `modelli.py` e `services/livelli.py` | Metadato per docenti e compositore. Non influisce sul calcolo. |
| **2. Priorità Operazioni** | **PRIORITÀ ALGEBRICA** | Funzione `svolgimento_per_priorita(v)` in `metodi/svolgimento.py` | Semplificazione algebrica a blocchi di pari precedenza matematica. |
| **3. Albero Lavagna GUI** | **PROFONDITÀ AST** | Proprietà `NodoTermine.profondita` e `profondita_riga` in `studio_espressioni.py` | Gerarchia di annidamento delle righe nella lavagna interattiva. |

**Regola tassativa:** È tassativamente vietato usare il termine ambiguo 'livello' senza qualificarlo o usare i vecchi nomi deprecati.

Gli alias storici (`livello`, `svolgimento_stesso_livello`) restano esclusivamente per retro-compatibilità e non vanno usati in codice nuovo.

Nota di verifica: `NodoTermine.profondita` è il simbolo effettivo; la profondità di riga è il parametro `profondita` della lavagna in `generatore grafico librerie.py`, mentre `studio_espressioni.py` riesporta `NodoTermine`.
