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
- `ui/dialogo_anteprima.py` (finestra modale di anteprima e parametri)
- `Impaginazione/opzioni_anteprima.py` (sola resa HTML: colonne, centratura, intestazioni)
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
| **3. Albero Lavagna GUI** | **PROFONDITÀ AST** | Proprietà `NodoTermine.profondita`, `profondita_riga` in `studio_espressioni.py` e funzione `risolvi_albero_gerarchico()` in `risolutore_gerarchico_ast.py` | Gerarchia di annidamento delle righe nella lavagna interattiva, risolta bottom-up. |

**Regola tassativa:** È tassativamente vietato usare il termine ambiguo 'livello' senza qualificarlo o usare i vecchi nomi deprecati.

Gli alias storici (`livello`, `svolgimento_stesso_livello`) restano esclusivamente per retro-compatibilità e non vanno usati in codice nuovo.

Nota di verifica: `NodoTermine.profondita` è il simbolo effettivo; la profondità di riga è il parametro `profondita` della lavagna in `generatore grafico librerie.py`, mentre `studio_espressioni.py` riesporta `NodoTermine`.

Nota di conservazione: l'espansione di un operando/fattore non riscrive mai la riga genitore. La sub-espressione vive in una sotto-riga (`NodoTermine.espansione`) i cui figli ricevono `genitore` e `profondita` aggiornati, mentre `NodoTermine.figli` espone dinamicamente l'unione di `espansione` e `fattori`.

---

## 6. REGOLE SUI MODELLI DATI MATEMATICI ED ISOLAMENTO COMPONENTI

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
   - `editor_grafico_parametrico/`: modulo CAD 2D autonomo ed ESCLUSO dal merge. Vietato importarlo nel core.

5. MODALITÀ DI SVOLGIMENTO NEI FILE .VLIB:
   - `modalita = "passo"`: invoca `svolgimento_passo_passo` (singola operazione atomica).
   - `modalita = "livelli"`: invoca `svolgimento_per_priorita` (operazioni di pari precedenza).
   - `modalita = "gerarchico_ast"`: invoca `svolgimento_gerarchico_ast` (sotto-espressioni risolte bottom-up, poi priorità algebrica).
   - Vietato confondere la stringa `modalita = "livelli"` con la difficoltà dell'esercizio o con l'AST.

---

## 7. FLUSSO GERARCHICO STUDIO -> `.vlib` -> ESECUTORE (AGGIORNAMENTO 2026-12-06)

Il flusso end-to-end per la composizione, il salvataggio e la generazione casuale di espressioni ad albero gerarchico con parametri e conteggi asimmetrici per nodo segue questa catena:

1. **Composizione su Lavagna (`generatore grafico librerie.py` / `studio_espressioni.py`)**:
   - L'utente compone un albero di `NodoTermine` in `StudioEspressioniWidget` (`PROFONDITÀ AST`).
   - `_ridisegna_lavagna()` e `_apri_sezione_salvataggio()` sincronizzano sempre il riferimento della radice sul pannello VLIB mediante `pannello_librerie.set_studio_radice(self.radice)`.
2. **Serializzazione Ricorsiva `.vlib` (`serializza_struttura_ast` & `_blocco_esercizio_vlib`)**:
   - `serializza_struttura_ast(radice)` converte ricorsivamente ogni nodo `NodoTermine` (`espansione`, `fattori`, `nodo_base`, `parametri`, `racchiudi_parentesi`) in uno schema AST Python (`struttura_ast`) senza perdere i conteggi reali di ciascun sottonodo (es. 6 termini nel sottonodo A, 4 nel sottonodo B).
   - `_aggiungi_in_memoria()` e `_blocco_esercizio_vlib()` salvano `DIFFICOLTA ...` e scrivono `struttura_ast` nel blocco `DATI` insieme al blocco `CODICE` che delega a `genera_espressione_da_struttura`, includendo `METODO genera_espressione_da_struttura DA metodi.generazione` nei `METODI ESTERNI`.
3. **Parsing ed Esecuzione Isolata (`Configurazione/librerie_vlib.py`)**:
   - `analizza_testo()` supporta nei blocchi `DATI` anche strutture Python annidate su più righe bilanciando `(`, `[`, `{` fuori dalle stringhe, oltre al formato compatto su singola riga.
   - `EsecutoreLibrerieVlb.funzione()` fornisce una `copy.deepcopy()` di `esercizio.dati` a ogni singola invocazione di `genera(dati)`, prevenendo mutazioni tra generazioni consecutive.
