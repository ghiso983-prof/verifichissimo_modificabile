# DOCUMENTAZIONE_TECNICA_FILE.md

Documento tecnico permanente del progetto (merge Verifichissimo + StudioEspressioni).
Aggiornare questo file durante il lavoro: ogni modifica/correzione/scoperta va registrata.

> **Nota 2026-12-07**: la mappa aggiornata dei moduli e le regole correnti sono in
> `docs_ai/CONTRATTO_ARCHITETTURA.md`. Le sezioni sotto restano come registro
> storico degli interventi; dove parlano di file poi rimossi (per esempio
> `ui/exercises_tab.py` o gli editor grafici) non descrivono più lo stato attuale.

## Stato aggiornamento
- Data ultimo aggiornamento: 2026-12-05 (verifica GUI, percorsi motori in `core/` e nomenclatura univoca dei tre ambiti)
- Cartella di lavoro: `C:\Users\ghiso\OneDrive\Documents\verifichissimo\verifichissimo_modificabile`
- Regola: non inventare; distinguere VERIFICATO / PARZIALMENTE VERIFICATO / DA VERIFICARE / PRESUMIBILMENTE NON UTILIZZATO / NECESSARIO.

## Ambito merge (VERIFICATO)
- Obiettivo: integrare StudioEspressioni in Verifichissimo (app principale) mantenendo funzionalit?.
- Base usata esclusivamente: `verifichissimo_modificabile` (nessuna copia/variante usata).
- Editor parametrico (`editor_grafico_parametrico/`) e `editor_grafico/`: RIMOSSI il 2026-12-07 su richiesta dell'utente (backup esterno disponibile). Non erano necessari al funzionamento dell'app: l'unico riferimento residuo in `ui/ui_caricamento.py` (registrazione di `CatalogoDatiSolaLettura`, mai usato da alcun form) è stato eliminato.
- Pulizia 2026-12-07: rimossi anche `ui/forms/RigaEsercizioSelezionato.ui`, i file vuoti `err_vlib.txt` / `dirlist.txt`, l'artefatto `check_out.json` e due funzioni PDF morte e duplicate in `Impaginazione/generatore_pdf.py` (`_costruisci_html_per_pdf`, `_genera_pdf_reportlab_fallback`).

## Mappa file/gruppi

### Entry point / bootstrap
- `verifichissimo.py` ? VERIFICATO/NECESSARIO. Avvio app, gestione venv/dipendenze, `--check`, carica `ui.main_window.MainWindow`, applica `stile_moderno.qss`. Dipendenze: PySide6, core.paths, layout.configurazione, ui.main_window. Rischio modifica: alto (entrypoint).

### Core/servizi
- `core/paths.py` ? VERIFICATO/NECESSARIO. Definisce ROOT/DATI/LIBRERIE/CONFIG/OUTPUT/TEMP e crea cartelle su import.
- `services/services.py` ? VERIFICATO/NECESSARIO. `V2Services`: gestore librerie (`GestoreLibrerie(ROOT)`), scansione/cartelle esterne (`ricarica_librerie`), classi, misure, preferenze, output, backup.
- `services/esercizi.py` ? VERIFICATO/NECESSARIO. Selezione/analisi impaginazione/generazione PDF raccolte; usa `motore_esercizi` e `Impaginazione.generatore_pdf`.
- `services/generazione.py` ? VERIFICATO/NECESSARIO. Generazione verifiche.
- `services/livelli.py`, `services/ordinamento.py` ? PARZIALMENTE VERIFICATO/NECESSARI (usati da UI/generazione).

### Configurazione/librerie (VLIB)
- `Configurazione/librerie_vlib.py` ? VERIFICATO/NECESSARIO. Parser/caricatore VLB reale: `analizza_testo`, `analizza_file`, `EsecutoreLibrerieVlb` (`ottieni_namespace`, `funzione`), `genera_contesto_ai`, `carica_libreria_vlib`. NON espone `salva_libreria_vlib` n? `normalizza_codice_python` (verifica diretta). 
- `Configurazione/gestore_librerie.py` ? VERIFICATO/NECESSARIO. Scansione `.vlib` in `Dati/Librerie/<Materia>` e radici extra (`rglob("*.vlib")`), caricamento via `carica_libreria_vlib`.
- `Configurazione/sicurezza_librerie.py` ? VERIFICATO/NECESSARIO. Allowlist import: `random, math, fractions, itertools, functools, metodi, metodi.calcoli, metodi.generazione, metodi.svolgimento, metodi.visualizzazione`.
- `Configurazione/modelli.py`, `Configurazione/compositore.py`, `Configurazione/guida_ai_librerie.py` ? PARZIALMENTE VERIFICATO/NECESSARI per dominio.

