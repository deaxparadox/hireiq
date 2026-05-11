# backend/core/embeddings.py
"""
Embedding generation and caching system for semantic analysis
Optimized for performance with LRU caching and lightweight models
"""

import logging
from typing import Dict, List, Optional, Tuple
import hashlib
from datetime import datetime, timedelta, timezone
import numpy as np

logger = logging.getLogger(__name__)

try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False
    logger.warning("sentence-transformers not available. Install with: pip install sentence-transformers")

# Fallback to basic similarity if sentence-transformers not available
try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

class EmbeddingCache:
    """LRU cache for embeddings with expiration"""
    
    def __init__(self, max_size: int = 1000, ttl_hours: int = 24):
        self.cache: Dict[str, Tuple[np.ndarray, datetime]] = {}
        self.max_size = max_size
        self.ttl = timedelta(hours=ttl_hours)
    
    def _generate_key(self, text: str, model_name: str) -> str:
        """Generate cache key from text and model"""
        content = f"{model_name}:{text.lower().strip()}"
        return hashlib.md5(content.encode()).hexdigest()
    
    def get(self, text: str, model_name: str) -> Optional[np.ndarray]:
        """Get embedding from cache if not expired"""
        key = self._generate_key(text, model_name)
        
        if key in self.cache:
            embedding, timestamp = self.cache[key]
            if datetime.now(timezone.utc) - timestamp < self.ttl:
                return embedding
            else:
                # Expired, remove from cache
                del self.cache[key]
        
        return None
    
    def put(self, text: str, model_name: str, embedding: np.ndarray):
        """Store embedding in cache with LRU eviction"""
        key = self._generate_key(text, model_name)
        
        # LRU eviction if cache full
        if len(self.cache) >= self.max_size:
            # Remove oldest entry
            oldest_key = min(self.cache.keys(), 
                           key=lambda k: self.cache[k][1])
            del self.cache[oldest_key]
        
        self.cache[key] = (embedding, datetime.now(timezone.utc))
    
    def clear_expired(self):
        """Clean up expired entries"""
        now = datetime.now(timezone.utc)
        expired_keys = [
            key for key, (_, timestamp) in self.cache.items()
            if now - timestamp >= self.ttl
        ]
        
        for key in expired_keys:
            del self.cache[key]
        
        if expired_keys:
            logger.debug(f"Cleared {len(expired_keys)} expired embeddings from cache")

