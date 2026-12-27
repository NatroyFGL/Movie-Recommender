from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Field, Session, SQLModel, select

from api.auth import current_user, hash_password
from api.database import Movie, Rating, User, get_session

router = APIRouter(prefix='/users', tags=['users'])

#shapes of the request bodies
class UserCreate(SQLModel):
    username: str = Field(min_length=3, max_length=30)
    password: str = Field(min_length=8, max_length=64)

class RatingIn(SQLModel):
    stars: int = Field(ge=1, le=5)

#what we send back about a user. never the password hash
class UserPublic(SQLModel):
    id: int
    username: str
    is_admin: bool

#find one user by id, or stop with 404
def find_user(session, user_id):
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f'User {user_id} not found')
    return user

#CREATE a user (sign up). the password is stored as a hash, never as plain text
@router.post('', status_code=201, response_model=UserPublic)
def create_user(new_user: UserCreate, session: Session = Depends(get_session)):
    if len(new_user.password.encode('utf-8')) > 72:
        raise HTTPException(status_code=422, detail='Password is too long')
    existing = session.exec(select(User).where(User.username == new_user.username)).first()
    if existing:
        raise HTTPException(status_code=409, detail=f'Username {new_user.username} is taken')

    user = User(username=new_user.username, password_hash=hash_password(new_user.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user

#who am I? (needs a login). defined before /{user_id} so "me" isn't read as an id
@router.get('/me', response_model=UserPublic)
def get_me(user: User = Depends(current_user)):
    return user

#READ one user
@router.get('/{user_id}', response_model=UserPublic)
def get_user(user_id: int, session: Session = Depends(get_session)):
    return find_user(session, user_id)

#rate a movie: creates the rating the first time, changes it after that. only as yourself
@router.put('/{user_id}/ratings/{movie_id}')
def rate_movie(
    user_id: int,
    movie_id: int,
    body: RatingIn,
    session: Session = Depends(get_session),
    me: User = Depends(current_user),
):
    find_user(session, user_id)
    if me.id != user_id:
        raise HTTPException(status_code=403, detail='You can only rate movies as yourself')
    movie = session.exec(select(Movie).where(Movie.movie_id == movie_id)).first()
    if movie is None:
        raise HTTPException(status_code=404, detail=f'Movie {movie_id} not found')

    rating = session.exec(
        select(Rating).where(Rating.user_id == user_id, Rating.movie_id == movie_id)
    ).first()
    if rating is None:
        rating = Rating(user_id=user_id, movie_id=movie_id, stars=body.stars)
    else:
        rating.stars = body.stars

    session.add(rating)
    session.commit()
    session.refresh(rating)
    return {'user_id': user_id, 'movie_id': movie_id, 'title': movie.title, 'stars': rating.stars}

#all ratings of one user, with the movie titles (JOIN rating + movie tables)
@router.get('/{user_id}/ratings')
def list_ratings(user_id: int, session: Session = Depends(get_session)):
    find_user(session, user_id)
    rows = session.exec(
        select(Rating, Movie)
        .join(Movie, Rating.movie_id == Movie.movie_id)
        .where(Rating.user_id == user_id)
        .order_by(Rating.id)
    ).all()
    return [{'movie_id': movie.movie_id, 'title': movie.title, 'stars': rating.stars} for rating, movie in rows]
