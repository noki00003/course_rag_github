#!/usr/bin/env python3
"""
Index extracted texts into ChromaDB.
Reads JSON files from extracted_texts/ folder and creates ChromaDB collections.

This is Step 2 of the 2-step indexing process.
Text extraction (expensive OCR) is already done in Step 1.

Usage:
    python index_from_texts.py
"""
import os
import sys
import json
from pathlib import Path
from dotenv import load_dotenv
import chromadb
from google import genai

# Get the project root directory (now 2 levels up: course_indexing/ -> scripts/ -> project_root/)
PROJECT_ROOT = Path(__file__).parent.parent.parent

# Load environment variables from project root
load_dotenv(PROJECT_ROOT / ".env")

# Configuration
EXTRACTED_TEXTS_DIR = PROJECT_ROOT / "extracted_texts"
CHROMA_DB_DIR = PROJECT_ROOT / "chroma_db"
CHUNK_SIZE = 1500  # characters per chunk
CHUNK_OVERLAP = 250  # overlap between chunks


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    """Split text into overlapping chunks."""
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk)
        start = end - overlap
    return chunks


def create_smart_batches(items: list, max_tokens: int = 12000) -> list[list]:
    """
    Create batches based on estimated token count to stay within API limits.

    Args:
        items: List of items to batch (chunks, metadatas, ids as tuples)
        max_tokens: Maximum tokens per batch (default: 12000 for safety with mathematical text)

    Returns:
        List of batches, where each batch is a list of items
    """
    batches = []
    current_batch = []
    current_token_count = 0

    for item in items:
        # Extract chunk text (first element of tuple)
        chunk_text = item[0]

        # Very conservative estimate for mathematical/technical text: ~1 token per 2 characters
        # (mathematical symbols, formulas, and technical terms use significantly more tokens)
        estimated_tokens = len(chunk_text) // 2

        # If adding this item would exceed limit and we have items in current batch
        if current_token_count + estimated_tokens > max_tokens and current_batch:
            # Save current batch and start new one
            batches.append(current_batch)
            current_batch = [item]
            current_token_count = estimated_tokens
        else:
            # Add item to current batch
            current_batch.append(item)
            current_token_count += estimated_tokens

    # Add final batch if not empty
    if current_batch:
        batches.append(current_batch)

    return batches


