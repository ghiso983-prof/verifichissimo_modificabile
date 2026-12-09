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
- `metodi/algebra.py`: algebra letterale multi-lettera (`MonomioAlgebrico`, `PolinomioAlgebrico`, `EspressioneAlgebrica`) con termini non combinati automaticamente per conservare i passaggi didattici; `passo_somma_algebrica`/`passo_espressione_algebrica`/`svolgimento_algebrico` fondono i monomi simili uno alla volta o per livello e `genera_prima_espressione_algebrica` produce N blocchi polinomiali di cui V visibili, con gli N−V transienti a somma zero. Il nodo `monomio` accetta `parti` opzionale (es. `{"x": 2, "y": 1}`); `variabile`/`grado` restano alias della prima lettera per retrocompatibilità.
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

### D. Selettore contestuale degli algoritmi di generazione (AGGIORNAMENTO 2026-12-07)

Il clic su una pillola/nodo della lavagna apre `DialogoOpzioniTermine`. Il dialogo espone in alto un selettore «Algoritmo» filtrato per tipo di numero e, sotto, la pagina dei parametri dell'algoritmo scelto.

- **Registro estensibile** in `generatore grafico librerie.py`: `ALGORITMI_GENERAZIONE` è una tupla di `SpecificaAlgoritmo`; ogni specifica dichiara `id`, `nome`, `tipi_numero`, `tipi_menu`, i `ParametroAlgoritmo` (tipo `int`/`bool`, range, default, visibilità per tipo) e le funzioni `genera`/`anteprima`.
- **Aggiungere un algoritmo** richiede solo una funzione generatrice e una voce nel registro: il dialogo costruisce da solo combo, pagine `QStackedWidget` e controlli Qt.
- **Algoritmi attuali**:
  - `interi`: «Somma e prodotti» (algoritmo unico storico) + «Divisione».
  - `frazioni`: «Somma», «Moltiplicazione» (prodotto fattorizzato) + «Divisione».
