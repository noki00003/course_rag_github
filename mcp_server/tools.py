"""
MCP Tools and Resources for Course RAG System
"""
from dotenv import load_dotenv
import chromadb
from google import genai
import os
import json
import re
from pathlib import Path
from typing import Optional
import fitz  # PyMuPDF

# Import existing search functions
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from search_tool import search_course_materials, search_multiple_collections

load_dotenv()

# Configuration
CHROMA_DB_PATH = os.getenv('CHROMA_DB_PATH', './chroma_db')
CHROMADB_TEXTS_PATH = os.getenv('CHROMADB_TEXTS_PATH', './chromadb_texts')
EXTRACTED_TEXTS_PATH = os.getenv('EXTRACTED_TEXTS_PATH', './extracted_texts')  # Fallback
MCP_IMAGES_PATH = os.getenv('MCP_IMAGES_PATH', './mcp_images')  # PDF page image cache


def get_search_texts_path():
    """
    Get the path for text/regex search.

    Prefers chromadb_texts/ (regenerated cache from ChromaDB),
    falls back to extracted_texts/ (OCR cache) if chromadb_texts/ is empty/missing.

    Returns:
        Path object for the search directory
    """
    chromadb_path = Path(CHROMADB_TEXTS_PATH)
    extracted_path = Path(EXTRACTED_TEXTS_PATH)

    # Check if chromadb_texts exists and has content
    if chromadb_path.exists() and any(chromadb_path.glob("*.json")):
        return chromadb_path

    # Fallback to extracted_texts
    if extracted_path.exists():
        return extracted_path

    # Neither exists - return chromadb_path (will cause proper error later)
    return chromadb_path


# ============================================================================
# TOOLS
# ============================================================================

def search_collection_tool(collection_name: str, query: str, top_k: int = 3) -> dict:
    """
    Durchsucht eine ChromaDB-Collection semantisch nach relevanten Chunks.

    Verwendet text-embedding-005 für semantische Suche und erweitert automatisch
    den Kontext durch Einbeziehung benachbarter Chunks (N-1, N, N+1).

    Args:
        collection_name: Name der ChromaDB-Collection (z.B. "mfi3_lecture_slides_1")
        query: Suchbegriff oder Keywords (z.B. "Exercise 1", "Definition 1.3.1")
        top_k: Anzahl der zu findenden Chunks (Standard: 3)

    Returns:
        Dict mit 'success', 'results', 'message'
    """
    try:
        result_text = search_course_materials(collection_name, query, top_k)
        return {
            "success": True,
            "results": result_text,
            "collection": collection_name,
            "query": query
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "collection": collection_name,
            "query": query
        }


def search_multiple_collections_tool(collection_names: list, query: str, top_k: int = 3) -> dict:
    """
    Durchsucht mehrere ChromaDB-Collections parallel und kombiniert Ergebnisse nach Relevanz.

    Args:
        collection_names: Liste von Collection-Namen
        query: Suchbegriff oder Keywords
        top_k: Gesamtanzahl der besten Chunks über alle Collections (Standard: 3)

    Returns:
        Dict mit 'success', 'results', 'message'
    """
    try:
        result_text = search_multiple_collections(collection_names, query, top_k)
        return {
            "success": True,
            "results": result_text,
            "collections_searched": collection_names,
            "query": query
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "collections_searched": collection_names,
            "query": query
        }


