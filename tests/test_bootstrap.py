import io
import zipfile

import pytest
from sqlmodel import Session, create_engine, select

import scripts.bootstrap as bootstrap_module
import scripts.import_movielens as import_module
import scripts.seed_db as seed_module
from api.database import Movie, User, database_url


@pytest.mark.parametrize('given, expected', [
    ('postgres://u:p@host/db', 'postgresql+psycopg://u:p@host/db'),
    ('postgresql://u:p@host/db', 'postgresql+psycopg://u:p@host/db'),
    ('postgresql+psycopg://u:p@host/db', 'postgresql+psycopg://u:p@host/db'),
    ('sqlite:///movies.db', 'sqlite:///movies.db'),
])
def test_database_url(given, expected):
    assert database_url(given) == expected


#servers have no model/ folder, so the movies must load from the seed file in the repo
def test_seed_file_has_all_movies(monkeypatch):
    monkeypatch.setattr(seed_module, 'PKL_FILE', seed_module.Path('missing.pkl'))
    movies = seed_module.load_movies()
    assert len(movies) == 4800
    assert (272, 'Batman Begins') in [(movie_id, title) for movie_id, title, _ in movies]


@pytest.fixture
def empty_engine(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "fresh.db"}', connect_args={'check_same_thread': False})
    yield engine
    engine.dispose()


def test_bootstrap_fills_an_empty_database_once(empty_engine, monkeypatch):
    imports = []
    monkeypatch.setattr(bootstrap_module, 'import_movielens', lambda engine: imports.append(1) or _add_movielens_user(engine))

    bootstrap_module.bootstrap(empty_engine)
    bootstrap_module.bootstrap(empty_engine)

    with Session(empty_engine) as session:
        assert len(session.exec(select(Movie)).all()) == 4800
    assert imports == [1]   #the second start finds the data and does nothing


def _add_movielens_user(engine):
    with Session(engine) as session:
        session.add(User(username='movielens_1'))
        session.commit()


#a tiny MovieLens zip, served by a fake website
def fake_zip():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        archive.writestr('ml-latest-small/links.csv', 'movieId,imdbId,tmdbId\n1,1,272\n')
        archive.writestr('ml-latest-small/ratings.csv', 'userId,movieId,rating,timestamp\n1,1,5.0,0\n')
    return buffer.getvalue()


def test_import_downloads_movielens_when_files_are_missing(test_engine, monkeypatch, tmp_path):
    class FakeResponse:
        content = fake_zip()
        def raise_for_status(self):
            pass

    monkeypatch.setattr(import_module.requests, 'get', lambda url, timeout: FakeResponse())
    summary = import_module.import_movielens(test_engine, tmp_path / 'not-downloaded-yet')
    assert summary == {'users': 1, 'ratings': 1}
