"""Genera il prontuario ed il contesto AI per creare librerie VLB.

Il testo è composto a sezioni selezionabili:

- **automatiche** (lette dal codice con AST, quindi sempre allineate):
  ``api`` (funzioni pubbliche di ``metodi/``), ``sandbox`` (import consentiti),
  ``modalita`` (modalità di svolgimento supportate);
- **statiche** versionate nella documentazione: ``contratto`` (formato VLIB e
  modelli dati, letto da ``docs_ai/CONTRATTO_LIBRERIE_AI.md``);
- **contesto della sessione**: ``esempio`` (una sola libreria), ``librerie``
  (solo nomi e descrizioni) e la richiesta libera dell'utente.

Nessuna sezione copia il codice del programma: solo firme, docstring e regole.
"""

from __future__ import annotations

import ast
from pathlib import Path

FAMIGLIE = (
    "metodi/calcoli.py",
    "metodi/generazione.py",
    "metodi/svolgimento.py",
    "metodi/visualizzazione.py",
)

GUIDA = Path(__file__).resolve().parent / "guida_ai_librerie.txt"
CONTRATTO = Path("docs_ai") / "SPECIFICA_FORMATO_VLIB.md"

SEZIONI = ("api", "contratto", "modalita", "sandbox", "esempio", "librerie")
SEZIONI_PREDEFINITE = ("api", "contratto", "modalita", "sandbox", "esempio")

MASSIMO_RIGHE_ESEMPIO = 160

# Spiegazione breve delle modalità accettate da crea_esercizio(). Le modalità
# reali vengono comunque lette dal codice: questo dizionario aggiunge solo la
# semantica, non l'elenco.
_MODALITA_DESCRIZIONI = {
    "totale": "svolge tutto l'esercizio e restituisce la soluzione completa.",
    "livelli": "PRIORITÀ ALGEBRICA: un blocco di operazioni di pari precedenza per volta.",
    "passo": "una sola operazione atomica per volta.",
    "gerarchico_ast": "PROFONDITÀ AST: risolve prima la sotto-espressione più profonda, bottom-up.",
}


def _radice(radice: Path | None = None) -> Path:
    return Path(radice).resolve() if radice is not None else Path(__file__).resolve().parent.parent


def _testo(percorso: Path) -> str:
    return percorso.read_text(encoding="utf-8-sig")


# ---------------------------------------------------------------------------
# Sezione API (automatica da metodi/*.py)
# ---------------------------------------------------------------------------
def _firma_funzione(nodo: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    argomenti = ast.arguments(
        posonlyargs=nodo.args.posonlyargs,
        args=nodo.args.args,
        vararg=nodo.args.vararg,
        kwonlyargs=nodo.args.kwonlyargs,
        kw_defaults=nodo.args.kw_defaults,
        kwarg=nodo.args.kwarg,
        defaults=nodo.args.defaults,
    )
    testo = ast.unparse(argomenti)
    if nodo.returns is not None:
        testo += " -> " + ast.unparse(nodo.returns)
    return testo


def ispeziona_modulo(percorso: Path) -> list[tuple[str, str, str]]:
    """(nome, firma, docstring) delle sole funzioni/classi pubbliche."""
    albero = ast.parse(_testo(percorso), filename=str(percorso))
    risultati: list[tuple[str, str, str]] = []
    for nodo in albero.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if not nodo.name.startswith("_"):
                doc = ast.get_docstring(nodo, clean=True) or "Nessuna docstring disponibile."
                risultati.append((nodo.name, _firma_funzione(nodo), doc))
        elif isinstance(nodo, ast.ClassDef) and not nodo.name.startswith("_"):
            doc = ast.get_docstring(nodo, clean=True) or "Nessuna docstring disponibile."
            risultati.append((nodo.name, "classe", doc))
    return risultati


def genera_sezione_api(radice: Path | None = None) -> str:
    """API pubbliche di metodi/ con firma, docstring e dichiarazione METODO."""
    radice = _radice(radice)
    righe = [
        "## API del motore matematico",
        "",
        "Queste sono le funzioni condivise disponibili nelle librerie. Per usarle "
        "dichiarale in `METODI ESTERNI`, senza copiarne il codice:",
        "",
        "```text",
        "METODI ESTERNI",
        "  METODO nome_funzione DA metodi.modulo",
        "FINE METODI ESTERNI",
        "```",
        "",
    ]
    for relativo in FAMIGLIE:
        percorso = radice / relativo
        righe.append("### " + relativo)
        if not percorso.is_file():
            righe.append("- Modulo non trovato.")
            righe.append("")
            continue
        for nome, firma, doc in ispeziona_modulo(percorso):
            righe.append("#### " + nome)
            righe.append("- Firma: `" + firma + "`")
            righe.append("- Docstring:")
            for linea in doc.splitlines():
                righe.append("  " + linea)
            modulo = relativo.replace("/", ".").removesuffix(".py")
            righe.append("- Dichiarazione: `METODO " + nome + " DA " + modulo + "`")
            righe.append("")
    return "\n".join(righe).rstrip()


# ---------------------------------------------------------------------------
# Sezione contratto (statica, da docs_ai)
# ---------------------------------------------------------------------------
def genera_sezione_contratto(radice: Path | None = None) -> str:
    """Contratto VLIB e modelli dati, letto dal documento versionato."""
    percorso = _radice(radice) / CONTRATTO
    if not percorso.is_file():
        return (
            "## Contratto VLIB e modelli dati\n\n"
            f"Documento non trovato: {CONTRATTO.as_posix()}"
        )
    return "## Contratto VLIB e modelli dati\n\n" + _testo(percorso).strip()


# ---------------------------------------------------------------------------
# Sezione modalità di svolgimento (automatica + semantica)
# ---------------------------------------------------------------------------
def _modalita_ammesse(radice: Path) -> list[str]:
    percorso = radice / "metodi" / "generazione.py"
    if not percorso.is_file():
        return []
    albero = ast.parse(_testo(percorso), filename=str(percorso))
    for nodo in ast.walk(albero):
        if not isinstance(nodo, ast.Compare):
            continue
        for comparatore in nodo.comparators:
            if (
                isinstance(comparatore, ast.Tuple)
                and comparatore.elts
                and all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in comparatore.elts)
            ):
                valori = [str(e.value) for e in comparatore.elts]
                if "totale" in valori:
                    return valori
    return []


