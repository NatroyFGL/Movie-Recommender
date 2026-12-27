from sqlalchemy import text
from sqlmodel import Session, create_engine, select

from api.auth import check_password, hash_password
from api.database import User, create_tables
from scripts.make_admin import make_admin


def test_password_is_hashed_not_stored():
    hashed = hash_password('password123')
    assert 'password123' not in hashed
    assert check_password('password123', hashed)
    assert not check_password('wrong-password', hashed)
    assert not check_password('anything', None)   #MovieLens users have no password


#a database made before logins existed: the user table has no password or admin columns yet
def test_old_database_gets_the_login_columns(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "old.db"}')
    with engine.begin() as connection:
        connection.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY, username VARCHAR UNIQUE)'))
        connection.execute(text('INSERT INTO "user" (username) VALUES (\'old_quang\')'))

    create_tables(engine)
    create_tables(engine)   #running it again is safe

    with Session(engine) as session:
        user = session.exec(select(User)).one()
    assert (user.username, user.password_hash, user.is_admin) == ('old_quang', None, False)
    engine.dispose()


def test_make_admin(tmp_path):
    engine = create_engine(f'sqlite:///{tmp_path / "admin.db"}')
    create_tables(engine)
    with Session(engine) as session:
        session.add(User(username='boss', password_hash=hash_password('password123')))
        session.commit()

    make_admin('boss', engine)
    with Session(engine) as session:
        assert session.exec(select(User)).one().is_admin
    engine.dispose()