### Motori matematici/rendering (NON riscrivere)
- `metodi/calcoli.py`, `metodi/generazione.py`, `metodi/svolgimento.py`, `metodi/visualizzazione.py`, `metodi/__init__.py` ? VERIFICATO/NECESSARIO. API usate da generazione esercizi/librerie e da fallback/adattamento StudioEspressioni.
- `Motore/*` ? PARZIALMENTE VERIFICATO/NECESSARIO. Motore simbolico/MathML/parser/equazioni.
- `Frazioni/*` ? PARZIALMENTE VERIFICATO/NECESSARIO.
- `Grafica/*` ? PARZIALMENTE VERIFICATO/NECESSARIO per figure/grafici; non usato direttamente da StudioEspressioni.

### UI principale
- `ui/main_window.py` ? VERIFICATO/NECESSARIO. Contiene MainWindow e tab (Generate/Levels/Test/Measures/Libraries/Modify). Collega servizi e pagine; chiama `ExercisesTab._chiudi_anteprima_hover()` al cambio pagina/chiusura (compatibilit? mantenuta).
- `ui/exercises_tab.py` ? VERIFICATO/NECESSARIO (modificato, intervento correttivo). Pagina ?Genera esercizi? ora contiene SOLO lo StudioEspressioni (sezione C). Rimossa completamente dalla UI la raccolta/composizione PDF (ex A/B) e i relativi contenitori/layout.
- `ui/costruttori_interfaccia.py` ? VERIFICATO/NECESSARIO. Costruisce pagine reali; importa `ExercisesTab`.
- `ui/forms/ExercisesTab.ui` ? PARZIALMENTE VERIFICATO/PRESUMIBILMENTE NON UTILIZZATO dalla pagina runtime dopo il correttivo. Non eliminato (nessuna pulizia). Definiva i vecchi A/B; `ExercisesTab` non lo carica pi?.
- `ui/forms/*.ui`, `ui/ui_caricamento.py`, `ui/widgets.py`, `ui/disposizione_finestre.py`, `ui/anteprima_hover.py` ? VERIFICATO/NECESSARI in generale; `ExercisesTab` non usa pi? `carica_ui`/widget raccolta.
- `ui/classes_tab.py`, `ui/facilitation_dialog.py`, `ui/levels_position.py` ? PARZIALMENTE VERIFICATO/NECESSARI.

### Impaginazione/output
- `Impaginazione/generatore_pdf.py` ? VERIFICATO/NECESSARIO. Genera PDF verifiche/raccolte.
- `Impaginazione/layout_anteprima.py`, `layout_soluzioni.py`, `riepilogo_facilitati.py` ? PARZIALMENTE VERIFICATO.
- `core/motore_esercizi.py` ? VERIFICATO. Percorso ufficiale del motore esercizi: serializzazione/HTML raccolta; importato da services/UI tramite `core.motore_esercizi`.
- `core/motore_verifica.py` ? VERIFICATO. Percorso ufficiale del motore verifica: impaginazione HTML/PDF usata da `Impaginazione/*` tramite `core.motore_verifica`.

### StudioEspressioni (sorgente integrato)
- `generatore grafico librerie.py` ? VERIFICATO/PARZIALMENTE VERIFICATO/NECESSARIO. Monolite storico con logica/GUI StudioEspressioni. Modifica tecnica indispensabile: estratta GUI principale riusabile in `StudioEspressioniWidget(QWidget)`; `StudioEspressioniWindow(QMainWindow)` mantenuta come wrapper standalone per compatibilit? (`main()` invariato come comportamento). Aggiunto `imposta_cartella_librerie()` per puntare alla cartella librerie dell'app. Nessuna riscrittura algoritmica.
- `studio_espressioni.py` ? VERIFICATO/NECESSARIO (nuovo, integrazione). Wrapper che carica una sola volta il monolite e riespone API (`StudioEspressioniWidget`, `StudioEspressioniWindow`, ecc.) senza duplicare logica.
- Funzioni/comandi Studio preservati nel codice sorgente: normalizzazione MathML/`cdot`, generazione livello (`genera_livello_da_obiettivo`), modello `NodoTermine`, dialogo opzioni termine, click termine -> espansione (`_clic_su_termine`), rigenerazione/eliminazione sotto-livelli, ricostruzione espressione completa, pannello soluzioni/passaggi, pannello librerie VLIB (browse/carica lista/salva nuovo/aggiungi/modifica), rendering formula (QWebEngine con fallback QTextBrowser).