- **Generatori core** in `metodi/generazione.py`: `genera_somma_da_obiettivo`, `genera_prodotto_da_obiettivo`, `genera_divisione_interi`, `genera_divisione_frazioni`.
- **Somma di frazioni**: i denominatori usano solo i fattori primi del denominatore del numero cliccato (es. da `1/10` solo 2 e 5, fino a `max_den`). `denominatori_ammessi(max_den, primi_consentiti)` la implementa senza alterare la regola storica quando `primi_consentiti=None`.
- **Moltiplicazione di frazioni**: numero e denominatore vengono scomposti in primi e distribuiti tra i fattori; il fattore `1` compare solo quando i primi sono esauriti.
- **Divisione frazioni**: stessa distribuzione della moltiplicazione per ottenere `A` e `B` con `A·B = obiettivo`; l'espressione mostrata è `A ÷ (1/B)`. I numeratori prima dell'inversione restano entro `max_num` ed entro due fattori primi distinti.
- **Nodo `divisione`**: aggiunto al modello `metodi` (`metodi.calcoli.divisione`), con priorità pari al prodotto ma ordine obbligatorio dividendo → divisore nello svolgimento. Dividendo e divisore sono operandi cliccabili della lavagna (`NodoTermine.assicura_operandi`); un operando espanso viene sempre ricomposto dentro un gruppo e il divisore è sempre parentesizzato.
- **Parentesi negative**: il parametro «Parentesi con segno meno» genera il contenuto per `-obiettivo` e avvolge l'espansione in un gruppo con `segno=-1` (`parametri["segno_gruppo"]`). La distribuzione del meno è lasciata ai passaggi del solutore (`_distribuisci_negazioni_priorita`).
- **Potenze e segni espliciti**: il modello `metodi` ha i nodi `potenza(base, esponente)` e `segnato(segno, elemento)`. `(-3)^2 = 9` e `-3^2 = -9` restano distinti: nel primo caso il segno sta nella base, nel secondo fuori. La potenza ha priorità più alta di prodotto/divisione. I generatori `genera_potenza_interi`/`genera_potenza_frazioni` producono una potenza più l'eventuale termine di compensazione (mai nullo) per conservare il valore del nodo; gli esponenti sono interi, negativi ammessi solo per le frazioni, e con esponente negativo la regola dei primi del seed si applica al numeratore della base.
- **Pillola numerica unica nella lavagna**: ogni numero è reso da `_PillolaNumeroItem` con un solo riquadro e il testo completo dei segni annidati (es. `−(−3)`, `(−3)^2`, `−3^2`). I token di riga sono `_TokenRiga` con `tipo`, `testo` e nodo associato.
- **Scheda «Algebra»** (AGGIORNAMENTO 2026-12-07): `AlgebraTab` in `generatore grafico librerie.py`, aperta dal pulsante «Algebra» sotto il selettore Tipo. Usa il modello separato `metodi.algebra.EspressioneAlgebrica` (N blocchi, V visibili, N−V transienti a somma zero) con i comandi «Genera algebra», «Passo», «Livello», «Risolvi». La lavagna numerica e `NodoTermine` restano invariati; la parte numerica dei coefficienti può essere intera o frazionaria e le lettere sono condivise con esponenti 0..`esponente_max` (0 = lettera omessa).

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
- `_costruisci_html_unico_pdf()` usa lo **stesso foglio di stile** dell'anteprima (`core.motore_verifica._inizio_html`) più le sole regole `@page` e di interruzione pagina. Ogni verifica è un blocco `.verifica`; lo script `paginazione-dom-reale` misura i blocchi reali e li distribuisce nelle pagine: le verifiche brevi **condividono la pagina**, una verifica che non entra viene spostata intera, e solo se supera da sola una pagina intera viene distribuita sulle pagine successive con gli esercizi **interi** (mai spezzati); dopo di essa la verifica seguente riparte da una pagina nuova.
- `services/esercizi.py` accetta `tipo_impaginazione` e `font_family` in `genera_html_raccolta()`, `genera_pdf_raccolta()`, `prepara_raccolta()` e `genera_raccolta_pdf()`; il default `None`/`normale` mantiene l'output storico.
- «Raccolte Esercizi PDF» riusa `AreaComposizioneVerifica` (stessa composizione visiva di «Genera verifiche»): ogni posizione contiene **un solo esercizio** (nessuna alternativa, nessun rilascio su scheda) e il controllo numerico della posizione è il **numero di ripetizioni** (`numero_estrazioni`) al posto del punteggio. La pipeline di stampa resta invariata: `SelezioneEsercizio` → `prepara_raccolta()` → `genera_raccolta_pdf()`.

### D. Regole di intestazione e impaginazione dell'anteprima

