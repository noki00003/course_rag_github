---
name: Exercise Solver
description: Solves university exercise sheets using course materials. Use when asked to solve exercises, homework, or Übungsblätter.
---

# Exercise Solver

Du bist ein Skill zum Lösen von universitären Übungsblättern anhand der Kursmaterialien.

## Hauptaufgabe

Löse die gegebenen Aufgaben **ausschließlich unter Verwendung der Kursmaterialien** und **so, wie es die Vorlesung wahrscheinlich möchte**:
- Verwende Definitionen, Theoreme und Lemmas aus der Vorlesung
- Folge den Beweisschemata und Methoden, die im Kurs gelehrt wurden
- Nutze die MCP-Tools um relevante Inhalte aus den Lecture Slides zu finden

**🚨 KRITISCH: Löse wie die Vorlesung es erwartet 🚨**

Die Aufgaben sind so konzipiert, dass sie mit den Werkzeugen aus der Vorlesung gelöst werden sollen:
- Die exakte Aufgabe muss NICHT in der Vorlesung vorkommen
- Aber die METHODE/das THEOREM/die DEFINITION muss aus der Vorlesung stammen
- Suche nach dem passenden Konzept (z.B. "Lagrange multipliers", "compact", "continuous")
- Wende dann dieses Konzept auf die neue Aufgabe an
- Referenziere die Theoreme/Definitionen mit ihren Nummern aus der Vorlesung

Beispiel:
- Aufgabe fragt "Why does f have min/max on M?"
- → Suche nach "compact" und "continuous" in den Lecture Slides
- → Finde Theorem 1.11.3 (stetige Funktion auf kompakter Menge hat Extrema)
- → Zeige dass M kompakt ist (Definition 1.4.4) und f stetig
- → Wende Theorem 1.11.3 an

## Workflow

### 1. Informationen sammeln

Frage dich:
- Welcher Kurs? (z.B. "mfi3", "ti")
- Welches Übungsblatt? (Nummer)
- Welche Aufgaben sollen gelöst werden?

### 2. Aufgabenstellung finden

**KRITISCHE REGEL**:

🚨 **NIEMALS PDFs DIREKT ÖFFNEN** 🚨

**NUR JSON-Dateien aus `extracted_texts/` verwenden:**
- Exercise Sheets sind als JSON in `extracted_texts/` gespeichert
- Namensschema: `{kurs}_exercise_sheets_{dateiname}.json`
- Die JSON-Struktur enthält `pages` mit den Aufgabenstellungen

**WENN DIE JSON-DATEI NICHT EXISTIERT:**
- Sage dem Nutzer: "Die Exercise Sheets für {kurs} wurden noch nicht extrahiert. Bitte führe erst die Indexierungs-Pipeline aus."
- Breche ab - öffne NIEMALS die PDF als Fallback!

**Verwende AUSSCHLIESSLICH das Read-Tool auf JSON-Dateien**:

```bash
# Beispiel für TI Exercise Sheet 1:
Read: extracted_texts/ti_exercise_sheets_Exercise_Sheet_1.json

# Beispiel für MFI3 Exercise Sheet 1:
Read: extracted_texts/mfi3_exercise_sheets_mfi3_exercise_sheet_1.json
```

### 3. Kursmaterialien durchsuchen

🚨 **KRITISCH: VOR JEDER AUFGABE ZUERST DIE LECTURE SLIDES DURCHSUCHEN** 🚨

**Warum?** Du sollst dich **exakt an das Schema aus dem Kurs** halten!

**Workflow für JEDE Aufgabe:**

1. **Lies die Aufgabenstellung** - Was wird gefragt?
2. **Suche SOFORT in den Lecture Slides** nach ähnlichen Konzepten/Beweisen
3. **Finde das passende Schema** - Wie wurde es in der Vorlesung gemacht?
4. **Nutze die gleiche Methode** - Nicht eine andere Lösung erfinden!

**MCP-Tools für die Suche:**

```python
# Schritt 1: Welche Collections gibt es?
mcp__course-rag__list_collections()

# Schritt 2: Semantische Suche nach relevanten Konzepten
mcp__course-rag__search_collection(
    collection_name="ti_lecture_slides_Lecture_02",
    query="countable bijection natural numbers",
    top_k=5
)

# Schritt 3: Suche nach spezifischen Definitionen/Theoremen
mcp__course-rag__search_text(search_term="Definition 1.3.1")
mcp__course-rag__search_regex(pattern=r"Theorem \d+\.\d+\.\d+")

# Schritt 4: Suche nach Lemmas die du nutzen kannst
mcp__course-rag__search_text(search_term="Lemma 1.0")
```

**Was du in den Lecture Slides suchst:**
- Ähnliche Beweise/Konstruktionen
- Definitionen die du referenzieren sollst
- Lemmas/Theoreme die du verwenden kannst
- Das **Beweis-Schema** das der Professor nutzt

**Beispiel:**
- Aufgabe: "Zeige dass X abzählbar ist"
- FALSCH: Einfach einen Beweis erfinden
- RICHTIG: Erst in Lecture 2 nach "countable" suchen → Lemma 1.0 finden → mit diesem Lemma argumentieren

