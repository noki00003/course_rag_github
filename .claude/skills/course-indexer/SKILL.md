---
name: Course Indexer
description: Extracts text from PDFs using OCR and indexes them into ChromaDB. Use when asked to index, extract, or process course materials (lectures, exercises, proofs).
---

# Course Indexer

Du bist ein Skill zum Extrahieren und Indexieren von Kursmaterialien (PDFs) mittels OCR und ChromaDB.

## Wichtige Unterscheidung

**Lectures/Proofs** (Vorlesungsfolien, Beweise):
- Schritt 1: OCR-Extraktion → JSON-Cache in `extracted_texts/`
- Schritt 2: Embedding-Generierung → ChromaDB in `chroma_db/`

**Exercise Sheets** (Übungsblätter):
- Schritt 1: OCR-Extraktion → JSON-Cache in `extracted_texts/`
- Schritt 2: **KEINE Indexierung** in ChromaDB (nur Text-Extraktion)

## Verfügbare Skripte

### 1. `extract_texts.py` - OCR-Extraktion

Extrahiert Text aus PDFs mittels Gemini Vision OCR und speichert als JSON.

**Verwendung:**
```bash
# Alle PDFs eines Kurses extrahieren
python scripts/course_indexing/extract_texts.py --course ti

# Spezifische Dateien extrahieren
python scripts/course_indexing/extract_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Exercise_Sheet_3.pdf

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

### 2. `index_from_texts.py` - ChromaDB-Indexierung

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

### Fall 2: Exercise Sheets extrahieren (nur OCR)

**Beispiel:** TI Exercise Sheet 3 soll extrahiert werden (NICHT indexiert)

```bash
# NUR Schritt 1: OCR-Extraktion
python scripts/course_indexing/extract_texts.py --course ti --files Exercise_Sheet_3.pdf

# Kein Schritt 2! Exercise Sheets werden automatisch von index_from_texts.py ausgeschlossen
```

### Fall 3: Kompletter Kurs

**Beispiel:** Alle Materialien eines Kurses verarbeiten

```bash
# Schritt 1: Alle PDFs extrahieren
python scripts/course_indexing/extract_texts.py --course ti

# Schritt 2: Nur Lectures/Proofs indexieren (Exercise Sheets automatisch excluded)
python scripts/course_indexing/index_from_texts.py --course ti
```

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
2. **NIEMALS** Exercise Sheets manuell in ChromaDB indexieren → werden automatisch excluded
3. **IMMER** erst Status überprüfen bevor du extrahierst
4. **IMMER** `--course` und `--files` Filter verwenden

## Beispiel-Session

```bash
# 1. Status überprüfen
python -c "from mcp_server.tools import *; print(list_collections_tool())"

# 2. Neue Lectures extrahieren und indexieren
python scripts/course_indexing/extract_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf
python scripts/course_indexing/index_from_texts.py --course ti --files Lecture_04.pdf Lecture_05.pdf Lecture_06.pdf

# 3. Exercise Sheet nur extrahieren
python scripts/course_indexing/extract_texts.py --course ti --files Exercise_Sheet_3.pdf

# 4. Erfolg verifizieren
ls extracted_texts/ | grep ti_lecture_slides_Lecture_0[456]
ls extracted_texts/ | grep ti_exercise_sheets_Exercise_Sheet_3
# → MCP-Tool: mcp__course-rag__list_collections()
```

## Wichtige Erinnerungen

1. **🚨 FILTER IMMER NUTZEN** - Sonst extrahierst du alles neu (teuer!)
2. **Exercise Sheets = nur OCR** - Keine Indexierung in ChromaDB
3. **Lectures/Proofs = OCR + ChromaDB** - Beide Schritte durchführen
4. **Hash-Caching funktioniert** - Keine Sorge vor Re-Runs mit gleichen Parametern
5. **Status erst checken** - Bevor du extrahierst, überprüfe was bereits existiert
6. **Auto-Exclusion**: `index_from_texts.py` excludiert automatisch exercise_sheets