- **Anteprima integrale multi-verifica**: la colonna sinistra mostra TUTTE le verifiche generate, una scheda A4/A3 per verifica, con tutti gli esercizi (non solo il primo).
- **Titolo**: nessun titolo fittizio («VERIFICA DI MATEMATICA»). In modalità numerazione compare `Verifica N. 1` (poi `N. 2`, ecc.); con classe e assegnazione «per nome» compare il nome dell'alunno.
- **Numerazione**: il prefisso `1)`, `2)` viene racchiuso in `<span class="numero-esercizio">` con `white-space: nowrap` e `&nbsp;`, così non va mai a capo da solo.
- **Riga esercizio unica (Flexbox)**: `.es-riga` è `display:flex; justify-content:space-between; align-items:baseline; width:100%`; i paragrafi interni al testo (`<p>` prodotti dalle librerie) diventano `display:inline`, così numero, espressione e punteggio restano sulla stessa riga.
- **Centrata**: intestazione, sezioni e formule ricevono `text-align:center !important; margin-left:auto !important; margin-right:auto !important` (`.foglio-a4`, `.pagi`, `h1`, `h2`, `.es-testo`, `.testo-esercizio`, `.esercizi-anteprima`).
- **Foglio A4 realistico**: l'anteprima mostra fogli bianchi `.foglio-a4` (210×297 mm, padding 15mm 20mm, ombra `0 4px 15px rgba(0,0,0,0.18)`) centrati su sfondo grigio `#e5e7eb`, con `page-break-after: always`; per A3/Letter/Legal le dimensioni seguono il formato scelto. La classe `.quesito-row` applica la riga Flexbox `justify-content: space-between; align-items: baseline`.
- **Auto-fit font**: lo script `opzioni-adattamento` riduce progressivamente il font (fino a 10px nell'anteprima) di ogni blocco che eccede la larghezza utile. In «Ottimizzata» usa una griglia a 2 colonne solo se la larghezza minima (`min-content`) di ogni esercizio sta in mezza pagina; altrimenti passa a una colonna e applica lo stesso auto-fit.
- **Font scelto dall'utente**: `_costruisci_html_unico_pdf()` applica direttamente `configurazione.font_size` (`body { font-size: Xpx; }`); nessun valore cablato a 16/20px. `_font_size_per_occupazione()` riduce il font solo se il contenuto non entra (proporzionale all'occupazione, minimo 11px) e non lo aumenta mai oltre la scelta dell'utente. La stima di `analizza_spazio()` parte dalla dimensione della UI e non aggiunge 40px fissi per esercizio.
- **Paginazione con riempimento dinamico**: lo script `paginazione-dom-reale` di `_costruisci_html_unico_pdf()` misura l'altezza reale dei blocchi. Le verifiche brevi condividono la stessa pagina fino a riempirla (spaziatura `spaziatura_minima` tra una verifica e l'altra); una verifica che non entra nella pagina restante ma entra in una pagina vuota viene spostata **intera** alla pagina successiva. Eccezione: se una verifica supera da sola una pagina intera, i suoi esercizi scorrono sulle pagine successive sempre **interi** (mai spezzati), e la verifica dopo riparte da una pagina nuova. `analizza_spazio()` stima le altezze e `conferma_spazio()` mostra il warning «Verifiche fuori pagina» (Si/No): «No» interrompe e riporta alle opzioni, «Si» prosegue. Se un **singolo** esercizio è più alto di una pagina intera, `conferma_spazio()` mostra un errore con OK, non genera nulla e riporta all'anteprima.
- **Single source of truth**: `genera_anteprima_verifiche_modale()` è un wrapper trasparente che invoca `_costruisci_html_unico_pdf()` e aggiunge solo CSS da schermo (fogli A4). Anteprima e PDF condividono quindi `_inizio_html` di `core.motore_verifica`, la spaziatura `margin-bottom: 12px` (`.es-riga-testo`, `.esercizio-anteprima`), lo stesso `font_size` della UI, lo stesso raggruppamento per pagina e la riga Flexbox `.es-riga`/`.quesito-row`. `STILE_BASE_HTML` è stato rimosso e `_intestazione_html()` delega al CSS del core.
- **Svolgimenti**: «SVOLGIMENTI E SOLUZIONI» è un blocco `h1` su riga dedicata; la sezione soluzioni delle batterie ha `page-break-before: always`, margine superiore e bordo di separazione dagli esercizi.
- **Batterie**: il selettore di impaginazione è nascosto e la modalità è sempre «Normale»; lo spazio verticale tra esercizi scende a `0.3em` e la risposta a `1em`.
- **Formati pagina**: A4, A3, Letter, Legal, sia per le verifiche sia per le batterie.

---

## 10. COMPOSIZIONE DELLA VERIFICA: POSIZIONI E ALTERNATIVE (AGGIORNAMENTO 2026-12-07)

Questa sezione definisce la nomenclatura e il flusso di drag & drop della scheda **«Genera verifiche»**. Vale la regola d'oro del documento: si interviene solo sulla UI, mai sul motore di estrazione.

### A. Terminologia vincolante

| Concetto visivo | Nome ufficiale | Struttura dati / classe | Significato |
| :--- | :--- | :--- | :--- |
| Riquadro esterno | **POSIZIONE** | `ElementoComposizione` (`id_posizione`, `candidati`, `punteggio`); `GruppoPosizioneComposizione` | Slot logico della verifica. Corrisponde a un numero d'esercizio nella verifica generata. |
| Riquadro interno | **ALTERNATIVA** (o **VARIANTE**) | Voce di `ElementoComposizione.candidati`; `SchedaAlternativaComposizione` | Esercizio che il motore può estrarre al posto degli altri della stessa posizione. |
| Superficie completa | **AREA DI COMPOSIZIONE** | `AreaComposizioneVerifica` | Contenitore scorrevole con le posizioni impilate e la zona finale di rilascio. |
| Zona tratteggiata finale | **ZONA NUOVA POSIZIONE** | `ZonaNuovaPosizione` | Bersaglio che fonda una nuova posizione in fondo all'elenco. |

