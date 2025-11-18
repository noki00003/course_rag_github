#!/usr/bin/env python3
"""
LaTeX to PDF Compiler

Kompiliert LaTeX-Dateien zu PDFs mit pdflatex.
Unterstützt mehrere Durchläufe für Referenzen und automatische Cleanup-Optionen.

Usage:
    python compile_latex.py <latex_file>
    python compile_latex.py <latex_file> --output-dir <dir>
    python compile_latex.py --all  # Kompiliert alle .tex Dateien im Projekt
"""

import subprocess
import argparse
import sys
from pathlib import Path
import shutil


def check_latex_installed():
    """Prüft, ob pdflatex installiert ist."""
    if not shutil.which("pdflatex"):
        print("Error: pdflatex ist nicht installiert!")
        print("Installation:")
        print("  Ubuntu/Debian: sudo apt-get install texlive-latex-base texlive-latex-extra")
        print("  macOS: brew install --cask mactex")
        return False
    return True


def get_default_output_dir(tex_file: Path, project_root: Path) -> Path:
    """
    Bestimmt das Standard-Ausgabeverzeichnis für eine .tex Datei.

    Wenn die .tex Datei unter course_materials/ liegt, wird nur der Kurs-Name
    (z.B. mfi3, ti) extrahiert und nach pdfs/kurs/ gemappt.
    Sonst bleibt sie im gleichen Ordner.

    Args:
        tex_file: Pfad zur .tex Datei
        project_root: Projekt-Root-Verzeichnis

    Returns:
        Ausgabeverzeichnis für das PDF
    """
    try:
        # Versuche relativen Pfad von project_root zu bekommen
        relative_path = tex_file.parent.relative_to(project_root / "course_materials")
        # Extrahiere nur den Kurs-Namen (erste Komponente)
        course_name = relative_path.parts[0]
        # Mappe zu pdfs/kurs/ (ohne Unterordner)
        output_dir = project_root / "pdfs" / course_name
        return output_dir
    except ValueError:
        # .tex Datei liegt nicht unter course_materials/, behalte gleichen Ordner
        return tex_file.parent


def compile_latex(
    tex_file: Path,
    output_dir: Path = None,
    passes: int = 2,
    cleanup: bool = True,
    verbose: bool = False,
    project_root: Path = None
) -> bool:
    """
    Kompiliert eine LaTeX-Datei zu PDF.

    Args:
        tex_file: Pfad zur .tex Datei
        output_dir: Ausgabeverzeichnis (Standard: pdfs/ mit gleicher Struktur)
        passes: Anzahl der pdflatex-Durchläufe (für Referenzen)
        cleanup: Auxiliäre Dateien (.aux, .log, etc.) löschen
        verbose: Detaillierte Ausgabe
        project_root: Projekt-Root (für automatisches Mapping)

    Returns:
        True wenn erfolgreich, False bei Fehler
    """
    tex_file = Path(tex_file).resolve()

    if not tex_file.exists():
        print(f"Error: Datei nicht gefunden: {tex_file}")
        return False

    if tex_file.suffix != ".tex":
        print(f"Error: Keine .tex Datei: {tex_file}")
        return False

    # Projekt-Root bestimmen
    if project_root is None:
        project_root = Path(__file__).parent.parent.parent  # course_rag/

    # Output-Verzeichnis bestimmen
    if output_dir is None:
        output_dir = get_default_output_dir(tex_file, project_root)
    else:
        output_dir = Path(output_dir).resolve()

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Kompiliere: {tex_file.name}")

    # pdflatex mehrmals ausführen (für Referenzen, TOC, etc.)
    for pass_num in range(1, passes + 1):
        if passes > 1:
            print(f"  Pass {pass_num}/{passes}...")

        cmd = [
            "pdflatex",
            "-interaction=nonstopmode",  # Nicht bei Fehlern stoppen
            f"-output-directory={output_dir}",
            str(tex_file)
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=tex_file.parent
        )

        if verbose:
            print(result.stdout)

        if result.returncode != 0:
            print(f"  Error: Kompilierung fehlgeschlagen!")
            print("\n--- LaTeX Error Log ---")
            # Zeige relevante Fehlerzeilen
            for line in result.stdout.split('\n'):
                if line.startswith('!') or 'Error' in line or 'error' in line:
                    print(line)
            print("--- End Log ---\n")

            # Zeige .log Datei Location für Details
            log_file = output_dir / f"{tex_file.stem}.log"
            if log_file.exists():
                print(f"Vollständiges Log: {log_file}")

            return False

    # PDF-Datei prüfen
    pdf_file = output_dir / f"{tex_file.stem}.pdf"
    if pdf_file.exists():
        print(f"  ✓ PDF erstellt: {pdf_file}")
    else:
        print(f"  Error: PDF wurde nicht erstellt!")
        return False

    # Cleanup: Auxiliäre Dateien löschen
    if cleanup:
        aux_extensions = ['.aux', '.log', '.out', '.toc', '.synctex.gz']
        for ext in aux_extensions:
            aux_file = output_dir / f"{tex_file.stem}{ext}"
            if aux_file.exists():
                aux_file.unlink()
                if verbose:
                    print(f"  Gelöscht: {aux_file.name}")

    return True


