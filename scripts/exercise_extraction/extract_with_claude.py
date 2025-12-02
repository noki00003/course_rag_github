#!/usr/bin/env python3
"""
Extract text from Exercise Sheet PDFs using Claude CLI.

This script uses the `claude` CLI command to extract text from exercise sheets.
It's designed for small PDFs (max 2 pages) to avoid excessive API costs.

Usage:
    python extract_with_claude.py <pdf_path>

Example:
    python extract_with_claude.py course_materials/mfi3/exercises/exercise_sheet_7.pdf
"""
import os
import sys
import json
import subprocess
import tempfile
from pathlib import Path
from datetime import datetime

import pymupdf
from PIL import Image

# Get the project root directory
PROJECT_ROOT = Path(__file__).parent.parent.parent

# Configuration
MAX_PAGES = 2  # Maximum pages allowed for exercise sheets
IMAGE_WIDTH = 1200  # Higher resolution for better OCR
EXTRACTED_TEXTS_DIR = PROJECT_ROOT / "extracted_texts"


def pdf_page_to_image(page, target_width: int = IMAGE_WIDTH) -> Image.Image:
    """Convert a PDF page to a PIL Image."""
    rect = page.rect
    width = rect.width
    zoom = target_width / width

    mat = pymupdf.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)

    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    return img


def extract_page_with_claude(image_path: Path, page_num: int) -> str:
    """Extract text from a single page image using Claude CLI."""

    prompt = f"""Look at this image of page {page_num} from an exercise sheet.

Extract ALL text from this document page EXACTLY as it appears.

INSTRUCTIONS:
1. Extract all text preserving:
   - Mathematical formulas with subscripts and superscripts
   - Special symbols (∈, →, ε, δ, ∞, ≠, ≤, ≥, etc.)
   - Structure and formatting
   - Exercise numbers and labels

2. For visual elements (diagrams, graphs):
   - Describe them clearly: [DIAGRAM: description]

3. Keep the exact structure of exercises, definitions, and proofs.

Output ONLY the extracted text, no commentary."""

    # Build claude command
    cmd = [
        "claude",
        "-p", f"{prompt}\n\nImage file: {image_path}",
        "--dangerously-skip-permissions",
        "--output-format", "text"
    ]

    print(f"   🤖 Calling Claude CLI for page {page_num}...")

    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,  # 2 minute timeout per page
            cwd=str(PROJECT_ROOT)  # Run from project root for file access
        )

        if result.returncode != 0:
            print(f"   ❌ Claude CLI error: {result.stderr}")
            return f"[ERROR extracting page {page_num}: {result.stderr}]"

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        print(f"   ⏱️ Timeout extracting page {page_num}")
        return f"[TIMEOUT extracting page {page_num}]"
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return f"[ERROR: {e}]"


def validate_exercise_sheet(pdf_path: Path) -> bool:
    """Validate that the PDF is an exercise sheet with max 2 pages."""

    # Check if path contains 'exercise' or 'übung'
    path_lower = str(pdf_path).lower()
    is_exercise = any(term in path_lower for term in ['exercise', 'übung', 'aufgabe', 'sheet'])

    if not is_exercise:
        print(f"⚠️  Warning: Path doesn't appear to be an exercise sheet: {pdf_path}")
        print("   Expected: path containing 'exercise', 'übung', 'aufgabe', or 'sheet'")
        response = input("   Continue anyway? [y/N]: ")
        if response.lower() != 'y':
            return False

    # Check page count
    doc = pymupdf.open(pdf_path)
    page_count = len(doc)
    doc.close()

    if page_count > MAX_PAGES:
        print(f"❌ PDF has {page_count} pages, but maximum allowed is {MAX_PAGES}")
        print("   This script is only for small exercise sheets.")
        print("   Use the regular extract_texts.py for larger documents.")
        return False

    return True


