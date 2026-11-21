// Movie Recommender demo page. The maths lives in recommender.js; this file draws the page.
import { decodeVectors, recommend, recommendForUser, topWords } from './recommender.js';

const DEFAULT_MOVIE = 272; // Batman Begins, the example used in the project's tests
const PRESETS = [
  [[1726, 5], [24428, 5], [1771, 4], [4348, 1]], // Iron Man, The Avengers, Captain America, Pride & Prejudice
  [[157336, 5], [286217, 5], [49047, 4], [597, 1]], // Interstellar, The Martian, Gravity, Titanic
  [[862, 5], [12, 5], [14160, 4]], // Toy Story, Finding Nemo, Up
  [[694, 5], [138843, 5], [270303, 4], [862, 1]], // The Shining, The Conjuring, It Follows, Toy Story
];
const SAVED_RATINGS = 'movie-recommender-ratings';

// poster colours by first genre: [background, lettering]
const GENRE_COLORS = {
  Action: ['#e8590c', '#fff8f0'], Adventure: ['#2f7d4a', '#fffbea'], Animation: ['#1c6fd1', '#fff'],
  Comedy: ['#f5c518', '#231a05'], Crime: ['#1f2328', '#f1f1f1'], Documentary: ['#6b7280', '#fff'],
  Drama: ['#5b2a86', '#fbefff'], Family: ['#5fb3f0', '#0b2236'], Fantasy: ['#6d3fd6', '#fff'],
  Foreign: ['#495057', '#fff'], History: ['#9a5b2e', '#fff6ea'], Horror: ['#151515', '#ff5a5a'],
  Music: ['#d6336c', '#fff'], Mystery: ['#2e3d8f', '#e8ecff'], Romance: ['#f28bb0', '#3a0a1c'],
  'Science Fiction': ['#0b7a8c', '#e9ffff'], 'TV Movie': ['#6b7280', '#fff'], Thriller: ['#2b2f33', '#ffd43b'],
  War: ['#59602c', '#fbffe6'], Western: ['#c06a2b', '#fff6ea'],
};
const NO_GENRE = ['#495057', '#fff'];

const $ = (selector) => document.querySelector(selector);
const esc = (text) => String(text).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const number = new Intl.NumberFormat('en');
const percent = (value) => `${(value * 100).toFixed(1)}%`;
const fold = (text) => text.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

const state = { movies: [], byId: new Map(), index: null, selected: null, similar: null, ratings: new Map(), posters: false, overviews: null, evaluation: null };