4. **Generazione Ricorsiva Esatta (`metodi/generazione.py::genera_espressione_da_struttura`)**:
   - Costruisce il vettore AST rispettando ricorsivamente ogni sottonodo, i prodotti e i fattori espansi definiti in `struttura_ast`, mantenendo invariate le posizioni dei sottonodi strutturati e garantendo l'uguaglianza esatta (`Fraction`) tra la somma generata e l'obiettivo.
   - Le interfacce storiche (`genera_espressione`, `genera_annidata`, `crea_esercizio`, `genera_livello_da_obiettivo`) restano invariate per compatibilità con le librerie precedenti.

---

## 8. STRUTTURA GUI DI `StudioEspressioniWidget` / `PannelloLibrerieVlibWidget` (AGGIORNAMENTO 2026-12-06)

### A. Layout orizzontale compatto
`PannelloLibrerieVlibWidget._costruisci_gui()` organizza il pannello in **3 righe di parametri** (`QHBoxLayout`) + **2 righe di pulsanti d'azione**:

1. **Riga parametri 1** - metadati esercizio: `edit_nome_es` (Nome esercizio), `edit_desc_es` (Descrizione esercizio), `combo_difficolta_es` (Difficoltà).
2. **Riga parametri 2** - destinazione: `combo_azione` (Nuova libreria / Aggiungi a libreria esistente / Sovrascrivi intera libreria), `combo_lib_esistente` (Libreria esistente).
3. **Riga parametri 3** - nuova libreria e bersaglio: `edit_nuova_lib_id` (ID nuova libreria), `edit_nuova_lib_nome` (Nome nuova libreria), `edit_es_target` (Esercizio target).
4. **Riga azioni 1** - memoria: «Metti esercizio in memoria» (`btn_aggiungi_memoria`), «Rimuovi selezionato» (`btn_rimuovi_memoria`).
5. **Riga azioni 2** - salvataggio: «Salva Nuova Libreria» (`btn_salva_nuova`), «Aggiungi a Libreria» (`btn_aggiungi_esistente`), «Sovrascrivi Libreria» (`btn_sovrascrivi`). Ogni pulsante imposta `combo_azione` e salva subito tramite `_salva_azione(indice)`.

### B. Controlli rimossi e deprecati
Rimossi dal pannello Librerie & Salvataggio perché ridondanti o sostituiti:

| Controllo rimosso | Sostituzione / stato attuale |
| :--- | :--- |
| `spin_termini`, `spin_prodotti` | Conteggi derivati dalla struttura reale della lavagna (`struttura_ast`, `_conta_termini_nodo()`, `_conta_prodotti_nodo()`). |
| `spin_max_den` | `PannelloLibrerieVlibWidget.MAX_DEN_PREDEFINITO = 40`. |
| `check_annidata`, `check_mescola` | Forzati a `True` nel salvataggio VLIB. |
| `btn_sfoglia_lib` | Rimosso: la libreria si sceglie da `combo_lib_esistente`. |
| `combo_modalita_sol` | Rimosso dal pannello: la modalità arriva dal pannello Soluzioni. Resta solo come property di compatibilità `PannelloLibrerieVlibWidget.combo_modalita_sol`, che inoltra a `PannelloSoluzioniWidget.combo_algoritmo`; `_combo_modalita_compat` è nascosto. |

Nota: `spin_termini`, `spin_prodotti` e `spin_max_den` sopravvivono esclusivamente in `DialogoOpzioniTermine` per la singola espansione di un termine, non nel pannello Librerie.

### C. Abilitazione dinamica dei campi
`_aggiorna_stato_controlli()` abilita/disabilita i campi in base a `combo_azione`:

| Destinazione | ID Nuova Lib | Nome Nuova Lib | Libreria esistente | Esercizio Target |
| :--- | :---: | :---: | :---: | :---: |
| Nuova libreria | ON | ON | OFF | OFF |
| Aggiungi a libreria esistente | OFF | OFF | ON | OFF |
| Sovrascrivi intera libreria | OFF | OFF | ON | ON |

Quando la destinazione non è «Nuova libreria», `_popola_esercizi_da_libreria()` aggiorna il completamento automatico dei nomi esercizio usato da `edit_es_target`.

---

## 9. FINESTRA MODALE DI ANTEPRIMA E SIDEBAR PARAMETRI (AGGIORNAMENTO 2026-12-06)

Le tre pagine principali delegano la configurazione a un'unica finestra modale: `ui/dialogo_anteprima.py::DialogoAnteprima`. La classe è condivisa da «Genera verifiche», «Verifiche per livelli» e «Raccolte Esercizi PDF»; i motori di calcolo e di impaginazione non vengono modificati.

### A. Struttura a due colonne

