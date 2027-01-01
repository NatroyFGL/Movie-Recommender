"""Turn each movie's text into 384 numbers that capture its meaning.

                movies from the database
           (4,800 x movie_id, title, tags)
                         |
                         v
            build_embedding_index()
                         |
                         v
            movie_embeddings()
                fingerprint(movies) -> 'a3f9c1...'
                same code as the saved file?
                   |                  |
                  YES                 NO
                   |                  v
                   |        embed(all tags)
                   |            load_model()  -> MiniLM network
                   |        save model/movie_embeddings.npz
                   v                  v
                4,800 x 384 numbers
                         |
                         v
            subtract the average movie
                         |
                         v
            index: movie_ids, titles, positions (movie_lookup)
                   vectors 4,800 x 384
                         |
                         v
            recommend() / recommend_for_user()   (same code TF-IDF uses)

Saved file  model/movie_embeddings.npz
    key      'a3f9c1...'           which movies and tags it was made from
    vectors  4,800 x 384 numbers   (about 7 MB)

Used by  scripts/evaluate.py (embeddings row) and api/search.py (search by meaning).
The live API uses it through /search, when sentence-transformers is installed.
"""
import hashlib
from functools import lru_cache
from pathlib import Path

import numpy as np

from api.recommender import movie_lookup

MODEL_NAME = 'all-MiniLM-L6-v2'
CACHE_FILE = 'model/movie_embeddings.npz'


#load the model once
@lru_cache
def load_model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME)


#embed into vectors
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


'''
we starting search from here with example:
4,800 movies (id, title, tags)
            ▼
{
  'movie_ids': [19995, 285, 272, ...],          position → TMDB id
  'titles':    ['Avatar', 'Pirates...', ...],   position → title
  'positions': {19995: 0, 272: 119, ...},       TMDB id → position
  'vectors':   4,800 × 384 numbers              each movie's meaning
} 
'''
def build_embedding_index(movies, cache_file=CACHE_FILE):
    vectors = movie_embeddings(movies, cache_file)
    return {**movie_lookup(movies), 'vectors': vectors - vectors.mean(axis=0)}