def load_extracted_text(json_file: Path) -> dict:
    """Load extracted text from JSON file."""
    with open(json_file, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_collection_metadata(collection) -> dict:
    """Get metadata from collection."""
    try:
        results = collection.get(limit=1, include=['metadatas'])
        if results['metadatas']:
            return results['metadatas'][0]
        return {}
    except:
        return {}


def main():
    print("=" * 80)
    print("🔮 Indexing extracted texts into ChromaDB")
    print("=" * 80)
    print()

    # Parse arguments
    filter_course = None
    filter_files = None
    if len(sys.argv) > 1:
        i = 1
        while i < len(sys.argv):
            arg = sys.argv[i]
            if arg == "--course":
                if i + 1 >= len(sys.argv):
                    print("❌ --course requires a course name")
                    sys.exit(1)
                filter_course = sys.argv[i + 1]
                print(f"🔍 Filtering to course: {filter_course}")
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
                print(f"🔍 Filtering to files: {filter_files}")
            else:
                print(f"❌ Invalid argument '{arg}'. Usage: python index_from_texts.py [--course COURSE_NAME] [--files FILE1.pdf FILE2.pdf ...]")
                sys.exit(1)
        print()

    # Check if extracted_texts directory exists
    texts_dir = Path(EXTRACTED_TEXTS_DIR)
    if not texts_dir.exists():
        print(f"❌ Directory '{EXTRACTED_TEXTS_DIR}' not found!")
        print("   Run extract_texts.py first to extract text from PDFs.")
        sys.exit(1)

    # Find all JSON files
    json_files = list(texts_dir.glob("*.json"))

    # IMPORTANT: Exclude exercise_sheets - they should only be extracted (OCR), never embedded
    json_files = [f for f in json_files if "exercise_sheets" not in f.stem]
    print(f"🚫 Excluded exercise_sheets from indexing (OCR only, no embeddings)")

    # Filter by course if specified
    if filter_course:
        json_files = [f for f in json_files if f.stem.startswith(f"{filter_course}_")]
        if not json_files:
            print(f"❌ No JSON files found for course '{filter_course}'!")
            print("   Run extract_texts.py --course {filter_course} first.")
            sys.exit(1)

    # Filter by specific files if specified
    if filter_files:
        # Normalize filter_files (remove .pdf extension if present, match against collection name)
        normalized_filters = [f.replace('.pdf', '') for f in filter_files]

        original_count = len(json_files)
        original_files = json_files.copy()

        # Match by checking if any normalized filter is in the json file stem
        json_files = [
            f for f in json_files
            if any(nf in f.stem for nf in normalized_filters)
        ]

        if not json_files:
            print(f"❌ No JSON files matched the specified files: {filter_files}")
            print(f"   Available JSON files:")
            for jf in original_files:
                print(f"      - {jf.name}")
            sys.exit(1)

        print(f"🔍 Filtered to {len(json_files)} file(s) from {original_count} total:")
        for jf in json_files:
            print(f"   - {jf.name}")
        print()

    if not json_files:
        print(f"❌ No JSON files found in '{EXTRACTED_TEXTS_DIR}'!")
        print("   Run extract_texts.py first.")
        sys.exit(1)

    print(f"📁 Found {len(json_files)} extracted text file(s)")

    # Initialize Vertex AI client
    print("📡 Connecting to Vertex AI...")
    client = genai.Client()

    # Initialize ChromaDB
    print(f"💾 Setting up ChromaDB at {CHROMA_DB_DIR}...")
    chroma_client = chromadb.PersistentClient(path=CHROMA_DB_DIR)

    # Get existing collections
    existing_collections = {c.name: c for c in chroma_client.list_collections()}
    print(f"📚 Found {len(existing_collections)} existing collection(s)")

    # Check which need indexing
    to_index = []
    to_skip = []

    print("\n🔍 Checking which texts need indexing...")
    for json_file in json_files:
        data = load_extracted_text(json_file)
        metadata = data['metadata']
        collection_name = metadata['collection_name']

        # Check if collection exists with same file hash
        if collection_name in existing_collections:
            collection = existing_collections[collection_name]
            stored_meta = get_collection_metadata(collection)
            stored_hash = stored_meta.get('file_hash')

            if stored_hash == metadata['file_hash']:
                to_skip.append(json_file)
                print(f"   ✅ {json_file.stem} - already indexed")
            else:
                to_index.append((json_file, data, True))  # needs recreate
                print(f"   🔄 {json_file.stem} - will re-index (hash changed)")
        else:
            to_index.append((json_file, data, False))  # new
            print(f"   🆕 {json_file.stem} - new collection")

    print(f"\n✅ Skipping {len(to_skip)} already indexed")
    print(f"🆕 Indexing {len(to_index)} collection(s)")

    if not to_index:
        print("\n✅ Everything is already indexed!")
        return

    # Process each text file
    for i, (json_file, data, needs_recreate) in enumerate(to_index, 1):
        metadata = data['metadata']
        pages = data['pages']
        collection_name = metadata['collection_name']

        print(f"\n{'='*60}")
        print(f"📖 [{i}/{len(to_index)}] {metadata['filename']}")
        print(f"📁 Folder: {metadata['folder']}")
        print(f"📚 Collection: {collection_name}")
        print(f"{'='*60}")

        # Delete old collection if exists
        if needs_recreate:
            chroma_client.delete_collection(name=collection_name)
            print(f"   🗑️  Removed old collection")

        # Create new collection
        collection = chroma_client.create_collection(name=collection_name)
        print(f"   ✨ Created new collection")

        # Use pages directly as chunks (1 page = 1 chunk)
        # Sort pages by number to ensure correct order
        page_numbers = sorted(int(k) for k in pages.keys())
        chunks = [pages[str(i)] for i in page_numbers]

        print(f"   📄 Using {len(pages)} pages as chunks (1 page = 1 chunk)")
        print(f"   📏 Total text: {sum(len(chunk) for chunk in chunks):,} characters")
        print(f"   📦 Created {len(chunks)} chunks")

        # Prepare data for batching (chunk, metadata, id)
        batch_items = []
        for i, (page_num, chunk) in enumerate(zip(page_numbers, chunks)):
            chunk_metadata = {
                "source": metadata['file_path'],
                "file_hash": metadata['file_hash'],
                "filename": metadata['filename'],
                "folder": metadata['folder'],
                "page_number": page_num,      # Explicit page number (0-indexed from PDF)
                "chunk_index": i,             # Same as page_number in this strategy
                "total_chunks": len(chunks)   # Total pages = total chunks
            }
            batch_items.append((chunk, chunk_metadata, f"chunk_{i}"))

        # Create smart batches based on token estimation
        print(f"   🔮 Generating embeddings with smart batching...")
        smart_batches = create_smart_batches(batch_items, max_tokens=10000)
        total_batches = len(smart_batches)
        print(f"      Created {total_batches} optimized batches")

        for batch_num, batch in enumerate(smart_batches, 1):
            # Unpack batch items
            batch_chunks = [item[0] for item in batch]
            batch_metadatas = [item[1] for item in batch]
            batch_ids = [item[2] for item in batch]

            # Get embeddings from Vertex AI
            response = client.models.embed_content(
                model="text-embedding-005",
                contents=batch_chunks
            )

            # Extract embeddings
            embeddings = [embedding.values for embedding in response.embeddings]

            # Add to ChromaDB
            collection.add(
                documents=batch_chunks,
                embeddings=embeddings,
                metadatas=batch_metadatas,
                ids=batch_ids
            )

            print(f"      Batch {batch_num}/{total_batches} done ({len(batch_chunks)} chunks, ~{sum(len(c)//4 for c in batch_chunks)} tokens)")

        print(f"   ✅ Successfully indexed {len(chunks)} chunks")

    print(f"\n{'='*80}")
    print(f"✅ Successfully indexed {len(to_index)} collection(s)")
    print(f"💾 Database stored at: {CHROMA_DB_DIR}")
    print(f"💰 Cost saved by skipping {len(to_skip)} unchanged collections!")
    print(f"{'='*80}")


if __name__ == "__main__":
    main()
