"""
A2A Memory Layer - Vector Store Implementation
Simple in-memory vector store for semantic memory search.

In production, this would be replaced with a proper vector database
like Pinecone, Weaviate, or Qdrant.
"""

import math
from typing import List, Dict, Any, Tuple, Optional
import re
from collections import defaultdict
import random


class SimpleEmbedder:
    """
    Simple text embedder using basic NLP techniques.

    In production, replace with a proper embedding model like:
    - OpenAI text-embedding-ada-002
    - SentenceTransformers
    - Cohere embeddings
    """

    def __init__(self, embedding_dim: int = 384):
        self.embedding_dim = embedding_dim
        # Simple vocabulary for demo purposes
        self.vocabulary = {}
        self.vocab_size = 0

    def _preprocess_text(self, text: str) -> List[str]:
        """Basic text preprocessing"""
        # Convert to lowercase and split into words
        text = text.lower()
        # Remove punctuation and split
        words = re.findall(r'\b\w+\b', text)
        return words

    def _build_vocab(self, texts: List[str]) -> None:
        """Build vocabulary from texts"""
        word_counts = defaultdict(int)

        for text in texts:
            words = self._preprocess_text(text)
            for word in words:
                word_counts[word] += 1

        # Keep most frequent words
        sorted_words = sorted(word_counts.items(), key=lambda x: x[1], reverse=True)
        for i, (word, count) in enumerate(sorted_words[:self.embedding_dim]):
            self.vocabulary[word] = i

        self.vocab_size = len(self.vocabulary)

    def embed(self, text: str) -> List[float]:
        """
        Create a simple embedding vector for text.

        Uses TF-IDF-like approach with positional encoding.
        """
        words = self._preprocess_text(text)

        # Create vector
        vector = [0.0] * self.embedding_dim

        # Fill vector based on word presence and position
        for i, word in enumerate(words):
            if word in self.vocabulary:
                idx = self.vocabulary[word]
                # Simple TF with positional decay
                weight = 1.0 / (1.0 + i * 0.1)  # Words later in text have less weight
                vector[idx] += weight

        # Add some random components for better separation
        for i in range(self.embedding_dim):
            vector[i] += random.gauss(0, 0.01)

        # Normalize
        norm = math.sqrt(sum(x * x for x in vector))
        if norm > 0:
            vector = [x / norm for x in vector]

        return vector

    def embed_query(self, query: str) -> List[float]:
        """Embed a search query (same as regular embedding for now)"""
        return self.embed(query)


class SemanticMemoryStore:
    """
    In-memory semantic memory store with vector similarity search.

    In production, replace with a proper vector database.
    """

    def __init__(self):
        self.memories: Dict[str, Dict[str, Any]] = {}  # memory_id -> {embedding, metadata, content}
        self.embedder = SimpleEmbedder()
        self._is_trained = False

    def _ensure_trained(self) -> None:
        """Ensure embedder is trained on current data"""
        if not self._is_trained and self.memories:
            texts = [mem['content'] for mem in self.memories.values()]
            self.embedder._build_vocab(texts)
            self._is_trained = True

    def add_memory(
        self,
        memory_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Add a memory to the store"""
        self._ensure_trained()

        embedding = self.embedder.embed(content)

        self.memories[memory_id] = {
            'content': content,
            'embedding': embedding,
            'metadata': metadata or {}
        }

    def remove_memory(self, memory_id: str) -> bool:
        """Remove a memory from the store"""
        if memory_id in self.memories:
            del self.memories[memory_id]
            return True
        return False

    def search(
        self,
        query: str,
        top_k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Search for similar memories.

        Returns list of (memory_id, similarity_score, metadata) tuples.
        """
        if not self.memories:
            return []

        self._ensure_trained()
        query_embedding = self.embedder.embed_query(query)

        # Calculate similarities
        results = []
        for memory_id, memory_data in self.memories.items():
            # Apply metadata filter
            if filter_metadata:
                metadata = memory_data.get('metadata', {})
                if not all(
                    metadata.get(key) == value
                    for key, value in filter_metadata.items()
                ):
                    continue

            # Calculate cosine similarity
            memory_embedding = memory_data['embedding']
            similarity = self._cosine_similarity(query_embedding, memory_embedding)

            results.append((
                memory_id,
                similarity,
                memory_data.get('metadata', {})
            ))

        # Sort by similarity and return top k
        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        if len(vec1) != len(vec2):
            return 0.0

        # Calculate dot product
        dot_product = sum(a * b for a, b in zip(vec1, vec2))

        # Calculate norms
        norm_a = math.sqrt(sum(a * a for a in vec1))
        norm_b = math.sqrt(sum(b * b for b in vec2))

        # Avoid division by zero
        if norm_a == 0 or norm_b == 0:
            return 0.0

        return dot_product / (norm_a * norm_b)

    def size(self) -> int:
        """Get the number of memories stored"""
        return len(self.memories)

    def clear(self) -> None:
        """Clear all memories"""
        self.memories.clear()
        self._is_trained = False

    # === Persistence ===

    def to_dict(self) -> Dict[str, Any]:
        """Serialize the store"""
        return {
            'memories': self.memories,
            'is_trained': self._is_trained,
            'vocabulary': self.embedder.vocabulary,
            'embedding_dim': self.embedder.embedding_dim,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SemanticMemoryStore":
        """Deserialize the store"""
        store = cls()
        store.memories = data.get('memories', {})
        store._is_trained = data.get('is_trained', False)
        store.embedder.vocabulary = data.get('vocabulary', {})
        store.embedder.embedding_dim = data.get('embedding_dim', 384)
        store.embedder.vocab_size = len(store.embedder.vocabulary)
        return store