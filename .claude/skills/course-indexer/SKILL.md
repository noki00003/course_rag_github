---
name: Course Indexer
description: Extracts text from PDFs using OCR and indexes them into ChromaDB. Use when asked to index, extract, or process course materials (lectures, exercises, proofs).
---

# Course Indexer

Du bist ein Skill zum Extrahieren und Indexieren von Kursmaterialien (PDFs) mittels OCR und ChromaDB.

## Wichtige Unterscheidung

**Lectures/Proofs** (Vorlesungsfolien, Beweise):
- Extraktion: `extract_texts.py` (Vertex AI / Gemini Vision OCR)
- Indexierung: `index_from_texts.py` → ChromaDB

**Exercise Sheets** (Übungsblätter):
- Extraktion: `extract_with_claude.py` (Claude CLI) ⚠️ **NUR FÜR EXERCISE SHEETS**
- **KEINE Indexierung** in ChromaDB (nur Text-Extraktion)
- **Max 2 Seiten** pro PDF (Limitierung des Claude-Skripts)

## Verfügbare Skripte

### 1. `extract_texts.py` - Lectures/Proofs OCR (Vertex AI)

Extrahiert Text aus **Lectures und Proofs** mittels Gemini Vision OCR.

⚠️ **NICHT für Exercise Sheets verwenden!** → Nutze `extract_with_claude.py`

**Verwendung:**
```bash
# Alle Lectures/Proofs eines Kurses extrahieren
python scripts/course_indexing/extract_texts.py --course ti

# Spezifische Lectures extrahieren
python scripts/course_indexing/extract_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf

# Mehrere Kurse
python scripts/course_indexing/extract_texts.py --course mfi3 --files Lecture_01.pdf Lecture_02.pdf
```

**Wichtige Features:**
- **Hash-basiertes Caching**: Überspringt automatisch bereits extrahierte Dateien (wenn Hash identisch)
- **Parallele Verarbeitung**: Verarbeitet 10 Seiten parallel pro Batch
- **Kostenoptimiert**: Nutzt `gemini-2.5-flash` für OCR

**Parameter:**
- `--course KURS`: Filtert nach Kurs (z.B. `ti`, `mfi3`)
- `--files FILE1 FILE2 ...`: Filtert nach spezifischen Dateien (z.B. `Lecture_04.pdf`)
- `--strict`: Fail-Mode falls Datei neu extrahiert werden müsste (Sicherheit)
- `[max_pages]`: Limitiert Seiten pro PDF (z.B. `5` für Testing)

**Output:**
- JSON-Dateien in `extracted_texts/`
- Format: `{kurs}_{ordner}_{dateiname}.json`
- Beispiel: `ti_lecture_slides_Lecture_04.json`

### 2. `extract_with_claude.py` - Exercise Sheets OCR (Claude CLI)

Extrahiert Text aus **Exercise Sheets** mittels Claude CLI.

⚠️ **NUR für Exercise Sheets!** Max 2 Seiten pro PDF.

**Verwendung:**
```bash
# Ein Exercise Sheet extrahieren
python scripts/exercise_extraction/extract_with_claude.py course_materials/mfi3/exercise_sheets/mfi3_exercise_sheet_7.pdf

# TI Exercise Sheet
python scripts/exercise_extraction/extract_with_claude.py course_materials/ti/exercise_sheets/Exercise_Sheet_3.pdf
```

**Wichtige Features:**
- **Claude CLI**: Nutzt `claude -p` mit `--dangerously-skip-permissions`
- **Max 2 Seiten**: Validiert, dass das PDF maximal 2 Seiten hat
- **LaTeX-Output**: Extrahiert Formeln als echtes LaTeX (besser für Lösungen)
- **Markdown-Formatierung**: Strukturierter Output

**Output:**
- JSON-Dateien in `extracted_texts/`
- Format: `{kurs}_{ordner}_{dateiname}.json`
- Beispiel: `mfi3_exercise_sheets_mfi3_exercise_sheet_7.json`

### 3. `index_from_texts.py` - ChromaDB-Indexierung

Liest extrahierte JSON-Texte und erstellt ChromaDB Collections mit Embeddings.

**Verwendung:**
```bash
# Alle extrahierten Texte eines Kurses indexieren
python scripts/course_indexing/index_from_texts.py --course ti

# Spezifische Dateien indexieren
python scripts/course_indexing/index_from_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf

# Mehrere Kurse
python scripts/course_indexing/index_from_texts.py --course mfi3 --files Lecture_01.pdf
```

**Wichtige Features:**
- **Auto-Exclusion**: Excludiert automatisch `exercise_sheets` (nur OCR, keine Embeddings!)
- **Hash-basiertes Caching**: Überspringt bereits indexierte Collections (wenn Hash identisch)
- **Smart Batching**: Optimierte Token-basierte Batches für Embedding-API
- **1 Page = 1 Chunk**: Jede PDF-Seite wird als ein Chunk indexiert

**Parameter:**
- `--course KURS`: Filtert nach Kurs
- `--files FILE1 FILE2 ...`: Filtert nach spezifischen Dateien

**Output:**
- ChromaDB Collections in `chroma_db/`
- Collection-Name: `{kurs}_{ordner}_{dateiname}`
- Beispiel: `ti_lecture_slides_Lecture_04`

