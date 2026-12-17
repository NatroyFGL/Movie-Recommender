import numpy as np
from scipy.sparse import csr_matrix
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.preprocessing import normalize


#the lookups every index needs: position -> id/title, and id -> position
def movie_lookup(movies):
    return {
        'movie_ids': [movie.movie_id for movie in movies],
        'titles': [movie.title for movie in movies],
        'positions': {movie.movie_id: position for position, movie in enumerate(movies)},
    }


#'tfidf' (default): rare words count more, common words less. 'counts': plain word counts (the old way)
def make_vectorizer(method):
    if method == 'counts':
        return CountVectorizer(max_features=5000, stop_words='english')
    return TfidfVectorizer(stop_words='english')


#CONTENT: a vector for every movie from the words in its tags
def build_index(movies, method='tfidf'):
    vectorizer = make_vectorizer(method)
    vectors = normalize(vectorizer.fit_transform([movie.tags for movie in movies]))
    return {**movie_lookup(movies), 'vectors': vectors}


#COLLABORATIVE: a vector for every movie learned from WHO rated WHAT (tags are not used at all)
#ratings = a table with user_id, movie_id, stars
def build_cf_index(movies, ratings, n_factors=50):
    lookup = movie_lookup(movies)
    ratings = ratings[ratings['movie_id'].isin(lookup['positions'])]
    user_rows = {user_id: row for row, user_id in enumerate(ratings['user_id'].unique())}

    #rows = users, columns = movies, values = stars (most cells are empty)
    matrix = csr_matrix(
        (ratings['stars'].astype(float), (ratings['user_id'].map(user_rows), ratings['movie_id'].map(lookup['positions']))),
        shape=(len(user_rows), len(movies)),
    )
    svd = TruncatedSVD(n_components=n_factors, random_state=42).fit(matrix)
    return {**lookup, 'vectors': svd.components_.T}


#weights says how much each movie counts. returns one match score per movie
def match_scores(index, weights):
    taste = index['vectors'].T @ weights
    return index['vectors'] @ taste


#best k movies, skipping the ones in exclude and anything with no match at all
def top_k(index, scores, exclude, k):
    scores = scores.copy()
    scores[exclude] = -np.inf

    results = []
    for position in np.argsort(-scores, kind='stable')[:k]:
        if scores[position] <= 0:
            break
        results.append({
            'movie_id': index['movie_ids'][position],
            'title': index['titles'][position],
            'score': round(float(scores[position]), 3),
        })
    return results


#movies similar to one movie
def recommend(index, movie_id, k):
    position = index['positions'][movie_id]
    weights = np.zeros(len(index['movie_ids']))
    weights[position] = 1
    return top_k(index, match_scores(index, weights), [position], k)


#a user's ratings as weights: liked movies (4-5 stars) pull, disliked ones (1-2 stars) push
def user_weights(index, stars_by_movie):
    weights = np.zeros(len(index['movie_ids']))
    rated = []
    for movie_id, stars in stars_by_movie.items():
        if movie_id in index['positions']:
            position = index['positions'][movie_id]
            weights[position] = stars - 3
            rated.append(position)
    return weights, rated


#personal recommendations from ONE model (content or collaborative)
def recommend_for_user(index, stars_by_movie, k):
    weights, rated = user_weights(index, stars_by_movie)
    return top_k(index, match_scores(index, weights), rated, k)


#shrink scores so the best one is 1. the two models score on very different scales
def scaled(scores):
    top = scores.max()
    return scores / top if top > 0 else scores


#one mixed score per movie from the collaborative and content models
def hybrid_scores(content_index, cf_index, weights, cf_share=0.8):
    content_scores = scaled(match_scores(content_index, weights))
    cf_scores = scaled(match_scores(cf_index, weights))
    return cf_share * cf_scores + (1 - cf_share) * content_scores


#HYBRID: 80% collaborative + 20% content. both indexes must be built from the same movie list
#with no collaborative index (not enough ratings yet), it is just the content model
def recommend_hybrid(content_index, cf_index, stars_by_movie, k, cf_share=0.8):
    if cf_index is None:
        return recommend_for_user(content_index, stars_by_movie, k)

    weights, rated = user_weights(content_index, stars_by_movie)
    return top_k(content_index, hybrid_scores(content_index, cf_index, weights, cf_share), rated, k)