def search_text_in_materials(
    search_term: str,
    folder: Optional[str] = None,
    case_sensitive: bool = False,
    match_whole_word: bool = False
) -> dict:
    """
    Durchsucht extrahierte JSON-Texte nach exakten Begriffen (z.B. "Definition 1.3.1").

    Nützlich für Textsuche nach präzisen Referenzen, die möglicherweise nicht
    semantisch gefunden werden.

    Args:
        search_term: Zu suchender Text (z.B. "Definition 1.3.1", "Exercise 1")
        folder: Optionaler Unterordner (z.B. "exercises", "lecture_slides", "proofs")
        case_sensitive: Groß-/Kleinschreibung beachten (Standard: False)
        match_whole_word: Nur ganze Wörter matchen (Standard: False)

    Returns:
        Dict mit 'success', 'matches' (Liste von Fundstellen), 'total_matches'
    """
    try:
        base_path = get_search_texts_path()

        # Determine search path based on structure
        # chromadb_texts: flat structure (*.json in root)
        # extracted_texts: hierarchical (folder/json/*.json)
        if base_path.name == 'chromadb_texts':
            # Flat structure - search in root
            search_path = base_path
        else:
            # Hierarchical structure - use folder/json
            if folder:
                search_path = base_path / folder / "json"
            else:
                search_path = base_path

        if not search_path.exists():
            return {
                "success": False,
                "error": f"Path not found: {search_path}"
            }

        matches = []

        # Find all JSON files
        json_files = list(search_path.rglob("*.json"))

        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Search in pages
                if 'pages' in data:
                    for page_num, page_text in data['pages'].items():
                        # Prepare search term and text
                        if not case_sensitive:
                            search_in = page_text.lower()
                            term = search_term.lower()
                        else:
                            search_in = page_text
                            term = search_term

                        # Word boundary matching
                        if match_whole_word:
                            pattern = r'\b' + re.escape(term) + r'\b'
                            if re.search(pattern, search_in, re.IGNORECASE if not case_sensitive else 0):
                                matches.append({
                                    "file": str(json_file.relative_to(base_path)),
                                    "page": page_num,
                                    "filename": data.get('metadata', {}).get('filename', 'Unknown'),
                                    "context": _extract_context(page_text, term, case_sensitive)
                                })
                        else:
                            if term in search_in:
                                matches.append({
                                    "file": str(json_file.relative_to(base_path)),
                                    "page": page_num,
                                    "filename": data.get('metadata', {}).get('filename', 'Unknown'),
                                    "context": _extract_context(page_text, term, case_sensitive)
                                })

            except Exception as e:
                # Skip files that can't be read
                continue

        return {
            "success": True,
            "matches": matches,
            "total_matches": len(matches),
            "search_term": search_term,
            "searched_in": str(base_path)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def regex_search_materials(
    pattern: str,
    folder: Optional[str] = None,
    max_matches: int = 20
) -> dict:
    """
    Durchsucht extrahierte JSON-Texte mit Regex-Pattern.

    Besonders nützlich für:
    - Alle Definitionen finden: r"Definition \\d+\\.\\d+\\.\\d+"
    - Alle Theoreme finden: r"Theorem \\d+\\.\\d+\\.\\d+"
    - Alle Exercises finden: r"Exercise \\d+"

    Args:
        pattern: Regex-Pattern (Python re Syntax)
        folder: Optionaler Unterordner (z.B. "exercises", "lecture_slides")
        max_matches: Maximale Anzahl Matches (Standard: 20)

    Returns:
        Dict mit 'success', 'matches', 'pattern'
    """
    try:
        base_path = get_search_texts_path()

        # Determine search path based on structure
        # chromadb_texts: flat structure (*.json in root)
        # extracted_texts: hierarchical (folder/json/*.json)
        if base_path.name == 'chromadb_texts':
            # Flat structure - search in root
            search_path = base_path
        else:
            # Hierarchical structure - use folder/json
            if folder:
                search_path = base_path / folder / "json"
            else:
                search_path = base_path

        if not search_path.exists():
            return {
                "success": False,
                "error": f"Path not found: {search_path}"
            }

        matches = []
        regex = re.compile(pattern)

        # Find all JSON files
        json_files = list(search_path.rglob("*.json"))

        for json_file in json_files:
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                # Search in pages
                if 'pages' in data:
                    for page_num, page_text in data['pages'].items():
                        # Find all matches
                        for match in regex.finditer(page_text):
                            if len(matches) >= max_matches:
                                break

                            matches.append({
                                "file": str(json_file.relative_to(base_path)),
                                "page": page_num,
                                "filename": data.get('metadata', {}).get('filename', 'Unknown'),
                                "match": match.group(0),
                                "context": _extract_context_around_match(page_text, match)
                            })

                        if len(matches) >= max_matches:
                            break

            except Exception as e:
                continue

        return {
            "success": True,
            "matches": matches,
            "total_matches": len(matches),
            "pattern": pattern,
            "searched_in": str(base_path)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def list_collections_tool() -> dict:
    """
    Listet alle verfügbaren ChromaDB-Collections auf.

    Returns:
        Dict mit 'success', 'collections' (Liste von Namen), 'total'
    """
    try:
        chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        collections = chroma_client.list_collections()

        collection_info = []
        for col in collections:
            collection_info.append({
                "name": col.name,
                "count": col.count()
            })

        return {
            "success": True,
            "collections": collection_info,
            "total": len(collection_info)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_collection_info_tool(collection_name: str) -> dict:
    """
    Gibt detaillierte Informationen über eine ChromaDB-Collection zurück.

    Args:
        collection_name: Name der Collection

    Returns:
        Dict mit 'success', 'name', 'count', 'metadata', 'sample_chunks'
    """
    try:
        chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        collection = chroma_client.get_collection(name=collection_name)

        # Get total count
        total_count = collection.count()

        # Get sample chunks (first 3)
        sample = collection.get(limit=3, include=['documents', 'metadatas'])

        sample_chunks = []
        if sample['ids']:
            for chunk_id, doc, meta in zip(sample['ids'], sample['documents'], sample['metadatas']):
                sample_chunks.append({
                    "id": chunk_id,
                    "preview": doc[:200] + "..." if len(doc) > 200 else doc,
                    "metadata": meta
                })

        return {
            "success": True,
            "name": collection_name,
            "count": total_count,
            "sample_chunks": sample_chunks
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "collection": collection_name
        }


def get_chunk_by_index_tool(collection_name: str, chunk_index: int) -> dict:
    """
    Ruft einen spezifischen Chunk anhand seines Index ab.

    Args:
        collection_name: Name der Collection
        chunk_index: Index des Chunks (z.B. 42 für "chunk_42")

    Returns:
        Dict mit 'success', 'chunk_id', 'document', 'metadata'
    """
    try:
        chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
        collection = chroma_client.get_collection(name=collection_name)

        chunk_id = f"chunk_{chunk_index}"

        result = collection.get(
            ids=[chunk_id],
            include=['documents', 'metadatas']
        )

        if not result['ids']:
            return {
                "success": False,
                "error": f"Chunk {chunk_id} not found in collection {collection_name}"
            }

        return {
            "success": True,
            "chunk_id": result['ids'][0],
            "document": result['documents'][0],
            "metadata": result['metadatas'][0]
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "collection": collection_name,
            "chunk_index": chunk_index
        }


def pdf_page_to_image_tool(pdf_path: str, page_number: int, dpi: int = 300) -> dict:
    """
    Konvertiert eine PDF-Seite zu einem PNG-Bild zur visuellen Überprüfung.

    Nützlich für:
    - Graphen in LaTeX-PDFs überprüfen (TikZ, PGFPlots)
    - Formatierung visuell kontrollieren
    - Diagramme aus kompilierten PDFs ansehen

    Das Bild wird in mcp_images/current_page.png gespeichert und überschreibt
    vorherige Bilder, sodass immer nur ein Bild im Ordner liegt.

    Args:
        pdf_path: Pfad zur PDF-Datei (absolut oder relativ)
        page_number: Seitennummer (1-indexed, wie im PDF-Viewer)
        dpi: Auflösung für Rendering (Standard: 300, höher = bessere Qualität)

    Returns:
        Dict mit 'success', 'image_path', 'page_number', 'pdf_path'
    """
    try:
        # Convert to Path object and resolve
        pdf_file = Path(pdf_path)

        # If relative path, resolve relative to current working directory
        if not pdf_file.is_absolute():
            pdf_file = Path.cwd() / pdf_file

        # Validate PDF exists
        if not pdf_file.exists():
            return {
                "success": False,
                "error": f"PDF file not found: {pdf_path}",
                "pdf_path": str(pdf_file)
            }

        # Open PDF
        doc = fitz.open(str(pdf_file))

        # Store page count before potential early return
        total_pages = doc.page_count

        # Validate page number
        if page_number < 1 or page_number > total_pages:
            doc.close()
            return {
                "success": False,
                "error": f"Invalid page number: {page_number}. PDF has {total_pages} pages.",
                "pdf_path": str(pdf_file),
                "page_number": page_number,
                "total_pages": total_pages
            }

        # Get page (convert 1-indexed to 0-indexed)
        page = doc[page_number - 1]

        # Calculate zoom factor for desired DPI (default 72 DPI in fitz)
        zoom = dpi / 72
        mat = fitz.Matrix(zoom, zoom)

        # Render page to pixmap
        pix = page.get_pixmap(matrix=mat)

        # Ensure output directory exists
        output_dir = Path(MCP_IMAGES_PATH)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Save to fixed filename (overwrites previous)
        output_path = output_dir / "current_page.png"
        pix.save(str(output_path))

        # Close document
        doc.close()

        return {
            "success": True,
            "image_path": str(output_path.absolute()),
            "page_number": page_number,
            "pdf_path": str(pdf_file),
            "total_pages": total_pages,
            "dpi": dpi
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "pdf_path": pdf_path,
            "page_number": page_number
        }


# ============================================================================
# RESOURCES
# ============================================================================

def get_course_overview() -> dict:
    """
    Resource: course://overview

    Gibt eine Übersicht über alle Kursmaterialien zurück.
    """
    try:
        base_path = Path(EXTRACTED_TEXTS_PATH)
        overview = {
            "courses": {},
            "total_files": 0
        }

        # Scan extracted_texts structure
        if base_path.exists():
            for course_folder in base_path.iterdir():
                if course_folder.is_dir():
                    course_name = course_folder.name
                    overview["courses"][course_name] = {
                        "folders": {},
                        "total_files": 0
                    }

                    # Scan subfolders
                    for subfolder in course_folder.iterdir():
                        if subfolder.is_dir():
                            json_folder = subfolder / "json"
                            if json_folder.exists():
                                json_files = list(json_folder.glob("*.json"))
                                overview["courses"][course_name]["folders"][subfolder.name] = len(json_files)
                                overview["courses"][course_name]["total_files"] += len(json_files)
                                overview["total_files"] += len(json_files)

        return {
            "success": True,
            "overview": overview
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_all_collections() -> dict:
    """
    Resource: collections://all

    Gibt alle ChromaDB-Collections mit Details zurück.
    """
    return list_collections_tool()


def get_extracted_files(folder: Optional[str] = None) -> dict:
    """
    Resource: extracted://files

    Listet alle extrahierten JSON-Dateien auf.

    Args:
        folder: Optionaler Filter für Unterordner
    """
    try:
        base_path = Path(EXTRACTED_TEXTS_PATH)

        if folder:
            search_path = base_path / folder / "json"
        else:
            search_path = base_path

        if not search_path.exists():
            return {
                "success": False,
                "error": f"Path not found: {search_path}"
            }

        files = []
        for json_file in search_path.rglob("*.json"):
            try:
                with open(json_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                files.append({
                    "file": str(json_file.relative_to(base_path)),
                    "filename": data.get('metadata', {}).get('filename', 'Unknown'),
                    "pages": data.get('metadata', {}).get('total_pages', 0)
                })
            except:
                continue

        return {
            "success": True,
            "files": files,
            "total": len(files)
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


def get_collection_metadata(collection_name: str) -> dict:
    """
    Resource: collections://{name}/metadata

    Gibt Metadaten einer Collection zurück.
    """
    return get_collection_info_tool(collection_name)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _extract_context(text: str, search_term: str, case_sensitive: bool, context_chars: int = 150) -> str:
    """
    Extrahiert Kontext um einen Suchbegriff herum.
    """
    if not case_sensitive:
        pos = text.lower().find(search_term.lower())
    else:
        pos = text.find(search_term)

    if pos == -1:
        return ""

    start = max(0, pos - context_chars)
    end = min(len(text), pos + len(search_term) + context_chars)

    context = text[start:end]
    if start > 0:
        context = "..." + context
    if end < len(text):
        context = context + "..."

    return context


def _extract_context_around_match(text: str, match: re.Match, context_chars: int = 150) -> str:
    """
    Extrahiert Kontext um einen Regex-Match herum.
    """
    start = max(0, match.start() - context_chars)
    end = min(len(text), match.end() + context_chars)

    context = text[start:end]
    if start > 0:
        context = "..." + context
    if end < len(text):
        context = context + "..."

    return context