### Editor grafici (RIMOSSI IL 2026-12-07)
- `editor_grafico_parametrico/*`, `editor_grafico/*` ? RIMOSSI su richiesta dell'utente; non erano usati dal flusso principale. Backup esterno in `%TEMP%\opencode\backup_verifichissimo\` per una eventuale reimportazione.

### Test
- `tests/verifica_regressioni_istruzioni.py` ? VERIFICATO come presente; esecuzione BLOCCATA da fixture mancante (`Output/test_collaudo_v8_frazioni.html` assente in questa cartella). Non ? un errore introdotto dal merge.
- `tests/verifica_D2_disequazioni_fratte.py` ? VERIFICATO/ESEGUITO: PASS.

## Modifiche eseguite
- Creato questo documento tecnico.
- `studio_espressioni.py`: nuovo wrapper di integrazione che carica `generatore grafico librerie.py` come modulo e riespone le classi/funzioni Studio senza duplicazione.
- `generatore grafico librerie.py`: refactor minimo indispensabile per embedding GUI.
  - `StudioEspressioniWindow` rinominata/trasformata in `StudioEspressioniWidget(QWidget)` (stessa logica, stesso layout interno a tab: Lavagna/Soluzioni/Librerie & Salvataggio).
  - Aggiunti `QVBoxLayout` interno, `_cartella_librerie_default()`, `imposta_cartella_librerie()` per usare la cartella librerie reale dell'app.
  - Reintrodotta `StudioEspressioniWindow(QMainWindow)` come wrapper standalone che contiene `StudioEspressioniWidget` (compatibilit? con `main()`/avvio standalone).
- `ui/exercises_tab.py`: integrazione nella pagina esistente ?Genera esercizi?.
  - Import opzionale di `StudioEspressioniWidget`.
  - Aggiunta integrazione sotto lo splitter esistente (stessa pagina, nessuna nuova finestra/tab di navigazione app).
  - Collegamento cartella salvataggio Studio alla materia selezionata (`Dati/Librerie/<Materia>`).
  - Dopo `Salva modifiche` dello Studio: ricarica librerie in `V2Services` e aggiorna combo librerie della pagina; ricarica elenco `.vlib` nello Studio.
- Corretto documento: rimossa affermazione errata che il sorgente Studio dipenda direttamente da API `salva_libreria_vlib`/`normalizza_codice_python` di `Configurazione.librerie_vlib.py`. Verifica: `Configurazione/librerie_vlib.py` non contiene tali funzioni; il pannello Studio salva costruendo testo VLIB e scrivendo file.

## Verifiche eseguite
- `python verifichissimo.py --check` ? PASS. `dependencies: true`, `libraries: 5`, moduli importati OK (include `ui.exercises_tab`, `ui.main_window`).
- `python verifichissimo.py --check` (riverifica 2026-12-05) ? PASS con **0 errori**: `dependencies: true`, moduli importati OK (inclusi `core.motore_verifica`, `services.esercizi`, `ui.exercises_tab`, `ui.main_window`), `avvisi: []`.
- `python -c "from studio_espressioni import StudioEspressioniWidget, StudioEspressioniWindow; print('ok', StudioEspressioniWidget.__name__)"` ? PASS.
- Smoke GUI offscreen: `QT_QPA_PLATFORM=offscreen` + creazione `QApplication`, `V2Services`, `ExercisesTab` ? PASS (`ok True StudioEspressioniWidget`).
- Smoke compatibilit? VLB generato da Studio: costruzione blocco con `_blocco_esercizio_vlib`, parsing con `analizza_testo` reale, esecuzione con `EsecutoreLibrerieVlb.funzione(... )()` ? PASS (genera testo/soluzione/risultato).
- `python tests/verifica_D2_disequazioni_fratte.py` ? PASS (`36 casi, 134 controlli, 0 errori`).
- `python tests/verifica_regressioni_istruzioni.py` ? NON ESEGUITO COMPLETAMENTE: manca fixture `Output/test_collaudo_v8_frazioni.html` (FileNotFoundError). Da rieseguire in ambiente dove le fixture HTML di collaudo sono presenti.

