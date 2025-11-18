# CLAUDE.md

Diese Datei bietet Anleitung für Claude Code (claude.ai/code) bei der Arbeit mit Code in diesem Repository.

## Projektübersicht

Course RAG - Ein MCP (Model Context Protocol) Server für universitäre Kursarbeit. Das System extrahiert Text aus PDF-Kursmaterialien mittels OCR (Gemini Vision), indexiert sie in ChromaDB mit Embeddings (text-embedding-005) und stellt Such-Tools über MCP bereit, die von Claude direkt genutzt werden können.

## Entwicklungs-Befehle

### MCP-Server starten

Der MCP-Server wird automatisch von Claude Code gestartet, wenn er in der MCP-Konfiguration eingetragen ist. Für manuelle Tests:

```bash
# MCP-Server direkt ausführen
python -m mcp_server.server
```

### Indexierungs-Pipeline

Der Indexierungsprozess ist eine 2-Schritt-Pipeline, die teure OCR von Embedding-Generierung trennt:

```bash
# Komplette Indexierung (empfohlen)
python scripts/course_indexing/index_all.py

# Test-Modus (nur erste N Seiten pro PDF)
python scripts/course_indexing/index_all.py 5

# Einzelne Schritte (falls benötigt)
python scripts/course_indexing/extract_texts.py      # Schritt 1: OCR-Extraktion → JSON
python scripts/course_indexing/index_from_texts.py   # Schritt 2: JSON → Embeddings → ChromaDB
```

### LaTeX zu PDF kompilieren

Für Übungsblatt-Lösungen gibt es ein Compile-Skript:

```bash
# Einzelne .tex Datei kompilieren
python scripts/utils/compile_latex.py course_materials/mfi3/exercise_sheets/solutions/exercise_sheet_2.tex

# Alle .tex Dateien im Projekt kompilieren
python scripts/utils/compile_latex.py --all
```

Das Skript:
- Kompiliert .tex Dateien aus `course_materials/{kurs}/exercise_sheets/solutions/`
- Speichert PDFs automatisch in `pdfs/{kurs}/` (z.B. `pdfs/mfi3/exercise_sheet_2.pdf`)
- Führt 2 Durchläufe für Referenzen durch
- Löscht automatisch Hilfsdateien (.aux, .log, etc.)

## Architektur

### Kern-Datenfluss

1. **Input**: PDF-Dateien in `course_materials/mfi3/` (lecture_slides, proofs, exercises)
2. **Extraktion**: Gemini Vision OCR → JSON-Cache in `extracted_texts/` (OCR-Cache)
3. **Indexierung**: Text-Embedding (text-embedding-005) → ChromaDB in `chroma_db/`
4. **Server-Start**: ChromaDB → Text-Extraktion → `chromadb_texts/` (Regenerierbarer Cache)
5. **Query**: Claude → MCP-Tool-Aufruf → Vektorsuche/Textsuche → Kontext-Abruf → Antwort

### Schlüssel-Komponenten

**`mcp_server/server.py`** - FastMCP Server
- Registriert alle MCP-Tools für Claude
- Stellt Resources bereit (Collection-Metadaten, etc.)
- Regeneriert `chromadb_texts/` Cache beim Server-Start
- Läuft als Hintergrundprozess für Claude Code

**`mcp_server/chromadb_cache.py`** - Cache-Regenerierung
- `regenerate_cache()`: Extrahiert Texte aus ChromaDB → `chromadb_texts/`
- Wird automatisch beim MCP-Server-Start ausgeführt
- Löscht und regeneriert Cache komplett (1-2 Sekunden)
- Erstellt flache JSON-Struktur (eine Datei pro Collection)

