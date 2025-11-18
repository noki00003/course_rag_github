#!/usr/bin/env python3
"""
Exercise Sheet Splitter

Teilt ein Exercise Sheet mit mehreren Tasks in separate PDF-Dateien auf.
Jede Task bekommt ihren eigenen Header und wird als separate PDF erstellt.

Usage:
    python split_exercise_sheet.py <latex_file> --output-dir <dir>
"""

import subprocess
import argparse
import sys
import re
import tempfile
import shutil
from pathlib import Path


def extract_preamble_and_header(content: str) -> tuple[str, str]:
    """
    Extrahiert Preamble und Header aus der LaTeX-Datei.

    Returns:
        (preamble, header) - Preamble bis \begin{document}, Header danach bis erste Section
    """
    # Finde \begin{document}
    begin_doc_match = re.search(r'\\begin\{document\}', content)
    if not begin_doc_match:
        raise ValueError("Kein \\begin{document} gefunden!")

    preamble = content[:begin_doc_match.end()]

    # Finde erste \section*
    after_begin = content[begin_doc_match.end():]
    section_match = re.search(r'\\section\*', after_begin)
    if not section_match:
        raise ValueError("Keine \\section* gefunden!")

    header = after_begin[:section_match.start()]

    return preamble, header


def extract_tasks(content: str) -> list[tuple[str, str]]:
    """
    Extrahiert alle Tasks aus der LaTeX-Datei.

    Returns:
        Liste von (task_name, task_content) Tupeln
    """
    tasks = []

    # Finde alle \section* Definitionen
    sections = list(re.finditer(r'\\section\*\{(.*?)\}', content))

    for i, section_match in enumerate(sections):
        task_name = section_match.group(1)
        start = section_match.start()

        # Ende ist entweder nächste Section oder \end{document}
        if i + 1 < len(sections):
            end = sections[i + 1].start()
        else:
            end_doc_match = re.search(r'\\end\{document\}', content[start:])
            if end_doc_match:
                end = start + end_doc_match.start()
            else:
                end = len(content)

        task_content = content[start:end]
        # Entferne \newpage am Ende falls vorhanden
        task_content = re.sub(r'\\newpage\s*$', '', task_content)

        tasks.append((task_name, task_content))

    return tasks


def create_single_task_tex(preamble: str, header: str, task_content: str) -> str:
    """
    Erstellt eine vollständige LaTeX-Datei für eine einzelne Task.
    """
    return f"{preamble}\n\n{header}\n\n{task_content}\n\n\\end{{document}}\n"


def compile_latex(tex_file: Path, output_dir: Path) -> bool:
    """
    Kompiliert eine LaTeX-Datei zu PDF.

    Returns:
        True wenn erfolgreich, False bei Fehler
    """
    cmd = [
        "pdflatex",
        "-interaction=nonstopmode",
        f"-output-directory={output_dir}",
        str(tex_file)
    ]

    # 2 Durchläufe für Referenzen
    for _ in range(2):
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=tex_file.parent
        )

        if result.returncode != 0:
            print(f"  Error: Kompilierung fehlgeschlagen!")
            print("\n--- LaTeX Error Log ---")
            for line in result.stdout.split('\n'):
                if line.startswith('!') or 'Error' in line or 'error' in line:
                    print(line)
            print("--- End Log ---\n")
            return False

    # Prüfe ob PDF erstellt wurde
    pdf_file = output_dir / f"{tex_file.stem}.pdf"
    return pdf_file.exists()


