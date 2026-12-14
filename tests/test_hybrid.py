import numpy as np
import pandas as pd

from api.database import Movie
from api.recommender import build_cf_index, build_index, recommend_for_user, recommend_hybrid, scaled

#movies 10, 20, 50 are space movies. 30, 40 are love stories. nobody has rated movie 50
MOVIES = [
    Movie(movie_id=10, title='Space One', tags='space alien planet'),
    Movie(movie_id=20, title='Space Two', tags='space alien rocket'),
    Movie(movie_id=30, title='Love One', tags='love romance wedding'),
    Movie(movie_id=40, title='Love Two', tags='love romance summer'),
    Movie(movie_id=50, title='Space Three', tags='space alien planet rocket'),
]

#users 1-3 love the two rated space movies, users 4-6 love the two love stories
RATINGS = pd.DataFrame({
    'user_id':  [1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6],
    'movie_id': [10, 20, 10, 20, 10, 20, 30, 40, 30, 40, 30, 40],
    'stars':    [5, 5, 5, 4, 4, 5, 5, 5, 4, 5, 5, 4],
})


def ids(results):
    return [movie['movie_id'] for movie in results]


def test_scaled_makes_best_score_one():
    assert list(scaled(np.array([2.0, 1.0, 0.0]))) == [1.0, 0.5, 0.0]
    assert list(scaled(np.array([0.0, 0.0]))) == [0.0, 0.0]


def test_without_collaborative_index_it_is_content_only():
    content = build_index(MOVIES)
    assert recommend_hybrid(content, None, {10: 5}, 3) == recommend_for_user(content, {10: 5}, 3)


def test_hybrid_can_recommend_a_movie_nobody_rated():
    content = build_index(MOVIES)
    cf = build_cf_index(MOVIES, RATINGS, n_factors=2)
    assert 50 not in ids(recommend_for_user(cf, {10: 5}, 5))      #collaborative alone can't see it
    assert 50 in ids(recommend_hybrid(content, cf, {10: 5}, 5))   #the content part finds it


def test_hybrid_keeps_what_both_models_agree_on_first():
    content = build_index(MOVIES)
    cf = build_cf_index(MOVIES, RATINGS, n_factors=2)
    assert ids(recommend_hybrid(content, cf, {10: 5}, 1)) == [20]
