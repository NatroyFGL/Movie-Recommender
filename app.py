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


#the login token, sent with requests that need a login
def auth_header():
    token = st.session_state.get('token')
    return {'Authorization': f'Bearer {token}'} if token else {}


#log in: username + password -> token. returns an error message, or None if it worked
def log_in(username, password):
    try:
        response = requests.post(f'{API_URL}/auth/login', data={'username': username, 'password': password}, timeout=30)
    except requests.RequestException:
        return f'Could not reach the API at {API_URL}.'
    if response.status_code != 200:
        return 'Wrong username or password.'
    st.session_state.token = response.json()['access_token']
    st.session_state.username = username
    return None


#sign up, then log in straight away
def sign_up(username, password):
    try:
        response = requests.post(f'{API_URL}/users', json={'username': username, 'password': password}, timeout=30)
    except requests.RequestException:
        return f'Could not reach the API at {API_URL}.'
    if response.status_code == 409:
        return 'That username is taken.'
    if response.status_code != 201:
        return 'Username needs 3-30 characters and the password 8-64.'
    return log_in(username, password)


#send a message to the chat endpoint. errors from the API (like a missing OpenAI key) are shown in the chat
def api_chat(messages):
    try:
        response = requests.post(f'{API_URL}/chat', json={'messages': messages, 'k': 5}, headers=auth_header(), timeout=60)
    except requests.RequestException:
        return {'reply': f'Could not reach the API at {API_URL}. Is it running?', 'movies': []}
    if response.status_code == 401:
        st.session_state.pop('token', None)   #the login expired
        return {'reply': 'Your login has expired. Log in again in the sidebar.', 'movies': []}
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

#sidebar: log in or sign up. the token is kept in session_state for this browser tab
with st.sidebar:
    if st.session_state.get('token'):
        st.write(f"Logged in as **{st.session_state.username}**")
        if st.button('Log out'):
            for key in ('token', 'username', 'chat'):
                st.session_state.pop(key, None)
            st.rerun()
    else:
        mode = st.radio('Account', ['Log in', 'Sign up'], horizontal=True)
        with st.form('account'):
            username = st.text_input('Username')
            password = st.text_input('Password', type='password')
            if st.form_submit_button(mode):
                error = log_in(username, password) if mode == 'Log in' else sign_up(username, password)
                if error:
                    st.error(error)
                else:
                    st.rerun()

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

    if not st.session_state.get('token'):
        st.info('Log in or sign up in the sidebar to chat.')
    question = st.chat_input('Ask for a movie, e.g. a funny heist movie', disabled=not st.session_state.get('token'))
    if question:
        st.session_state.chat.append({'role': 'user', 'content': question})
        history = [{'role': m['role'], 'content': m['content']} for m in st.session_state.chat]
        with st.spinner('Thinking...'):
            answer = api_chat(history)
        st.session_state.chat.append({'role': 'assistant', 'content': answer['reply'], 'movies': answer['movies']})
        st.rerun()
