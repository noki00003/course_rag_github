#!/usr/bin/env python3
"""
Extract text from Exercise Sheet PDFs using Gemini Vision OCR.
Saves extracted text as JSON files for later use.

This tool is designed for extracting exercise sheets with incremental processing:
- Only processes new/changed PDFs (hash-based caching)
- Parallel OCR processing for speed
- Saves to separate exercises folder

Usage:
    python extract_exercise.py [--folder FOLDER_PATH]

Examples:
    python extract_exercise.py                                    # Use default mfi3 exercise_sheets
    python extract_exercise.py --folder course_materials/mfi3/exercise_sheets
"""
import os
import sys
import json
import hashlib
import argparse
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import pymupdf
from google import genai
from PIL import Image
from concurrent.futures import ThreadPoolExecutor, as_completed

# Get the project root directory (2 levels up: exercise_extraction/ -> scripts/ -> project_root/)
PROJECT_ROOT = Path(__file__).parent.parent.parent

# Load environment variables from project root
load_dotenv(PROJECT_ROOT / ".env")

# Configuration
EXERCISES_BASE_DIR = PROJECT_ROOT / "extracted_texts" / "exercises"
JSON_DIR = EXERCISES_BASE_DIR / "json"
TXT_DIR = EXERCISES_BASE_DIR / "txt"
OCR_IMAGE_WIDTH = 720  # SD resolution for OCR
BATCH_SIZE = 10  # Process 10 pages in parallel

# Default folder for exercise sheets
DEFAULT_FOLDER = PROJECT_ROOT / "course_materials/mfi3/exercise_sheets"


def compute_file_hash(file_path: Path) -> str:
    """Compute SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def pdf_page_to_image(page, target_width: int = OCR_IMAGE_WIDTH) -> Image.Image:
    """Convert a PDF page to a PIL Image."""
    rect = page.rect
    width = rect.width
    zoom = target_width / width

    mat = pymupdf.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)

    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    return img


def extract_page_text(page_data: tuple) -> tuple[int, str]:
    """Extract text from a single page using Gemini Vision OCR."""
    page_num, page_image, client, model = page_data

    prompt = """Extract all text from this document page.
Pay special attention to:
- Mathematical formulas with subscripts and superscripts (e.g., x₁², x₀)
- Special symbols (∈, →, ε, δ, ∞, ≠, etc.)
- Exercise numbers and questions
- Maintain the correct structure and formatting