async function getJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path} answered ${response.status}`);
  return response.json();
}

// real posters come from api/poster.js when the page runs on Vercel with a TMDB key; otherwise we draw title cards
async function postersAvailable() {
  if (location.protocol === 'file:') return false;
  try {
    const response = await fetch(`api/poster?id=${DEFAULT_MOVIE}&format=json`, { signal: AbortSignal.timeout(4000) });
    return response.ok && typeof (await response.json()).url === 'string';
  } catch {
    return false;
  }
}

// ---------- search ----------
function search(query, limit = 8) {
  const q = fold(query);
  if (!q) return [];
  const found = [];
  for (const movie of state.movies) {
    const at = movie.key.indexOf(q);
    if (at < 0) continue;
    const rank = movie.key === q ? -1 : at === 0 ? 0 : movie.key[at - 1] === ' ' ? 1 : 2; // exact, title start, word start, anywhere
    found.push([rank, movie]);
  }
  found.sort((a, b) => a[0] - b[0] || b[1].votes - a[1].votes);
  return found.slice(0, limit).map(([, movie]) => movie);
}

function setupCombo(input, onChoose) {
  const list = document.getElementById(input.getAttribute('aria-controls'));
  let items = [];
  let active = -1;
  const close = () => {
    list.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  };
  const draw = () => {
    const query = input.value.trim();
    if (!query) return close();
    list.innerHTML = items.length
      ? items.map((movie, i) => `<li role="option" id="${list.id}-${i}" data-i="${i}" aria-selected="${i === active}"><span>${esc(movie.title)}</span><small>${movie.year ?? ''}</small></li>`).join('')
      : `<li class="none" role="presentation">No title contains “${esc(query)}”. Try another word.</li>`;
    list.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    if (active >= 0) {
      input.setAttribute('aria-activedescendant', `${list.id}-${active}`);
      document.getElementById(`${list.id}-${active}`).scrollIntoView({ block: 'nearest' });
    } else input.removeAttribute('aria-activedescendant');
  };
  const choose = (i) => {
    const movie = items[i];
    if (!movie) return;
    input.value = '';
    items = [];
    close();
    onChoose(movie);
  };
  input.addEventListener('input', () => {
    items = search(input.value);
    active = items.length ? 0 : -1;
    draw();
  });
  input.addEventListener('focus', () => input.value.trim() && draw());
  input.addEventListener('blur', () => setTimeout(close, 150));
  input.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      if (!items.length) return;
      event.preventDefault();
      active = (active + (event.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
      draw();
    } else if (event.key === 'Enter' && active >= 0 && !list.hidden) {
      event.preventDefault();
      choose(active);
    } else if (event.key === 'Escape' && !list.hidden) {
      event.preventDefault();
      close();
    }
  });
  list.addEventListener('mousedown', (event) => event.preventDefault());
  list.addEventListener('click', (event) => {
    const option = event.target.closest('[role=option]');
    if (option) choose(Number(option.dataset.i));
  });
  input.disabled = false;
}

// ---------- posters and cards ----------
function scramble(n) {
  let h = Math.imul(n, 2654435761) >>> 0;
  h ^= h >>> 15;
  return Math.imul(h, 2246822519) >>> 0;
}

function posterHTML(movie, size) {
  const [paper, ink] = GENRE_COLORS[movie.genres[0]] ?? NO_GENRE;
  const h = scramble(movie.id);
  const x = 15 + (h % 70);
  const y = 18 + ((h >>> 8) % 64);
  const r = 24 + ((h >>> 16) % 24);
  // big letters for short titles, and never so big that the longest word spills out
  const longest = Math.max(4, ...movie.title.split(/\s+/).map((word) => word.length));
  const n = movie.title.length;
  const letters = Math.min(n <= 10 ? 26 : n <= 18 ? 20 : n <= 30 ? 15 : 11.5, 150 / longest);
  const image = state.posters ? `<img src="api/poster?id=${movie.id}&amp;size=${size}" alt="" loading="lazy" decoding="async">` : '';
  return `<span class="poster k${h % 3}" style="--g:${paper};--gi:${ink};--x:${x}%;--y:${y}%;--r:${r}%;--fs:${letters.toFixed(1)}cqw" aria-hidden="true"><span class="pt">${esc(movie.title)}</span><span class="pm">${movie.year ?? ''}${movie.genres[0] ? `<br>${esc(movie.genres[0])}` : ''}</span>${image}</span>`;
}

function cardHTML(movie, score, best, words, label) {
  const width = Math.max(4, (score / best) * 100).toFixed(1);
  return `<li class="rec">
    <button class="pick" type="button" data-id="${movie.id}" aria-label="Show movies like ${esc(movie.title)}">
      <span class="frame">${posterHTML(movie, 'w342')}</span>
      <span class="rtitle">${esc(movie.title)}</span>
      <span class="ryear">${movie.year ?? ''}</span>
    </button>
    <p class="sim"><span class="meter" aria-hidden="true"><i style="width:${width}%"></i></span><span>${score.toFixed(2)} ${label}</span></p>
    ${words.length ? `<p class="why">Matched on ${words.map((word) => `<b>${esc(word)}</b>`).join(', ')}</p>` : ''}
  </li>`;
}

// ---------- similar movies ----------
function select(id, byUser) {
  const movie = state.byId.get(id);
  if (!movie) return;
  state.selected = movie;
  state.similar = recommend(state.index, movie.pos, 5);
  renderPicked();
  renderSimilar();
  renderHow();
  if (!byUser) return;
  try { history.replaceState(null, '', `#movie-${id}`); } catch { /* sandboxed frames may refuse */ }
  const stage = $('#stage');
  if (stage.getBoundingClientRect().top < 0) stage.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}

