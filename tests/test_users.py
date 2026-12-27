import pytest

from tests.conftest import PASSWORD, signup


def test_create_user(client):
    response = client.post('/users', json={'username': 'quang', 'password': PASSWORD})
    assert response.status_code == 201
    assert response.json()['username'] == 'quang'
    assert response.json()['id'] is not None
    assert 'password' not in str(response.json())   #the hash is never sent back


def test_username_taken(client):
    client.post('/users', json={'username': 'alice', 'password': PASSWORD})
    response = client.post('/users', json={'username': 'alice', 'password': PASSWORD})
    assert response.status_code == 409


@pytest.mark.parametrize('username', ['ab', 'x' * 31])
def test_username_bad_length(client, username):
    response = client.post('/users', json={'username': username, 'password': PASSWORD})
    assert response.status_code == 422


@pytest.mark.parametrize('password', ['', 'short', 'x' * 65])
def test_password_bad_length(client, password):
    response = client.post('/users', json={'username': 'pw_tester', 'password': password})
    assert response.status_code == 422


def test_get_user(client):
    user_id, _ = signup(client, 'bob')
    response = client.get(f'/users/{user_id}')
    assert response.status_code == 200
    assert response.json() == {'id': user_id, 'username': 'bob', 'is_admin': False}


def test_get_missing_user(client):
    response = client.get('/users/999999')
    assert response.status_code == 404


def test_new_user_has_no_ratings(client):
    user_id, _ = signup(client, 'carol')
    assert client.get(f'/users/{user_id}/ratings').json() == []


def test_rate_movies(client):
    user_id, me = signup(client, 'dave')
    response = client.put(f'/users/{user_id}/ratings/272', json={'stars': 5}, headers=me)
    assert response.status_code == 200
    assert response.json() == {'user_id': user_id, 'movie_id': 272, 'title': 'Batman Begins', 'stars': 5}

    client.put(f'/users/{user_id}/ratings/19995', json={'stars': 3}, headers=me)
    ratings = client.get(f'/users/{user_id}/ratings').json()
    assert ratings == [
        {'movie_id': 272, 'title': 'Batman Begins', 'stars': 5},
        {'movie_id': 19995, 'title': 'Avatar', 'stars': 3},
    ]


def test_rate_same_movie_again_changes_it(client):
    user_id, me = signup(client, 'erin')
    client.put(f'/users/{user_id}/ratings/272', json={'stars': 2}, headers=me)
    client.put(f'/users/{user_id}/ratings/272', json={'stars': 4}, headers=me)

    ratings = client.get(f'/users/{user_id}/ratings').json()
    assert len(ratings) == 1
    assert ratings[0]['stars'] == 4


def test_ratings_are_per_user(client):
    frank, frank_login = signup(client, 'frank')
    grace, _ = signup(client, 'grace')
    client.put(f'/users/{frank}/ratings/272', json={'stars': 5}, headers=frank_login)

    assert len(client.get(f'/users/{frank}/ratings').json()) == 1
    assert client.get(f'/users/{grace}/ratings').json() == []


@pytest.mark.parametrize('stars', [0, 6])
def test_stars_out_of_range(client, stars):
    user_id, me = signup(client, f'stars{stars}')
    response = client.put(f'/users/{user_id}/ratings/272', json={'stars': stars}, headers=me)
    assert response.status_code == 422


def test_rate_missing_movie(client):
    user_id, me = signup(client, 'henry')
    response = client.put(f'/users/{user_id}/ratings/999999', json={'stars': 4}, headers=me)
    assert response.status_code == 404
    assert response.json() == {'detail': 'Movie 999999 not found'}


def test_rate_as_missing_user(client):
    _, me = signup(client, 'ivan')
    response = client.put('/users/999999/ratings/272', json={'stars': 4}, headers=me)
    assert response.status_code == 404
    assert response.json() == {'detail': 'User 999999 not found'}


#logins
def test_rating_needs_a_login(client):
    user_id, _ = signup(client, 'judy')
    response = client.put(f'/users/{user_id}/ratings/272', json={'stars': 5})
    assert response.status_code == 401


def test_cannot_rate_as_someone_else(client):
    kim, _ = signup(client, 'kim')
    _, leo_login = signup(client, 'leo')
    response = client.put(f'/users/{kim}/ratings/272', json={'stars': 1}, headers=leo_login)
    assert response.status_code == 403
    assert client.get(f'/users/{kim}/ratings').json() == []


def test_wrong_password(client):
    signup(client, 'mia')
    response = client.post('/auth/login', data={'username': 'mia', 'password': 'not-the-password'})
    assert response.status_code == 401


def test_unknown_username(client):
    response = client.post('/auth/login', data={'username': 'nobody_here', 'password': PASSWORD})
    assert response.status_code == 401


def test_fake_or_changed_token_is_rejected(client):
    user_id, me = signup(client, 'ned')
    changed = {'Authorization': me['Authorization'][:-3] + 'abc'}
    assert client.put(f'/users/{user_id}/ratings/272', json={'stars': 5}, headers=changed).status_code == 401
    assert client.get('/users/me', headers={'Authorization': 'Bearer not-a-token'}).status_code == 401


def test_who_am_i(client):
    user_id, me = signup(client, 'olga')
    assert client.get('/users/me', headers=me).json() == {'id': user_id, 'username': 'olga', 'is_admin': False}
    assert client.get('/users/me').status_code == 401


def test_expired_token_is_rejected(client):
    from api.auth import create_token

    user_id, _ = signup(client, 'pam')
    expired = {'Authorization': f'Bearer {create_token(user_id, minutes=-1)}'}
    assert client.get('/users/me', headers=expired).status_code == 401
