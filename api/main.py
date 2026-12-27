import os
from contextlib import asynccontextmanager
from typing import Literal

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pydantic import Field as PydanticField
from sqlmodel import Field, Session, SQLModel, col, delete, select


from api.database import Movie, Rating, create_tables, get_session
from api.posters import get_poster
from api.recommender import build_cf_index, build_index, recommend, recommend_hybrid
from api.search import build_search_index, search_method, search_movies
from api.explain import ExplainError, explain, explanations_available
from api.chat import chat, chat_available, retrieval_query, CANDIDATES
from api import auth, users
from api.auth import admin_user, current_user
from api.database import User
from api.users import find_user

data = {}

#collaborative filtering needs enough people's ratings to learn patterns. below this, use content only
MIN_RATINGS_FOR_CF = 1000

#server start -> create tables, index is built on the first request -> yield(...) -> clean up when server stops
@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    data['index'] = None
    data['cf_index'] = None
    data['search_index'] = None
    yield
    data.clear()

app = FastAPI(title='Movie Recommender API', lifespan=lifespan) # creates app
app.include_router(users.router) # adds all the /users endpoints from api/users.py
app.include_router(auth.router)  # adds /auth/login from api/auth.py

#which websites may call this API from the browser. needed when the React app is hosted at another
#address (e.g. Render). in dev and Docker the app calls /api on its own address, so this isn't used
ALLOWED_ORIGINS = [origin.strip() for origin in os.getenv('ALLOWED_ORIGINS', 'http://localhost:5173').split(',') if origin.strip()]
app.add_middleware(CORSMiddleware, allow_origins=ALLOWED_ORIGINS, allow_methods=['*'], allow_headers=['*'])

#all ratings as a table: user_id, movie_id, stars
def ratings_table(session):
    rows = session.exec(select(Rating.user_id, Rating.movie_id, Rating.stars)).all()
    return pd.DataFrame(rows, columns=['user_id', 'movie_id', 'stars'])

#build both indexes from the database the first time they're needed, then reuse them
#content: from tags. collaborative: from ratings (only if there are enough of them)
def get_index(session: Session = Depends(get_session)):
    if data['index'] is None:
        movies = session.exec(select(Movie).order_by(Movie.id)).all()
        data['index'] = build_index(movies)
        ratings = ratings_table(session)
        data['cf_index'] = build_cf_index(movies, ratings) if len(ratings) >= MIN_RATINGS_FOR_CF else None
        print('Built index for', len(movies), 'movies, collaborative:', data['cf_index'] is not None)
    return data['index']

#the search index (words + meaning), built the first time someone searches
def get_search_index(session: Session = Depends(get_session)):
    if data['search_index'] is None:
        movies = session.exec(select(Movie).order_by(Movie.id)).all()
        data['search_index'] = build_search_index(movies)
        print('Built search index, method:', search_method(data['search_index']))
    return data['search_index']

#throw the indexes away after movies change, so the next request rebuilds them
def reset_index():
    data['index'] = None
    data['cf_index'] = None
    data['search_index'] = None

#shapes of the request body for creating / updating a movie
class MovieCreate(SQLModel):
    movie_id: int
    title: str = Field(min_length=1)
    tags: str = ''

class MovieUpdate(SQLModel):
    title: str | None = Field(default=None, min_length=1)
    tags: str | None = None

#find one movie in the database, or stop with 404
def find_movie(session, movie_id):
    movie = session.exec(select(Movie).where(Movie.movie_id == movie_id)).first()
    if movie is None:
        raise HTTPException(status_code=404, detail=f'Movie {movie_id} not found')
    return movie

@app.get('/health') #endpoint ensuring server running
def health(index = Depends(get_index)):
    model = 'hybrid' if data['cf_index'] is not None else 'content'
    return {'status': 'ok', 'movies_loaded': len(index['movie_ids']), 'for_you_model': model}