**`mcp_server/tools.py`** - MCP-Tool-Implementierungen
- `search_collection_tool()`: Einzelne Collection-Suche mit Kontext-Erweiterung (N-1, N, N+1)
- `search_multiple_collections_tool()`: Multi-Collection-Suche mit Relevanz-Ranking
- `search_text_in_materials()`: Exakte Textsuche (nutzt `chromadb_texts/`, Fallback auf `extracted_texts/`)
- `regex_search_materials()`: Regex-basierte Suche (nutzt `chromadb_texts/`, Fallback auf `extracted_texts/`)
- `list_collections_tool()`: Listet alle verfügbaren Collections
- `get_collection_info_tool()`: Detailinfos zu einer Collection
- `get_chunk_by_index_tool()`: Ruft spezifischen Chunk ab

**Indexierungs-Skripte** (`scripts/course_indexing/`)
- Hash-basiertes Caching: Überspringt unveränderte Dateien mittels SHA256
- Parallele OCR: Verarbeitet PDF-Seiten in Batches (10 Seiten/Batch)
- Chunk-Strategie: 1 PDF-Seite = 1 Chunk (perfekte Synchronisation)
- Smartes Batching: Token-bewusstes Batching für Embedding-API (~10K Tokens/Batch)
- Eine Collection pro PDF-Datei für granulare Auswahl

**Utility-Skripte** (`scripts/utils/`)
- `cost_estimator.py`: Schätzt API-Kosten für OCR und Embeddings
- `compile_latex.py`: Kompiliert .tex Dateien zu PDFs (Output: `pdfs/{kurs}/`)

## Verzeichnisstruktur

```
course_rag/
├── mcp_server/              # MCP-Server (FastMCP)
│   ├── server.py           # Server-Definition mit Tool-Registrierung
│   ├── chromadb_cache.py   # Cache-Regenerierung aus ChromaDB
│   └── tools.py            # Tool-Implementierungen
├── scripts/                 # Indexierungs-Pipeline
│   ├── course_indexing/    # OCR & Embedding-Scripts
│   ├── exercise_extraction/# Exercise-spezifische Tools
│   └── utils/              # Hilfs-Tools (Kostenschätzung, etc.)
├── course_materials/        # Input: PDF-Dateien
│   └── mfi3/               # Kurs-spezifischer Ordner
│       ├── lecture_slides/
│       ├── proofs/
│       └── exercises/
├── extracted_texts/         # OCR-Cache: JSON-Texte von OCR (persistent)
│   └── mfi3/               # Hierarchische Struktur
│       ├── lecture_slides/json/
│       ├── proofs/json/
│       └── exercises/json/
├── chromadb_texts/          # Such-Cache: Aus ChromaDB regeneriert (beim Start)
│   ├── mfi3_lecture_slides_1.json  # Flache Struktur
│   ├── mfi3_proofs_Proofs.json
│   └── ...
├── chroma_db/              # Datenbank: ChromaDB Vector Store
├── pdfs/                   # Output: Kompilierte PDFs
│   ├── mfi3/               # PDFs für MFI3 (exercise_sheet_1.pdf, etc.)
│   └── ti/                 # PDFs für TI
└── .env                    # Umgebungsvariablen
```

## Umgebungskonfiguration

Erforderliche `.env`-Variablen:
```bash
GOOGLE_CLOUD_PROJECT=deine-projekt-id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_GENAI_USE_VERTEXAI=True
GEMINI_MODEL=gemini-2.5-flash
```

Optionale `.env`-Variablen:
```bash
CHROMA_DB_PATH=./chroma_db              # ChromaDB Speicherort (Standard: ./chroma_db)
CHROMADB_TEXTS_PATH=./chromadb_texts    # Such-Cache Speicherort (Standard: ./chromadb_texts)
EXTRACTED_TEXTS_PATH=./extracted_texts  # OCR-Cache Speicherort (Standard: ./extracted_texts)
```

## Collection-Namenskonvention

Collections folgen dem Muster: `{kurs}_{ordner}_{dateiname}`
- Beispiel: `mfi3_lecture_slides_1`
- Ermöglicht strukturiertes Mapping: Kurs → Materialtyp → Dokument
- Jede PDF → separate Collection für granulare Auswahl

## Such-Strategie für Claude