| Zona | Contenuto | Quota |
| :--- | :--- | :--- |
| Colonna sinistra | `QWebEngineView` con l'output reale del motore, pagina A4/A3 portrait | 65-70% |
| Colonna destra | `QScrollArea` con la sidebar dei parametri | 30-35% |
| Riga finale | `[ ✕ Annulla ]` e `[ 🖨️ CONFERMA E GENERA PDF FINALE ]` | intera larghezza |

La finestra è modale (`QDialog.exec()`), dimensionata all'**85%** dello schermo disponibile (`QApplication.primaryScreen().availableGeometry()`), con minimi ridotti per i monitor piccoli. La sidebar destra è sempre dentro una `QScrollArea`; la barra azioni è un widget dedicato in fondo al layout radice, quindi resta visibile anche quando la finestra viene rimpicciolita. L'anteprima viene ricostruita con un debounce di **120 ms** quando cambia un parametro.

**Regola di salvataggio v3**: durante l'apertura della modale e l'anteprima **nessun file viene scritto nella cartella `Output/`**. L'HTML di anteprima è generato interamente in memoria. Il salvataggio reale dei PDF/HTML in `Output/` avviene esclusivamente quando l'utente clicca su `[ 🖨️ CONFERMA E GENERA PDF FINALE ]`. Durante la stampa la modale viene nascosta per non bloccare i dialoghi del motore e viene riaperta solo in caso di errore.

### A1. Anteprima completa e reattiva delle verifiche

- **Tutte le verifiche**: `GenerateTab._anteprima_modale_html()` e `LevelsTab._anteprima_modale_html()` generano l'intero elenco di assegnazioni e passano a `genera_anteprima_verifiche_modale()`: ogni verifica è una `<section class="scheda-verifica">` con la propria intestazione e interruzione di pagina, non solo la prima.
- **Segnali reattivi**: `DialogoAnteprima` collega `textChanged`, `valueChanged`, `currentIndexChanged` e `stateChanged` di tutti i controlli (Nome file, N. verifiche, N. semplificate, font, formato, tipo font, Mescola, radio di impaginazione) e i tre selettori dei nominativi (`sorgente`, `classe`, `assegnazione`). Ogni cambio emette `anteprimaRichiesta` e rigenera l'anteprima in meno di 120 ms.
- **Titoli**: `titolo_anteprima()` produce `Verifica N. n` in modalità numerazione e il nome dell'alunno quando la classe è selezionata con assegnazione «per nome».

### B. Controlli spostati dalle pagine principali

| Sezione della sidebar | Controlli | Visibile per |
| :--- | :--- | :--- |
| Identificazione e quantità | `Nome file PDF`; riga affiancata `N. verifiche` + `N. semplificate`; conteggio automatico dalla classe | Verifiche (per le batterie resta il solo Nome file) |
| Tipografia e formato | Riga affiancata `Dimensione font` + `Formato pagina` (A4/A3/Letter/Legal); `Tipo font`; `Mescola esercizi` | Verifiche e batterie (Mescola solo verifiche) |
| Tipo impaginazione | `Normale`, `Centrata`, `Ottimizzata (2 colonne affiancate)` | Tutte |
| Alunni e classe | `NamesSelector` / `NamesSelectorGenera`: Nominativi, Classe, Assegnazione | Solo verifiche |

Ogni campo ha l'**etichetta sopra** l'input (`_campo()`), così le righe affiancate non allungano verticalmente la sidebar. In modalità batterie il primo controllo è direttamente `Nome file PDF`, senza pulsanti o input ambigui sopra di esso.

Le pagine principali conservano esclusivamente elenco, composizione e pulsante blu «Genera verifica» / «Genera esercizi» / «Genera verifiche»: il pulsante apre la modale e non genera più direttamente.

### C. Collegamento ai motori esistenti

- `Impaginazione/layout_anteprima.py::genera_anteprima_verifiche_modale()` riusa `_inizio_html`, `_riga_esercizio` e `_divis` di `core/motore_verifica.py`; non ridefinisce il calcolo. `genera_anteprima_verifica_modale()` resta come delega alla versione singola.
- `Impaginazione/opzioni_anteprima.py::applica_opzioni_output()` è una trasformazione pura dell'HTML già generato: CSS, intestazioni, numerazione non spezzabile, raggruppamento in griglia e script di adattamento. Non tocca mai le funzioni di generazione.
- `Impaginazione/generatore_pdf.py` accetta un hook opzionale `trasformazione_html` in `genera_pdf_verifiche()` e `salva_html_verifiche()`; senza hook il comportamento storico è invariato.
- `_costruisci_html_unico_pdf()` usa lo **stesso foglio di stile** dell'anteprima (`core.motore_verifica._inizio_html`) più le sole regole `@page` e di interruzione pagina. Ogni verifica è una `<section class='scheda-verifica'>` con `break-inside: avoid`: più verifiche brevi condividono la pagina (riempimento dinamico da `analizza_spazio()`), ma nessuna viene mai spezzata a metà.
- `services/esercizi.py` accetta `tipo_impaginazione` e `font_family` in `genera_html_raccolta()`, `genera_pdf_raccolta()`, `prepara_raccolta()` e `genera_raccolta_pdf()`; il default `None`/`normale` mantiene l'output storico.

