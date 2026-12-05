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
    METODO <funzione_1> DA <modulo_importabile>
    METODO <funzione_2> DA <modulo_importabile>
  FINE METODI ESTERNI

  ESERCIZIO <Nome Esercizio 1>
    DESCRIZIONE "<Descrizione del singolo esercizio>"
    LIVELLO <livellobase | livellointermedio | livelloavanzato>
    DATI
      parametro_1 = valore_1
      parametro_2 = "stringa"
      parametro_3 = [1, 2, 3]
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

### 2.3 Blocco ESERCIZIO
Ogni file `.vlib` può contenere uno o più esercizi parametrici.

* **`ESERCIZIO <Titolo>`**: Nome della variante di esercizio.
* **`DESCRIZIONE "<stringa>"`**: Istruzioni o dettagli specifici.
* **`LIVELLO <livellobase | livellointermedio | livelloavanzato>`**: Grado di difficoltà per la selezione automatica nelle verifiche.
* **`DATI ... FINE DATI`**: Modello di parametri in formato `chiave = valore`. Supporta interi, float, boolean (`true`/`false`), stringhe e liste.
* **`CODICE ... FINE CODICE`**: Definizione obbligatoria della funzione Python `def genera(dati):`.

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