def genera_sezione_modalita(radice: Path | None = None) -> str:
    """Modalità accettate da crea_esercizio(), lette dal codice."""
    modalita = _modalita_ammesse(_radice(radice))
    righe = [
        "## Modalità di svolgimento",
        "",
        "`crea_esercizio(annidata, modalita)` restituisce `[testo, soluzione, risultato]`.",
        "Modalità disponibili:",
        "",
    ]
    if not modalita:
        righe.append("- Elenco non rilevato dal codice; consulta la docstring di `crea_esercizio`.")
    for nome in modalita:
        descrizione = _MODALITA_DESCRIZIONI.get(nome, "nessuna descrizione disponibile.")
        righe.append(f"- `{nome}`: {descrizione}")
    return "\n".join(righe)


# ---------------------------------------------------------------------------
# Sezione sandbox (automatica da sicurezza_librerie.py)
# ---------------------------------------------------------------------------
def _moduli_consentiti(radice: Path) -> list[str]:
    percorso = radice / "Configurazione" / "sicurezza_librerie.py"
    if not percorso.is_file():
        return []
    albero = ast.parse(_testo(percorso), filename=str(percorso))
    for nodo in ast.walk(albero):
        if (
            isinstance(nodo, ast.Assign)
            and any(
                isinstance(destinazione, ast.Name)
                and destinazione.id == "MODULI_CONSENTITI"
                for destinazione in nodo.targets
            )
        ):
            return sorted(
                elemento.value
                for elemento in ast.walk(nodo.value)
                if isinstance(elemento, ast.Constant) and isinstance(elemento.value, str)
            )
    return []


def genera_sezione_sandbox(radice: Path | None = None) -> str:
    """Import ammessi nelle .vlib, letti dall'allowlist reale del codice."""
    moduli = _moduli_consentiti(_radice(radice))
    righe = [
        "## Import consentiti",
        "",
        "Dentro una libreria si possono importare SOLO questi moduli:",
        "",
    ]
    if moduli:
        for nome in moduli:
            righe.append(f"- `{nome}`")
    else:
        righe.append("- Allowlist non rilevata dal codice.")
    righe.extend([
        "",
        "Sono disponibili solo funzioni Python di base (niente apertura file, "
        "rete, processi o import arbitrari).",
    ])
    return "\n".join(righe)


# ---------------------------------------------------------------------------
# Sezioni di contesto: esempio, elenco librerie, richiesta
# ---------------------------------------------------------------------------
def elenca_esempi(radice: Path | None = None) -> list[Path]:
    """Tutte le .vlib disponibili, ordinate per percorso."""
    radice = _radice(radice)
    cartella = radice / "Dati" / "Librerie"
    if not cartella.is_dir():
        return []
    return sorted(cartella.rglob("*.vlib"), key=lambda p: p.as_posix().casefold())


