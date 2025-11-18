# Scripts

Diese Skripte bereiten PDF-Dokumente für das RAG-System vor und bieten Hilfsfunktionen.

## Ordnerstruktur

```
scripts/
├── course_indexing/          # Kurs-Indexierung (lecture_slides, proofs)
│   ├── extract_texts.py      # Text-Extraktion mit Gemini OCR (Schritt 1)
│   ├── index_from_texts.py   # Indexierung in ChromaDB (Schritt 2)
│   └── index_all.py          # Komplette Pipeline (empfohlen)
├── exercise_extraction/      # Exercise Sheet Extraktion
│   └── extract_exercise.py   # Extraktion von Übungsblättern
└── utils/                    # Hilfsfunktionen
    └── cost_estimator.py     # Kostenberechnung
```

## Verwendung

### 1. Kurs-Indexierung (Lecture Slides, Proofs)

**Komplette Indexierung (empfohlen):**

```bash
# Vom Projekt-Root aus:
python scripts/course_indexing/index_all.py

# Oder für Tests (nur erste 5 Seiten):
python scripts/course_indexing/index_all.py 5
```

**Einzelne Schritte:**

```bash
# Nur Text-Extraktion
python scripts/course_indexing/extract_texts.py

# Nur Indexierung (wenn Texte bereits extrahiert sind)
python scripts/course_indexing/index_from_texts.py
```

**Was passiert:**
- **Input**: `course_materials/mfi3/lecture_slides/` und `course_materials/mfi3/proofs/`
- **Zwischenspeicher**: `extracted_texts/*.json`
- **Output**: `chroma_db/` (Vector Database)

### 2. Exercise Sheet Extraktion

Extrahiert Text aus Übungsblättern für spätere Verwendung (z.B. Copy-Paste):

```bash
# Standard: mfi3/exercise_sheets
python scripts/exercise_extraction/extract_exercise.py

# Anderer Ordner:
python scripts/exercise_extraction/extract_exercise.py --folder course_materials/other_course/exercises
```

**Was passiert:**
- **Input**: PDF-Dateien im angegebenen Ordner (default: `course_materials/mfi3/exercise_sheets/`)
- **Output**:
  - `extracted_texts/exercises/json/*.json` - Strukturierte JSON-Dateien mit Metadata
  - `extracted_texts/exercises/txt/*.txt` - Einfache Textdateien (ideal für Copy-Paste)

**Inkrementelle Verarbeitung:**
- Nur neue oder geänderte PDFs werden extrahiert
- SHA256-Hash-basiertes Caching
- Einfach neue PDFs hinzufügen und erneut laufen lassen

## Kosten sparen

Alle Skripte nutzen intelligentes Caching:
- SHA256-Hash-Checks überspringen unveränderte Dateien
- OCR-Ergebnisse werden als JSON gespeichert (günstige Re-Indexierung)
- Nur neue/geänderte Dateien werden verarbeitet