Regola: nei nomi nuovi non si usa «livello» da solo (ambiguo, cfr. §5). Si dice **posizione** per lo slot e **alternativa** per il singolo esercizio che vi appartiene.

### B. Regole del drag & drop

1. **Rilascio nel vuoto (in fondo all'elenco)** → nasce una **nuova POSIZIONE** con l'esercizio trascinato, in coda alle posizioni esistenti.
2. **Rilascio sopra una scheda o sul riquadro di una posizione** → l'esercizio diventa una **ALTERNATIVA** della stessa posizione.
3. **Massimo due schede affiancate per riga**: la griglia del gruppo ha due colonne. La terza alternativa va a capo nella riga sotto, ma resta figlia dello stesso `GruppoPosizioneComposizione`, quindi della stessa posizione logica.
4. **Trascinamento di una scheda già composta**: la scheda può essere spostata su un'altra posizione (diventa un'alternativa) o nel vuoto (fonda una nuova posizione in coda). Se la posizione di origine resta senza alternative viene rimossa e gli id vengono rinumerati dal compositore.
5. **Cestino della scheda**: elimina la singola alternativa; se era l'ultima, elimina la posizione.

Il payload del trascinamento è `DatiTrascinamentoEsercizio` con MIME `application/x-verifichissimo-esercizio-composizione`. Contiene solo dati serializzabili:

- `origine`: `catalogo` oppure `composizione`;
- `chiave_esercizio`: `InfoEsercizio.chiave_univoca`;
- `id_posizione` e `indice_alternativa`: presenti solo quando la scheda proviene dalla composizione.

Il catalogo della scheda (`GenerateTab._catalogo_esercizi`) risolve la chiave nell'oggetto `InfoEsercizio` reale: nessun oggetto Python viene serializzato nel MIME.

### C. File e classi coinvolti

| File | Contenuto |
| :--- | :--- |
| `ui/widgets.py` | `DatiTrascinamentoEsercizio`, `SchedaAlternativaComposizione`, `GruppoPosizioneComposizione`, `ZonaNuovaPosizione`, `AreaComposizioneVerifica`; `EsercizioRiga` è la sorgente del drag dal catalogo. |
| `ui/forms/SchedaAlternativaComposizione.ui` | Scheda: solo `QLabel#titolo` e `QToolButton#cestino`. |
| `ui/forms/GruppoPosizioneComposizione.ui` | Intestazione della posizione (titolo, conteggio alternative, punteggio, sposta su/giù) e griglia a due colonne. |
| `ui/forms/GenerateTab.ui` | La composizione è `AreaComposizioneVerifica` con l'etichetta esplicativa delle due regole di rilascio. |
| `ui/forms/EsercizioRiga.ui` | Riga del catalogo: pulsante anteprima, titolo dentro `QFrame#scheda_titolo`, pulsanti icona nuova posizione / alternativa. |
| `ui/main_window.py` (`GenerateTab`) | Unico controller: traduce i segnali dei widget in operazioni sul `CompositoreVerifiche` e gestisce anteprima breve/completa. |
| `ui/anteprima_hover.py` | `crea_anteprima()`, `posiziona_anteprima()` e `DialogoAnteprimaCompleta` (modale con titolo e svolgimento). |
| `Impaginazione/layout_anteprima.py` | `genera_anteprima_testo_esercizio()` (solo traccia) e `genera_anteprima_esercizio()` (anteprima completa). |
| `stile_moderno.qss` | Stili di posizione, alternativa, stato `dropAttivo`, card del catalogo e zona nuova posizione. |

### D. Limite invalicabile del motore

`Configurazione/compositore.py` resta invariato. `CompositoreVerifiche.pianifica_selezioni()` continua a scegliere casualmente una sola alternativa quando `ElementoComposizione.is_alternativa` è vero, oppure il primo candidato quando la posizione ne ha uno solo. La UI si limita a modificare `ElementoComposizione.candidati` e a chiamare i metodi esistenti `aggiungi_posizione()`, `rimuovi_posizione()` e `sposta_posizione()`.