Output the extracted text exactly as it appears, preserving mathematical notation."""

    response = client.models.generate_content(
        model=model,
        contents=[prompt, page_image]
    )

    return (page_num, response.text)


def extract_pdf_text(pdf_path: Path, client) -> dict:
    """
    Extract text from PDF using Gemini Vision OCR with parallel processing.

    Returns:
        Dictionary with page numbers as keys and extracted text as values
    """
    doc = pymupdf.open(pdf_path)
    model = "gemini-2.5-flash"  # Hardcoded for cost savings

    total_pages = len(doc)

    print(f"   📄 Extracting all {total_pages} pages")

    # Convert pages to images
    page_images = []
    for page_num in range(total_pages):
        page = doc[page_num]
        image = pdf_page_to_image(page)
        page_images.append((page_num + 1, image, client, model))

    # Process in batches
    results = {}
    total_batches = (total_pages + BATCH_SIZE - 1) // BATCH_SIZE

    for batch_idx in range(0, total_pages, BATCH_SIZE):
        batch_end = min(batch_idx + BATCH_SIZE, total_pages)
        batch = page_images[batch_idx:batch_end]
        current_batch = (batch_idx // BATCH_SIZE) + 1

        print(f"   🔄 Batch {current_batch}/{total_batches}: Processing pages {batch_idx+1}-{batch_end}...")

        with ThreadPoolExecutor(max_workers=BATCH_SIZE) as executor:
            futures = [executor.submit(extract_page_text, page_data) for page_data in batch]

            for future in as_completed(futures):
                page_num, text = future.result()
                results[page_num] = text
                print(f"      ✓ Page {page_num} extracted")

        # Delay between batches
        import time
        if batch_idx + BATCH_SIZE < total_pages:
            time.sleep(2)

    doc.close()
    return results


def save_extracted_text(pdf_path: Path, file_hash: str, pages_dict: dict):
    """Save extracted text as both JSON and TXT files."""
    # Simple naming: just use the PDF filename without .pdf
    filename_stem = pdf_path.stem
    json_file = JSON_DIR / f"{filename_stem}.json"
    txt_file = TXT_DIR / f"{filename_stem}.txt"

    # Prepare JSON data
    data = {
        "metadata": {
            "filename": pdf_path.name,
            "file_hash": file_hash,
            "file_path": str(pdf_path),
            "total_pages": len(pymupdf.open(pdf_path)),
            "extracted_pages": len(pages_dict),
            "extraction_date": datetime.now().isoformat(),
        },
        "pages": {str(k): v for k, v in pages_dict.items()}
    }

    # Save JSON
    json_file.parent.mkdir(parents=True, exist_ok=True)
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # Prepare plain text (combine all pages with page separators)
    full_text_parts = []
    sorted_page_nums = sorted(pages_dict.keys(), key=int)
    for page_key in sorted_page_nums:
        page_text = pages_dict[page_key]
        if len(pages_dict) > 1:
            full_text_parts.append(f"--- Page {page_key} ---\n{page_text}")
        else:
            full_text_parts.append(page_text)

    full_text = "\n\n".join(full_text_parts)

    # Save TXT
    txt_file.parent.mkdir(parents=True, exist_ok=True)
    with open(txt_file, 'w', encoding='utf-8') as f:
        f.write(full_text)

    print(f"   ✅ Saved JSON: {json_file}")
    print(f"   ✅ Saved TXT:  {txt_file}")

    # Print stats
    total_chars = sum(len(text) for text in pages_dict.values())
    print(f"   📊 {len(pages_dict)} pages, {total_chars:,} characters")


def load_existing_extraction(filename_stem: str) -> dict:
    """Load existing extraction if available."""
    json_file = JSON_DIR / f"{filename_stem}.json"

    if json_file.exists():
        with open(json_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def main():
    # Parse arguments
    parser = argparse.ArgumentParser(
        description='Extract text from Exercise Sheet PDFs using Gemini Vision OCR'
    )
    parser.add_argument(
        '--folder',
        type=str,
        default=str(DEFAULT_FOLDER),
        help=f'Path to folder containing exercise PDFs (default: {DEFAULT_FOLDER})'
    )
    args = parser.parse_args()

    folder_path = Path(args.folder)

    print("=" * 80)
    print("📝 Exercise Sheet Text Extraction")
    print("=" * 80)
    print()

    # Check folder exists
    if not folder_path.exists():
        print(f"❌ Folder '{folder_path}' not found!")
        sys.exit(1)

    # Find PDFs
    pdf_files = list(folder_path.glob("*.pdf"))
    if not pdf_files:
        print(f"❌ No PDF files found in '{folder_path}'!")
        sys.exit(1)

    print(f"📁 Folder: {folder_path}")
    print(f"   Found {len(pdf_files)} PDF file(s)")

    # Initialize Vertex AI client
    print("\n📡 Connecting to Vertex AI...")
    client = genai.Client()

    # Check which need extraction
    pdfs_to_extract = []
    pdfs_to_skip = []

    print("\n🔍 Checking for existing extractions...")
    for pdf_path in pdf_files:
        file_hash = compute_file_hash(pdf_path)
        existing = load_existing_extraction(pdf_path.stem)

        if existing:
            stored_hash = existing['metadata'].get('file_hash')
            stored_pages = existing['metadata'].get('extracted_pages')

            if stored_hash == file_hash:
                pdfs_to_skip.append(pdf_path)
                print(f"   ✅ {pdf_path.name} - already extracted ({stored_pages} pages)")
            else:
                pdfs_to_extract.append((pdf_path, file_hash))
                print(f"   🔄 {pdf_path.name} - will re-extract (hash changed)")
        else:
            pdfs_to_extract.append((pdf_path, file_hash))
            print(f"   🆕 {pdf_path.name} - new extraction")

    print(f"\n✅ Skipping {len(pdfs_to_skip)} already extracted")
    print(f"🆕 Extracting {len(pdfs_to_extract)} PDF(s)")

    if not pdfs_to_extract:
        print("\n✅ All PDFs already extracted!")
        return

    # Calculate total pages
    total_pages = 0
    for pdf_path, _ in pdfs_to_extract:
        doc = pymupdf.open(pdf_path)
        total_pages += len(doc)
        doc.close()

    print(f"\n💰 Will process ~{total_pages} pages total")
    print()

    # Extract each PDF
    for i, (pdf_path, file_hash) in enumerate(pdfs_to_extract, 1):
        print(f"\n{'='*60}")
        print(f"📖 [{i}/{len(pdfs_to_extract)}] {pdf_path.name}")
        print(f"{'='*60}")

        # Extract text
        pages_dict = extract_pdf_text(pdf_path, client)

        # Save JSON
        save_extracted_text(pdf_path, file_hash, pages_dict)

    print(f"\n{'='*80}")
    print(f"✅ Successfully extracted {len(pdfs_to_extract)} PDF(s)")
    print(f"💾 JSON saved to: {JSON_DIR}/")
    print(f"💾 TXT saved to:  {TXT_DIR}/")
    print(f"{'='*80}")


if __name__ == "__main__":
    main()