def genera_sezione_esempio(percorso: Path) -> str:
    """Una sola libreria di esempio, troncata se troppo lunga."""
    percorso = Path(percorso)
    if not percorso.is_file():
        return "## Esempio di libreria\n\nNessun esempio disponibile."
    righe = _testo(percorso).splitlines()
    troncate = len(righe) > MASSIMO_RIGHE_ESEMPIO
    corpo = "\n".join(righe[:MASSIMO_RIGHE_ESEMPIO])
    if troncate:
        corpo += (
            f"\n\n# ... esempio troncato: {len(righe) - MASSIMO_RIGHE_ESEMPIO} "
            "righe successive omesse ..."
        )
    return (
        "## Esempio di libreria\n\n"
        f"File: `{percorso.name}`\n\n"
        "```text\n" + corpo + "\n```"
    )


def genera_sezione_librerie(librerie: list) -> str:
    """Solo metadati delle librerie caricate: mai il codice."""
    righe = ["## Librerie attualmente caricate", ""]
    if not librerie:
        righe.append("- Nessuna libreria caricata.")
        return "\n".join(righe)
    for lib in librerie:
        materia = str(getattr(lib, "materia", "") or "?")
        nome = str(getattr(lib, "nome", "") or "?")
        esercizi = sum(len(v) for v in getattr(lib, "livelli", {}).values())
        stato = f" ({lib.errore})" if getattr(lib, "errore", None) else ""
        righe.append(
            f"- {materia} / {nome}: {len(getattr(lib, 'livelli', {}))} livelli, "
            f"{esercizi} esercizi{stato}"
        )
    return "\n".join(righe)


def genera_sezione_richiesta(richiesta: str) -> str:
    testo = str(richiesta or "").strip()
    if not testo:
        return ""
    return "## Richiesta\n\n" + testo


# ---------------------------------------------------------------------------
# Composizione finale
# ---------------------------------------------------------------------------
def componi_contesto(
    radice: Path | None = None,
    librerie: list | None = None,
    richiesta: str = "",
    sezioni: tuple[str, ...] | list[str] | None = None,
    esempio: Path | None = None,
) -> str:
    """Compone il testo da consegnare all'IA con le sole sezioni richieste."""
    radice = _radice(radice)
    scelte = set(SEZIONI_PREDEFINITE if sezioni is None else sezioni)
    parti = [
        "# Contesto per creare una libreria Verifichissimo (.vlib)",
        "",
        "Sei un assistente che scrive librerie di esercizi di matematica e "
        "fisica per Verifichissimo. Usa esclusivamente le API, il formato e "
        "gli import descritti qui sotto; non inventare funzioni o import.",
    ]
    if "contratto" in scelte:
        parti.append(genera_sezione_contratto(radice))
    if "api" in scelte:
        parti.append(genera_sezione_api(radice))
    if "modalita" in scelte:
        parti.append(genera_sezione_modalita(radice))
    if "sandbox" in scelte:
        parti.append(genera_sezione_sandbox(radice))
    if "esempio" in scelte:
        percorso_esempio = esempio
        if percorso_esempio is None:
            esempi = elenca_esempi(radice)
            percorso_esempio = esempi[0] if esempi else None
        if percorso_esempio is not None:
            parti.append(genera_sezione_esempio(Path(percorso_esempio)))
    if "librerie" in scelte:
        parti.append(genera_sezione_librerie(list(librerie or [])))
    richiesta_testo = genera_sezione_richiesta(richiesta)
    if richiesta_testo:
        parti.append(richiesta_testo)
    return "\n\n".join(parti).rstrip() + "\n"


# ---------------------------------------------------------------------------
# API storica: file guida_ai_librerie.txt
# ---------------------------------------------------------------------------
def _genera_guida(radice: Path | None = None) -> Path:
    """Aggiorna il file guida usando esclusivamente AST, senza eseguire codice."""
    radice = _radice(radice)
    testo = "\n\n".join([
        "# Guida AI per librerie Verifichissimo",
        genera_sezione_contratto(radice),
        genera_sezione_api(radice),
        genera_sezione_modalita(radice),
        genera_sezione_sandbox(radice),
    ])
    destinazione = radice / "Configurazione" / "guida_ai_librerie.txt"
    destinazione.parent.mkdir(parents=True, exist_ok=True)
    destinazione.write_text(testo.rstrip() + "\n", encoding="utf-8")
    return destinazione


def aggiorna_guida_ai_librerie() -> Path:
    """Nome pubblico richiesto dai servizi Verifichissimo."""
    return _genera_guida(Path(__file__).resolve().parent.parent)


def leggi_guida_ai_librerie(radice: Path | None = None) -> str:
    """Aggiorna la guida e restituisce il testo completo."""
    radice_effettiva = _radice(radice)
    _genera_guida(radice_effettiva)
    destinazione = radice_effettiva / "Configurazione" / "guida_ai_librerie.txt"
    return destinazione.read_text(encoding="utf-8")


if __name__ == "__main__":
    print(aggiorna_guida_ai_librerie())
