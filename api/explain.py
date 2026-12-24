"""Ask an LLM (OpenAI) to explain each recommendation: "because you liked ...".

    user's liked movies (4-5 stars)  ─┐
    recommended movies               ─┼─► prompt with each movie's plot and tags
                                      ▼
                         OpenAI (OPENAI_MODEL, default gpt-4o-mini)
                                      ▼
                JSON: one short reason per movie + which liked movie it links to
                                      ▼
            keep a reason only if it names a real recommended movie and a real liked movie

The model only sees the movies we send it, and is told to use only those plots, so it explains our
picks instead of inventing new ones. Needs OPENAI_API_KEY in .env. Without it the endpoint says so (503).
"""
import json
import os

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = 'gpt-4o-mini'
MAX_LIKED = 8          #only the user's top liked movies go into the prompt
MAX_TEXT_WORDS = 60    #each movie's plot + tags, cut short to keep the prompt small


class ExplainError(Exception):
    """Something went wrong talking to the LLM. The message is safe to show the user."""


def explanations_available():
    return bool(os.getenv('OPENAI_API_KEY'))


def short_text(tags):
    words = tags.split()
    return ' '.join(words[:MAX_TEXT_WORDS]) + (' ...' if len(words) > MAX_TEXT_WORDS else '')


#the answer must be JSON in exactly this shape
ANSWER_SHAPE = {
    'type': 'object',
    'properties': {
        'explanations': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'movie_id': {'type': 'integer'},
                    'because_you_liked': {'type': 'integer'},
                    'reason': {'type': 'string'},
                },
                'required': ['movie_id', 'because_you_liked', 'reason'],
                'additionalProperties': False,
            },
        },
    },
    'required': ['explanations'],
    'additionalProperties': False,
}

INSTRUCTIONS = (
    'You explain movie recommendations to a user. For each recommended movie, pick the one liked movie '
    'it is most connected to and write one short, friendly sentence (under 30 words) saying why the user '
    'may enjoy it. Use only the plots and tags given here, never outside knowledge, and do not invent '
    'plot details. Return every recommended movie exactly once, using the given movie ids.'
)


#liked and recommended: lists of Movie rows. returns the messages we send to the LLM
def build_messages(liked, recommended):
    def describe(movie):
        return {'movie_id': movie.movie_id, 'title': movie.title, 'plot_and_tags': short_text(movie.tags)}

    facts = {
        'movies_the_user_liked': [describe(movie) for movie in liked[:MAX_LIKED]],
        'recommended_movies': [describe(movie) for movie in recommended],
    }
    return [
        {'role': 'system', 'content': INSTRUCTIONS},
        {'role': 'user', 'content': json.dumps(facts, ensure_ascii=False)},
    ]


def make_client():
    from openai import OpenAI
    return OpenAI(timeout=30)


#returns {movie_id: {'reason': ..., 'because_you_liked': movie_id}} for the recommended movies
def explain(liked, recommended, client=None):
    if not liked or not recommended:
        return {}
    if client is None:
        if not explanations_available():
            raise ExplainError('Explanations need an OPENAI_API_KEY in the .env file.')
        client = make_client()

    import openai
    try:
        response = client.chat.completions.create(
            model=os.getenv('OPENAI_MODEL', DEFAULT_MODEL),
            messages=build_messages(liked, recommended),
            response_format={'type': 'json_schema', 'json_schema': {'name': 'explanations', 'strict': True, 'schema': ANSWER_SHAPE}},
            temperature=0.3,
        )
        answer = json.loads(response.choices[0].message.content)
    except openai.AuthenticationError:
        raise ExplainError('OpenAI rejected the API key. Check OPENAI_API_KEY in .env.')
    except openai.OpenAIError as error:
        raise ExplainError(f'OpenAI request failed: {type(error).__name__}')
    except (json.JSONDecodeError, TypeError, IndexError):
        raise ExplainError('OpenAI sent an answer we could not read.')

    #keep only reasons about our movies, linked to a movie the user really liked
    recommended_ids = {movie.movie_id for movie in recommended}
    liked_ids = {movie.movie_id for movie in liked[:MAX_LIKED]}
    reasons = {}
    for item in answer.get('explanations', []):
        if item['movie_id'] in recommended_ids and item['because_you_liked'] in liked_ids and item['reason'].strip():
            reasons[item['movie_id']] = {'reason': item['reason'].strip(), 'because_you_liked': item['because_you_liked']}
    return reasons
