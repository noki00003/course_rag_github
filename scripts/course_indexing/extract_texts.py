#!/usr/bin/env python3
"""
Extract text from PDF documents using Gemini Vision OCR.
Saves extracted text as JSON files for later indexing.

This allows separating expensive OCR from ChromaDB indexing,
creating a checkpoint for safe processing.

Usage:
    python extract_texts.py [max_pages_per_pdf] [--strict]

Examples:
    python extract_texts.py          # Extract all pages
    python extract_texts.py 5        # Extract only first 5 pages (testing)
    python extract_texts.py --strict # Fail if trying to re-extract existing files
"""
import os
import sys
import json
import hashlib
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import pymupdf
from google import genai
from PIL import Image
from concurrent.futures import ThreadPoolExecutor, as_completed

# Get the project root directory (now 2 levels up: course_indexing/ -> scripts/ -> project_root/)
PROJECT_ROOT = Path(__file__).parent.parent.parent

# Load environment variables from project root
load_dotenv(PROJECT_ROOT / ".env")

# Configuration
EXTRACTED_TEXTS_DIR = PROJECT_ROOT / "extracted_texts"
OCR_IMAGE_WIDTH = 720  # SD resolution for OCR
BATCH_SIZE = 10  # Process 10 pages in parallel

# Auto-discover all courses and material folders
COURSE_MATERIALS_DIR = PROJECT_ROOT / "course_materials"


def create_collection_name(course: str, folder_name: str, filename: str) -> str:
    """Create collection name from course, folder, and filename."""
    if filename.endswith('.pdf'):
        filename = filename[:-4]

    filename = filename.replace(' ', '_').replace('-', '_')
    folder_name = folder_name.replace(' ', '_').replace('-', '_')

    return f"{course}_{folder_name}_{filename}"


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

    prompt = """Extract all text from this document page and describe visual elements.

INSTRUCTIONS:
1. Extract all text EXACTLY as it appears, preserving:
   - Mathematical formulas with subscripts and superscripts (e.g., x₁², x₀)
   - Special symbols (∈, →, ε, δ, ∞, ≠, ≤, ≥, etc.)
   - Structure and formatting

2. For visual elements (diagrams, graphs, charts, figures) that cannot be represented as text:
   - Describe them clearly and concisely at the position where they appear
   - Use the format: [DIAGRAM: description]
   - Example: [DIAGRAM: Arrow diagram showing function f:A→B with arrows from set A to set B]

3. Keep descriptions brief but informative - focus on what's important for understanding the content.

Output the extracted text with visual descriptions inline where they appear."""

    response = client.models.generate_content(
        model=model,
        contents=[prompt, page_image]
    )

    return (page_num, response.text)


def extract_pdf_text(pdf_path: Path, client, max_pages: int = None) -> dict:
    """
    Extract text from PDF using Gemini Vision OCR with parallel processing.

    Returns:
        Dictionary with page numbers as keys and extracted text as values
    """
    doc = pymupdf.open(pdf_path)
    model = "gemini-2.5-flash"  # Hardcoded for cost savings

    total_pages = len(doc)
    pages_to_process = min(max_pages, total_pages) if max_pages else total_pages

    print(f"   📄 Extracting {pages_to_process} of {total_pages} pages")

    # Convert pages to images
    page_images = []
    for page_num in range(pages_to_process):
        page = doc[page_num]
        image = pdf_page_to_image(page)
        page_images.append((page_num + 1, image, client, model))

    # Process in batches
    results = {}
    total_batches = (pages_to_process + BATCH_SIZE - 1) // BATCH_SIZE

    for batch_idx in range(0, pages_to_process, BATCH_SIZE):
        batch_end = min(batch_idx + BATCH_SIZE, pages_to_process)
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
        if batch_idx + BATCH_SIZE < pages_to_process:
            time.sleep(2)

    doc.close()
    return results


def save_extracted_text(pdf_info: dict, pages_dict: dict, max_pages: int = None):
    """Save extracted text as JSON file."""
    collection_name = pdf_info['collection_name']
    output_file = Path(EXTRACTED_TEXTS_DIR) / f"{collection_name}.json"

    # Prepare data
    data = {
        "metadata": {
            "collection_name": collection_name,
            "filename": pdf_info['path'].name,
            "file_hash": pdf_info['file_hash'],
            "file_path": str(pdf_info['path']),
            "folder": pdf_info['folder'],
            "total_pages": len(pymupdf.open(pdf_info['path'])),
            "extracted_pages": len(pages_dict),
            "extraction_date": datetime.now().isoformat(),
            "max_pages_limit": max_pages
        },
        "pages": {str(k): v for k, v in pages_dict.items()}
    }

    # Save JSON
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"   ✅ Saved to {output_file}")

    # Print stats
    total_chars = sum(len(text) for text in pages_dict.values())
    print(f"   📊 {len(pages_dict)} pages, {total_chars:,} characters")


