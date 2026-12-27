import numpy as np
import pytest

from api import embeddings, search
from api.database import Movie

MOVIES = [
    Movie(movie_id=1, title='Robot War', tags='robots machines take over the planet'),
    Movie(movie_id=2, title='Wedding Day', tags='love wedding romance'),
    Movie(movie_id=3, title='Galaxy Trip', tags='spaceship galaxy stars'),
]


def titles(results):
    return [movie['title'] for movie in results]


#API tests and the words tests run without the neural network
@pytest.fixture(autouse=True)
def words_only(monkeypatch):
    monkeypatch.setattr(search, 'meaning_available', lambda: False)


def test_words_search_finds_shared_words():
    index = search.build_search_index(MOVIES)
    assert search.search_method(index) == 'words'
    assert titles(search.search_movies(index, 'robots everywhere', 5)) == ['Robot War']


def test_no_shared_words_means_no_results():
    index = search.build_search_index(MOVIES)
    assert search.search_movies(index, 'cowboys', 5) == []


#a fake network: the query 'outer space' means the same as Galaxy Trip, though they share no words
def test_meaning_finds_movies_without_shared_words(monkeypatch):
    index = search.build_search_index(MOVIES)
    index['meaning'] = np.array([[0.0, 1.0], [-1.0, 0.0], [1.0, 0.0]])
    monkeypatch.setattr(embeddings, 'embed', lambda texts: np.array([[1.0, 0.0]]))

    assert search.search_method(index) == 'meaning + words'
    assert titles(search.search_movies(index, 'outer space', 1)) == ['Galaxy Trip']


def test_search_endpoint(client):
    data = client.get('/search', params={'q': 'batman gotham joker', 'k': 3}).json()
    assert data['method'] == 'words'
    assert len(data['results']) == 3
    assert data['results'][0]['title'] in {'The Dark Knight', 'Batman Begins', 'The Dark Knight Rises'}
    assert data['results'][0]['poster'] == 'https://example.com/poster.jpg'


@pytest.mark.parametrize('query', ['', 'a', 'x' * 201])
def test_search_query_length(client, query):
    assert client.get('/search', params={'q': query}).status_code == 422


def test_search_sees_new_movies(client, admin_headers):
    client.post('/movies', json={'movie_id': 999010, 'title': 'Zorblax Returns', 'tags': 'zorblax alien wizard'}, headers=admin_headers)
    data = client.get('/search', params={'q': 'zorblax'}).json()
    assert data['results'][0]['title'] == 'Zorblax Returns'
