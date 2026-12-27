import os

#fast, weak password hashing for tests only. must be set before api.auth is imported
os.environ.setdefault('BCRYPT_ROUNDS', '4')

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, create_engine

from api.database import get_session
from api.main import app
from scripts.seed_db import seed

FAKE_POSTER = 'https://example.com/poster.jpg'


@pytest.fixture(scope='module')
def test_engine(tmp_path_factory):
    db_file = tmp_path_factory.mktemp('db') / 'test.db'
    engine = create_engine(f'sqlite:///{db_file}', connect_args={'check_same_thread': False})
    seed(engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope='module')
def client(test_engine):
    def get_test_session():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


PASSWORD = 'password123'


#sign up + log in. returns the new user's id and the header that proves who they are
def signup(client, username, password=PASSWORD):
    user_id = client.post('/users', json={'username': username, 'password': password}).json()['id']
    token = client.post('/auth/login', data={'username': username, 'password': password}).json()['access_token']
    return user_id, {'Authorization': f'Bearer {token}'}


#an admin in this file's test database, for adding, editing and deleting movies
@pytest.fixture(scope='module')
def admin_headers(client, test_engine):
    from api.auth import create_token, hash_password
    from api.database import User

    with Session(test_engine) as session:
        admin = User(username='test_admin', password_hash=hash_password(PASSWORD), is_admin=True)
        session.add(admin)
        session.commit()
        session.refresh(admin)
        return {'Authorization': f'Bearer {create_token(admin.id)}'}


@pytest.fixture(autouse=True)
def fake_posters(monkeypatch):
    monkeypatch.setattr('api.main.get_poster', lambda movie_id: FAKE_POSTER)