def create_collection_name(pdf_path: Path) -> str:
    """Create collection name from path."""
    # Try to extract course from path
    parts = pdf_path.parts
    course = "unknown"
    folder = "exercises"

    # Look for course_materials pattern
    for i, part in enumerate(parts):
        if part == "course_materials" and i + 1 < len(parts):
            course = parts[i + 1]
            if i + 2 < len(parts):
                folder = parts[i + 2]
            break

    filename = pdf_path.stem.replace(' ', '_').replace('-', '_')
    return f"{course}_{folder}_{filename}"


def create_collection_name_test(pdf_path: Path) -> str:
    """Create test collection name (with _claude_test suffix)."""
    base_name = create_collection_name(pdf_path)
    return f"{base_name}_claude_test"


def main():
    if len(sys.argv) < 2:
        print("Usage: python extract_with_claude.py <pdf_path> [--test]")
        print()
        print("Example:")
        print("  python extract_with_claude.py course_materials/mfi3/exercises/exercise_sheet_7.pdf")
        print("  python extract_with_claude.py course_materials/mfi3/exercises/exercise_sheet_7.pdf --test")
        sys.exit(1)

    pdf_path = Path(sys.argv[1])
    test_mode = "--test" in sys.argv

    # Make path absolute if relative
    if not pdf_path.is_absolute():
        pdf_path = PROJECT_ROOT / pdf_path

    print("=" * 70)
    print("📝 Exercise Sheet Extraction using Claude CLI")
    print("=" * 70)
    print()

    # Validate input
    if not pdf_path.exists():
        print(f"❌ File not found: {pdf_path}")
        sys.exit(1)

    if not pdf_path.suffix.lower() == '.pdf':
        print(f"❌ Not a PDF file: {pdf_path}")
        sys.exit(1)

    print(f"📄 Input: {pdf_path.name}")
    print(f"📁 Path: {pdf_path}")
    print()

    # Validate it's an exercise sheet with max 2 pages
    if not validate_exercise_sheet(pdf_path):
        sys.exit(1)

    # Open PDF
    doc = pymupdf.open(pdf_path)
    page_count = len(doc)
    print(f"📊 Pages: {page_count}")
    print()

    # Create temporary directory for images
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        pages_dict = {}

        print("🔄 Processing pages...")
        print()

        for page_num in range(page_count):
            page = doc[page_num]
            human_page = page_num + 1

            print(f"📖 Page {human_page}/{page_count}")

            # Convert to image
            print(f"   🖼️ Converting to image...")
            image = pdf_page_to_image(page)

            # Save image temporarily
            image_path = temp_path / f"page_{human_page}.png"
            image.save(image_path, "PNG")
            print(f"   💾 Saved to: {image_path}")

            # Extract with Claude
            extracted_text = extract_page_with_claude(image_path, human_page)
            pages_dict[human_page] = extracted_text

            print(f"   ✅ Extracted {len(extracted_text)} characters")
            print()

    doc.close()

    # Create output
    if test_mode:
        collection_name = create_collection_name_test(pdf_path)
        print("🧪 TEST MODE: Using test collection name")
    else:
        collection_name = create_collection_name(pdf_path)
    output_file = EXTRACTED_TEXTS_DIR / f"{collection_name}.json"

    data = {
        "metadata": {
            "collection_name": collection_name,
            "filename": pdf_path.name,
            "file_path": str(pdf_path),
            "total_pages": page_count,
            "extracted_pages": len(pages_dict),
            "extraction_date": datetime.now().isoformat(),
            "extraction_method": "claude_cli"
        },
        "pages": {str(k): v for k, v in pages_dict.items()}
    }

    # Save JSON
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print("=" * 70)
    print(f"✅ SUCCESS!")
    print(f"💾 Saved to: {output_file}")
    print()

    # Print summary
    total_chars = sum(len(text) for text in pages_dict.values())
    print(f"📊 Summary:")
    print(f"   Pages: {len(pages_dict)}")
    print(f"   Characters: {total_chars:,}")
    print("=" * 70)


if __name__ == "__main__":
    main()
