import json
from types import SimpleNamespace

import pytest

from api import explain as explain_module
from api.database import Movie
from api.explain import ExplainError, build_messages, explain
from tests.conftest import signup

LIKED = [Movie(movie_id=272, title='Batman Begins', tags='batman gotham crime')]
PICKS = [
    Movie(movie_id=155, title='The Dark Knight', tags='batman joker gotham'),
    Movie(movie_id=1124, title='The Prestige', tags='magicians rivalry'),
]


#a fake OpenAI client that returns whatever answer we give it, and remembers what it was sent
class FakeClient:
    def __init__(self, answer):
        self.sent = None
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))
        self.answer = answer

    def create(self, **request):
        self.sent = request
        content = self.answer if isinstance(self.answer, str) else json.dumps(self.answer)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def test_prompt_contains_only_our_movies():
    facts = json.loads(build_messages(LIKED, PICKS)[1]['content'])
    assert [movie['title'] for movie in facts['movies_the_user_liked']] == ['Batman Begins']
    assert [movie['movie_id'] for movie in facts['recommended_movies']] == [155, 1124]


def test_keeps_good_reasons_and_drops_made_up_ones():
    client = FakeClient({'explanations': [
        {'movie_id': 155, 'because_you_liked': 272, 'reason': 'More Batman in Gotham.'},
        {'movie_id': 999, 'because_you_liked': 272, 'reason': 'A movie we never recommended.'},
        {'movie_id': 1124, 'because_you_liked': 1, 'reason': 'Linked to a movie you never liked.'},
    ]})
    reasons = explain(LIKED, PICKS, client)
    assert reasons == {155: {'reason': 'More Batman in Gotham.', 'because_you_liked': 272}}
    assert client.sent['response_format']['type'] == 'json_schema'


def test_unreadable_answer_is_a_clear_error():
    with pytest.raises(ExplainError):
        explain(LIKED, PICKS, FakeClient('not json'))


def test_nothing_to_explain_does_not_call_openai():
    client = FakeClient({'explanations': []})
    assert explain([], PICKS, client) == {}
    assert client.sent is None


def test_endpoint_without_key_says_so(client, monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    user_id, me = signup(client, 'explainer1')
    response = client.get(f'/users/{user_id}/for-you/explained', headers=me)
    assert response.status_code == 503


def test_endpoint_needs_your_own_login(client, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    user_id, _ = signup(client, 'explainer3')
    _, someone_else = signup(client, 'explainer4')
    assert client.get(f'/users/{user_id}/for-you/explained').status_code == 401
    assert client.get(f'/users/{user_id}/for-you/explained', headers=someone_else).status_code == 403


def test_endpoint_adds_reasons(client, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    user_id, me = signup(client, 'explainer2')
    client.put(f'/users/{user_id}/ratings/272', json={'stars': 5}, headers=me)
    first_pick = client.get(f'/users/{user_id}/for-you', params={'k': 2}).json()['recommendations'][0]['movie_id']

    fake = FakeClient({'explanations': [{'movie_id': first_pick, 'because_you_liked': 272, 'reason': 'Same dark Gotham.'}]})
    monkeypatch.setattr(explain_module, 'make_client', lambda: fake)

    data = client.get(f'/users/{user_id}/for-you/explained', params={'k': 2}, headers=me).json()
    first, second = data['recommendations']
    assert first == {**first, 'reason': 'Same dark Gotham.', 'because_you_liked': 'Batman Begins'}
    assert second['reason'] is None
