# Movie Recommender System

Rate a few movies and get personal recommendations, or pick one movie and find similar ones.

The project has a FastAPI backend, a database of movies, users and ratings, and a Streamlit web app. Recommendations come from a hybrid model that combines what movies are about with what people with similar taste enjoyed.

## Results

Each model was tested on 601 users from MovieLens. 20% of every user's ratings were hidden, and the model had to find the hidden movies they liked (4-5 stars).

| Model | Hit rate@10 | Precision@10 | Recall@10 |
|---|---|---|---|
| Random | 0.040 | 0.004 | 0.001 |
| Most popular movies | 0.577 | 0.135 | 0.113 |
| Content, word counts | 0.068 | 0.008 | 0.013 |
| Content, TF-IDF | 0.313 | 0.047 | 0.046 |
| Collaborative filtering (SVD) | **0.755** | 0.207 | 0.219 |
| **Hybrid (used by the API)** | 0.752 | **0.215** | **0.226** |

Hit rate@10 is the share of users who got at least one hidden movie they liked in their top 10. The hybrid scores about the same as collaborative filtering, but it can also recommend movies nobody has rated yet.

## System structure

```
PREPARE ONCE
  TMDB CSV files ──► notebook ──► movie_list.pkl ──► seed_db.py ──────────┐
  MovieLens CSV files ─────────────────────────────► import_movielens.py ─┤
                                                                          ▼
                                                                       database
RUNNING APP
  User
   │
   ▼
  Streamlit (app.py)
   │  HTTP
   ▼
  FastAPI
  ├── main.py    movies, similar movies, personal picks
  └── users.py   sign up, rate movies
       │
       ├──► database.py ─────► SQLite or PostgreSQL   movies, users, ratings
       ├──► recommender.py     TF-IDF, SVD and hybrid models
       └──► posters.py ──────► TMDB API               poster images
```

## Database

```
┌──────────────┐        ┌──────────────────────┐        ┌──────────────┐
│ user         │        │ rating               │        │ movie        │
├──────────────┤        ├──────────────────────┤        ├──────────────┤
│ id        PK │◄───────│ id                PK │        │ id        PK │
│ username  U  │  1 : N │ user_id           FK │  N : 1 │ movie_id  U  │
└──────────────┘        │ movie_id          FK │───────►│ title        │
                        │ stars (1-5)          │        │ tags         │
                        │ U (user_id, movie_id)│        └──────────────┘
                        └──────────────────────┘
PK = primary key, FK = foreign key, U = unique
```

A user can rate many movies, but each movie only once. Rating it again changes the stars.

## How the recommendations work

- **Content model:** each movie's plot, genres, keywords, top 3 cast members and director become one block of text. TF-IDF turns that text into numbers, and rare words count more than common ones. This model finds similar movies.
- **Collaborative model:** SVD learns 50 hidden taste patterns from about 70,000 MovieLens ratings, so it can suggest movies that people with similar taste liked.
- **Hybrid model:** 80% collaborative and 20% content. It powers the personal picks. With fewer than 1,000 ratings in the database, the API uses the content model only.

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Server status and the active model |
| GET | `/movies` | Search and list movies |
| GET | `/movies/{id}` | One movie with its poster |
| POST | `/movies` | Add a movie |
| PATCH | `/movies/{id}` | Edit a movie |
| DELETE | `/movies/{id}` | Delete a movie |
| GET | `/movies/{id}/recommendations` | Similar movies |
| POST | `/users` | Create a user |
| GET | `/users/{id}` | View a user |
| PUT | `/users/{id}/ratings/{movie_id}` | Rate a movie, or change a rating |
| GET | `/users/{id}/ratings` | A user's ratings |
| GET | `/users/{id}/for-you` | Personal recommendations |

## Setup

### 1. Get the data and the API key

1. Install the packages: `pip install -r requirements.txt`
2. Download the [TMDB 5000 dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) and put both CSV files in `data/`.
3. Download [MovieLens latest small](https://grouplens.org/datasets/movielens/latest/) and unzip it to `data/ml-latest-small/`.
4. Run every cell in `notebooks/main.ipynb`. This creates `model/movie_list.pkl`.
5. Get a free [TMDB API key](https://www.themoviedb.org/settings/api) and create a file named `.env` in the project folder:

   ```
   TMDB_API_KEY=your_key_here
   ```

### 2. Run it with Docker

```
docker compose up -d --build
docker compose exec api python -m scripts.seed_db
docker compose exec api python -m scripts.import_movielens
```

This starts PostgreSQL, the API and the web app. The last two commands fill the database and are only needed the first time.

### Or run it without Docker

This uses a local SQLite file, `movies.db`.

```
python -m scripts.seed_db
python -m scripts.import_movielens
python -m uvicorn api.main:app --reload
```

Then start the web app in a second terminal:

```
python -m streamlit run app.py
```

### 3. Open it

- Web app: http://localhost:8501
- API docs: http://localhost:8000/docs

The web app shows similar movies. Users, ratings and personal picks are available through the API docs.

## Tests and experiments

```
python -m pytest              # 74 tests, run on temporary databases
python -m scripts.evaluate    # score every model
python -m scripts.tune        # try different hybrid settings
```

`evaluate` and `tune` save their results to MLflow. To see them, run this and open http://localhost:5000:

```
python -m mlflow ui --backend-store-uri sqlite:///mlflow.db
```

## Browser demo

`demo/` is a version that runs fully in the browser, with no Python server. It uses the earlier word-count model, so its picks and scores differ from the API's. See [demo/README.md](demo/README.md) to run or deploy it.

## Project files

| Path | What it is |
|---|---|
| `app.py` | Streamlit web app |
| `api/` | FastAPI backend, database tables and models |
| `scripts/` | Fill the database, score and tune the models, export the demo |
| `tests/` | Automatic tests |
| `notebooks/main.ipynb` | Cleans the TMDB data |
| `demo/` | Browser demo |
| `Dockerfile`, `docker-compose.yml` | Docker setup |
| `data/`, `model/` | Datasets and generated files (not on GitHub) |

## Known limits

- There is no login yet, so anyone who can reach the API can act as any user.
- The collaborative model relearns its patterns only when the server restarts or a movie changes. New ratings still affect a user's own picks right away.
