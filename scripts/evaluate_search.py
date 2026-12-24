"""How good is search? Search with every movie's TMDB tagline and check where the right movie lands.

Taglines are not part of the tags we search, so this tests describing a movie in other words.
    "Why so serious?"  -> is The Dark Knight in the top 10?

Run it from the project folder (needs data/tmdb_5000_movies.csv and requirements-ml.txt):
    python -m scripts.evaluate_search
"""
import numpy as np
import pandas as pd

from api import search
from api.recommender import scaled
from scripts.evaluate import load_data


#for each query: how many movies scored higher than the right one (0 = it came first)
def ranks(score_rows, answers):
    return np.array([(scores > scores[answer]).sum() for scores, answer in zip(score_rows, answers)])


def report(name, found_ranks):
    print(f'{name:<22} top 1: {np.mean(found_ranks < 1):6.1%}   top 10: {np.mean(found_ranks < 10):6.1%}')


def main():
    movies, _ = load_data()
    positions = {movie.movie_id: position for position, movie in enumerate(movies)}
    taglines = pd.read_csv('data/tmdb_5000_movies.csv')
    taglines = taglines[taglines['id'].isin(positions) & taglines['tagline'].notna()]
    taglines = taglines[taglines['tagline'].str.split().str.len() >= 4]   #skip one-word taglines
    queries, answers = list(taglines['tagline']), [positions[movie_id] for movie_id in taglines['id']]
    print(f'{len(queries)} taglines, e.g. "{queries[0]}"\n')

    index = search.build_search_index(movies)
    words = (index['words'] @ index['vectorizer'].transform(queries).T).toarray().T
    report('words only', ranks(words, answers))
    if index['meaning'] is None:
        print('meaning skipped: pip install -r requirements-ml.txt')
        return

    from api.embeddings import embed
    meaning = embed(queries) @ index['meaning'].T
    report('meaning only', ranks(meaning, answers))
    mixed = [search.MEANING_SHARE * scaled(m) + (1 - search.MEANING_SHARE) * scaled(w) for m, w in zip(meaning, words)]
    report('meaning + words', ranks(mixed, answers))


if __name__ == '__main__':
    main()
