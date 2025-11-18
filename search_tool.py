#!/usr/bin/env python3
"""
Search Tool for Course RAG System

Provides semantic search functionality with ChromaDB and context expansion.
"""
import os
from pathlib import Path
from dotenv import load_dotenv
import chromadb
from google import genai

# Load environment variables
load_dotenv()

# Configuration
CHROMA_DB_PATH = os.getenv('CHROMA_DB_PATH', './chroma_db')

# Initialize clients (lazy initialization)
_chroma_client = None
_genai_client = None


def get_chroma_client():
    """Get or initialize ChromaDB client."""
    global _chroma_client
    if _chroma_client is None:
        _chroma_client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
    return _chroma_client


def get_genai_client():
    """Get or initialize Google GenAI client."""
    global _genai_client
    if _genai_client is None:
        _genai_client = genai.Client()
    return _genai_client


def generate_query_embedding(query: str) -> list[float]:
    """
    Generate embedding for search query using text-embedding-005.

    Args:
        query: Search query string

    Returns:
        List of floats representing the embedding vector
    """
    client = get_genai_client()
    response = client.models.embed_content(
        model="text-embedding-005",
        contents=[query]
    )
    return response.embeddings[0].values


def get_chunk_with_context(collection, chunk_id: str, metadata: dict) -> tuple[str, list[dict]]:
    """
    Get a chunk with its surrounding context (N-1, N, N+1).

    Args:
        collection: ChromaDB collection
        chunk_id: ID of the target chunk (e.g., "chunk_42")
        metadata: Metadata of the target chunk

    Returns:
        Tuple of (combined_text, chunk_metadatas)
    """
    chunk_index = metadata.get('chunk_index', 0)
    total_chunks = metadata.get('total_chunks', 1)

    # Determine which chunks to fetch
    chunks_to_fetch = []

    # Previous chunk (N-1)
    if chunk_index > 0:
        chunks_to_fetch.append(f"chunk_{chunk_index - 1}")

    # Current chunk (N)
    chunks_to_fetch.append(chunk_id)

    # Next chunk (N+1)
    if chunk_index < total_chunks - 1:
        chunks_to_fetch.append(f"chunk_{chunk_index + 1}")

    # Fetch chunks from ChromaDB
    try:
        result = collection.get(
            ids=chunks_to_fetch,
            include=['documents', 'metadatas']
        )

        if not result['ids']:
            return "", []

        # Combine chunks in order
        combined_text = "\n\n---\n\n".join(result['documents'])

        return combined_text, result['metadatas']

    except Exception as e:
        # Fallback: return just the current chunk
        result = collection.get(
            ids=[chunk_id],
            include=['documents', 'metadatas']
        )
        return result['documents'][0] if result['documents'] else "", result['metadatas']


def search_course_materials(collection_name: str, query: str, top_k: int = 3) -> str:
    """
    Search a single ChromaDB collection semantically with context expansion.

    Args:
        collection_name: Name of the ChromaDB collection (e.g., "mfi3_lecture_slides_1")
        query: Search query or keywords (e.g., "Exercise 1", "Definition 1.3.1")
        top_k: Number of chunks to find (default: 3)

    Returns:
        Formatted string with search results including context
    """
    try:
        # Get clients
        chroma_client = get_chroma_client()

        # Get collection
        try:
            collection = chroma_client.get_collection(name=collection_name)
        except Exception as e:
            return f"Error: Collection '{collection_name}' not found. Available collections: {[c.name for c in chroma_client.list_collections()]}"

        # Generate query embedding
        query_embedding = generate_query_embedding(query)

        # Perform vector search
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k,
            include=['documents', 'metadatas', 'distances']
        )

        if not results['ids'][0]:
            return f"No results found for query: '{query}' in collection '{collection_name}'"

        # Format results with context expansion
        output_parts = []
        output_parts.append(f"Search Results for: '{query}'")
        output_parts.append(f"Collection: {collection_name}")
        output_parts.append(f"Found {len(results['ids'][0])} result(s)")
        output_parts.append("=" * 80)
        output_parts.append("")

        for i, (chunk_id, document, metadata, distance) in enumerate(zip(
            results['ids'][0],
            results['documents'][0],
            results['metadatas'][0],
            results['distances'][0]
        ), 1):
            # Get chunk with context (N-1, N, N+1)
            context_text, context_metas = get_chunk_with_context(collection, chunk_id, metadata)

            # Calculate relevance score (convert distance to similarity)
            relevance = 1 - (distance / 2)  # Normalize to 0-1 range

            output_parts.append(f"Result #{i}")
            output_parts.append(f"Relevance: {relevance:.2%}")
            output_parts.append(f"Source: {metadata.get('filename', 'Unknown')}")
            output_parts.append(f"Chunk: {metadata.get('chunk_index', 0)} / {metadata.get('total_chunks', 0)}")
            output_parts.append(f"Folder: {metadata.get('folder', 'Unknown')}")
            output_parts.append("")
            output_parts.append("Content (with context):")
            output_parts.append("-" * 80)
            output_parts.append(context_text)
            output_parts.append("-" * 80)
            output_parts.append("")

        return "\n".join(output_parts)

    except Exception as e:
        return f"Error searching collection '{collection_name}': {str(e)}"


