#!/usr/bin/env python3
"""
Test di Validazione Automatica per tutte le librerie .vlib del progetto Verifichissimo.
Eseguire con: python tests/test_vlib.py
"""

import sys
from pathlib import Path

# La console Windows può usare cp1252: i simboli ✅/❌ non devono far
# fallire il test con UnicodeEncodeError (l'esito dei controlli non cambia).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

# Risoluzione dinamica della radice del progetto
ROOT = Path(__file__).resolve().parent
if ROOT.name == "tests":
    ROOT = ROOT.parent

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from Configurazione.librerie_vlib import analizza_file, EsecutoreLibrerieVlb


def valida_librerie():
    print("=== AVVIO VALIDAZIONE AUTOMATICA LIBRERIE .VLIB ===")
    dati_dir = ROOT / "Dati" / "Librerie"

    if not dati_dir.exists():
        print(f"❌ Cartella non trovata: {dati_dir}")
        return

    file_vlib = list(dati_dir.rglob("*.vlib"))
    print(f"Trovati {len(file_vlib)} file .vlib da analizzare...\n")

    esecutore = EsecutoreLibrerieVlb()
    superati = 0
    falliti = 0

    for f in file_vlib:
        try:
            rel_path = f.relative_to(ROOT)
        except ValueError:
            rel_path = f.name

        print(f"Testing: {rel_path} ... ", end="")
        try:
            libreria = analizza_file(f)
            count_es = 0
            for es in libreria.esercizi:
                gen_fn = esecutore.funzione(libreria, es)
                res = gen_fn()
                count_es += 1
            print(f"✅ OK ({count_es} esercizi validati)")
            superati += 1
        except Exception as exc:
            print(f"❌ ERRORE SINTASSI/EXEC: {exc}")
            falliti += 1

    print("\n=======================================================")
    print(f"RISULTATO FINALE: {superati} Superati, {falliti} Falliti su {len(file_vlib)} totali.")
    print("=======================================================")


if __name__ == "__main__":
    valida_librerie()
