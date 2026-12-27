import os

from sqlalchemy import inspect, text
from sqlmodel import Field, Session, SQLModel, UniqueConstraint, create_engine

#hosts like Render give "postgresql://..." or "postgres://...". SQLAlchemy needs to be told to use psycopg
def database_url(url):
    for start in ('postgres://', 'postgresql://'):
        if url.startswith(start):
            return 'postgresql+psycopg://' + url[len(start):]
    return url


#Docker and Render set DATABASE_URL to Postgres. without it we fall back to the SQLite file
DATABASE_URL = database_url(os.getenv('DATABASE_URL', 'sqlite:///movies.db'))
connect_args = {'check_same_thread': False} if DATABASE_URL.startswith('sqlite') else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)


class Movie(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    movie_id: int = Field(unique=True, index=True)
    title: str = Field(index=True)
    tags: str

class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)
    password_hash: str | None = None    #None = can't log in (the imported MovieLens users)
    is_admin: bool = False              #admins can add, edit and delete movies

#one row = one user's stars for one movie. a user can have many ratings, but only one per movie
class Rating(SQLModel, table=True):
    __table_args__ = (UniqueConstraint('user_id', 'movie_id'),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key='user.id', index=True)
    movie_id: int = Field(foreign_key='movie.movie_id', index=True)
    stars: int

#create_all makes missing tables, but never adds new columns to a table that already exists.
#databases made before logins existed get the two login columns added here
def add_missing_columns(db_engine):
    columns = {column['name'] for column in inspect(db_engine).get_columns('user')}
    with db_engine.begin() as connection:
        if 'password_hash' not in columns:
            connection.execute(text('ALTER TABLE "user" ADD COLUMN password_hash VARCHAR'))
        if 'is_admin' not in columns:
            connection.execute(text('ALTER TABLE "user" ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE'))


def create_tables(db_engine=engine):
    SQLModel.metadata.create_all(db_engine)
    add_missing_columns(db_engine)

#we have each sesson for each request per user when they wanna update data
def get_session():
    with Session(engine) as session:
        yield session
