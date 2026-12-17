import numpy as np
import pytest

from api import embeddings
from api.database import Movie
from api.recommender import recommend


def make_movies():
    return [
        Movie(movie_id=10, title='Space One', tags='space'),
        Movie(movie_id=20, title='Space Two', tags='galaxy'),
        Movie(movie_id=30, title='Love One', tags='wedding'),
    ]


#a fake network: space and galaxy get similar numbers, wedding gets different ones. no download needed
@pytest.fixture
def embed_calls(monkeypatch):
    numbers = {'space': [1.0, 0.0], 'galaxy': [0.9, 0.1], 'wedding': [0.0, 1.0], 'romance': [0.1, 0.9]}
    calls = []

    def fake_embed(texts):
        calls.append(texts)
        return np.array([numbers[text] for text in texts])

    monkeypatch.setattr(embeddings, 'embed', fake_embed)
    return calls


def test_matches_meaning_without_shared_words(embed_calls, tmp_path):
    index = embeddings.build_embedding_index(make_movies(), tmp_path / 'e.npz')
    assert [movie['title'] for movie in recommend(index, 10, 5)] == ['Space Two']


def test_second_time_uses_the_saved_file(embed_calls, tmp_path):
    first = embeddings.movie_embeddings(make_movies(), tmp_path / 'e.npz')
    second = embeddings.movie_embeddings(make_movies(), tmp_path / 'e.npz')
    assert len(embed_calls) == 1
    assert np.array_equal(first, second)


def test_changed_tags_are_embedded_again(embed_calls, tmp_path):
    movies = make_movies()
    embeddings.movie_embeddings(movies, tmp_path / 'e.npz')
    movies[0].tags = 'romance'
    vectors = embeddings.movie_embeddings(movies, tmp_path / 'e.npz')
    assert len(embed_calls) == 2
    assert list(vectors[0]) == [0.1, 0.9]
