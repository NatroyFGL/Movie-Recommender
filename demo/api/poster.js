// Vercel serverless function: GET /api/poster?id=<TMDB movie id>[&size=w185|w342|w500][&format=json]
// Looks the poster up on TMDB with the TMDB_API_KEY environment variable (set in the Vercel
// project settings, so the key never reaches the browser) and redirects to the image.
// Same idea as api/posters.py: remember each answer, and say clearly when there is no poster.
const SIZES = new Set(['w185', 'w342', 'w500']);
const posterPaths = new Map(); // movie id -> poster path or null, kept while the function stays warm

async function findPosterPath(movieId, apiKey) {
  if (posterPaths.has(movieId)) return posterPaths.get(movieId);
  const response = await fetch(`https://api.themoviedb.org/3/movie/${movieId}?api_key=${encodeURIComponent(apiKey)}`);
  if (response.status === 404) {
    posterPaths.set(movieId, null);
    return null;
  }
  if (!response.ok) throw new Error(`TMDB answered ${response.status}`);
  const path = (await response.json()).poster_path || null;
  posterPaths.set(movieId, path);
  return path;
}

function sendJSON(res, status, body, cacheSeconds = 0) {
  res.statusCode = status;
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  res.setHeader('Cache-Control', cacheSeconds ? `public, max-age=${cacheSeconds}, s-maxage=${cacheSeconds}` : 'no-store');
  res.end(JSON.stringify(body));
}

module.exports = async function handler(req, res) {
  const params = new URL(req.url, 'http://localhost').searchParams;
  const movieId = Number(params.get('id'));
  const size = SIZES.has(params.get('size')) ? params.get('size') : 'w342';
  if (!Number.isInteger(movieId) || movieId <= 0) return sendJSON(res, 400, { error: 'id must be a positive whole number' });

  const apiKey = process.env.TMDB_API_KEY;
  if (!apiKey) {
    // the page asks with format=json first; a calm "no posters" answer keeps the browser console clean
    const body = { url: null, error: 'TMDB_API_KEY is not set on the server' };
    return params.get('format') === 'json' ? sendJSON(res, 200, body) : sendJSON(res, 503, body);
  }

  let path;
  try {
    path = await findPosterPath(movieId, apiKey);
  } catch {
    return sendJSON(res, 502, { error: 'Could not reach TMDB' });
  }
  if (!path) return sendJSON(res, 404, { error: `No poster for movie ${movieId}` }, 86400);

  const url = `https://image.tmdb.org/t/p/${size}${path}`;
  if (params.get('format') === 'json') return sendJSON(res, 200, { url }, 604800);
  res.statusCode = 302;
  res.setHeader('Location', url);
  res.setHeader('Cache-Control', 'public, max-age=604800, s-maxage=604800');
  res.end();
};
