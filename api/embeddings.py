import hashlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from api.recommender import movie_lookup

MODEL_NAME = 'all-MiniLM-L6-v2'
CACHE_FILE = 'model/movie_embeddings.npz'


#load the ready-made neural network once. imported here because it is slow to load and only needed for embeddings
@lru_cache
def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


#texts -> one row of 384 numbers per text. similar meaning = similar numbers
def embed(texts):
    return load_model().encode(texts, normalize_embeddings=True, batch_size=64)


#changes when the model, a movie or its tags change, so we know the saved file is out of date
def fingerprint(movies):
    text = MODEL_NAME + ''.join(f'{movie.movie_id}|{movie.tags}\n' for movie in movies)
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


#embeddings for every movie. slow the first time (about a minute), then loaded from the saved file
def movie_embeddings(movies, cache_file=CACHE_FILE):
    key = fingerprint(movies)
    path = Path(cache_file)
    if path.exists():
        with np.load(path) as saved:
            if str(saved['key']) == key:
                return saved['vectors']

    vectors = embed([movie.tags for movie in movies])
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, key=key, vectors=vectors)
    return vectors


#same kind of index as build_index and build_cf_index, so the same recommend functions work
#all movies look a bit alike to the network, so we subtract the average movie to keep only what is different
def build_embedding_index(movies, cache_file=CACHE_FILE):
    vectors = movie_embeddings(movies, cache_file)
    return {**movie_lookup(movies), 'vectors': vectors - vectors.mean(axis=0)}
