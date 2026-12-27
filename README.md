# Movie Recommender System

Rate a few movies and get personal recommendations, or pick one movie and find similar ones.

The project has a FastAPI backend, a database of movies, users and ratings, and a React web app. Recommendations come from a hybrid model that combines what movies are about with what people with similar taste enjoyed.

## Results

Each model was tested on 601 users from MovieLens. 20% of every user's ratings were hidden, and the model had to find the hidden movies they liked (4-5 stars).

| Model | Hit rate@10 | Precision@10 | Recall@10 |
|---|---|---|---|
| [Random](#random) | 0.040 | 0.004 | 0.001 |
| [Most popular movies](#most-popular-movies) | 0.577 | 0.135 | 0.113 |
| [Content, word counts](#content-word-counts) | 0.068 | 0.008 | 0.013 |
| [Content, TF-IDF](#content-tf-idf) | 0.313 | 0.047 | 0.046 |
| [Content, embeddings](#content-embeddings) | 0.225 | 0.030 | 0.026 |
| [Collaborative filtering (SVD)](#collaborative-filtering-svd) | 0.755 | 0.207 | 0.219 |
| [Hybrid (used by the API)](#hybrid) | 0.752 | 0.215 | 0.226 |
| [Two-tower neural network](#two-tower-neural-network) | 0.747 | 0.189 | 0.196 |
| [**Hybrid + two-tower**](#hybrid--two-tower) | **0.789** | **0.233** | **0.243** |

Click a model to see how it works and what its score means.

**What the scores mean.** Say a user has 4 hidden movies they liked, and the model's 10 picks include 2 of them:

| Score | Question | This user | Hybrid, average of all users |
|---|---|---|---|
| Hit rate@10 | Did it find at least one? | Yes = 1 | 0.752: 75% of users got a hit |
| Precision@10 | How many of the 10 picks were right? | 2 / 10 = 0.2 | 0.215: about 2 of the 10 picks |
| Recall@10 | How many of the hidden movies did it find? | 2 / 4 = 0.5 | 0.226: about 23% of them |

## System structure

```
╔═══════════════════════ 1. PREPARE DATA (run once) ═══════════════════════╗
║                                                                          ║
║  TMDB CSVs ──► notebook ──► movie_list.pkl ──► export_seed ──► seed/     ║
║                                                     (980 KB, in GitHub)  ║
║                                                                          ║
║  MovieLens (download) ──────────────────────────┐                        ║
║                                                 ▼                        ║
║  seed_db ─────────► DATABASE ◄──── import_movielens                      ║
║     ▲                  ▲                                                 ║
║     └── bootstrap ─────┘  (does both automatically if the database       ║
║                            is empty, when the server starts)             ║
╚══════════════════════════════════════════════════════════════════════════╝

╔═══════════════════════════ 2. RUNNING APP ═══════════════════════════════╗
║                                                                          ║
║                               User                                       ║
║                                │                                         ║
║                                ▼                                         ║
║   React app   [Discover] [Describe] [For you] [Chat]   + log in, ★ rate  ║
║                                │ HTTP                                    ║
║                                ▼                                         ║
║   FastAPI ┌─ main.py   movies, recommendations, for-you, search, chat    ║
║           ├─ users.py  sign up, rate movies                              ║
║           └─ auth.py   log in, JWT tokens, admins                        ║
║                │                                                         ║
║      ┌─────────┼──────────────┬───────────────┬──────────────┐           ║
║      ▼         ▼              ▼               ▼              ▼           ║
║  database   recommender    search.py      explain.py      posters.py     ║
║   .py        .py             │            chat.py            │           ║
║    │       TF-IDF            ▼              │                ▼           ║
║    │       SVD          embeddings.py       ▼            TMDB API        ║
║    │       hybrid        (meaning)       OpenAI                          ║
║    ▼                                                                     ║
║  SQLite (laptop) or PostgreSQL (Docker / Render)                         ║
║  ┌──────┐   ┌────────┐   ┌───────┐                                       ║
║  │ user │◄──│ rating │──►│ movie │                                       ║
║  └──────┘   └────────┘   └───────┘                                       ║
╚══════════════════════════════════════════════════════════════════════════╝

╔══════════════════ 3. EXPERIMENTS (not in the live app) ══════════════════╗
║                                                                          ║
║  evaluate.py ──► scores every model ──► MLflow (mlflow.db)               ║
║  tune.py ───────► 15 hybrid settings ──┘                                 ║
║  evaluate_search.py   tagline search test                                ║
║  benchmark_search.py ──► vector_search.py (FAISS)                        ║
║  two_tower.py         PyTorch network  (best: 79% mixed with hybrid)     ║
║                                                                          ║
║  tests/  134 tests, each file on its own temporary database              ║
╚══════════════════════════════════════════════════════════════════════════╝

╔══════════════════════════════ 4. RUN IT ═════════════════════════════════╗
║  Laptop:   uvicorn + npm run dev + SQLite                                ║
║  Docker:   docker compose up → db + api + frontend                       ║
║  Render:   render.yaml → movie-db + movie-api + movie-app                ║
╚══════════════════════════════════════════════════════════════════════════╝
```

| Feature | Endpoint | Model |
|---|---|---|
| Similar movies | `/movies/{id}/recommendations` | TF-IDF |
| For you | `/users/{id}/for-you` | Hybrid: 80% SVD + 20% TF-IDF |
| Reasons | `/users/{id}/for-you/explained` | Hybrid + OpenAI |
| Describe a movie | `/search` | 70% meaning + 30% words |
| Chat | `/chat` | Search finds 15 movies, OpenAI picks from those |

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

## Search by description

Type what you feel like watching, like "robots taking over the world", and get matching movies: I, Robot, Transformers, Terminator Salvation. Search scores every movie by **meaning** (embeddings, 70%) and **shared words** (TF-IDF, 30%).

Tested by searching with every movie's TMDB tagline, which isn't part of the text being searched:

| Search method | Right movie in the top 10 |
|---|---|
| Words only | 16.8% |
| Meaning only | 17.6% |
| **Meaning + words** | **20.2%** |

Taglines are short and vague ("A Plan No One Escapes"), so this is a hard test. Without the extra packages in `requirements-ml.txt` (for example in Docker), search uses words only.

## Explanations

`/users/{id}/for-you/explained` adds a short reason to each personal pick, written by OpenAI. The answer looks like this:

```
The Prestige: "Like Batman Begins, it's a dark story about obsession and rivalry."
               because you liked → Batman Begins
```

The model only gets the plots of the user's liked movies and of the picks, and is told to use nothing else. A reason is kept only if it names a real pick and a movie the user really liked. It needs `OPENAI_API_KEY` in `.env`. Without it, the endpoint returns 503 and everything else keeps working.

## Chat (RAG)

The Chat tab lets you ask in plain words, and follow up: "a heist movie", then "something funnier".

```
your messages ──► search.py finds 15 candidate movies ──► OpenAI picks from ONLY those 15 ──► reply + posters
```

This is retrieval-augmented generation (RAG): the model can only suggest movies the search found in our database, and any other id it returns is dropped. It needs `OPENAI_API_KEY` in `.env`, like the explanations.

## How the recommendations work

The first two are baselines: simple methods that show whether the real models are any good.

### Random

Picks 10 movies at random. Only 4% of users get a hit, so this is the score of pure luck.

### Most popular movies

Shows everyone the most liked movies they haven't rated. It ignores personal taste but still gets 58%, because most people watch and like famous movies. It beats both content models, so this is the score a personal model has to beat.

### Content, word counts

Finds movies whose plot, genres, keywords, cast and director share words with the movies a user liked. Every word counts the same, so common words create bad matches. At 7%, it is barely better than random.

### Content, TF-IDF

The same idea, but rare words like "gotham" count more than common words like "man". That lifts the hit rate from 7% to 31%. The API uses this model for similar movies.

### Content, embeddings

A ready-made neural network (`all-MiniLM-L6-v2`) turns each movie's text into 384 numbers that capture its meaning, so "space" and "galaxy" count as related. It scores 22.5%, below TF-IDF, so the API doesn't use it for recommendations.

### Collaborative filtering (SVD)

Ignores the text and learns 50 taste patterns from about 70,000 MovieLens ratings: people with similar taste also liked these movies. It is the first model to beat the most popular movies, at 75.5%. It can't recommend a movie nobody has rated.

### Hybrid

Mixes 80% collaborative and 20% content. It scores about the same as collaborative filtering, but it can also recommend movies nobody has rated. The API uses it for personal picks. With fewer than 1,000 ratings in the database, the API uses the content model only.

### Two-tower neural network

A PyTorch model trained on the MovieLens ratings. One part turns a user's ratings into 64 numbers, the other turns each movie into 64 numbers, and it learns to match users with movies they like. It scores slightly below the hybrid for all users, but better for new users with only 3 likes (54% against 50%).

### Hybrid + two-tower

Mixes the hybrid and the neural network 50/50. This is the best model, and it beat the hybrid on all three random splits tested. The API doesn't use it yet, because PyTorch would make the Docker image much bigger.

## API

| Method | Path | What it does | Login |
|---|---|---|---|
| GET | `/health` | Server status and the active model | |
| GET | `/movies` | Search and list movies | |
| GET | `/movies/{id}` | One movie with its poster | |
| POST | `/movies` | Add a movie | admin |
| PATCH | `/movies/{id}` | Edit a movie | admin |
| DELETE | `/movies/{id}` | Delete a movie | admin |
| GET | `/movies/{id}/recommendations` | Similar movies | |
| POST | `/users` | Sign up (username + password) | |
| POST | `/auth/login` | Log in, get a token | |
| GET | `/users/me` | Who am I | yes |
| GET | `/users/{id}` | View a user | |
| PUT | `/users/{id}/ratings/{movie_id}` | Rate a movie, or change a rating | yes, as that user |
| GET | `/users/{id}/ratings` | A user's ratings | |
| GET | `/users/{id}/for-you` | Personal recommendations | |
| GET | `/search?q=...` | Search movies by description | |
| GET | `/users/{id}/for-you/explained` | Personal picks, each with an AI-written reason | yes, as that user |
| POST | `/chat` | Chat about what to watch (RAG) | yes |

## Logins

```
POST /users        sign up        password stored as a bcrypt hash, never as plain text
POST /auth/login   log in    ──►  token (JWT): "user 7, valid for 60 minutes", signed with JWT_SECRET
then send it       Authorization: Bearer <token>   ──►  401 if missing or expired, 403 if not allowed
```

In `/docs`, click **Authorize** and log in to try the protected endpoints. To make someone an admin: `python -m scripts.make_admin USERNAME`. The imported MovieLens users have no password, so they can't log in.

## Setup

### 1. Get the data and the API key

1. Install the packages: `pip install -r requirements.txt`
2. Download the [TMDB 5000 dataset](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) and put both CSV files in `data/`.
3. Download [MovieLens latest small](https://grouplens.org/datasets/movielens/latest/) and unzip it to `data/ml-latest-small/`.
4. Run every cell in `notebooks/main.ipynb`. This creates `model/movie_list.pkl`.
5. Copy `.env.example` to a new file named `.env`, and put in a free [TMDB API key](https://www.themoviedb.org/settings/api) for posters. For explanations, also add an [OpenAI API key](https://platform.openai.com/api-keys):

   ```
   TMDB_API_KEY=your_key_here
   OPENAI_API_KEY=your_key_here
   ```

### 2. Run it with Docker

```
docker compose up -d --build
```

This starts PostgreSQL, the API and the React app. On its first start, the API fills the empty database by itself. Open http://localhost:3000.

### Or run it without Docker

This uses a local SQLite file, `movies.db`. Install [Node.js](https://nodejs.org) for the web app.

```
python -m scripts.seed_db
python -m scripts.import_movielens
python -m uvicorn api.main:app --reload
```

Then start the web app in a second terminal:

```
cd frontend
npm install
npm run dev
```

### 3. Open it

- Web app: http://localhost:5173 (with Docker: http://localhost:3000)
- API docs: http://localhost:8000/docs

## Web app

React 19 + Vite + Tailwind CSS, in `frontend/`.

| Page | What it does | Endpoint |
|---|---|---|
| Discover | pick a movie, get 10 similar ones | `/movies`, `/movies/{id}/recommendations` |
| Describe | search by description | `/search` |
| For you | personal picks, refreshed after every rating, with "Explain my picks" | `/users/{id}/for-you`, `/users/{id}/for-you/explained` |
| Chat | chat with the movie assistant | `/chat` |
| Log in | log in or sign up | `/auth/login`, `/users` |

When logged in, every movie card has stars to rate it. The app calls `/api/...`. While developing, Vite forwards those calls to FastAPI. In Docker, nginx does. Run `npm test` in `frontend/` for the web app's tests.

## Tests and experiments

```
python -m pytest                    # 134 tests, run on temporary databases
python -m scripts.evaluate          # score every model
python -m scripts.tune              # try different hybrid settings
python -m scripts.benchmark_search  # FAISS vs numpy search speed
python -m scripts.evaluate_search   # score search with movie taglines
```

The embeddings, the two-tower network and the FAISS benchmark need extra packages: `pip install -r requirements-ml.txt`.

`evaluate` and `tune` save their results to MLflow. To see them, run this and open http://localhost:5000:

```
python -m mlflow ui --backend-store-uri sqlite:///mlflow.db
```

## Browser demo

`demo/` is a version that runs fully in the browser, with no Python server. It uses the earlier word-count model, so its picks and scores differ from the API's. See [demo/README.md](demo/README.md) to run or deploy it.

## Project files

| Path | What it is |
|---|---|
| `frontend/` | React web app |
| `api/` | FastAPI backend, database tables and models |
| `scripts/` | Fill the database, score and tune the models, export the demo |
| `tests/` | Automatic tests |
| `notebooks/main.ipynb` | Cleans the TMDB data |
| `demo/` | Browser demo |
| `Dockerfile`, `docker-compose.yml` | Docker setup |
| `data/`, `model/` | Datasets and generated files (not on GitHub) |

## Known limits

- Ratings and personal picks can be viewed by anyone. Only changing them needs a login.
- The collaborative model relearns its patterns only when the server restarts or a movie changes. New ratings still affect a user's own picks right away.
