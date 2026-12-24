"""Search movies by describing them: "robots taking over the world" -> I, Robot, A.I. ...

    query text
        |
        +--> words:   TF-IDF, which movies share the query's words      (always available)
        |
        +--> meaning: embeddings (Step 18), which movies mean the same   (only if
        |             sentence-transformers is installed, see requirements-ml.txt)
        v
    score = 70% meaning + 30% words    (words only, if meaning is not available)
        v
    top k movies

Tested by searching every movie's TMDB tagline (taglines are not in the tags), see scripts/evaluate_search.py:
    words only            right movie in the top 10 for 16.8% of taglines
    meaning only          17.6%
    70% meaning + 30%     20.2%   <- used here
"""
from importlib.util import find_spec

from api.recommender import make_vectorizer, movie_lookup, scaled, top_k

MEANING_SHARE = 0.7


#True when the embeddings packages are installed (on your laptop). False in the small Docker image
def meaning_available():
    return find_spec('sentence_transformers') is not None


def build_search_index(movies):
    vectorizer = make_vectorizer('tfidf')
    index = {
        **movie_lookup(movies),
        'vectorizer': vectorizer,
        'words': vectorizer.fit_transform([movie.tags for movie in movies]),
        'meaning': None,
    }
    if meaning_available():
        from api.embeddings import movie_embeddings
        index['meaning'] = movie_embeddings(movies)
    return index


#one score per movie for this query
def search_scores(index, query):
    word_scores = (index['words'] @ index['vectorizer'].transform([query]).T).toarray().ravel()
    if index['meaning'] is None:
        return word_scores

    from api.embeddings import embed
    meaning_scores = index['meaning'] @ embed([query])[0]
    return MEANING_SHARE * scaled(meaning_scores) + (1 - MEANING_SHARE) * scaled(word_scores)


#"robots taking over the world" -> [{'movie_id', 'title', 'score'}, ...]
def search_movies(index, query, k):
    return top_k(index, search_scores(index, query), [], k)


def search_method(index):
    return 'words' if index['meaning'] is None else 'meaning + words'
