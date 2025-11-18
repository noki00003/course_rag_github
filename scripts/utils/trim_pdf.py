#!/usr/bin/env python3
"""
Skript zum Entfernen der ersten N Seiten aus einer PDF.
Erstellt ein Backup der Original-PDF vor dem Überschreiben.
"""

import sys
from pathlib import Path
from pypdf import PdfReader, PdfWriter
import shutil

def trim_pdf(input_path: str, start_page: int):
    """
    Entfernt die ersten start_page-1 Seiten aus einer PDF.

    Args:
        input_path: Pfad zur Input-PDF
        start_page: Erste Seite, die behalten werden soll (1-indexed)
    """
    input_path = Path(input_path)

    if not input_path.exists():
        print(f"Error: PDF nicht gefunden: {input_path}")
        return False

    # Backup erstellen
    backup_path = input_path.with_suffix('.pdf.backup')
    print(f"Erstelle Backup: {backup_path}")
    shutil.copy2(input_path, backup_path)

    # PDF laden
    reader = PdfReader(input_path)
    total_pages = len(reader.pages)
    print(f"Original PDF hat {total_pages} Seiten")

    if start_page > total_pages:
        print(f"Error: start_page ({start_page}) ist größer als Gesamtseitenzahl ({total_pages})")
        return False

    # Neue PDF mit Seiten ab start_page erstellen
    writer = PdfWriter()
    start_index = start_page - 1  # Convert to 0-indexed

    print(f"Extrahiere Seiten {start_page}-{total_pages} ({total_pages - start_index} Seiten)")
    for page_num in range(start_index, total_pages):
        writer.add_page(reader.pages[page_num])

    # Speichern
    print(f"Speichere getrimmt PDF: {input_path}")
    with open(input_path, 'wb') as output_file:
        writer.write(output_file)

    print(f"Fertig! Neue PDF hat {total_pages - start_index} Seiten")
    print(f"Backup verfügbar unter: {backup_path}")
    return True

if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python trim_pdf.py <pdf_path> <start_page>")
        print("Example: python trim_pdf.py course_materials/mfi3/lecture_slides/mfi3_lecture_slides_2.pdf 133")
        sys.exit(1)

    pdf_path = sys.argv[1]
    start_page = int(sys.argv[2])

    success = trim_pdf(pdf_path, start_page)
    sys.exit(0 if success else 1)