class EmbeddingGenerator:
    """High-performance embedding generation with caching"""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = None
        self.cache = EmbeddingCache()
        self.fallback_vectorizer = None
        
        # Initialize model
        self._initialize_model()
    
    def _initialize_model(self):
        """Initialize the best available embedding model"""
        if SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                self.model = SentenceTransformer(self.model_name)
                logger.info(f"Initialized SentenceTransformer model: {self.model_name}")
                return
            except (ImportError, OSError, RuntimeError, ValueError, TypeError) as e:
                # TD1-2: Avoid blind exception handling; model load can fail for expected dependency/IO issues.
                logger.warning(f"Failed to load SentenceTransformer: {e}")
        
        # Fallback to TF-IDF if sentence-transformers unavailable
        if SKLEARN_AVAILABLE:
            self.fallback_vectorizer = TfidfVectorizer(
                max_features=384,  # Match embedding dimension
                stop_words='english',
                lowercase=True,
                ngram_range=(1, 2)
            )
            logger.info("Using TF-IDF vectorizer as fallback")
        else:
            logger.error("No embedding method available! Install sentence-transformers or scikit-learn")
    
    def generate_embedding(self, text: str) -> Optional[np.ndarray]:
        """Generate embedding for text with caching"""
        if not text or not text.strip():
            return None
        
        # Check cache first
        cached = self.cache.get(text, self.model_name)
        if cached is not None:
            return cached
        
        embedding = None
        
        # Try SentenceTransformer first
        if self.model is not None:
            try:
                embedding = self.model.encode([text.strip()])[0]
            except (RuntimeError, ValueError, TypeError) as e:
                # TD1-2: Avoid blind exception handling; model encoding can fail for expected runtime/input errors.
                logger.warning(f"SentenceTransformer encoding failed: {e}")
        
        # Fallback to TF-IDF
        if embedding is None and self.fallback_vectorizer is not None:
            try:
                # For single text, we need to fit on a dummy corpus first
                # This is not ideal but works as a fallback
                dummy_corpus = [text.strip(), "dummy text for fitting"]
                tfidf_matrix = self.fallback_vectorizer.fit_transform(dummy_corpus)
                embedding = tfidf_matrix[0].toarray().flatten()
            except (RuntimeError, ValueError, TypeError) as e:
                # TD1-2: Avoid blind exception handling; TF-IDF encoding can fail for expected input/runtime errors.
                logger.error(f"TF-IDF encoding failed: {e}")
                return None
        
        if embedding is not None:
            # Ensure embedding is numpy array
            if not isinstance(embedding, np.ndarray):
                embedding = np.array(embedding)
            
            # Cache the result
            self.cache.put(text, self.model_name, embedding)
            
            return embedding
        
        # SEC: don't log the text. Embeddings receive user-provided strings
        # (chat queries, profile fields) that can contain PII. Length is
        # enough to differentiate "empty input" from "real input failure".
        logger.error("Failed to generate embedding (text_length=%d)", len(text or ""))
        return None
    
    def generate_embeddings_batch(self, texts: List[str]) -> List[Optional[np.ndarray]]:
        """Generate embeddings for multiple texts efficiently"""
        if not texts:
            return []
        
        results = []
        uncached_texts = []
        uncached_indices = []
        
        # Check cache for all texts
        for i, text in enumerate(texts):
            if not text or not text.strip():
                results.append(None)
                continue
                
            cached = self.cache.get(text, self.model_name)
            if cached is not None:
                results.append(cached)
            else:
                results.append(None)  # Placeholder
                uncached_texts.append(text.strip())
                uncached_indices.append(i)
        
        # Generate embeddings for uncached texts
        if uncached_texts:
            if self.model is not None:
                try:
                    embeddings = self.model.encode(uncached_texts)
                    for idx, embedding in zip(uncached_indices, embeddings):
                        if not isinstance(embedding, np.ndarray):
                            embedding = np.array(embedding)
                        results[idx] = embedding
                        # Cache the result
                        self.cache.put(texts[idx], self.model_name, embedding)
                except (RuntimeError, ValueError, TypeError) as e:
                    # TD1-2: Avoid blind exception handling; batch encoding can fail for expected runtime/input errors.
                    logger.warning(f"Batch encoding failed: {e}")
                    # Fall back to individual generation
                    for idx in uncached_indices:
                        results[idx] = self.generate_embedding(texts[idx])
            else:
                # Use fallback method
                for idx in uncached_indices:
                    results[idx] = self.generate_embedding(texts[idx])
        
        return results
    
    def compute_similarity(self, text1: str, text2: str) -> float:
        """Compute semantic similarity between two texts"""
        emb1 = self.generate_embedding(text1)
        emb2 = self.generate_embedding(text2)
        
        if emb1 is None or emb2 is None:
            return 0.0
        
        # Cosine similarity
        try:
            similarity = np.dot(emb1, emb2) / (np.linalg.norm(emb1) * np.linalg.norm(emb2))
            return float(similarity)
        except (FloatingPointError, ValueError, TypeError) as e:
            # TD1-2: Avoid blind exception handling; similarity computation can fail for expected numeric issues.
            logger.error(f"Similarity computation failed: {e}")
            return 0.0
    
    def compute_similarities_batch(self, query_text: str, candidate_texts: List[str]) -> List[float]:
        """Compute similarities between query and multiple candidates"""
        query_emb = self.generate_embedding(query_text)
        if query_emb is None:
            return [0.0] * len(candidate_texts)
        
        candidate_embs = self.generate_embeddings_batch(candidate_texts)
        similarities = []
        
        for emb in candidate_embs:
            if emb is None:
                similarities.append(0.0)
            else:
                try:
                    similarity = np.dot(query_emb, emb) / (np.linalg.norm(query_emb) * np.linalg.norm(emb))
                    similarities.append(float(similarity))
                except (FloatingPointError, ValueError, TypeError):
                    # TD1-2: Avoid blind exception handling; similarity computation can fail for expected numeric issues.
                    similarities.append(0.0)
        
        return similarities
    
    def find_most_similar(self, query_text: str, candidate_texts: List[str], 
                         threshold: float = 0.5) -> List[Tuple[int, str, float]]:
        """Find most similar texts above threshold, sorted by similarity"""
        if not candidate_texts:
            return []
        
        similarities = self.compute_similarities_batch(query_text, candidate_texts)
        
        # Filter by threshold and sort
        results = [
            (i, text, sim) 
            for i, (text, sim) in enumerate(zip(candidate_texts, similarities))
            if sim >= threshold
        ]
        
        return sorted(results, key=lambda x: x[2], reverse=True)
    
    def cleanup_cache(self):
        """Clean up expired cache entries"""
        self.cache.clear_expired()

# Global embedding generator instance
_embedding_generator: Optional[EmbeddingGenerator] = None

def get_embedding_generator() -> EmbeddingGenerator:
    """Get the global embedding generator instance"""
    global _embedding_generator
    if _embedding_generator is None:
        _embedding_generator = EmbeddingGenerator()
    return _embedding_generator

# Convenience functions for easy access
def generate_embedding(text: str) -> Optional[np.ndarray]:
    """Generate embedding for text"""
    return get_embedding_generator().generate_embedding(text)

def compute_similarity(text1: str, text2: str) -> float:
    """Compute semantic similarity between texts"""
    return get_embedding_generator().compute_similarity(text1, text2)

def find_similar_texts(query: str, candidates: List[str], threshold: float = 0.5) -> List[Tuple[int, str, float]]:
    """Find similar texts above threshold"""
    return get_embedding_generator().find_most_similar(query, candidates, threshold)
