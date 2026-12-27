from tests.conftest import signup

NEW_MOVIE = {'movie_id': 999001, 'title': 'My Test Movie', 'tags': 'space robots friendship'}


def test_create_movie(client, admin_headers):
    response = client.post('/movies', json=NEW_MOVIE, headers=admin_headers)
    assert response.status_code == 201
    assert response.json()['title'] == 'My Test Movie'

    assert client.get('/movies/999001').status_code == 200
    assert client.get('/movies', params={'search': 'My Test Movie'}).json()['total'] == 1


def test_create_duplicate_movie(client, admin_headers):
    response = client.post('/movies', json={'movie_id': 272, 'title': 'Batman Again'}, headers=admin_headers)
    assert response.status_code == 409


def test_create_movie_with_empty_title(client, admin_headers):
    response = client.post('/movies', json={'movie_id': 999002, 'title': ''}, headers=admin_headers)
    assert response.status_code == 422


def test_update_title_only(client, admin_headers):
    old_tags = client.get('/movies/272').json()['tags']

    response = client.patch('/movies/272', json={'title': 'Batman Begins (2005)'}, headers=admin_headers)
    assert response.status_code == 200
    assert response.json()['title'] == 'Batman Begins (2005)'
    assert response.json()['tags'] == old_tags


def test_update_missing_movie(client, admin_headers):
    response = client.patch('/movies/999999', json={'title': 'Nope'}, headers=admin_headers)
    assert response.status_code == 404


def test_delete_movie(client, admin_headers):
    client.post('/movies', json={'movie_id': 999003, 'title': 'Delete Me'}, headers=admin_headers)

    response = client.delete('/movies/999003', headers=admin_headers)
    assert response.status_code == 204
    assert client.get('/movies/999003').status_code == 404


def test_delete_missing_movie(client, admin_headers):
    response = client.delete('/movies/999999', headers=admin_headers)
    assert response.status_code == 404


def test_new_movie_gets_recommendations(client, admin_headers):
    client.post('/movies', json={'movie_id': 999004, 'title': 'Brand New', 'tags': 'batman gotham joker wayne'}, headers=admin_headers)
    response = client.get('/movies/999004/recommendations')
    assert response.status_code == 200
    titles = [movie['title'] for movie in response.json()['recommendations']]
    assert 'The Dark Knight' in titles


def test_new_movie_shows_up_in_other_recommendations(client, admin_headers):
    tags = client.get('/movies/272').json()['tags']
    client.post('/movies', json={'movie_id': 999005, 'title': 'Batman Begins Copy', 'tags': tags}, headers=admin_headers)
    data = client.get('/movies/272/recommendations').json()
    assert data['recommendations'][0]['title'] == 'Batman Begins Copy'


def test_movie_without_tags_gets_empty_recommendations(client, admin_headers):
    client.post('/movies', json={'movie_id': 999006, 'title': 'No Tags'}, headers=admin_headers)
    response = client.get('/movies/999006/recommendations')
    assert response.status_code == 200
    assert response.json()['recommendations'] == []


def test_deleted_movie_is_never_recommended(client, admin_headers):
    client.delete('/movies/155', headers=admin_headers)
    data = client.get('/movies/272/recommendations', params={'k': 20}).json()
    assert 155 not in [movie['movie_id'] for movie in data['recommendations']]


#only admins can change movies
def test_changing_movies_needs_a_login(client):
    assert client.post('/movies', json={'movie_id': 999007, 'title': 'Sneaky'}).status_code == 401
    assert client.patch('/movies/272', json={'title': 'Hacked'}).status_code == 401
    assert client.delete('/movies/272').status_code == 401


def test_normal_users_cannot_change_movies(client):
    _, me = signup(client, 'normal_user')
    assert client.post('/movies', json={'movie_id': 999008, 'title': 'Sneaky'}, headers=me).status_code == 403
    assert client.patch('/movies/272', json={'title': 'Hacked'}, headers=me).status_code == 403
    assert client.delete('/movies/272', headers=me).status_code == 403
    assert client.get('/movies/272').status_code == 200
