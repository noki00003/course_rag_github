"""
Course RAG MCP Server

FastMCP server providing tools and resources for searching university course materials.
"""
from fastmcp import FastMCP
from typing import Optional
import os

# Import tool functions
from mcp_server.tools import (
    # Tools
    search_collection_tool,
    search_multiple_collections_tool,
    search_text_in_materials,
    regex_search_materials,
    list_collections_tool,
    get_collection_info_tool,
    get_chunk_by_index_tool,
    pdf_page_to_image_tool,
    # Resources
    get_course_overview,
    get_all_collections,
    get_extracted_files,
    get_collection_metadata
)

# Import cache regeneration
from mcp_server.chromadb_cache import regenerate_cache

# Create FastMCP server instance
mcp = FastMCP("Course RAG Server")


# ============================================================================
# TOOLS
# ============================================================================

@mcp.tool()
def search_collection(collection_name: str, query: str, top_k: int = 3):
    """
    Durchsucht eine ChromaDB-Collection semantisch nach relevanten Chunks.

    Verwendet text-embedding-005 für semantische Suche und erweitert automatisch
    den Kontext durch Einbeziehung benachbarter Chunks (N-1, N, N+1).

    WICHTIG: Verwende präzise Keywords für beste Ergebnisse:
    - Für "Aufgabe 1" → "Exercise 1" (Englisch)
    - Für "Definition X" → exakt "Definition X"
    - Für Themen → englische Fachbegriffe (z.B. "continuity", "epsilon delta")

    Args:
        collection_name: Name der ChromaDB-Collection (z.B. "mfi3_lecture_slides_1")
        query: Suchbegriff oder Keywords (z.B. "Exercise 1", "Definition 1.3.1")
        top_k: Anzahl der zu findenden Chunks (Standard: 3, empfohlen: 3-10)

    Returns:
        Dict mit 'success', 'results', 'collection', 'query'
    """
    return search_collection_tool(collection_name, query, top_k)


@mcp.tool()
def search_multiple_collections(collection_names: list, query: str, top_k: int = 3):
    """
    Durchsucht mehrere ChromaDB-Collections parallel und kombiniert Ergebnisse nach Relevanz.

    Besonders nützlich, wenn du nicht weißt, in welcher Datei/Collection die Information ist.
    Die Ergebnisse werden nach Relevanz-Score sortiert und die besten top_k werden zurückgegeben.

    WICHTIG: Verwende präzise Keywords für beste Ergebnisse (siehe search_collection).

    Args:
        collection_names: Liste von Collection-Namen (z.B. ["mfi3_lecture_slides_1", "mfi3_proofs_Proofs"])
        query: Suchbegriff oder Keywords
        top_k: Gesamtanzahl der besten Chunks über alle Collections (Standard: 3)

    Returns:
        Dict mit 'success', 'results', 'collections_searched', 'query'
    """
    return search_multiple_collections_tool(collection_names, query, top_k)


@mcp.tool()
def search_text(
    search_term: str,
    folder: Optional[str] = None,
    case_sensitive: bool = False,
    match_whole_word: bool = False
):
    """
    Durchsucht extrahierte JSON-Texte nach exakten Begriffen (Textsuche).

    Nützlich für präzise Referenzen, die möglicherweise nicht semantisch gefunden werden:
    - "Definition 1.3.1" (exakte Definitionsnummer)
    - "Exercise 1" (exakte Aufgabennummer)
    - "Theorem 2.4.5" (exakte Theorem-Referenz)

    Im Gegensatz zur semantischen Suche findet diese Funktion exakte Text-Matches.

    Args:
        search_term: Zu suchender Text (z.B. "Definition 1.3.1", "Exercise 1")
        folder: Optionaler Unterordner (z.B. "exercises", "lecture_slides", "proofs")
        case_sensitive: Groß-/Kleinschreibung beachten (Standard: False)
        match_whole_word: Nur ganze Wörter matchen (Standard: False)

    Returns:
        Dict mit 'success', 'matches' (Liste von Fundstellen), 'total_matches'
    """
    return search_text_in_materials(search_term, folder, case_sensitive, match_whole_word)