def load_existing_extraction(collection_name: str) -> dict:
    """Load existing extraction if available."""
    json_file = Path(EXTRACTED_TEXTS_DIR) / f"{collection_name}.json"

    if json_file.exists():
        with open(json_file, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None


def main():
    # Parse arguments
    max_pages_per_pdf = None
    strict_mode = False
    filter_course = None
    filter_files = None

    print("=" * 80)
    print("📝 Text Extraction from PDFs - DEBUG MODE")
    print("=" * 80)
    print()

    # Parse arguments
    print("🔍 [DEBUG] Parsing arguments...")
    print(f"   sys.argv: {sys.argv}")

    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg == "--strict":
            strict_mode = True
            print(f"   ✓ Strict mode ENABLED (will fail if re-extracting)")
            i += 1
        elif arg == "--course":
            if i + 1 >= len(sys.argv):
                print("❌ --course requires a course name")
                sys.exit(1)
            filter_course = sys.argv[i + 1]
            print(f"   ✓ Filtering to course: {filter_course}")
            i += 2
        elif arg == "--files":
            # Collect all following arguments until next flag or end
            filter_files = []
            i += 1
            while i < len(sys.argv) and not sys.argv[i].startswith('--'):
                filter_files.append(sys.argv[i])
                i += 1
            if not filter_files:
                print("❌ --files requires at least one filename")
                sys.exit(1)
            print(f"   ✓ Filtering to files: {filter_files}")
        else:
            try:
                max_pages_per_pdf = int(arg)
                if max_pages_per_pdf <= 0:
                    print("❌ max_pages_per_pdf must be positive")
                    sys.exit(1)
                print(f"   ✓ max_pages_per_pdf = {max_pages_per_pdf}")
                i += 1
            except ValueError:
                print(f"❌ Invalid argument '{arg}'. Usage: python extract_texts.py [max_pages_per_pdf] [--strict] [--course COURSE_NAME] [--files FILE1.pdf FILE2.pdf ...]")
                sys.exit(1)

    if max_pages_per_pdf:
        print(f"⚠️  TEST MODE: Only extracting first {max_pages_per_pdf} pages per PDF")
    if strict_mode:
        print(f"🔒 STRICT MODE: Will fail if any file needs re-extraction")
    print()

    # Initialize Vertex AI client
    print("📡 Connecting to Vertex AI...")
    print("   ✓ Creating Genai client...")
    client = genai.Client()
    print("   ✓ Connected!")
    print()

    # Collect PDFs from all courses automatically
    print("📂 [DEBUG] Auto-discovering PDFs from all courses...")
    print(f"   Course materials directory: {COURSE_MATERIALS_DIR}")
    print()

    all_pdfs = []

    # Find all course directories
    if not COURSE_MATERIALS_DIR.exists():
        print(f"❌ Course materials directory not found: {COURSE_MATERIALS_DIR}")
        sys.exit(1)

    course_dirs = [d for d in COURSE_MATERIALS_DIR.iterdir() if d.is_dir()]
    print(f"🎓 Found {len(course_dirs)} course(s): {[d.name for d in course_dirs]}")

    # Filter courses if specified
    if filter_course:
        course_dirs = [d for d in course_dirs if d.name == filter_course]
        if not course_dirs:
            print(f"❌ Course '{filter_course}' not found!")
            print(f"   Available courses: {[d.name for d in sorted(COURSE_MATERIALS_DIR.iterdir()) if d.is_dir()]}")
            sys.exit(1)
        print(f"🔍 Filtered to course: {filter_course}")
    print()

    for course_dir in sorted(course_dirs):
        course_name = course_dir.name
        print(f"📚 Processing course: {course_name}")

        # Find all material folders within this course
        material_folders = [d for d in course_dir.iterdir() if d.is_dir()]
        print(f"   Found {len(material_folders)} material folder(s): {[d.name for d in material_folders]}")

        for folder_path in sorted(material_folders):
            folder_name = folder_path.name
            print(f"\n   📁 Scanning folder: {folder_path}")

            pdf_files = list(folder_path.glob("*.pdf"))
            print(f"      Found {len(pdf_files)} PDF(s)")

            for pdf_path in pdf_files:
                collection_name = create_collection_name(course_name, folder_name, pdf_path.stem)
                print(f"      📄 {pdf_path.name}")
                print(f"         → Collection: {collection_name}")

                print(f"         → Computing file hash...")
                file_hash = compute_file_hash(pdf_path)
                print(f"         → Hash: {file_hash[:16]}...")

                all_pdfs.append({
                    'path': pdf_path,
                    'folder': folder_name,
                    'course': course_name,
                    'collection_name': collection_name,
                    'file_hash': file_hash
                })

        print()

    print(f"\n📊 Total PDFs collected: {len(all_pdfs)}")
    print()

    # Filter by specific files if specified
    if filter_files:
        # Normalize filter_files (remove .pdf extension if present)
        normalized_filters = [f.replace('.pdf', '') for f in filter_files]

        original_count = len(all_pdfs)
        original_pdfs = all_pdfs.copy()
        all_pdfs = [pdf for pdf in all_pdfs if pdf['path'].stem in normalized_filters]

        if not all_pdfs:
            print(f"❌ No PDFs matched the specified files: {filter_files}")
            print(f"   Available PDFs in course '{filter_course or 'all'}':")
            for pdf in original_pdfs:
                print(f"      - {pdf['path'].name}")
            sys.exit(1)

        print(f"🔍 Filtered to {len(all_pdfs)} file(s) from {original_count} total:")
        for pdf in all_pdfs:
            print(f"   - {pdf['path'].name}")
        print()

    # Check for existing extractions
    pdfs_to_extract = []
    pdfs_to_skip = []

    print("🔍 Checking for existing extractions...")
    print()

    for i, pdf_info in enumerate(all_pdfs, 1):
        print(f"[{i}/{len(all_pdfs)}] {pdf_info['path'].name}")
        print(f"   Collection: {pdf_info['collection_name']}")

        existing = load_existing_extraction(pdf_info['collection_name'])

        if existing:
            print(f"   ✓ Found existing extraction")

            # Check if hash matches and pages match
            stored_hash = existing['metadata'].get('file_hash')
            stored_pages = existing['metadata'].get('extracted_pages')
            stored_limit = existing['metadata'].get('max_pages_limit')
            stored_date = existing['metadata'].get('extraction_date')

            print(f"      Stored hash: {stored_hash[:16] if stored_hash else 'NONE'}...")
            print(f"      Current hash: {pdf_info['file_hash'][:16]}...")
            print(f"      Stored pages: {stored_pages}, Stored limit: {stored_limit}")
            print(f"      Extracted on: {stored_date}")
            print(f"      Current limit: {max_pages_per_pdf}")

            # Smart comparison:
            # - If hashes don't match → file changed → MUST RE-EXTRACT
            # - If current limit is None (all pages):
            #   - Use existing extraction if it exists (covers all pages)
            # - If current limit is set (N pages):
            #   - Use existing if it already has >= N pages

            if stored_hash != pdf_info['file_hash']:
                print(f"   🔄 WILL RE-EXTRACT - File hash changed!")
                if strict_mode:
                    print(f"\n❌ STRICT MODE: File has changed!")
                    print(f"   File: {pdf_info['path'].name}")
                    sys.exit(1)
                pdfs_to_extract.append(pdf_info)
            elif max_pages_per_pdf is None:
                # Requesting all pages - use existing extraction
                print(f"   ✅ SKIP - Using existing extraction (all pages available)")
                pdfs_to_skip.append(pdf_info)
            elif stored_limit is None or stored_limit >= max_pages_per_pdf:
                # Requesting N pages, and we have >= N pages → can use existing
                print(f"   ✅ SKIP - Existing extraction covers requested pages ({max_pages_per_pdf})")
                pdfs_to_skip.append(pdf_info)
            else:
                # Requesting more pages than stored (e.g., stored_limit=1, current=5)
                print(f"   🔄 WILL RE-EXTRACT - Need more pages ({stored_limit} < {max_pages_per_pdf})")
                if strict_mode:
                    print(f"\n❌ STRICT MODE: Cannot change extraction limits!")
                    print(f"   Stored: {stored_limit} pages, Requested: {max_pages_per_pdf} pages")
                    sys.exit(1)
                pdfs_to_extract.append(pdf_info)
        else:
            print(f"   🆕 NEW - No existing extraction found")
            pdfs_to_extract.append(pdf_info)

        print()

    print("=" * 80)
    print(f"📊 Summary:")
    print(f"   ✅ Skipping {len(pdfs_to_skip)} already extracted")
    print(f"   🆕 Extracting {len(pdfs_to_extract)} PDFs")
    print("=" * 80)
    print()

    if not pdfs_to_extract:
        print("✅ SUCCESS: All PDFs already extracted! No work needed.")
        return

    # Calculate total pages
    print("📈 Calculating total pages to extract...")
    total_pages = 0
    for pdf_info in pdfs_to_extract:
        doc = pymupdf.open(pdf_info['path'])
        if max_pages_per_pdf:
            page_count = min(max_pages_per_pdf, len(doc))
        else:
            page_count = len(doc)
        total_pages += page_count
        print(f"   {pdf_info['path'].name}: {page_count} pages")
        doc.close()

    print(f"\n💰 Will process ~{total_pages} pages total")
    print()

    # Extract each PDF
    for i, pdf_info in enumerate(pdfs_to_extract, 1):
        print(f"\n{'='*60}")
        print(f"📖 [{i}/{len(pdfs_to_extract)}] {pdf_info['path'].name}")
        print(f"📁 Folder: {pdf_info['folder']}")
        print(f"📚 Collection: {pdf_info['collection_name']}")
        print(f"{'='*60}")

        # Extract text
        print(f"⏳ Starting OCR extraction...")
        pages_dict = extract_pdf_text(pdf_info['path'], client, max_pages=max_pages_per_pdf)

        # Save JSON
        print(f"💾 Saving extracted text...")
        save_extracted_text(pdf_info, pages_dict, max_pages_per_pdf)

    print(f"\n{'='*80}")
    print(f"✅ SUCCESS: Successfully extracted {len(pdfs_to_extract)} PDF(s)")
    print(f"💾 Texts saved to: {EXTRACTED_TEXTS_DIR}/")
    print(f"{'='*80}")


if __name__ == "__main__":
    main()
