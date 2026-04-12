"""
Analogical Similarity Engine for GSD-3.

Provides an interface to embed natural language intents and retrieve
matching Golden Procedures utilizing a local ChromaDB instance.
"""

from __future__ import annotations

import logging
import os
import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


class SimilarityEngine:
    """Manages vector embeddings and retrieval against Golden Procedures."""

    def __init__(self, db_dir: str = ".chroma_db", collection_name: str = "golden_procedures"):
        self.db_dir = db_dir
        self.collection_name = collection_name
        
        # Initialize Persistent Client
        self.client = chromadb.PersistentClient(path=self.db_dir, settings=Settings(anonymized_telemetry=False))
        
        # We start with the default SentenceTransformer embedding function (all-MiniLM-L6-v2)
        # Fast, local, and sufficient for CFD workflow prompt matching.
        self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
        
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            embedding_function=self.embedding_fn,
            metadata={"description": "Golden Standard CFD Workflow Procedures"}
        )

    def inject_golden_procedure(self, doc_id: str, document_text: str, metadata: Dict[str, Any] = None):
        """Add or update a known Golden Procedure into the vector store."""
        if metadata is None:
            metadata = {}
            
        logger.info(f"Injecting Golden Procedure [{doc_id}] into ChromaDB")
        self.collection.upsert(
            ids=[doc_id],
            documents=[document_text],
            metadatas=[metadata]
        )

    def retrieve_similar(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """Retrieve the top K similar procedures given an unknown query."""
        logger.debug(f"Querying SimilarityEngine for: {query}")
        
        # Check if collection is empty
        if self.collection.count() == 0:
            logger.warning("Golden Procedures collection is empty! Returning no matches.")
            return []
            
        results = self.collection.query(
            query_texts=[query],
            n_results=min(top_k, self.collection.count())
        )
        
        matches = []
        if results and results.get("ids") and results["ids"][0]:
            # Flatten the batch list of results 
            ids = results["ids"][0]
            distances = results["distances"][0] if "distances" in results and results["distances"] else [0.0] * len(ids)
            documents = results["documents"][0] if "documents" in results and results["documents"] else [""] * len(ids)
            metadatas = results["metadatas"][0] if "metadatas" in results and results["metadatas"] else [{}] * len(ids)
            
            for i in range(len(ids)):
                matches.append({
                    "id": ids[i],
                    "document": documents[i],
                    "metadata": metadatas[i],
                    "distance": distances[i]
                })
                
        return matches

    def clear_database(self):
        """Reset the collection (Useful for testing)."""
        logger.warning(f"Resetting collection: {self.collection_name}")
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.create_collection(
            name=self.collection_name, 
            embedding_function=self.embedding_fn
        )