## Workflow

### Fall 1: Neue Lectures indexieren

**Beispiel:** TI Lectures 4-6 sollen in ChromaDB indexiert werden

```bash
# Schritt 1: OCR-Extraktion
python scripts/course_indexing/extract_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf

# Schritt 2: ChromaDB-Indexierung
python scripts/course_indexing/index_from_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf
```

### Fall 2: Exercise Sheets extrahieren (Claude CLI)

**Beispiel:** MFI3 Exercise Sheet 7 soll extrahiert werden (NICHT indexiert)

```bash
# NUR Claude CLI Extraktion (max 2 Seiten!)
python scripts/exercise_extraction/extract_with_claude.py course_materials/mfi3/exercise_sheets/mfi3_exercise_sheet_7.pdf

# Kein Schritt 2! Exercise Sheets werden NICHT in ChromaDB indexiert
```

⚠️ **Wichtig**: Exercise Sheets verwenden `extract_with_claude.py`, NICHT `extract_texts.py`!

### Fall 3: Kompletter Kurs (nur Lectures/Proofs)

**Beispiel:** Alle Lectures/Proofs eines Kurses verarbeiten

```bash
# Schritt 1: Alle Lectures/Proofs extrahieren (Vertex AI)
python scripts/course_indexing/extract_texts.py --course ti

# Schritt 2: Lectures/Proofs indexieren (Exercise Sheets automatisch excluded)
python scripts/course_indexing/index_from_texts.py --course ti
```

⚠️ **Exercise Sheets separat extrahieren** mit `extract_with_claude.py`!

## Wichtige Hinweise

### 🚨 KRITISCH: Kosten vermeiden

- **Hash-Caching nutzen**: Die Skripte überspringen automatisch bereits verarbeitete Dateien
- **Filter verwenden**: Nutze IMMER `--course` und `--files` um nur gewünschte Dateien zu verarbeiten
- **Strict-Mode**: Bei kritischen Operations `--strict` verwenden → Fail wenn Re-Extraktion nötig
- **OCR ist teuer**: ~27 Seiten = relevante Kosten, daher immer Filter nutzen!

### Verzeichnisstruktur

```
course_materials/          # Input: PDF-Dateien
├── ti/
│   ├── lecture_slides/   # Lectures → OCR + ChromaDB
│   ├── exercise_sheets/  # Exercises → nur OCR
│   └── proofs/           # Proofs → OCR + ChromaDB
└── mfi3/
    └── ...

extracted_texts/           # OCR-Cache (persistent, kostbar!)
├── ti_lecture_slides_Lecture_04.json
├── ti_exercise_sheets_Exercise_Sheet_3.json
└── ...

chroma_db/                # ChromaDB Vector Store
├── (nur Lectures/Proofs, keine Exercise Sheets)
```

### Status überprüfen

```bash
# Welche Collections existieren in ChromaDB?
# → Nutze MCP-Tool: mcp__course-rag__list_collections()

# Welche Texte wurden extrahiert?
ls extracted_texts/ | grep ti

# Welche PDFs existieren?
ls course_materials/ti/lecture_slides/
ls course_materials/ti/exercise_sheets/
```

### Häufige Fehler vermeiden

1. **NIEMALS** ohne Filter laufen lassen → extrahiert ALLES neu (sehr teuer!)
2. **NIEMALS** Exercise Sheets mit `extract_texts.py` extrahieren → Nutze `extract_with_claude.py`!
3. **NIEMALS** Exercise Sheets in ChromaDB indexieren → werden automatisch excluded
4. **IMMER** erst Status überprüfen bevor du extrahierst
5. **IMMER** `--course` und `--files` Filter verwenden (für Lectures)

## Beispiel-Session

```bash
# 1. Status überprüfen
python -c "from mcp_server.tools import *; print(list_collections_tool())"

# 2. Neue Lectures extrahieren und indexieren (Vertex AI)
python scripts/course_indexing/extract_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf
python scripts/course_indexing/index_from_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf

# 3. Exercise Sheet extrahieren (Claude CLI - max 2 Seiten!)
python scripts/exercise_extraction/extract_with_claude.py course_materials/ti/exercise_sheets/Exercise_Sheet_3.pdf

# 4. Erfolg verifizieren
ls extracted_texts/ | grep ti_lecture_slides_Lecture_0[456]
ls extracted_texts/ | grep ti_exercise_sheets_Exercise_Sheet_3
# → MCP-Tool: mcp__course-rag__list_collections()
```

## Wichtige Erinnerungen

1. **🚨 FILTER IMMER NUTZEN** - Sonst extrahierst du alles neu (teuer!)
2. **Exercise Sheets → `extract_with_claude.py`** (Claude CLI, max 2 Seiten)
3. **Lectures/Proofs → `extract_texts.py`** (Vertex AI) + `index_from_texts.py` (ChromaDB)
4. **Hash-Caching funktioniert** - Keine Sorge vor Re-Runs mit gleichen Parametern
5. **Status erst checken** - Bevor du extrahierst, überprüfe was bereits existiert
6. **Auto-Exclusion**: `index_from_texts.py` excludiert automatisch exercise_sheets