def split_exercise_sheet(
    tex_file: Path,
    output_dir: Path = None,
    keep_temp: bool = False
) -> bool:
    """
    Teilt ein Exercise Sheet in separate PDFs auf.

    Args:
        tex_file: Pfad zur .tex Datei
        output_dir: Ausgabeverzeichnis für PDFs
        keep_temp: Temporäre .tex Dateien behalten (für Debugging)

    Returns:
        True wenn erfolgreich, False bei Fehler
    """
    tex_file = Path(tex_file).resolve()

    if not tex_file.exists():
        print(f"Error: Datei nicht gefunden: {tex_file}")
        return False

    # Lese LaTeX-Datei
    print(f"Lese: {tex_file.name}")
    content = tex_file.read_text(encoding='utf-8')

    # Extrahiere Komponenten
    try:
        preamble, header = extract_preamble_and_header(content)
        tasks = extract_tasks(content)
    except ValueError as e:
        print(f"Error: {e}")
        return False

    if not tasks:
        print("Error: Keine Tasks gefunden!")
        return False

    print(f"Gefunden: {len(tasks)} Tasks")

    # Ausgabeverzeichnis bestimmen
    if output_dir is None:
        project_root = Path(__file__).parent.parent.parent
        output_dir = project_root / "pdfs" / "ti" / "separate_exercises"
    else:
        output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)
    print(f"Ausgabe: {output_dir}")

    # Erstelle temporäres Verzeichnis für .tex Dateien
    temp_dir = Path(tempfile.mkdtemp(prefix="exercise_split_"))
    print(f"Temporär: {temp_dir}\n")

    success_count = 0
    failed_tasks = []

    # Erstelle und kompiliere jede Task
    for task_name, task_content in tasks:
        print(f"Verarbeite: {task_name}")

        # Erstelle LaTeX-Datei
        task_tex = create_single_task_tex(preamble, header, task_content)

        # Sanitize task name für Dateinamen
        safe_name = re.sub(r'[^\w\s-]', '', task_name.lower())
        safe_name = re.sub(r'[-\s]+', '_', safe_name)

        temp_tex_file = temp_dir / f"{safe_name}.tex"
        temp_tex_file.write_text(task_tex, encoding='utf-8')
        print(f"  Erstellt: {temp_tex_file.name}")

        # Kompiliere
        print(f"  Kompiliere...")
        if compile_latex(temp_tex_file, temp_dir):
            # Verschiebe PDF ins Ausgabeverzeichnis
            temp_pdf = temp_dir / f"{safe_name}.pdf"
            final_pdf = output_dir / f"{safe_name}.pdf"
            shutil.move(str(temp_pdf), str(final_pdf))
            print(f"  ✓ PDF erstellt: {final_pdf}")
            success_count += 1
        else:
            print(f"  ✗ Fehler bei Kompilierung")
            failed_tasks.append(task_name)

        print()

    # Aufräumen
    if not keep_temp:
        print(f"Lösche temporäre Dateien: {temp_dir}")
        shutil.rmtree(temp_dir)
    else:
        print(f"Temporäre Dateien behalten: {temp_dir}")

    # Zusammenfassung
    print(f"\n{'='*50}")
    print(f"Erfolgreich: {success_count}/{len(tasks)}")
    if failed_tasks:
        print(f"\nFehlgeschlagen:")
        for task in failed_tasks:
            print(f"  - {task}")
        return False

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Teilt Exercise Sheets in separate Task-PDFs auf",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Beispiele:
  %(prog)s exercise_sheet_1.tex
  %(prog)s exercise_sheet_1.tex --output-dir ./my_pdfs
  %(prog)s exercise_sheet_1.tex --keep-temp
        """
    )

    parser.add_argument(
        'tex_file',
        help='LaTeX-Datei zum Aufteilen'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        help='Ausgabeverzeichnis für PDFs (Standard: pdfs/ti/separate_exercises/)'
    )
    parser.add_argument(
        '--keep-temp',
        action='store_true',
        help='Temporäre .tex Dateien behalten (für Debugging)'
    )

    args = parser.parse_args()

    # Prüfe ob pdflatex installiert ist
    if not shutil.which("pdflatex"):
        print("Error: pdflatex ist nicht installiert!")
        sys.exit(1)

    success = split_exercise_sheet(
        tex_file=args.tex_file,
        output_dir=args.output_dir,
        keep_temp=args.keep_temp
    )

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