### E. Anteprime, icone e uniformità delle card

La card del titolo nel catalogo sinistro (`QFrame#scheda_titolo` dentro `EsercizioRiga.ui`) condivide con `SchedaAlternativaComposizione` la stessa regola QSS di base: sfondo bianco, bordo arrotondato e accento laterale blu. Il titolo dell'esercizio è quindi incasellato esattamente come le alternative della composizione.

| Elemento | Comportamento |
| :--- | :--- |
| `QToolButton#anteprima` (catalogo) | Icona a occhio. **Solo** l'hover su questo pulsante mostra l'anteprima rapida; il clic apre quella completa. |
| Hover sulla scheda di composizione | Mostra l'anteprima rapida con la sola traccia. |
| Clic sulla scheda di composizione | Apre l'anteprima completa (titolo, traccia, svolgimento). |
| `QToolButton#piu` | Icona di schede impilate con «+»: aggiunge una **nuova POSIZIONE**. |
| `QToolButton#alternativa` | Icona a ramo con due schede e «+»: aggiunge un'**ALTERNATIVA** alla posizione selezionata. |

I segnali mouse sono espliciti e separati:

- `EsercizioRiga.anteprimaHover` / `anteprimaLasciata` / `anteprimaCliccata`;
- `SchedaAlternativaComposizione.anteprimaHover` / `anteprimaLasciata` / `cliccata`;
- gli stessi segnali vengono inoltrati da `GruppoPosizioneComposizione` ad `AreaComposizioneVerifica`.

Le due anteprime usano funzioni distinte di `Impaginazione/layout_anteprima.py`:

- `genera_anteprima_testo_esercizio()`: solo la traccia, senza titolo, metadati o soluzione;
- `genera_anteprima_esercizio()`: titolo, traccia e svolgimento, mostrata da `DialogoAnteprimaCompleta` in `ui/anteprima_hover.py`.

Durante un drag & drop il flag condiviso `ui.widgets.trascinamento_in_corso()` resta attivo per tutta la durata di `QDrag.exec`: nessun gestore di hover mostra anteprime brevi o complete finché il trascinamento non termina.

---

## 11. SCHEDA «VERIFICHE PER LIVELLI»: CARD, CONTROLLI E RIORDINO (AGGIORNAMENTO 2026-12-07)

La scheda `LevelsTab` mantiene la propria specificità: ogni livello è un gruppo indipendente con esercizi attivabili e un numero di estrazioni proprio. Il restyle allinea la resa visiva a «Genera verifiche», senza toccare `services/livelli.py` né la pianificazione del `CompositoreVerifiche`.

### A. Nomenclatura

| Concetto | Nome ufficiale | Classe / struttura |
| :--- | :--- | :--- |
| Livello aggiunto alla lista | **LIVELLO PRINCIPALE** | `LevelGroupWidget` (`QGroupBox`) |
| Esercizio interno al livello | **SUB-ESERCIZIO / CARD** | `SchedaEsercizioLivello` (`QFrame`) |
| Segno di stato esterno | **INTERRUTTORE VERDE/ROSSO** | `RigaEsercizioLivello.stato` (`QToolButton`) |
| Numero di esercizi da estrarre | **QUANTITÀ DEL LIVELLO** | `LevelGroupWidget.quantita` + `selettore_quantita` (`QSpinBox`) |

### B. Disposizione dei controlli

- Il **cestino** esiste solo nell'intestazione di `LevelGroupWidget`: le card `SchedaEsercizioLivello` non lo contengono.
- Il **selettore della quantità** è stato rimosso dal pannello generale di `LevelsTab.ui` e vive nell'intestazione del singolo livello, accanto alle frecce di riordino e al cestino. È il corrispettivo del punteggio nella testata di `GruppoPosizioneComposizione`.
- La **quantità è vincolata agli esercizi verdi**: il massimo dello spin box è sempre `len(esercizi_verdi)`. Se l'utente esclude un esercizio, il valore viene abbassato automaticamente e non può più crescere oltre il numero di esercizi selezionati.
- Le **frecce Su / Giù** emettono `LevelGroupWidget.spostamentoRichiesto(delta)`. `LevelsTab.sposta_gruppo()` aggiorna insieme `self.posizioni` e l'ordine nel layout, poi `_aggiorna_limiti_posizioni()` abilita/disabilita le frecce ai bordi.
- Le card non hanno alcun selettore «pt».