## Problemi / decisioni aperte
- Test GUI manuale richiesto (non automatizzabile completamente qui): aprire app, andare in ?Genera esercizi?, verificare che la raccolta PDF funzioni ancora (aggiungi esercizio, genera PDF) e che lo Studio sotto funzioni (Genera Livello 1, click termine, opzioni/rigenera, Soluzioni, salva VLIB, libreria appare nel menu librerie dopo ricarica). Serve perch? il rendering MathML/QWebEngine e le interazioni mouse sono grafici.
- `ui/forms/ExercisesTab.ui` non ? stato toccato per minimizzare rischio regressioni/layout; integrazione fatta via codice. Se serve rifinitura grafica pura, va fatta in Designer.
- La cartella di salvataggio Studio ? allineata alla materia selezionata (`Dati/Librerie/<Materia>`). Le cartelle librerie esterne configurate non sono esposte nel pannello Studio (per non cambiare il comportamento storico del pannello); restano gestite dalla pagina Librerie/IA esistente.

## Intervento correttivo lavagna interattiva (2026-12-04)

### Cause verificate
- Le righe della lavagna venivano allungate dal layout verticale: una riga con contenuto alto circa 30 px occupava 138 px, perche' la `QLabel` interna e il widget riga non avevano altezza fissata. Questo spingeva in basso l'espressione completa e rendeva necessario scorrere.
- I prodotti erano visualizzati usando solo `NodoTermine.valore`: un prodotto `-3 * 2` appariva come `-6`. I fattori originali non erano presenti come pillole, quindi non erano selezionabili e mancava l'operatore di moltiplicazione.
- I testi degli operatori erano nello stesso scene layer delle pillole e potevano intercettare/oscurare il mouse; la larghezza della scena non era calcolata sui singoli token.

### Correzioni applicate (solo zona superiore interattiva)
- Aggiunti a `NodoTermine` i nodi dei fattori (`fattori`, `genitore`, `indice_fattore`) e i metodi `assicura_fattori()` / `sincronizza_antenati()`. Il modello matematico e `ricostruisci_espressione_completa()` non sono stati riscritti.
- La riga ora viene costruita con token: pillole per i numeri/fattori, `×` tra i fattori, `+` tra i termini positivi, parentesi per i gruppi generati dall'espansione di un fattore. Non viene mai sostituito il prodotto con il suo risultato.
- Ogni fattore e' una pillola cliccabile, inclusi i valori negativi (`-3`, `-2`). Il click apre lo stesso dialogo gia' esistente.
- Se si espande un fattore, il relativo dizionario nel prodotto viene sostituito da un gruppo equivalente; il valore totale resta invariato e l'espressione completa continua a usare il dizionario originale aggiornato.
- Altezza riga fissata (32 px senza riquadro, 38 px con riquadro), spaziatura verticale ridotta a 2 px, margini ridotti, righe allineate in alto; la vista non viene piu' allungata dal layout.
- Operatori e parentesi sono `QGraphicsSimpleTextItem` senza mouse e con z-order inferiore alle pillole; le pillole hanno z-order superiore. La scena viene dimensionata sulla larghezza reale dei token.
- La zona inferiore "Espressione generale completa" e il pannello Soluzioni NON sono stati modificati in questo intervento.

### Analisi "Selettore"
- `albero_selettori` contiene solo la radice "Espressioni" e i figli "Interi"/"Frazioni".
- L'unico effetto di `_on_albero_clic()` e' impostare `combo_tipo_avvio` su "interi" o "frazioni".
- `combo_tipo_avvio` e' gia' presente nel gruppo "Livello 1 (random)" e viene usato direttamente da `_genera_livello_1_random()`.
- Conclusione: il "Selettore" e' un duplicato del combo "Tipo"; non aggiunge stato, dati o azioni. La rimozione dalla UI e' sicura; l'oggetto puo' restare disponibile per compatibilita' ma non occupare spazio.
- Applicato: rimosso `albero_selettori` dal layout e nascosto (`hide()`); l'oggetto e il callback restano per compatibilita'. La colonna sinistra parte ora dal gruppo "Livello 1 (random)".
- Applicato: pulsante "Genera esercizio -> Salva" rinominato "Apri Librerie & Salvataggio" per descrivere l'azione reale (cambio tab, nessuna generazione/salvataggio).