@mcp.tool()
def search_regex(pattern: str, folder: Optional[str] = None, max_matches: int = 20):
    """
    Durchsucht extrahierte JSON-Texte mit Regex-Pattern.

    Besonders nützlich für:
    - Alle Definitionen finden: r"Definition \\d+\\.\\d+\\.\\d+"
    - Alle Theoreme finden: r"Theorem \\d+\\.\\d+\\.\\d+"
    - Alle Exercises finden: r"Exercise \\d+"
    - Alle Beispiele finden: r"Example \\d+\\.\\d+\\.\\d+"

    Args:
        pattern: Regex-Pattern (Python re Syntax)
        folder: Optionaler Unterordner (z.B. "exercises", "lecture_slides")
        max_matches: Maximale Anzahl Matches (Standard: 20)

    Returns:
        Dict mit 'success', 'matches', 'total_matches', 'pattern'
    """
    return regex_search_materials(pattern, folder, max_matches)


@mcp.tool()
def list_collections():
    """
    Listet alle verfügbaren ChromaDB-Collections auf.

    Zeigt alle Collections mit Namen und Anzahl der Chunks.
    Nützlich, um zu sehen, welche Materialien indexiert sind.

    Returns:
        Dict mit 'success', 'collections' (Liste mit name und count), 'total'
    """
    return list_collections_tool()


@mcp.tool()
def get_collection_info(collection_name: str):
    """
    Gibt detaillierte Informationen über eine ChromaDB-Collection zurück.

    Enthält:
    - Name der Collection
    - Anzahl der Chunks
    - Beispiel-Chunks (erste 3) mit Preview und Metadaten

    Args:
        collection_name: Name der Collection

    Returns:
        Dict mit 'success', 'name', 'count', 'sample_chunks'
    """
    return get_collection_info_tool(collection_name)


@mcp.tool()
def get_chunk(collection_name: str, chunk_index: int):
    """
    Ruft einen spezifischen Chunk anhand seines Index ab.

    Nützlich, wenn du eine exakte Chunk-Referenz hast (z.B. aus Metadaten oder
    vorherigen Suchergebnissen) und den vollständigen Inhalt abrufen möchtest.

    Args:
        collection_name: Name der Collection
        chunk_index: Index des Chunks (z.B. 42 für "chunk_42")

    Returns:
        Dict mit 'success', 'chunk_id', 'document', 'metadata'
    """
    return get_chunk_by_index_tool(collection_name, chunk_index)


@mcp.tool()
def pdf_page_to_image(pdf_path: str, page_number: int, dpi: int = 300):
    """
    Konvertiert eine PDF-Seite zu einem PNG-Bild zur visuellen Überprüfung.

    Nützlich für:
    - Graphen in LaTeX-PDFs überprüfen (TikZ, PGFPlots)
    - Formatierung visuell kontrollieren
    - Diagramme aus kompilierten PDFs ansehen

    Das Bild wird in mcp_images/current_page.png gespeichert und überschreibt
    vorheriges Bild, sodass immer nur ein Bild im Ordner liegt.

    Args:
        pdf_path: Pfad zur PDF-Datei (absolut oder relativ, z.B. "pdfs/mfi3/exercise_sheet_2.pdf")
        page_number: Seitennummer (1-indexed, wie im PDF-Viewer)
        dpi: Auflösung für Rendering (Standard: 300, höher = bessere Qualität)

    Returns:
        Dict mit 'success', 'image_path', 'page_number', 'pdf_path', 'total_pages'
    """
    return pdf_page_to_image_tool(pdf_path, page_number, dpi)


# ============================================================================
# RESOURCES
# ============================================================================

# Note: FastMCP requires resources to have template parameters.
# Static resources are provided through tools instead (list_collections, etc.)

@mcp.resource("collections://{collection_name}/metadata")
def collection_metadata(collection_name: str):
    """
    Gibt Metadaten einer spezifischen Collection zurück.

    Template-Resource mit collection_name als Parameter.

    Args:
        collection_name: Name der Collection

    Returns:
        Dict mit 'success', 'name', 'count', 'sample_chunks'
    """
    return get_collection_metadata(collection_name)


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    # Regenerate chromadb_texts cache on startup
    print("Initializing Course RAG Server...")
    print("Regenerating text cache from ChromaDB...")

    cache_result = regenerate_cache()

    if cache_result['success']:
        print(f"✓ Cache regenerated: {cache_result.get('files_created', 0)} files, "
              f"{cache_result.get('total_chunks', 0)} chunks")
    else:
        print(f"✗ Cache regeneration failed: {cache_result.get('error', 'Unknown error')}")
        print("  (Server will continue, but text search may not work)")

    print("Starting MCP server...")
    # Run the server
    mcp.run()