function renderPicked() {
  const movie = state.selected;
  if (!movie) return;
  const facts = [movie.year, movie.genres.join(', '), movie.votes ? `★ ${movie.rating.toFixed(1)} from ${number.format(movie.votes)} TMDB votes` : '']
    .filter(Boolean).map((fact) => `<span>${esc(fact)}</span>`).join('');
  const plot = state.overviews ? state.overviews[movie.pos] : 'Loading the plot summary…';
  const picked = $('#picked');
  picked.classList.remove('skel');
  picked.innerHTML = `<span class="frame">${posterHTML(movie, 'w500')}</span>
    <div><p class="ptitle">${esc(movie.title)}</p><p class="facts">${facts}</p>${plot ? `<p class="plot">${esc(plot)}</p>` : ''}</div>`;
  $('#recs-title').textContent = `Movies like ${movie.title}`;
}

function renderSimilar() {
  const { results, taste } = state.similar;
  $('#recs').innerHTML = results.length
    ? results.map(({ position, score }) => cardHTML(state.movies[position], score, results[0].score, topWords(state.index, position, taste), 'similarity')).join('')
    : '<li class="none">No other movie shares a word with this one. Try another title.</li>';
}

// ---------- your picks ----------
function loadRatings() {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(SAVED_RATINGS)); } catch { saved = null; }
  setRatings(Array.isArray(saved) ? saved : PRESETS[0], false);
}

function setRatings(pairs, save = true) {
  state.ratings = new Map(pairs
    .map(([id, stars]) => [state.byId.get(id)?.pos, Number(stars)])
    .filter(([position, stars]) => position !== undefined && stars >= 1 && stars <= 5));
  if (save) saveRatings();
}

function saveRatings() {
  try { localStorage.setItem(SAVED_RATINGS, JSON.stringify([...state.ratings].map(([position, stars]) => [state.movies[position].id, stars]))); } catch { /* storage may be off */ }
}

const PULL = { 5: '+2, pulls hard', 4: '+1, pulls', 3: '0, no effect', 2: '−1, pushes', 1: '−2, pushes hard' };

function ratedHTML(movie, stars) {
  const buttons = [1, 2, 3, 4, 5].map((n) => `<button class="star${n <= stars ? ' on' : ''}" type="button" data-rate="${movie.pos}" data-stars="${n}" aria-pressed="${n === stars}" aria-label="${n} star${n > 1 ? 's' : ''}">★</button>`).join('');
  return `<li>
    <span class="frame">${posterHTML(movie, 'w185')}</span>
    <span class="rt">${esc(movie.title)} <small>${movie.year ?? ''}</small></span>
    <button class="remove" type="button" data-remove="${movie.pos}" aria-label="Remove ${esc(movie.title)}">×</button>
    <span class="stars" role="group" aria-label="Your rating for ${esc(movie.title)}">${buttons}<span class="effect">${PULL[stars]}</span></span>
  </li>`;
}

function renderForYou() {
  const rated = [...state.ratings].reverse();
  $('#rated').innerHTML = rated.length
    ? rated.map(([position, stars]) => ratedHTML(state.movies[position], stars)).join('')
    : '<li class="none">Nothing rated yet. Search above, or start from a sample taste.</li>';
  const picks = $('#fy-picks');
  $('#fy-based').textContent = rated.length ? `Based on ${rated.length} rating${rated.length > 1 ? 's' : ''}` : '';
  if (!rated.length) {
    picks.innerHTML = '<li class="none">Your picks show up here as soon as you rate a movie.</li>';
    return;
  }
  const { results, taste } = recommendForUser(state.index, state.ratings, 8);
  const anyLiked = [...state.ratings.values()].some((stars) => stars >= 4);
  picks.innerHTML = results.length
    ? results.map(({ position, score }) => cardHTML(state.movies[position], score, results[0].score, topWords(state.index, position, taste), 'match')).join('')
    : `<li class="none">${anyLiked ? 'Nothing overlaps with these ratings yet. Rate a few more movies.' : 'Only low ratings so far. Give a movie 4 or 5 stars to pull in picks.'}</li>`;
}

