with open('generatore grafico librerie.py', 'r', encoding='utf-8') as f:
    content = f.read()

old = """            # Non puliamo _selezionati: le pillole mantengono il colore della
            # selezione ma diventano non-cliccabili in quanto "vincolate".
            # Riinseriamo gli elementi selezionati che potrebbero essere stati
            # rimossi dalla ricostruzione del vettore.
            for m in selected_elements:
                if m not in self.vettore_corrente:
                    self.vettore_corrente.insert(0, m)
            for chiave in self._selezionati:
                self._vincolati[chiave] = id(nodo)
            self._aggiorna_pillola_unificata()"""

new = """            # Non puliamo _selezionati: le pillole mantengono il colore della
            # selezione ma diventano non-cliccabili in quanto "vincolate".
            for chiave in self._selezionati:
                self._vincolati[chiave] = id(nodo)
            self._aggiorna_pillola_unificata()"""

if old in content:
    content = content.replace(old, new)
    with open('generatore grafico librerie.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print('REPLACEMENT SUCCESS')
else:
    print('OLD NOT FOUND')
    idx = content.find('Non puliamo _selezionati')
    if idx >= 0:
        print('Found at index', idx)