### D. Regole di intestazione e impaginazione dell'anteprima

- **Anteprima integrale multi-verifica**: la colonna sinistra mostra TUTTE le verifiche generate, una scheda A4/A3 per verifica, con tutti gli esercizi (non solo il primo).
- **Titolo**: nessun titolo fittizio («VERIFICA DI MATEMATICA»). In modalità numerazione compare `Verifica N. 1` (poi `N. 2`, ecc.); con classe e assegnazione «per nome» compare il nome dell'alunno.
- **Numerazione**: il prefisso `1)`, `2)` viene racchiuso in `<span class="numero-esercizio">` con `white-space: nowrap` e `&nbsp;`, così non va mai a capo da solo.
- **Riga esercizio unica (Flexbox)**: `.es-riga` è `display:flex; justify-content:space-between; align-items:baseline; width:100%`; i paragrafi interni al testo (`<p>` prodotti dalle librerie) diventano `display:inline`, così numero, espressione e punteggio restano sulla stessa riga.
- **Centrata**: intestazione, sezioni e formule ricevono `text-align:center !important; margin-left:auto !important; margin-right:auto !important` (`.foglio-a4`, `.pagi`, `h1`, `h2`, `.es-testo`, `.testo-esercizio`, `.esercizi-anteprima`).
- **Foglio A4 realistico**: l'anteprima mostra fogli bianchi `.foglio-a4` (210×297 mm, padding 15mm 20mm, ombra `0 4px 15px rgba(0,0,0,0.18)`) centrati su sfondo grigio `#e5e7eb`, con `page-break-after: always`; per A3/Letter/Legal le dimensioni seguono il formato scelto. La classe `.quesito-row` applica la riga Flexbox `justify-content: space-between; align-items: baseline`.
- **Auto-fit font**: lo script `opzioni-adattamento` riduce progressivamente il font (fino a 10px nell'anteprima) di ogni blocco che eccede la larghezza utile. In «Ottimizzata» usa una griglia a 2 colonne solo se la larghezza minima (`min-content`) di ogni esercizio sta in mezza pagina; altrimenti passa a una colonna e applica lo stesso auto-fit.
- **Font scelto dall'utente**: `_costruisci_html_unico_pdf()` applica direttamente `configurazione.font_size` (`body { font-size: Xpx; }`); nessun valore cablato a 16/20px. `_font_size_per_occupazione()` riduce il font solo se il contenuto non entra (proporzionale all'occupazione, minimo 11px) e non lo aumenta mai oltre la scelta dell'utente. La stima di `analizza_spazio()` parte dalla dimensione della UI e non aggiunge 40px fissi per esercizio.
- **Riempimento dinamico**: `verifiche_per_pagina` è calcolato da `analizza_spazio()` (non è più fissato a 1). Le verifiche brevi vengono raggruppate sullo stesso foglio fino a riempirlo; una verifica lunga occupa da sola la pagina. `data-altezza-massima` di ogni scheda è `altezza utile / verifiche_per_pagina`, e lo script riduce il font per farla rientrare: nessuna verifica viene mai spezzata o tagliata tra due pagine.
- **Single source of truth**: `genera_anteprima_verifiche_modale()` è un wrapper trasparente che invoca `_costruisci_html_unico_pdf()` e aggiunge solo CSS da schermo (fogli A4). Anteprima e PDF condividono quindi `_inizio_html` di `core.motore_verifica`, la spaziatura `margin-bottom: 12px` (`.es-riga-testo`, `.esercizio-anteprima`), lo stesso `font_size` della UI, lo stesso raggruppamento per pagina e la riga Flexbox `.es-riga`/`.quesito-row`. `STILE_BASE_HTML` è stato rimosso e `_intestazione_html()` delega al CSS del core.
- **Svolgimenti**: «SVOLGIMENTI E SOLUZIONI» è un blocco `h1` su riga dedicata; la sezione soluzioni delle batterie ha `page-break-before: always`, margine superiore e bordo di separazione dagli esercizi.
- **Batterie**: il selettore di impaginazione è nascosto e la modalità è sempre «Normale»; lo spazio verticale tra esercizi scende a `0.3em` e la risposta a `1em`.
- **Formati pagina**: A4, A3, Letter, Legal, sia per le verifiche sia per le batterie.
