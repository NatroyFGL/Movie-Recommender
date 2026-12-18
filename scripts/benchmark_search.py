"""How fast is FAISS compared with plain numpy? On our movies, and on a much bigger made-up set.

Run it from the project folder:  python -m scripts.benchmark_search

          movies from the database
                    |
                    v
       api/embeddings.py  (Step 18)
       4,800 x 384 numbers
                    |
                    v
    api/vector_search.py
       build_search_index(vectors, shelves)
          shelves=None  -> FAISS exact:   checks every row
          shelves=1000  -> FAISS shelves: groups rows by meaning, checks only 16 groups
       search(index, vector, k)
          one vector -> [(row, score), ...]
                    |
                    v
    this script: numpy vs FAISS exact vs FAISS shelves

How shelves work
    building:   4,800 movies -> sorted onto shelves by meaning
                [space] [love] [crime] [robots] [war] ...
    searching:  "robots taking over" -> pick the 16 closest shelves
                -> check only the movies on them -> top 10

Results on our laptop (one search)
    our 4,800 movies     numpy 0.26 ms | exact 0.22 ms | shelves 0.09 ms (94% correct)
    200,000 made-up      numpy 14 ms   | exact 18 ms   | shelves ~1 ms   (100% correct)
    -> for 4,800 movies everything is instant. shelves only pay off for big sets
"""
import time

import numpy as np

from api.embeddings import movie_embeddings
from api.vector_search import build_search_index, search
from scripts.evaluate import load_data

K = 10
QUERIES = 200
BIG = 200_000


def numpy_search(vectors, query, k):
    scores = vectors @ query
    best = np.argpartition(-scores, k)[:k]
    return [int(row) for row in best[np.argsort(-scores[best])]]


#copies of real movies with small random changes, so the big set still has realistic groups
def make_big(vectors, size, rng):
    rows = rng.integers(0, len(vectors), size)
    big = vectors[rows] + rng.normal(0, 0.03, (size, vectors.shape[1])).astype('float32')
    return big / np.linalg.norm(big, axis=1, keepdims=True)


#average time of one search, and how many of the true top 10 it found
def measure(name, search_fn, queries, truth):
    search_fn(queries[0])
    start = time.perf_counter()
    found = [search_fn(query) for query in queries]
    ms = (time.perf_counter() - start) * 1000 / len(queries)
    correct = np.mean([len(set(a) & set(b)) / K for a, b in zip(found, truth)])
    print(f'  {name:<18}{ms:>8.2f} ms{correct:>9.0%} correct')


def compare(title, vectors, queries, shelves):
    print(f'{title}: {len(vectors):,} vectors')
    truth = [numpy_search(vectors, query, K) for query in queries]
    exact = build_search_index(vectors)
    fast = build_search_index(vectors, shelves=shelves)
    measure('numpy', lambda q: numpy_search(vectors, q, K), queries, truth)
    measure('FAISS exact', lambda q: [row for row, _ in search(exact, q, K)], queries, truth)
    measure('FAISS shelves', lambda q: [row for row, _ in search(fast, q, K)], queries, truth)
    print()


def main():
    rng = np.random.default_rng(42)
    movies, _ = load_data()
    vectors = movie_embeddings(movies).astype('float32')
    queries = make_big(vectors, QUERIES, rng)

    compare('Our movies', vectors, queries, shelves=64)
    compare('Made-up big set', make_big(vectors, BIG, rng), queries, shelves=1000)


if __name__ == '__main__':
    main()