def find_all_tex_files(root_dir: Path = None) -> list[Path]:
    """Findet alle .tex Dateien im Projekt."""
    if root_dir is None:
        root_dir = Path(__file__).parent.parent.parent  # course_rag/

    tex_files = list(root_dir.glob("**/*.tex"))
    # Filtere temporäre/Build-Dateien
    tex_files = [f for f in tex_files if not any(
        part.startswith('.') or part == 'build'
        for part in f.parts
    )]
    return tex_files


def main():
    parser = argparse.ArgumentParser(
        description="Kompiliert LaTeX-Dateien zu PDFs",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Beispiele:
  %(prog)s exercise_sheet_1.tex
  %(prog)s exercise_sheet_1.tex --output-dir ./pdfs
  %(prog)s --all
  %(prog)s --all --no-cleanup
        """
    )

    parser.add_argument(
        'tex_file',
        nargs='?',
        help='LaTeX-Datei zum Kompilieren'
    )
    parser.add_argument(
        '--all',
        action='store_true',
        help='Alle .tex Dateien im Projekt kompilieren'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        help='Ausgabeverzeichnis für PDF (Standard: gleicher Ordner wie .tex)'
    )
    parser.add_argument(
        '--passes',
        type=int,
        default=2,
        help='Anzahl der Kompilierungs-Durchläufe (Standard: 2)'
    )
    parser.add_argument(
        '--no-cleanup',
        action='store_true',
        help='Auxiliäre Dateien (.aux, .log, etc.) behalten'
    )
    parser.add_argument(
        '--verbose',
        '-v',
        action='store_true',
        help='Detaillierte Ausgabe'
    )

    args = parser.parse_args()

    # Check ob pdflatex installiert ist
    if not check_latex_installed():
        sys.exit(1)

    # Bestimme zu kompilierende Dateien
    if args.all:
        tex_files = find_all_tex_files()
        if not tex_files:
            print("Keine .tex Dateien gefunden!")
            sys.exit(1)
        print(f"Gefunden: {len(tex_files)} .tex Dateien\n")
    elif args.tex_file:
        tex_files = [Path(args.tex_file)]
    else:
        parser.print_help()
        sys.exit(1)

    # Kompiliere alle Dateien
    success_count = 0
    failed_files = []

    for tex_file in tex_files:
        success = compile_latex(
            tex_file=tex_file,
            output_dir=args.output_dir,
            passes=args.passes,
            cleanup=not args.no_cleanup,
            verbose=args.verbose
        )

        if success:
            success_count += 1
        else:
            failed_files.append(tex_file)

        if len(tex_files) > 1:
            print()  # Leerzeile zwischen Dateien

    # Zusammenfassung
    if len(tex_files) > 1:
        print(f"\n{'='*50}")
        print(f"Erfolgreich: {success_count}/{len(tex_files)}")
        if failed_files:
            print(f"\nFehlgeschlagen:")
            for f in failed_files:
                print(f"  - {f}")
            sys.exit(1)
    elif not success_count:
        sys.exit(1)


if __name__ == "__main__":
    main()