// ---------- how it works ----------
function renderHow() {
  const movie = state.selected;
  const top = state.similar.results[0];
  const figure = $('#barcode');
  figure.hidden = !top;
  if (!top) return;
  const other = state.movies[top.position];
  const a = state.index.vectors[movie.pos].columns;
  const b = state.index.vectors[top.position].columns;
  const inA = new Set(a);
  const shared = new Set([...b].filter((column) => inA.has(column)));
  $('#barcode-caption').textContent = `${movie.title} uses ${a.length} of the 5,000 words and ${other.title} uses ${b.length}. They share ${shared.size}, which gives a similarity of ${top.score.toFixed(2)}, the highest of any movie.`;
  $('#strip-a-name').textContent = movie.title;
  $('#strip-b-name').textContent = other.title;
  $('#strip-a-count').textContent = `${a.length} words`;
  $('#strip-b-count').textContent = `${b.length} words, ${shared.size} shared`;
  const words = topWords(state.index, top.position, state.similar.taste, shared.size);
  $('#shared-words').innerHTML = words.map((word) => `<span class="word hit">${esc(word)}</span>`).join('');
  state.strips = { a: movie.pos, b: top.position, shared };
  drawStrips();
}

function drawStrip(svg, position, shared) {
  const width = svg.clientWidth || 600;
  const height = svg.clientHeight || 44;
  const step = width / state.index.wordCount;
  const mark = Math.max(2, step);
  const marks = [...state.index.vectors[position].columns].map((column) => {
    const hit = shared.has(column);
    const x = Math.min(width - mark, column * step).toFixed(1);
    return hit
      ? `<rect class="hit" x="${x}" y="0" width="${(mark + 1).toFixed(1)}" height="${height}" rx="1"/>`
      : `<rect class="tick" x="${x}" y="${height * 0.28}" width="${mark.toFixed(1)}" height="${height * 0.44}" rx="1"/>`;
  }).join('');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.innerHTML = `<rect class="base" x="0" y="${height / 2 - 0.5}" width="${width}" height="1"/>${marks}`;
}

function drawStrips() {
  if (!state.strips) return;
  drawStrip($('#strip-a'), state.strips.a, state.strips.shared);
  drawStrip($('#strip-b'), state.strips.b, state.strips.shared);
}

// ---------- evaluation ----------
function renderEvaluation() {
  const summary = state.evaluation;
  if (!summary) {
    $('#evaluation').hidden = true;
    return;
  }
  for (const element of document.querySelectorAll('[data-eval]')) element.textContent = number.format(summary[element.dataset.eval]);
  const results = [...summary.results].sort((a, b) => b.hit_rate - a.hit_rate);
  const isOurs = (result) => result.model.startsWith('This model');
  $('#bars').innerHTML = results.map((result) => {
    const tip = `Hit rate ${percent(result.hit_rate)}, precision ${result.precision.toFixed(3)}, recall ${result.recall.toFixed(3)}`;
    return `<div class="brow${isOurs(result) ? ' me' : ''}" role="listitem" tabindex="0" data-tip="${esc(tip)}" aria-label="${esc(result.model)}: ${esc(tip)}">
      <span class="blabel">${esc(result.model)}</span>
      <span class="btrack"><span class="bfill" style="width:${(result.hit_rate * 100).toFixed(1)}%"></span></span>
      <span class="bval">${percent(result.hit_rate)}</span>
    </div>`;
  }).join('');
  $('#eval-rows').innerHTML = results.map((result) => `<tr><td>${esc(result.model)}</td><td class="num">${percent(result.hit_rate)}</td><td class="num">${result.precision.toFixed(3)}</td><td class="num">${result.recall.toFixed(3)}</td></tr>`).join('');
  const ours = summary.results.find(isOurs);
  const random = summary.results.find((result) => result.model === 'Random');
  const popular = summary.results.find((result) => result.model === 'Most popular');
  if (ours && random && popular) {
    $('#takeaway').textContent = `Matching words found a liked movie for ${percent(ours.hit_rate)} of users, against ${percent(random.hit_rate)} for random picks and ${percent(popular.hit_rate)} for simply suggesting the most-liked movies. Words find look-alikes, but on this test they don't predict what people go on to rate highly. That is the next step on the roadmap: learning from the ratings themselves (collaborative filtering), then blending both so new users still get word-based picks.`;
  }
}

