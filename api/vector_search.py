import faiss
import numpy as np


#put vectors into a FAISS index so we can quickly find the closest ones. row numbers are kept as the ids
#shelves=None: exact, compares with every vector. best for small sets like our 4,800 movies
#shelves=1000: groups similar vectors onto shelves and only looks at the closest few. faster, but can miss some
def build_search_index(vectors, shelves=None, shelves_to_check=16):
    vectors = np.ascontiguousarray(vectors, dtype='float32')
    size = vectors.shape[1]
    if shelves is None:
        index = faiss.IndexFlatIP(size)
    else:
        index = faiss.IndexIVFFlat(faiss.IndexFlatIP(size), size, shelves, faiss.METRIC_INNER_PRODUCT)
        index.train(vectors)
        index.nprobe = shelves_to_check
    index.add(vectors)
    return index


#the k closest rows to one vector, best first: [(row, score), ...]
def search(index, vector, k):
    query = np.ascontiguousarray(vector, dtype='float32').reshape(1, -1)
    scores, rows = index.search(query, k)
    return [(int(row), float(score)) for row, score in zip(rows[0], scores[0]) if row != -1]
