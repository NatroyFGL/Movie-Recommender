# Live demo

This folder is a web page that runs the recommender in the browser, so it can be hosted for free without a Python server. It uses the same index as `api/recommender.py`: `scripts/export_demo.py` writes it to `demo/data/`, and the page's rankings match the API's for all 4,800 movies.

What it shows:

- Similar movies: search or pick an example, get the 5 closest movies with their similarity and the words they matched on.
- Your picks: rate movies with stars and get personal picks (4-5 stars pull, 1-2 stars push), like `GET /users/{id}/for-you`.
- How it works, with a "word barcode" of two movies, and the evaluation results from `scripts/evaluate.py`.

## Deploy on Vercel

1. Push the project to GitHub (this folder included).
2. On vercel.com choose **Add New > Project** and import `Movie-Recommender`.
3. Next to **Root Directory**, click **Edit** and choose `demo`. Leave the framework preset as **Other** with no build command.
4. Under **Environment Variables**, add `TMDB_API_KEY` with your TMDB key. This turns on real posters through `api/poster.js`. Without it the page still works and draws title cards instead.
5. Click **Deploy**. Every push to `main` redeploys.

From a terminal instead: `cd demo`, then `npx vercel` (log in and accept the defaults), `npx vercel env add TMDB_API_KEY production`, and `npx vercel --prod`.

## Run it on your computer

```
cd demo
python -m http.server 8000
```

Then open http://localhost:8000. Posters need the Vercel function, so locally you will see title cards.

## Rebuild the data after changing the model

From the project folder, with the database seeded:

```
python -m scripts.export_demo
```

## Files

- `index.html`: the page and its styles
- `app.js`: search, cards, star ratings, the barcode and the evaluation chart
- `recommender.js`: the maths from `api/recommender.py`, in JavaScript
- `api/poster.js`: Vercel function that looks up a poster on TMDB with your key and redirects to the image, so the key never reaches the browser
- `data/`: movies, word counts, vocabulary and evaluation scores exported from the database
