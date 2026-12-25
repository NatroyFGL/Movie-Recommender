"""Chat about movies: retrieval (our search) + generation (OpenAI) = RAG.

    conversation so far
          |
          v
    1. RETRIEVE  the recent user messages go into search.py (meaning + words) -> 15 candidate movies
          |
          v
    2. GENERATE  OpenAI gets the conversation + ONLY those 15 movies and their plots
          |
          v
    JSON: a short reply + the ids of the movies it suggests
          |
          v
    3. CHECK     keep only ids that were in the 15 candidates, at most k

The model can only suggest movies we found, so it can't invent titles that aren't in our database.
Needs OPENAI_API_KEY in .env (the same key as the explanations).
"""
import json
import os

from api.explain import DEFAULT_MODEL, ExplainError, explanations_available, make_client, short_text

CANDIDATES = 15
RECENT_USER_MESSAGES = 3   #"something funnier" only makes sense with the messages before it
MAX_HISTORY = 10           #messages sent to the model

ANSWER_SHAPE = {
    'type': 'object',
    'properties': {
        'reply': {'type': 'string'},
        'movie_ids': {'type': 'array', 'items': {'type': 'integer'}},
    },
    'required': ['reply', 'movie_ids'],
    'additionalProperties': False,
}

INSTRUCTIONS = (
    'You are a friendly movie assistant. Recommend movies only from the candidate list you are given, '
    'using only their plots and tags, never outside knowledge. Pick the best matches for what the user '
    'wants (at most {k}), put their ids in movie_ids, and write a short reply (2-4 sentences) that '
    'mentions them by title. If none of the candidates fit, say so and return an empty movie_ids list.'
)


def chat_available():
    return explanations_available()


#what we search for: the last few things the user said, joined together
def retrieval_query(messages):
    said = [message['content'] for message in messages if message['role'] == 'user']
    return ' '.join(said[-RECENT_USER_MESSAGES:])


def build_messages(messages, candidates, k):
    facts = [{'movie_id': movie.movie_id, 'title': movie.title, 'plot_and_tags': short_text(movie.tags)} for movie in candidates]
    return [
        {'role': 'system', 'content': INSTRUCTIONS.format(k=k)},
        {'role': 'system', 'content': 'Candidate movies: ' + json.dumps(facts, ensure_ascii=False)},
        *[{'role': message['role'], 'content': message['content']} for message in messages[-MAX_HISTORY:]],
    ]


#messages: [{'role': 'user' or 'assistant', 'content': ...}]. candidates: Movie rows from search
#returns {'reply': ..., 'movie_ids': [...]}
def chat(messages, candidates, k=5, client=None):
    if not candidates:
        return {'reply': "I couldn't find any movies matching that. Try describing it another way.", 'movie_ids': []}
    if client is None:
        if not chat_available():
            raise ExplainError('Chat needs an OPENAI_API_KEY in the .env file.')
        client = make_client()

    import openai
    try:
        response = client.chat.completions.create(
            model=os.getenv('OPENAI_MODEL', DEFAULT_MODEL),
            messages=build_messages(messages, candidates, k),
            response_format={'type': 'json_schema', 'json_schema': {'name': 'chat_answer', 'strict': True, 'schema': ANSWER_SHAPE}},
            temperature=0.5,
        )
        answer = json.loads(response.choices[0].message.content)
    except openai.AuthenticationError:
        raise ExplainError('OpenAI rejected the API key. Check OPENAI_API_KEY in .env.')
    except openai.OpenAIError as error:
        raise ExplainError(f'OpenAI request failed: {type(error).__name__}')
    except (json.JSONDecodeError, TypeError, IndexError):
        raise ExplainError('OpenAI sent an answer we could not read.')

    #only movies we actually found, each once, at most k
    allowed = {movie.movie_id for movie in candidates}
    movie_ids = []
    for movie_id in answer.get('movie_ids', []):
        if movie_id in allowed and movie_id not in movie_ids:
            movie_ids.append(movie_id)
    return {'reply': str(answer.get('reply', '')).strip(), 'movie_ids': movie_ids[:k]}
