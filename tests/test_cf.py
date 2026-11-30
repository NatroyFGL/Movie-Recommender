import pandas as pd

from api.database import Movie
from api.recommender import build_cf_index, recommend_for_user

#5 movies. nobody has rated movie 50
MOVIES = [Movie(movie_id=movie_id, title=f'Movie {movie_id}', tags='') for movie_id in [10, 20, 30, 40, 50]]

#users 1-3 love movies 10 and 20 (one group). users 4-6 love movies 30 and 40 (another group)
RATINGS = pd.DataFrame({
    'user_id':  [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
    'movie_id': [10, 20, 10, 20, 10, 20, 30, 40, 30, 40, 30, 40],
    'stars':    [5, 5, 5, 4, 4, 5, 5, 5, 4, 5, 5, 4],
})


def ids(results):
    return [movie['movie_id'] for movie in results]


def test_one_vector_per_movie():
    index = build_cf_index(MOVIES, RATINGS, n_factors=2)
    assert index['vectors'].shape == (5, 2)


def test_learns_which_movies_go_together():
    index = build_cf_index(MOVIES, RATINGS, n_factors=2)
    assert ids(recommend_for_user(index, {10: 5}, 1)) == [20]
    assert ids(recommend_for_user(index, {30: 5}, 1)) == [40]


def test_movie_nobody_rated_is_never_recommended():
    index = build_cf_index(MOVIES, RATINGS, n_factors=2)
    assert 50 not in ids(recommend_for_user(index, {10: 5, 30: 5}, 5))


def test_ratings_for_unknown_movies_are_ignored():
    extra = pd.concat([RATINGS, pd.DataFrame({'user_id': [1], 'movie_id': [999], 'stars': [5]})])
    index = build_cf_index(MOVIES, extra, n_factors=2)
    assert index['vectors'].shape == (5, 2)