### C. Stato verde/rosso e anteprime

- `RigaEsercizioLivello` affianca il segno di stato ✓/✗ (fuori dal riquadro) e `SchedaEsercizioLivello`. Il segno cambia lo stato verde/rosso senza intercettare hover e clic dell'anteprima; la card espone la proprietà dinamica `disponibile` per la resa cromatica.
- L'hover sulla card mostra l'anteprima breve con la sola traccia; il clic apre `DialogoAnteprimaCompleta` con titolo, quesito e svolgimento.
- Le card inoltrano `anteprimaHover`, `anteprimaLasciata` e `anteprimaCompletaRichiesta` a `LevelGroupWidget`, che le collega ai metodi di `LevelsTab`.
- Durante un drag & drop `trascinamento_in_corso()` sopprime sia l'anteprima breve sia quella completa.

### D. File coinvolti

| File | Contenuto |
| :--- | :--- |
| `ui/forms/LevelsTab.ui` | Form di selezione senza il selettore globale «Numero di esercizi». |
| `ui/forms/LevelGroupWidget.ui` | Intestazione del livello: badge, quantità, frecce, cestino; griglia a due colonne e conteggio. |
| `ui/forms/SchedaEsercizioLivello.ui` | Card del sub-esercizio: solo titolo. |
| `ui/levels_position.py` | `SchedaEsercizioLivello`, `RigaEsercizioLivello`, `LevelGroupWidget`, stato verde/rosso e segnali di anteprima/riordino. |
| `ui/main_window.py` (`LevelsTab`) | Inserimento/rimozione/riordino dei gruppi, anteprime breve e completa, aggiornamento dei limiti delle frecce. |
| `tests/test_livelli_ui.py` | Card senza cestino/punteggio, segno di stato esterno, griglia a due colonne, quantità vincolata ai verdi, frecce e riordino, resa cromatica verde/rossa. |

---

## 12. VERIFICHE SEMPLIFICATE DSA: SELEZIONE PER LIVELLO (AGGIORNAMENTO 2026-12-07)

La finestra `PersonalizzazioneVerificheDialog` serve solo ad attivare o disattivare l'**intero livello** (posizione) per ciascuna verifica facilitata. Non seleziona i singoli esercizi: quella scelta appartiene alla composizione della verifica, prima dell'anteprima.

### A. Nomenclatura

| Concetto | Nome ufficiale | Classe / struttura |
| :--- | :--- | :--- |
| Livello attivabile | **LIVELLO FACILITATO** | `GruppoPosizioneFacilitata` (`QFrame` + `QCheckBox`) |
| Quantità ridotta | **QUANTITÀ FACILITATA** | `PersonalizzazioneVerifica.quantita` + `QSpinBox#quantitaFacilitata` |
| Blocco di un alunno | **SEZIONE ALUNNO** | `SezioneAlunno` (`QGroupBox`) |
| Scelte raccolte | **PERSONALIZZAZIONE VERIFICA** | `PersonalizzazioneVerifica` (`posizioni`) |

`PersonalizzazioneVerifica.posizioni` contiene i livelli attivi. Il campo `alternative` resta supportato nel livello servizi per compatibilità e usi programmatici, ma il dialogo DSA non lo popola: qui non si scelgono singoli esercizi.

### B. Regole della finestra