// ---------- start ----------
function bindEvents() {
  document.addEventListener('click', (event) => {
    const pick = event.target.closest('[data-id]');
    if (pick) select(Number(pick.dataset.id), true);
  });
  $('#for-you').addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (!button) return;
    let focusAfter = null;
    if (button.dataset.rate) {
      const position = Number(button.dataset.rate);
      state.ratings.set(position, Number(button.dataset.stars));
      saveRatings();
      focusAfter = `[data-rate="${position}"][data-stars="${button.dataset.stars}"]`;
    } else if (button.dataset.remove) {
      state.ratings.delete(Number(button.dataset.remove));
      saveRatings();
      focusAfter = '#find-rate';
    } else if (button.dataset.preset) {
      setRatings(PRESETS[Number(button.dataset.preset)]);
    } else if ('clear' in button.dataset) {
      setRatings([]);
      focusAfter = '#find-rate';
    } else return;
    renderForYou();
    if (focusAfter) $(focusAfter)?.focus();
  });
  document.addEventListener('error', (event) => {
    if (event.target instanceof HTMLImageElement && event.target.closest('.poster')) event.target.remove();
  }, true);
  window.addEventListener('hashchange', () => {
    const id = idFromHash();
    if (id && id !== state.selected?.id) select(id, false);
  });
  new ResizeObserver(drawStrips).observe($('#barcode'));
}

function idFromHash() {
  const match = /^#movie-(\d+)$/.exec(location.hash);
  return match && state.byId.has(Number(match[1])) ? Number(match[1]) : null;
}

function showLoadError(error) {
  $('#stage').innerHTML = `<p class="error">The movie data didn't load (${esc(error.message)}). If you opened this file straight from disk, serve the folder instead, for example with <code>python -m http.server</code> inside <code>demo/</code>, then open http://localhost:8000.</p>`;
}

async function start() {
  try {
    const [rows, vectors, vocab, evaluation, posters] = await Promise.all([
      getJSON('data/movies.json'),
      getJSON('data/vectors.json'),
      getJSON('data/vocab.json'),
      getJSON('data/eval.json').catch(() => null),
      postersAvailable(),
    ]);
    state.movies = rows.map(([id, title, year, genres, rating, votes], pos) => ({ id, title, year, genres, rating, votes, pos, key: fold(title) }));
    state.byId = new Map(state.movies.map((movie) => [movie.id, movie]));
    state.index = { vectors: decodeVectors(vectors), vocab, wordCount: vocab.length };
    state.posters = posters;
    state.evaluation = evaluation;
  } catch (error) {
    showLoadError(error);
    return;
  }
  bindEvents();
  setupCombo($('#find-similar'), (movie) => select(movie.id, true));
  setupCombo($('#find-rate'), (movie) => {
    state.ratings.delete(movie.pos); // re-adding moves it to the top
    state.ratings.set(movie.pos, 5);
    saveRatings();
    renderForYou();
  });
  select(idFromHash() ?? DEFAULT_MOVIE, false);
  loadRatings();
  renderForYou();
  renderEvaluation();
  getJSON('data/overviews.json')
    .then((overviews) => { state.overviews = overviews; renderPicked(); })
    .catch(() => { state.overviews = []; renderPicked(); });
}

start();