Claude sollte beim Durchsuchen:
1. Deutsche Fragen in englische Keywords übersetzen (z.B. "Aufgabe 1" → "Exercise 1")
2. Präzise Keywords verwenden, nicht ganze Sätze
3. Bei Bedarf mehrere Such-Tools mit verschiedenen Begriffen aufrufen
4. Antworten auf Deutsch mit Markdown + LaTeX formatieren

**Verfügbare Such-Methoden:**
- **Semantische Suche**: `search_collection` / `search_multiple_collections` für konzeptuelle Fragen
- **Exakte Suche**: `search_text` für präzise Referenzen (Definition 1.3.1, Exercise 1)
- **Pattern-Suche**: `search_regex` für strukturierte Queries (alle Definitionen, alle Theoreme)

## Cache-System

Das System verwendet ein **zweistufiges Cache-System** für optimale Performance und Flexibilität:

### 1. OCR-Cache: `extracted_texts/` (Persistent)
- **Zweck**: Teure OCR-Ergebnisse permanent speichern
- **Quelle**: Gemini Vision OCR
- **Struktur**: Hierarchisch (`mfi3/lecture_slides/json/*.json`)
- **Format**: JSON mit vollständigen Seiten
- **Wann gelöscht**: Nie (außer manuell) - kostbare OCR-Daten!
- **Re-Generierung**: Nur via OCR-Pipeline (`extract_texts.py`)

### 2. Such-Cache: `chromadb_texts/` (Regenerierbar)
- **Zweck**: Schnelle Text-/Regex-Suche ermöglichen
- **Quelle**: ChromaDB (aus bereits indexierten Chunks)
- **Struktur**: Flach (eine JSON pro Collection)
- **Format**: JSON mit "pages" (tatsächlich Chunks)
- **Wann gelöscht**: Bei jedem MCP-Server-Start
- **Re-Generierung**: Automatisch beim Server-Start (1-2 Sekunden, kostenfrei)

### Warum zwei Caches?

1. **OCR ist teuer** → `extracted_texts/` bewahrt teure OCR-Ergebnisse
2. **Text-Suche braucht Volltext** → `chromadb_texts/` stellt Texte für Such-Tools bereit
3. **ChromaDB kann verloren gehen** → `extracted_texts/` ermöglicht Re-Indexierung ohne OCR
4. **Flexibilität** → `chromadb_texts/` kann jederzeit neu generiert werden

### Fallback-Mechanismus

Die Such-Tools (`search_text`, `search_regex`) verwenden intelligenten Fallback:
1. **Primär**: Sucht in `chromadb_texts/` (wenn vorhanden und nicht leer)
2. **Fallback**: Sucht in `extracted_texts/` (wenn `chromadb_texts/` fehlt)

Dies ermöglicht Robustheit, falls die Cache-Regenerierung fehlschlägt.

## Wichtige Hinweise

- **Sprache**: Nutzer fragen auf Deutsch, Kursmaterialien sind auf Englisch/mathematischer Notation
- **Kontext-Erweiterung**: Suchergebnisse enthalten automatisch benachbarte Chunks (N-1, N, N+1) für besseren Kontext
- **Kostenoptimierung**: OCR-Ergebnisse als JSON gecacht → Re-Indexierung ist günstig
- **MCP-Integration**: Alle Tools sind direkt von Claude aus aufrufbar ohne externes Interface
- **Chunk-Strategie**: **1 PDF-Seite = 1 Chunk** (seit 2025-10-22)
  - Jede PDF-Seite wird zu genau einem Chunk indexiert
  - `chunk_index` entspricht der Position (0-indexed)
  - `page_number` entspricht der PDF-Seitennummer (1-indexed)
  - Ermöglicht perfekte Synchronisation zwischen PDF-Seiten und Chunks
- **Cache-Regenerierung**: `chromadb_texts/` wird bei jedem Server-Start neu erstellt (schnell & kostenfrei)

## MCP-Server-Setup

Siehe `MCP_SERVER_SETUP.md` für detaillierte Anleitung zur Installation und Konfiguration des MCP-Servers in Claude Desktop oder Claude Code.