#search and list movies w some constraint (now reads from the database)
@app.get('/movies')
def list_movies(
    search: str | None = None,
    limit: int = Query(10, ge=1, le=50),
    offset: int = Query(0, ge=0),
    session: Session = Depends(get_session),
):
    query = select(Movie).order_by(Movie.id)
    if search:
        query = query.where(col(Movie.title).icontains(search))


    total = len(session.exec(query).all())
    page = session.exec(query.offset(offset).limit(limit)).all()
    return {
        'total': total,
        'results': [{'movie_id': movie.movie_id, 'title': movie.title} for movie in page],
    }

#get specifically a movie detail by its id (now reads from the database)
@app.get('/movies/{movie_id}')
def get_movie(movie_id: int, session: Session = Depends(get_session)):
    movie = find_movie(session, movie_id)
    result = movie.model_dump()
    result['poster'] = get_poster(movie_id)
    return result

#CREATE: add a new movie
@app.post('/movies', status_code=201)
def create_movie(new_movie: MovieCreate, session: Session = Depends(get_session), admin: User = Depends(admin_user)):
    existing = session.exec(select(Movie).where(Movie.movie_id == new_movie.movie_id)).first()
    if existing:
        raise HTTPException(status_code=409, detail=f'Movie {new_movie.movie_id} already exists')

    movie = Movie.model_validate(new_movie)
    session.add(movie)
    session.commit()
    session.refresh(movie)
    reset_index()
    return movie

#UPDATE: change only the fields that were sent
@app.patch('/movies/{movie_id}')
def update_movie(movie_id: int, changes: MovieUpdate, session: Session = Depends(get_session), admin: User = Depends(admin_user)):
    movie = find_movie(session, movie_id)
    movie.sqlmodel_update(changes.model_dump(exclude_none=True))
    session.add(movie)
    session.commit()
    session.refresh(movie)
    reset_index()
    return movie

#DELETE: remove a movie
@app.delete('/movies/{movie_id}', status_code=204)
def delete_movie(movie_id: int, session: Session = Depends(get_session), admin: User = Depends(admin_user)):
    movie = find_movie(session, movie_id)
    session.exec(delete(Rating).where(Rating.movie_id == movie_id))
    session.delete(movie)
    session.commit()
    reset_index()

class Recommendation(BaseModel):
    movie_id: int
    title: str
    score: float
    poster: str
class RecommendationResponse(BaseModel):
    movie_id: int
    title: str
    poster: str
    recommendations: list[Recommendation]

#recommend 5 movies
@app.get('/movies/{movie_id}/recommendations', response_model=RecommendationResponse)
def get_recommendations(
    movie_id: int,
    k: int = Query(5, ge=1, le=20),
    session: Session = Depends(get_session),
    index = Depends(get_index),
):
    movie = get_movie(movie_id, session)
    results = recommend(index, movie_id, k)
    for movie_result in results:
        movie_result['poster'] = get_poster(movie_result['movie_id'])
    return {'movie_id': movie_id, 'title': movie['title'], 'poster': movie['poster'], 'recommendations': results}

class SearchResponse(BaseModel):
    query: str
    method: str
    results: list[Recommendation]

#search by describing a movie, e.g. /search?q=robots taking over the world
@app.get('/search', response_model=SearchResponse)
def search(
    q: str = Query(min_length=2, max_length=200),
    k: int = Query(10, ge=1, le=50),
    index = Depends(get_search_index),
):
    results = search_movies(index, q, k)
    for movie_result in results:
        movie_result['poster'] = get_poster(movie_result['movie_id'])
    return {'query': q, 'method': search_method(index), 'results': results}

class ChatMessage(BaseModel):
    role: Literal['user', 'assistant']
    content: str = PydanticField(min_length=1, max_length=1000)

class ChatRequest(BaseModel):
    messages: list[ChatMessage] = PydanticField(min_length=1, max_length=30)
    k: int = PydanticField(5, ge=1, le=10)

class ChatResponse(BaseModel):
    reply: str
    movies: list[Recommendation]