def search_multiple_collections(collection_names: list[str], query: str, top_k: int = 3) -> str:
    """
    Search multiple ChromaDB collections in parallel and combine results by relevance.

    Args:
        collection_names: List of collection names to search
        query: Search query or keywords
        top_k: Total number of best chunks across all collections (default: 3)

    Returns:
        Formatted string with combined search results ranked by relevance
    """
    try:
        # Get clients
        chroma_client = get_chroma_client()

        # Generate query embedding once
        query_embedding = generate_query_embedding(query)

        # Collect results from all collections
        all_results = []

        for collection_name in collection_names:
            try:
                # Get collection
                collection = chroma_client.get_collection(name=collection_name)

                # Perform vector search
                results = collection.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k,  # Get top_k from each collection, then re-rank
                    include=['documents', 'metadatas', 'distances']
                )

                if results['ids'][0]:
                    # Store results with collection info
                    for chunk_id, document, metadata, distance in zip(
                        results['ids'][0],
                        results['documents'][0],
                        results['metadatas'][0],
                        results['distances'][0]
                    ):
                        all_results.append({
                            'collection_name': collection_name,
                            'collection': collection,
                            'chunk_id': chunk_id,
                            'document': document,
                            'metadata': metadata,
                            'distance': distance
                        })

            except Exception as e:
                # Skip collections that error
                continue

        if not all_results:
            return f"No results found for query: '{query}' across {len(collection_names)} collection(s)"

        # Sort by distance (lower is better) and take top_k
        all_results.sort(key=lambda x: x['distance'])
        top_results = all_results[:top_k]

        # Format results
        output_parts = []
        output_parts.append(f"Multi-Collection Search Results for: '{query}'")
        output_parts.append(f"Searched {len(collection_names)} collection(s)")
        output_parts.append(f"Found {len(top_results)} best result(s) across all collections")
        output_parts.append("=" * 80)
        output_parts.append("")

        for i, result in enumerate(top_results, 1):
            # Get chunk with context
            context_text, context_metas = get_chunk_with_context(
                result['collection'],
                result['chunk_id'],
                result['metadata']
            )

            # Calculate relevance score
            relevance = 1 - (result['distance'] / 2)

            output_parts.append(f"Result #{i}")
            output_parts.append(f"Relevance: {relevance:.2%}")
            output_parts.append(f"Collection: {result['collection_name']}")
            output_parts.append(f"Source: {result['metadata'].get('filename', 'Unknown')}")
            output_parts.append(f"Chunk: {result['metadata'].get('chunk_index', 0)} / {result['metadata'].get('total_chunks', 0)}")
            output_parts.append(f"Folder: {result['metadata'].get('folder', 'Unknown')}")
            output_parts.append("")
            output_parts.append("Content (with context):")
            output_parts.append("-" * 80)
            output_parts.append(context_text)
            output_parts.append("-" * 80)
            output_parts.append("")

        return "\n".join(output_parts)

    except Exception as e:
        return f"Error searching multiple collections: {str(e)}"


if __name__ == "__main__":
    # Test the search functionality
    print("Testing search_course_materials()...")
    print()

    # List available collections
    client = get_chroma_client()
    collections = client.list_collections()

    if not collections:
        print("No collections found. Run indexing first.")
    else:
        print(f"Available collections: {[c.name for c in collections]}")
        print()

        # Test search on first collection
        test_collection = collections[0].name
        print(f"Testing search on: {test_collection}")
        print()

        result = search_course_materials(test_collection, "definition theorem", top_k=2)
        print(result)
