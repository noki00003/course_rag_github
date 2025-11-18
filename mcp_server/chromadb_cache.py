#!/usr/bin/env python3
"""
ChromaDB Cache Generator

Extracts texts from ChromaDB collections and creates a searchable cache
in the chromadb_texts/ directory. This cache is regenerated on MCP server startup.
"""
import os
import json
import shutil
from pathlib import Path
from typing import Optional
import chromadb
from dotenv import load_dotenv

load_dotenv()

# Configuration
CHROMA_DB_PATH = os.getenv('CHROMA_DB_PATH', './chroma_db')
CHROMADB_TEXTS_PATH = os.getenv('CHROMADB_TEXTS_PATH', './chromadb_texts')


def regenerate_cache() -> dict:
    """
    Regenerate the chromadb_texts cache from ChromaDB collections.

    This function:
    1. Deletes the existing chromadb_texts/ directory
    2. Reads all collections from ChromaDB
    3. Extracts all chunks and organizes them as "pages"
    4. Writes one JSON file per collection

    Returns:
        Dict with success status and statistics
    """
    try:
        cache_path = Path(CHROMADB_TEXTS_PATH)

        # Step 1: Clear existing cache
        if cache_path.exists():
            shutil.rmtree(cache_path)
        cache_path.mkdir(parents=True, exist_ok=True)

        # Step 2: Initialize ChromaDB client
        chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        collections = chroma_client.list_collections()

        if not collections:
            return {
                "success": True,
                "message": "No collections found in ChromaDB",
                "collections_processed": 0,
                "files_created": 0
            }

        # Step 3: Process each collection
        files_created = 0
        total_chunks = 0

        for collection in collections:
            try:
                # Get all chunks from collection
                result = collection.get(
                    include=['documents', 'metadatas']
                )

                if not result['ids']:
                    continue

                # Sort by chunk_index to maintain order
                chunks_data = []
                for chunk_id, document, metadata in zip(
                    result['ids'],
                    result['documents'],
                    result['metadatas']
                ):
                    chunk_index = metadata.get('chunk_index', 0)
                    chunks_data.append({
                        'chunk_index': chunk_index,
                        'document': document,
                        'metadata': metadata
                    })

                # Sort by chunk_index
                chunks_data.sort(key=lambda x: x['chunk_index'])

                # Convert to pages format (for compatibility with search tools)
                pages = {}
                for chunk in chunks_data:
                    page_num = str(chunk['chunk_index'])
                    pages[page_num] = chunk['document']

                # Extract metadata from first chunk
                first_metadata = chunks_data[0]['metadata'] if chunks_data else {}

                # Create JSON structure
                json_data = {
                    "metadata": {
                        "filename": first_metadata.get('filename', 'Unknown'),
                        "folder": first_metadata.get('folder', 'Unknown'),
                        "total_pages": len(chunks_data),
                        "source": "chromadb",
                        "collection_name": collection.name
                    },
                    "pages": pages
                }

                # Write JSON file (one per collection)
                json_file = cache_path / f"{collection.name}.json"
                with open(json_file, 'w', encoding='utf-8') as f:
                    json.dump(json_data, f, indent=2, ensure_ascii=False)

                files_created += 1
                total_chunks += len(chunks_data)

            except Exception as e:
                # Log error but continue with other collections
                print(f"Warning: Failed to process collection {collection.name}: {e}")
                continue

        return {
            "success": True,
            "message": f"Cache regenerated successfully",
            "collections_processed": len(collections),
            "files_created": files_created,
            "total_chunks": total_chunks,
            "cache_path": str(cache_path)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": "Failed to regenerate cache"
        }


def get_cache_info() -> dict:
    """
    Get information about the current cache state.

    Returns:
        Dict with cache statistics
    """
    try:
        cache_path = Path(CHROMADB_TEXTS_PATH)

        if not cache_path.exists():
            return {
                "success": True,
                "exists": False,
                "message": "Cache directory does not exist"
            }

        json_files = list(cache_path.glob("*.json"))

        return {
            "success": True,
            "exists": True,
            "files_count": len(json_files),
            "cache_path": str(cache_path),
            "files": [f.name for f in json_files]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    # Test the cache regeneration
    print("Regenerating ChromaDB text cache...")
    result = regenerate_cache()

    if result['success']:
        print(f"✓ {result['message']}")
        print(f"  Collections processed: {result.get('collections_processed', 0)}")
        print(f"  Files created: {result.get('files_created', 0)}")
        print(f"  Total chunks: {result.get('total_chunks', 0)}")
        print(f"  Cache path: {result.get('cache_path', 'Unknown')}")
    else:
        print(f"✗ Error: {result.get('error', 'Unknown error')}")

    # Show cache info
    print("\nCache info:")
    info = get_cache_info()
    print(f"  Exists: {info.get('exists', False)}")
    print(f"  Files: {info.get('files_count', 0)}")