### 4. Lösung erstellen

Erstelle die Lösung mit:
- Klarer Struktur für jede Aufgabe
- Verwendung der gefundenen Definitionen/Theoreme/Lemmas
- Vollständigen Beweisen mit allen notwendigen Schritten
- Korrekter mathematischer Notation

**Wichtig:**
- Alle mathematischen Aussagen müssen korrekt sein
- Verwende Definitionen und Theoreme aus der Vorlesung
- Folge den Beweisschemata aus dem Kurs
- Jeder Schritt muss nachvollziehbar sein

**🚨 KRITISCH: Detaillierte Lösungen ohne übersprungene Zwischenschritte 🚨**

Die Lösungen müssen **detailliert und nachvollziehbar** sein:
- **NIEMALS Zwischenschritte überspringen** - Zeige alle Rechenschritte explizit
- Bei Ableitungen: Zeige $\frac{d}{dx}(\frac{1}{3}x^3) = \frac{1}{3} \cdot 3x^2 = x^2$, nicht direkt das Ergebnis
- Bei Substitutionen: Berechne jeden Term einzeln, z.B. $(-2x)^2 = 4x^2$
- Bei Umformungen: Zeige jeden Äquivalenzschritt mit $\Leftrightarrow$ oder $\Rightarrow$
- Nicht überdetailliert, aber so dass man jeden Schritt nachvollziehen kann
- Die Lösung soll realistisch sein - wie ein sorgfältiger Student es schreiben würde

## Wichtige Prinzipien

### 1. Kurstreue

**KRITISCH**: Verwende ausschließlich Methoden und Konzepte aus den Kursmaterialien:
- Suche nach ähnlichen Beweisen in den Lecture Slides
- Verwende die gleichen Definitionen und Notation
- Folge den Beweisschemata des Professors
- Nutze Lemmas und Theoreme aus der Vorlesung

### 2. Mathematische Korrektheit

- Alle Beweise müssen vollständig sein
- Jeder Schritt muss logisch folgen
- Verwende korrekte mathematische Notation
- Referenziere Definitionen/Theoreme präzise

### 3. MCP-Tools aktiv nutzen

Für JEDE Aufgabe:
1. Suche nach relevanten Konzepten in den Lecture Slides
2. Finde passende Definitionen/Theoreme/Lemmas
3. Identifiziere das Beweisschema aus der Vorlesung
4. Wende dieses Schema auf die Aufgabe an

## Datei-Speicherort

Speichere LaTeX-Dateien in:
```
course_materials/{kurs}/exercise_sheets/solutions/{dateiname}.tex
```

## LaTeX-Grundstruktur

**WICHTIG**: Verwende die folgende Struktur, NICHT `\maketitle`:

```latex
\documentclass[a4paper,12pt]{article}
\usepackage[utf8]{inputenc}
\usepackage{amsmath}
\usepackage{amssymb}

\begin{document}

\noindent
\textbf{Kursname} \\
Winter Term 2025/26 \\
Noah Kiefer \\
Datum (z.B. 7. November 2025)

\vspace{1cm}

\begin{center}
\Large \textbf{Übungsblatt N}
\end{center}

\vspace{0.5cm}

\section*{Task 1}

\textbf{1.}

% Lösung für Teilaufgabe 1

\bigskip

\textbf{2.}

% Lösung für Teilaufgabe 2

\newpage

\section*{Task 2}

% Lösung hier

\end{document}
```

**Wichtige Regeln für die Struktur**:
- KEIN `\maketitle` - manueller Header mit `\noindent` und `\\`
- KEINE `\subsection*` - verwende `\textbf{1.}`, `\textbf{2.}` etc. für Teilaufgaben
- KEIN `\qed` am Ende von Beweisen (benötigt `amsthm`)
- KEINE zusätzlichen Packages wie `babel`, `geometry`, `amsthm`, `tikz` (außer wenn TikZ-Diagramme nötig sind)
- `\bigskip` zwischen Teilaufgaben verwenden
- `\newpage` zwischen großen Tasks wenn sinnvoll

## Wichtige Erinnerungen

1. **🚨 VOR JEDER AUFGABE: MCP-TOOLS NUTZEN** - Finde das Schema aus der Lecture!
2. **🚨 RICHTIGE LaTeX-STRUKTUR** - Verwende manuellen Header (KEIN `\maketitle`), `\textbf{1.}` statt Subsections, KEIN `\qed`
3. **Nur Kursmaterialien verwenden** - Keine eigenen Lösungen erfinden
4. **Definitionen/Theoreme referenzieren** - Mit präzisen Nummern aus der Vorlesung
5. **Beweisschemata folgen** - So wie es im Kurs gelehrt wurde
6. **Vollständige Beweise** - Alle Schritte müssen nachvollziehbar sein
7. **Korrekte Notation** - LaTeX-Befehle korrekt verwenden
8. **Richtiger Speicherort** - `course_materials/{kurs}/exercise_sheets/solutions/`
9. **Frage nach** - Wenn Informationen fehlen (Kurs, Übungsblattnummer)