### Classificazione controlli "Librerie & Salvataggio"
- NECESSARI: Nome, Descrizione, Livello, Modalita' svolgimento, Termini random, Prodotti random, Max den, Annidata, Mescola, Destinazione, Libreria, ID/Nome nuova libreria, Esercizio target, "Metti algoritmo random in memoria", lista memoria, "Rimuovi", "Salva modifiche", "Sfoglia...".
- DUPLICATO/AMBIGUO: il pulsante "Genera esercizio -> Salva" non genera ne' salva: apre soltanto la tab "Librerie & Salvataggio". Va rinominato per chiarire l'azione, senza rimuoverlo.
- NON VERIFICATO: l'uso reale del campo "Livello" con valori diversi da `livellobase` e la necessita' del pulsante "Sfoglia..." quando la libreria e' gia' elencata; restano invariati per non cambiare il flusso storico.
- Nessuna rimozione di controlli Librerie in questo intervento.

## Nomenclatura univoca dei tre ambiti (2026-12-05)

Il termine **«livello»**, usato da solo, è ambiguo e non va più impiegato. Nomenclatura ufficiale definitiva:

| Ambito | Concetto Univoco | Nome nel Codice / Direttiva | Descrizione |
| :--- | :--- | :--- | :--- |
| **1. Difficoltà Esercizio** | **DIFFICOLTA** | Direttiva `DIFFICOLTA Base`, `DIFFICOLTA 1`, `DIFFICOLTA 2` nei `.vlib`; campo `difficolta` in `modelli.py` e `services/livelli.py` | Metadato per docenti e compositore. Non influisce sul calcolo. |
| **2. Priorità Operazioni** | **PRIORITÀ ALGEBRICA** | Funzione `svolgimento_per_priorita(v)` in `metodi/svolgimento.py` | Semplificazione algebrica a blocchi di pari precedenza matematica. |
| **3. Albero Lavagna GUI** | **PROFONDITÀ AST** | Proprietà `NodoTermine.profondita` e `profondita_riga` in `studio_espressioni.py` | Gerarchia di annidamento delle righe nella lavagna interattiva. |

**Regola tassativa:** È tassativamente vietato usare il termine ambiguo 'livello' senza qualificarlo o usare i vecchi nomi deprecati.

Gli alias storici (`livello`, `svolgimento_stesso_livello`) restano esclusivamente per retro-compatibilità e non vanno usati in codice nuovo.

Nota di verifica: `NodoTermine.profondita` è il simbolo effettivo; la profondità di riga è il parametro `profondita` della lavagna in `generatore grafico librerie.py`, mentre `studio_espressioni.py` riesporta `NodoTermine`.

## Risolutore Gerarchico AST (2026-12-05)

### Obiettivo
Algoritmo di risoluzione **indipendente e selezionabile**, affiancato a quello storico per il confronto. Nessuna modifica a GUI, widget, caselle Qt, layout, `generatore grafico librerie.py`, `studio_espressioni.py` o ai moduli del registro immutabile.

