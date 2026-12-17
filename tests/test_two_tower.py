import numpy as np
import pandas as pd
import pytest

pytest.importorskip('torch')
from api.database import Movie
from api.recommender import build_cf_index, build_index
from api.two_tower import recommend_combined, recommend_two_tower, train_two_tower

#movies 1-5 are loved by one group of people, movies 6-10 by another
MOVIES = [Movie(movie_id=i, title=f'Movie {i}', tags='space alien' if i <= 5 else 'love romance') for i in range(1, 11)]
RATINGS = pd.DataFrame([
    {'user_id': user, 'movie_id': movie, 'stars': 5}
    for user in range(40)
    for movie in (range(1, 6) if user < 20 else range(6, 11))
])
TEXT = np.eye(10, dtype='float32')


@pytest.fixture(scope='module')
def model():
    return train_two_tower(MOVIES, RATINGS, TEXT, rounds=60, size=8)


def ids(results):
    return {movie['movie_id'] for movie in results}


def test_learns_the_two_groups(model):
    assert ids(recommend_two_tower(model, {1: 5}, 4)) == {2, 3, 4, 5}
    assert ids(recommend_two_tower(model, {6: 5}, 4)) == {7, 8, 9, 10}


def test_rated_movies_are_not_recommended(model):
    assert not ids(recommend_two_tower(model, {1: 5, 2: 4}, 10)) & {1, 2}


def test_no_likes_gives_empty_list(model):
    assert recommend_two_tower(model, {}, 5) == []
    assert recommend_two_tower(model, {1: 1}, 5) == []


def test_combined_learns_the_groups_too(model):
    content, cf = build_index(MOVIES), build_cf_index(MOVIES, RATINGS, n_factors=2)
    assert ids(recommend_combined(content, cf, model, {1: 5}, 4)) == {2, 3, 4, 5}
    assert recommend_combined(content, cf, model, {}, 5) == []


def test_same_seed_gives_the_same_network(model):
    again = train_two_tower(MOVIES, RATINGS, TEXT, rounds=60, size=8)
    assert recommend_two_tower(again, {1: 5}, 5) == recommend_two_tower(model, {1: 5}, 5)
