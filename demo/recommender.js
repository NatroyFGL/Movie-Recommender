// The same maths as api/recommender.py, run in the browser.
// Every movie is a sparse vector of word counts scaled to length 1 (sklearn's normalize),
// so the dot product of two movies is their cosine similarity.

// vectors.json stores each movie as "gap*count" tokens (see scripts/export_demo.py)
export function decodeVectors(rows) {
  return rows.map((row) => {
    const columns = [];
    const counts = [];
    let column = 0;
    let sumOfSquares = 0;
    for (const token of row ? row.split(',') : []) {
      const [gap, count = '1'] = token.split('*');
      column += Number(gap);
      columns.push(column);
      counts.push(Number(count));
      sumOfSquares += Number(count) * Number(count);
    }
    const length = Math.sqrt(sumOfSquares) || 1;
    return {
      columns: Int32Array.from(columns),
      values: Float64Array.from(counts, (count) => count / length),
    };
  });
}

// weights: [[position, weight], ...]. Returns one match score per movie, vectors · (vectorsᵀ · weights)
export function matchScores(index, weights) {
  const taste = new Float64Array(index.wordCount);
  const ordered = [...weights].sort((a, b) => a[0] - b[0]);
  for (const [position, weight] of ordered) {
    const { columns, values } = index.vectors[position];
    for (let j = 0; j < columns.length; j++) taste[columns[j]] += values[j] * weight;
  }
  const scores = new Float64Array(index.vectors.length);
  index.vectors.forEach(({ columns, values }, position) => {
    let score = 0;
    for (let j = 0; j < columns.length; j++) score += values[j] * taste[columns[j]];
    scores[position] = score;
  });
  return { scores, taste };
}

// best k movies, skipping the ones in exclude and anything with no match at all.
// ties keep database order, like np.argsort(kind='stable')
export function topK(scores, exclude, k) {
  const masked = Float64Array.from(scores);
  for (const position of exclude) masked[position] = -Infinity;
  const order = Array.from(masked.keys()).sort((a, b) => masked[b] - masked[a] || a - b);
  const results = [];
  for (const position of order.slice(0, k)) {
    if (!(masked[position] > 0)) break;
    results.push({ position, score: masked[position] });
  }
  return results;
}

// movies similar to one movie
export function recommend(index, position, k) {
  const { scores, taste } = matchScores(index, [[position, 1]]);
  return { results: topK(scores, [position], k), taste };
}

// personal picks: 4-5 stars pull, 1-2 stars push, 3 stars is neutral
export function recommendForUser(index, starsByPosition, k) {
  const weights = [...starsByPosition].map(([position, stars]) => [position, stars - 3]);
  const { scores, taste } = matchScores(index, weights);
  return { results: topK(scores, [...starsByPosition.keys()], k), taste };
}

// the words that add the most to one movie's score, for the "why" line under each pick
export function topWords(index, position, taste, n = 4) {
  const { columns, values } = index.vectors[position];
  const parts = [];
  for (let j = 0; j < columns.length; j++) {
    const part = values[j] * taste[columns[j]];
    if (part > 0) parts.push([part, index.vocab[columns[j]]]);
  }
  return parts.sort((a, b) => b[0] - a[0]).slice(0, n).map(([, word]) => word);
}