- Le sezioni degli alunni sono disposte **due per riga** in una `QGridLayout`; l'ultima sezione dispari occupa entrambe le colonne.
- Ogni livello ha **una sola casella** («Includi il livello nella verifica»): attivarlo o disattivarlo è l'unica operazione possibile.
- Nel contesto «Verifiche per livelli» compare anche un selettore numerico per la quantità: parte dalla quantità normale del livello e può solo scendere (minimo 1), tornando al massimo a quella quantità normale. Non può mai superarla.
- La quantità ridotta vale **solo per quella verifica facilitata**: ogni sezione alunno ha il proprio selettore e le altre verifiche restano invariate.
- Nessuna casella per i singoli esercizi del livello: il loro elenco compare solo nel tooltip e nel conteggio.
- Il contesto differenzia le etichette: «Posizione Pn» in «Genera verifiche», «Livello Pn» in «Verifiche per livelli». La resa QSS delle caselle attive è blu per Genera e verde per Livelli; le escluse sono rosse.
- Card, spaziature e colori esistenti del dialogo restano invariati.

### C. Distinzione da «Verifiche per livelli»

- Il dialogo DSA non duplica la scelta degli esercizi: la composizione della verifica resta l'unico posto in cui si decide il pool di esercizi disponibili.
- In «Verifiche per livelli» la quantità richiesta per un livello è vincolata agli esercizi ancora selezionati: il selettore non può crescere oltre quel numero e viene abbassato se la selezione diminuisce.
- La logica di estrazione (casuale e senza ripetizione quando la quantità è maggiore di uno) non viene modificata dal dialogo: cambia solo l'insieme dei livelli ammessi e, se richiesto, la quantità ridotta della singola verifica.

### D. File coinvolti

| File | Contenuto |
| :--- | :--- |
| `ui/facilitation_dialog.py` | Un selettore per livello, sezioni alunno affiancate e raccolta delle posizioni attive. |
| `ui/forms/PersonalizzazioneVerificheDialog.ui` | Testo esplicativo aggiornato; struttura a scroll con pulsanti. |
| `Configurazione/modelli.py` | `PersonalizzazioneVerifica`, con `posizioni` e l'opzionale filtro `alternative`. |
| `services/generazione.py` | Supporto al nuovo tipo di personalizzazione e filtro non distruttivo del compositore. |
| `services/livelli.py` | Filtro opzionale delle alternative prima della pianificazione per assegnazione. |
| `ui/main_window.py` | Contesto `genera`/`livelli` passato al dialogo e normalizzazione delle selezioni in `LevelsTab`. |
| `tests/test_verifiche_facilitate.py` | Attivazione dell'intero livello, sezioni affiancate, quantità ridotta per singola verifica, generazione senza ripetizioni e pianificazione filtrata. |

---

## 13. STATO ATTUALE DEL PROGETTO (AGGIORNAMENTO 2026-12-07)

Questa sezione sostituisce le note storiche sui moduli non più presenti.

### A. Struttura attuale

| Area | Contenuto |
| :--- | :--- |
| `verifichissimo.py` | Entry point: prepara l'ambiente, applica `stile_moderno.qss`, supporta `--check`, avvia `MainWindow`. |
| `ui/` | Pagine e widget PySide6 (`main_window.py` con `GenerateTab`, `LevelsTab`, `TestLibraryTab`, `MeasuresTab`, `LibrariesTab`, `ClassesTab`, `StudioEspressioniTab`, `EserciziPdfTab`), finestra modale `dialogo_anteprima.py`, widget condivisi `widgets.py`, caricamento form `ui_caricamento.py`, form in `ui/forms/`. |
| `services/` | `V2Services` e servizi di dominio: `generazione.py` (verifiche), `esercizi.py` (raccolte PDF), `livelli.py`, `ordinamento.py`. |
| `Configurazione/` | Modelli dati, `CompositoreVerifiche`, gestione e sandbox delle librerie `.vlib`, prontuario AI. |
| `core/` | Percorsi (`paths.py`) e motori ufficiali di impaginazione `motore_verifica.py` / `motore_esercizi.py`. |
| `Impaginazione/` | HTML/PDF delle verifiche (`generatore_pdf.py`, `layout_anteprima.py`, `opzioni_anteprima.py`, `layout_soluzioni.py`, `riepilogo_facilitati.py`). |
| `layout/` | Adattamento GUI, configurazione della finestra, motore di layout. |
| `metodi/`, `Motore/`, `Frazioni/`, `Grafica/` | Modelli e motori matematici/grafici descritti nel §6 e nel registro immutabile. |
| `Dati/` | Librerie `.vlib`, classi e misure dell'utente. |
| `docs_ai/` | Documentazione per gli agenti AI. |
| `tests/` | Suite unittest `test_*.py` e collaudi standalone `verifica_*.py`. |