### File
- `risolutore_gerarchico_ast.py` ? NUOVO. Modulo autonomo (nessuna dipendenza PySide6 all'import).
- `risolvi_albero_gerarchico(nodo_radice)` ? API funzionale del risolutore: accetta la radice `NodoTermine` (o un vettore di dizionari) e restituisce `EsitoGerarchico` con valore esatto, passi bottom-up e profondità AST massima.
- `tests/verifica_risolutore_gerarchico_ast.py` ? NUOVO. Collaudo permanente.

### Logica (bottom-up)
1. La risoluzione parte da una **copia profonda** dell'albero `NodoTermine`: la riga GUI originaria non viene mai mutata.
2. Ogni sotto-livello (`NodoTermine.espansione`, cioè **PROFONDITÀ AST**) è trattato come una sub-espressione autonoma (variabile temporanea `SUBn`).
3. Prima si risolve la sub-espressione più profonda; il suo valore sostituisce il fattore/operando originario nella riga genitore.
4. La riga genitore viene svolta rispettando la **PRIORITÀ ALGEBRICA** (prodotti e gruppi prima delle somme) fino al risultato finale. I fattori di prodotto espansi (`NodoTermine.fattori`) sono risolti prima del prodotto.

La `DIFFICOLTÀ VLIB` non è coinvolta: è un metadato didattico, non una proprietà di calcolo.

### Selezione (GUI invariata)
La GUI non è stata toccata da questo intervento: il selettore storico resta invariato. La lavagna è stata aggiornata in un intervento successivo (vedi «Conservazione non distruttiva delle righe GUI»). Il nuovo risolutore si seleziona nel codice che usa l'API:

```powershell
$env:VERIFICHISSIMO_RISOLUTORE = "gerarchico_ast"   # oppure "storico" (predefinito)
```

```python
from risolutore_gerarchico_ast import risolvi, seleziona_risolutore
seleziona_risolutore("gerarchico_ast")
esito = risolvi(radice)                        # selezione corrente
esito = risolvi(radice, risolutore="storico")  # selezione esplicita
```

Confronto rapido: `python risolutore_gerarchico_ast.py --confronta`.

### Verifiche eseguite
- `python -B tests/verifica_risolutore_gerarchico_ast.py` ? PASS (`127 controlli, 0 errori`): riga piatta, sotto-espressioni, annidamento, fattore di prodotto, sincronizzazione del fattore espanso, non-mutazione dell'albero, ingresso funzionale `risolvi_albero_gerarchico`, equivalenza con `ricostruisci_espressione_completa`, selezione, confronto con lo storico, 24 espressioni casuali (interi/frazioni) e 8 gerarchie casuali.
- `python verifichissimo.py --check` ? PASS: `dependencies: true`, moduli importati, `avvisi: []`.

## Conservazione non distruttiva delle righe GUI (2026-12-05)

### Obiettivo
L'espansione di un qualsiasi operando/fattore nella lavagna non sovrascrive più la riga genitore: la riga origine resta identica in testo, token visibili e `nodo_base`; la sub-espressione espansa compare in una sotto-riga dedicata collegata al nodo selezionato.

### File
- `generatore grafico librerie.py` ? handler `_clic_su_termine`, tokenizzazione `_tokenizza_nodo` / `_tokenizza_fattore`, ricorsione di `disegna_albero` e proprietà derivata `NodoTermine.figli`.
- `tests/verifica_conservazione_righe_gui.py` ? NUOVO. Collaudo headless permanente.

### Logica generica (nessuna forma cablata)
1. Il click registra la sub-espressione solo in `nodo.espansione`, con figli a `profondita = nodo.profondita + 1` e `genitore = nodo`.
2. Nessuna chiamata a `sincronizza_antenati` durante l'espansione: il `nodo_base` del padre non viene riscritto.
3. La tokenizzazione ignora l'espansione: i token della riga genitore dipendono esclusivamente da `nodo_base` e `fattori`.
4. `NodoTermine.figli` espone dinamicamente l'unione di `espansione` e `fattori`, così la gerarchia è leggibile a qualunque profondità e per qualunque operazione (somme, prodotti, parentesi, frazioni).
5. `disegna_albero` scende ricorsivamente in tutti i nodi-token visibili (fattori annidati inclusi) e crea una riga figlia per ogni espansione trovata.

### Verifiche eseguite
- `python -B tests/verifica_conservazione_righe_gui.py` ? PASS (`10 controlli, 0 errori`): token e `nodo_base` del padre invariati, sotto-riga creata, `profondita`/`genitore`/`figli` coerenti anche su annidamento ulteriore.
- `python -B tests/verifica_risolutore_gerarchico_ast.py` ? PASS (`127 controlli, 0 errori`).
- `python verifichissimo.py --check` ? PASS: `dependencies: true`, moduli importati, `avvisi: []`.

## Integrazione della modalità `gerarchico_ast` (2026-12-05)

### Obiettivo
Esporre la risoluzione gerarchica bottom-up al motore di generazione automatica delle soluzioni e ai file `.vlib`, mantenendo intatte le modalità storiche.

### File
- `metodi/svolgimento.py` ? NUOVE funzioni additive `svolgimento_gerarchico_ast()`, `solutore_svolgimento()` e registro `SOLUTORI_SVOLGIMENTO`; `_soluzione_passaggi` usa il registro.
- `metodi/generazione.py` ? `crea_esercizio` accetta anche `modalita = "gerarchico_ast"`.
- `risolutore_gerarchico_ast.py` ? `REGISTRO_RISOLUTORI` con chiave `gerarchico_ast` collegata a `risolvi_albero_gerarchico`.
- `generatore grafico librerie.py` ? selettore del solutore nel pannello soluzioni e nel generatore `.vlib`.
- `Configurazione/guida_ai_librerie.py` ? prontuario aggiornato con le modalità supportate.
- `Dati/Librerie/Matematica/Numeri casuali/*.vlib` ? le librerie con passaggi manuali usano `solutore_svolgimento`.
- `tests/verifica_modalita_gerarchico_ast.py` ? NUOVO collaudo permanente.

### Logica
1. `svolgimento_gerarchico_ast(v)` cerca la sotto-espressione composta (gruppo/prodotto) più profonda e la riduce di un passo: i prodotti con più fattori vengono moltiplicati progressivamente (prima i fattori annidati più profondi, poi una moltiplicazione alla volta conservando i fattori restanti), i gruppi vengono chiusi; il valore sostituisce la sotto-espressione nella riga genitore. Quando l'albero è piatto applica `svolgimento_per_priorita`.
2. `SOLUTORI_SVOLGIMENTO` è il registro centrale del Core: `passo`, `livelli`, `gerarchico_ast`; `solutore_svolgimento(modalita)` restituisce il solutore o solleva `ValueError`.
3. `_soluzione_passaggi` usa il registro, quindi i PDF/fascicoli descrivono i passaggi bottom-up dalla sub-espressione più profonda alla radice.
4. `REGISTRO_RISOLUTORI` in `risolutore_gerarchico_ast.py` collega `"gerarchico_ast"` a `risolvi_albero_gerarchico`.
5. Retro-compatibilità: `passo` e `livelli` restano mappati alle stesse funzioni di prima.

### Verifiche eseguite
- `python -B tests/verifica_modalita_gerarchico_ast.py` ? PASS (`31 controlli, 0 errori`): registro, bottom-up, riduzione progressiva dei prodotti, 3 livelli di moltiplicazione, retro-compatibilità, composizione soluzioni ed esecuzione end-to-end di un `.vlib`.
- `python verifichissimo.py --check` ? PASS: `dependencies: true`, moduli importati, `avvisi: []`.

## Collaudo finale di non-regressione (2026-12-05)

Tutta la suite richiesta è verde:

- `python verifichissimo.py --check` ? PASS: `dependencies: true`, tutti i moduli caricati, `avvisi: []` (0 errori).
- `python -B tests/verifica_risolutore_gerarchico_ast.py` ? PASS (127 controlli, 0 errori).
- `python -B tests/verifica_conservazione_righe_gui.py` ? PASS (10 controlli, 0 errori).
- `python -B tests/verifica_modalita_gerarchico_ast.py` ? PASS (31 controlli, 0 errori).
- `python -B tests/verifica_D2_disequazioni_fratte.py` ? OK (36 casi, 134 controlli, 0 errori).
- `python -B tests/test_vlib-v4.py` ? PASS (6 librerie `.vlib` validate su 6; con `PYTHONIOENCODING=utf-8` per la console Windows cp1252).

Nota: `tests/verifica_regressioni_istruzioni.py` resta bloccato dalle fixture HTML pre-generate in `Output/` (`test_collaudo_v8_frazioni.html`, `_interi.html`, `_matematica.html`) assenti nella copia del progetto e non rigenerabili fedelmente senza i dati/seed originali; è un limite d'ambiente preesistente, non una regressione dell'architettura.

## Ricostruzione delle espressioni con fattori espansi (2026-12-05)

`ricostruisci_espressione_completa` (`generatore grafico librerie.py`) e `_componi_figlio` / `vettore_da_albero` (`risolutore_gerarchico_ast.py`) applicano ora la precedenza `espansione > fattori > nodo_base`:

1. espansione non vuota → gruppo ricomposto ricorsivamente;
2. espansione vuota e fattori presenti → nodo `prodotto` con i fattori ricomposti;
3. entrambi vuoti → copia profonda di `nodo_base`.

Un fattore espanso in una somma (es. `3 → (1 + 2)`) compare quindi nel prodotto ricostruito come `(1 + 2) * 4`, mantenendo invariato il valore complessivo.

Verifiche: `tests/verifica_conservazione_righe_gui.py` PASS (10 controlli), `tests/verifica_risolutore_gerarchico_ast.py` PASS (130 controlli), `python verifichissimo.py --check` PASS.
