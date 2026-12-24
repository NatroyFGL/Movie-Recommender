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


#5 posters in a row
def show_movies(movies):
    columns = st.columns(5)
    for column, movie in zip(columns, movies):
        with column:
            st.text(movie['title'])
            st.image(movie['poster'])


st.header('Movie Recommender System')
similar_tab, describe_tab = st.tabs(['Similar movies', 'Describe a movie'])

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
