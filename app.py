import os
import requests
import streamlit as st

API_URL = os.getenv('API_URL', 'http://localhost:8000')

def api_get(path, params=None):
    try:
        response = requests.get(f'{API_URL}{path}', params=params, timeout=30)
        response.raise_for_status()
        return response.json()
    except requests.RequestException:
        st.error(f'Could not reach the API at {API_URL}. Is it running?')
        st.stop()


#send a message to the chat endpoint. errors from the API (like a missing OpenAI key) are shown in the chat
def api_chat(messages):
    try:
        response = requests.post(f'{API_URL}/chat', json={'messages': messages, 'k': 5}, timeout=60)
    except requests.RequestException:
        return {'reply': f'Could not reach the API at {API_URL}. Is it running?', 'movies': []}
    if response.status_code != 200:
        return {'reply': response.json().get('detail', 'Something went wrong.'), 'movies': []}
    return response.json()


#5 posters in a row
def show_movies(movies):
    columns = st.columns(5)
    for column, movie in zip(columns, movies):
        with column:
            st.text(movie['title'])
            st.image(movie['poster'])


st.header('Movie Recommender System')
similar_tab, describe_tab, chat_tab = st.tabs(['Similar movies', 'Describe a movie', 'Chat'])

#pick a movie -> 5 similar movies
with similar_tab:
    search = st.text_input('Search for a movie', placeholder='e.g. batman')
    movies = api_get('/movies', {'search': search, 'limit': 50})['results']

    if not movies:
        st.warning('No movies found. Try another search.')
    else:
        selected = st.selectbox(
            'Pick a movie',
            movies,
            format_func=lambda movie: movie['title'],
        )
        if st.button('Show Recommendation'):
            with st.spinner('Finding similar movies...'):
                result = api_get(f"/movies/{selected['movie_id']}/recommendations", {'k': 5})
            show_movies(result['recommendations'])

#describe what you want to watch -> 5 matching movies
with describe_tab:
    description = st.text_input('What do you feel like watching?', placeholder='e.g. robots taking over the world')
    if st.button('Search') and len(description.strip()) >= 2:
        with st.spinner('Searching...'):
            result = api_get('/search', {'q': description, 'k': 5})
        if result['results']:
            show_movies(result['results'])
        else:
            st.warning('No matching movies. Try describing it another way.')

#chat: the conversation is kept in session_state, so it survives Streamlit's reruns
with chat_tab:
    if 'chat' not in st.session_state:
        st.session_state.chat = []   #[{'role', 'content', 'movies'}]

    for message in st.session_state.chat:
        with st.chat_message(message['role']):
            st.write(message['content'])
            if message.get('movies'):
                show_movies(message['movies'])

    question = st.chat_input('Ask for a movie, e.g. a funny heist movie')
    if question:
        st.session_state.chat.append({'role': 'user', 'content': question})
        history = [{'role': m['role'], 'content': m['content']} for m in st.session_state.chat]
        with st.spinner('Thinking...'):
            answer = api_chat(history)
        st.session_state.chat.append({'role': 'assistant', 'content': answer['reply'], 'movies': answer['movies']})
        st.rerun()