### B. Rimosso nella pulizia del 2026-12-07

- `editor_grafico/` e `editor_grafico_parametrico/` (incompleti, non usati dall'app; backup in `%TEMP%\opencode\backup_verifichissimo\`).
- `ui/forms/RigaEsercizioSelezionato.ui` (sostituito dalla composizione condivisa delle raccolte).
- `err_vlib.txt`, `dirlist.txt` (vuoti), `check_out.json` (artefatto di `--check`), script diagnostici in `Temp/`.
- In `Impaginazione/generatore_pdf.py`: `_costruisci_html_per_pdf()` e `_genera_pdf_reportlab_fallback()` (mai richiamati, duplicati dei generatori unificati).
- In `ui/ui_caricamento.py`: la registrazione di `CatalogoDatiSolaLettura` dell'editor grafico (nessun form la usava).
- Pagina «Modifica generale» (`ModifyTab`, `ui/forms/ModifyTab.ui`, voce in `layout/identificatori.py` e in `ui/costruttori_interfaccia.py`): non serviva più.

### C. Verifica di non regressione

Confronto dell'output prima/dopo la pulizia, su librerie reali e seed fisso: HTML delle verifiche, testi e soluzioni, analisi dello spazio e HTML della raccolta PDF risultano **identici byte per byte** (hash SHA-256 invariati).

- `python verifichissimo.py --check`: tutti i moduli caricati, `avvisi: []`.
- Istanziata `MainWindow` offscreen: tutte le 8 pagine attuali create correttamente.
- 80 test unittest `test_*.py`: OK.
- Collaudi standalone: `verifica_D2_disequazioni_fratte` (36 casi, 134 controlli), `verifica_conservazione_righe_gui` (10), `verifica_modalita_gerarchico_ast` (31), `verifica_polinomi_gerarchico_ast` (131), `verifica_risolutore_gerarchico_ast` (130), `verifica_selezione_righe_multiple` (12), `test_vlib-v4` (6 librerie): tutti OK.
- `verifica_regressioni_istruzioni.py` resta bloccato dalle fixture HTML assenti in `Output/` (limite d'ambiente preesistente, non una regressione).

### D. Pagina «Librerie / IA»: composizione del contesto

La pagina `LibrariesTab` serve a due cose: gestire le cartelle esterne/le librerie disponibili e **comporre il testo da consegnare a un'IA esterna** per creare nuove librerie di matematica e fisica. Non modifica nulla delle `.vlib` esistenti.

Sezioni selezionabili del testo:

| Sezione | Sorgente | Contenuto |
| :--- | :--- | :--- |
| API del motore | automatica, AST di `metodi/*.py` | Funzioni pubbliche con firma, docstring e dichiarazione `METODO ... DA ...`. |
| Contratto VLIB e modelli dati | statica, `docs_ai/SPECIFICA_FORMATO_VLIB.md` | Formato, sandbox, modelli dati (vettori `metodi`, AST `Motore`, oggetti `Frazioni`) e regole di conversione. |
| Modalità di svolgimento | automatica, AST di `metodi/generazione.py` | Modalità reali di `crea_esercizio` con la loro semantica. |
| Import consentiti | automatica, AST di `Configurazione/sicurezza_librerie.py` | Sola allowlist effettiva della sandbox. |
| Esempio di libreria | contesto | Una sola `.vlib` scelta, troncata se troppo lunga. |
| Librerie caricate | contesto | Solo metadati (materia, nome, numero livelli/esercizi), mai il codice. |
| Richiesta | utente | Testo libero con la richiesta da inoltrare all'IA. |

Regola di aggiornamento: la parte automatica si rigenera dal codice (non invecchia), il contratto sta nel documento VLIB versionato, la richiesta è dell'utente. Il testo non include mai il programma intero. Pulsanti: `Genera testo` (anche con debounce automatico su richiesta e sezioni), `Copia` e `Salva .md`.