#chat: search our movies with the conversation, then let the LLM answer using only what we found
@app.post('/chat', response_model=ChatResponse)
def chat_endpoint(
    request: ChatRequest,
    session: Session = Depends(get_session),
    index = Depends(get_search_index),
    me: User = Depends(current_user),
):
    if request.messages[-1].role != 'user':
        raise HTTPException(status_code=422, detail='The last message must be from the user.')
    if not chat_available():
        raise HTTPException(status_code=503, detail='Chat needs an OPENAI_API_KEY in the .env file.')

    messages = [message.model_dump() for message in request.messages]
    found = search_movies(index, retrieval_query(messages), CANDIDATES)
    rows = {movie.movie_id: movie for movie in session.exec(select(Movie).where(col(Movie.movie_id).in_([m['movie_id'] for m in found]))).all()}
    candidates = [rows[m['movie_id']] for m in found if m['movie_id'] in rows]

    try:
        answer = chat(messages, candidates, request.k)
    except ExplainError as error:
        raise HTTPException(status_code=502, detail=str(error))

    scores = {m['movie_id']: m['score'] for m in found}
    movies = [{'movie_id': movie_id, 'title': rows[movie_id].title, 'score': scores[movie_id], 'poster': get_poster(movie_id)}
              for movie_id in answer['movie_ids']]
    return {'reply': answer['reply'], 'movies': movies}

class ForYouResponse(BaseModel):
    user_id: int
    username: str
    based_on: int
    recommendations: list[Recommendation]

#personal recommendations from everything the user rated (hybrid: collaborative + content)
@app.get('/users/{user_id}/for-you', response_model=ForYouResponse)
def for_you(
    user_id: int,
    k: int = Query(10, ge=1, le=50),
    session: Session = Depends(get_session),
    index = Depends(get_index),
):
    user = find_user(session, user_id)
    ratings = session.exec(select(Rating).where(Rating.user_id == user_id)).all()
    stars_by_movie = {rating.movie_id: rating.stars for rating in ratings}

    results = recommend_hybrid(index, data['cf_index'], stars_by_movie, k)
    for movie_result in results:
        movie_result['poster'] = get_poster(movie_result['movie_id'])
    return {'user_id': user_id, 'username': user.username, 'based_on': len(stars_by_movie), 'recommendations': results}

class ExplainedRecommendation(Recommendation):
    reason: str | None
    because_you_liked: str | None

class ExplainedResponse(BaseModel):
    user_id: int
    username: str
    recommendations: list[ExplainedRecommendation]

#the same personal picks, each with a short "because you liked ..." reason written by an LLM
@app.get('/users/{user_id}/for-you/explained', response_model=ExplainedResponse)
def for_you_explained(
    user_id: int,
    k: int = Query(5, ge=1, le=10),
    session: Session = Depends(get_session),
    index = Depends(get_index),
    me: User = Depends(current_user),
):
    if me.id != user_id:
        raise HTTPException(status_code=403, detail='You can only see explanations for your own picks')
    if not explanations_available():
        raise HTTPException(status_code=503, detail='Explanations need an OPENAI_API_KEY in the .env file.')

    personal = for_you(user_id, k, session, index)
    picks = personal['recommendations']

    #the user's liked movies, best rated first, and the full rows of the picks (the LLM needs their plots)
    liked_rows = session.exec(
        select(Movie).join(Rating, Rating.movie_id == Movie.movie_id)
        .where(Rating.user_id == user_id, Rating.stars >= 4)
        .order_by(Rating.stars.desc(), Rating.id.desc())
    ).all()
    pick_rows = session.exec(select(Movie).where(col(Movie.movie_id).in_([pick['movie_id'] for pick in picks]))).all()

    try:
        reasons = explain(liked_rows, pick_rows)
    except ExplainError as error:
        raise HTTPException(status_code=502, detail=str(error))

    titles = {movie.movie_id: movie.title for movie in liked_rows}
    for pick in picks:
        reason = reasons.get(pick['movie_id'])
        pick['reason'] = reason['reason'] if reason else None
        pick['because_you_liked'] = titles[reason['because_you_liked']] if reason else None
    return {'user_id': user_id, 'username': personal['username'], 'recommendations': picks}
