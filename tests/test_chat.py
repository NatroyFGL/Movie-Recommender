import json
from types import SimpleNamespace

import pytest

from api import explain as explain_module
from api import search
from api.chat import chat, retrieval_query
from api.database import Movie
from api.explain import ExplainError
from tests.conftest import signup

CANDIDATES = [
    Movie(movie_id=155, title='The Dark Knight', tags='batman joker gotham'),
    Movie(movie_id=1124, title='The Prestige', tags='magicians rivalry'),
]


class FakeClient:
    def __init__(self, answer):
        self.sent = None
        self.answer = answer
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **request):
        self.sent = request
        content = self.answer if isinstance(self.answer, str) else json.dumps(self.answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_search_uses_the_recent_user_messages():
    messages = [
        {'role': 'user', 'content': 'a heist movie'},
        {'role': 'assistant', 'content': 'Try Inception.'},
        {'role': 'user', 'content': 'but funnier'},
    ]
    assert retrieval_query(messages) == 'a heist movie but funnier'


def test_keeps_only_movies_we_found():
    client = FakeClient({'reply': 'Try The Dark Knight.', 'movie_ids': [155, 999, 155, 1124]})
    answer = chat([{'role': 'user', 'content': 'dark hero'}], CANDIDATES, k=5, client=client)
    assert answer == {'reply': 'Try The Dark Knight.', 'movie_ids': [155, 1124]}

    sent = client.sent['messages']
    assert 'The Dark Knight' in sent[1]['content']        #the candidates go to the model
    assert sent[-1] == {'role': 'user', 'content': 'dark hero'}


def test_returns_at_most_k_movies():
    client = FakeClient({'reply': 'Both.', 'movie_ids': [155, 1124]})
    assert chat([{'role': 'user', 'content': 'x'}], CANDIDATES, k=1, client=client)['movie_ids'] == [155]


def test_no_candidates_does_not_call_openai():
    client = FakeClient({'reply': '', 'movie_ids': []})
    answer = chat([{'role': 'user', 'content': 'zzz'}], [], client=client)
    assert answer['movie_ids'] == []
    assert client.sent is None


def test_unreadable_answer_is_a_clear_error():
    with pytest.raises(ExplainError):
        chat([{'role': 'user', 'content': 'x'}], CANDIDATES, client=FakeClient('not json'))


@pytest.fixture(autouse=True)
def words_only(monkeypatch):
    monkeypatch.setattr(search, 'meaning_available', lambda: False)


@pytest.fixture(scope='module')
def me(client):
    return signup(client, 'chatter')[1]


def test_endpoint_needs_a_login(client):
    assert client.post('/chat', json={'messages': [{'role': 'user', 'content': 'batman'}]}).status_code == 401


def test_endpoint_without_key_says_so(client, monkeypatch, me):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    response = client.post('/chat', json={'messages': [{'role': 'user', 'content': 'batman'}]}, headers=me)
    assert response.status_code == 503


def test_endpoint_checks_the_messages(client, me):
    assert client.post('/chat', json={'messages': []}, headers=me).status_code == 422
    assert client.post('/chat', json={'messages': [{'role': 'assistant', 'content': 'hi'}]}, headers=me).status_code == 422
    assert client.post('/chat', json={'messages': [{'role': 'robot', 'content': 'hi'}]}, headers=me).status_code == 422


def test_endpoint_answers_with_movies_and_posters(client, monkeypatch, me):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    fake = FakeClient({'reply': 'You might like The Dark Knight.', 'movie_ids': [155]})
    monkeypatch.setattr(explain_module, 'make_client', lambda: fake)
    monkeypatch.setattr('api.chat.make_client', lambda: fake)

    data = client.post('/chat', json={'messages': [{'role': 'user', 'content': 'batman joker gotham'}]}, headers=me).json()
    assert data['reply'] == 'You might like The Dark Knight.'
    assert [movie['title'] for movie in data['movies']] == ['The Dark Knight']
    assert data['movies'][0]['poster'] == 'https://example.com/poster.jpg'
