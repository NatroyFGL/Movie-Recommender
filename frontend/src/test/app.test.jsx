import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { api, ApiError, setToken } from '../api'
import { AuthProvider } from '../auth'
import StarRating from '../components/StarRating'
import Chat from '../pages/Chat'
import { RatingsProvider } from '../useRatings'

//a fake backend: fetch returns whatever this function says for each path
function fakeBackend(routes) {
  global.fetch = vi.fn(async (url, options = {}) => {
    const path = new URL(url).pathname.replace(/^\/api/, '')
    const reply = routes[`${options.method || 'GET'} ${path}`]
    if (!reply) return new Response(JSON.stringify({ detail: 'Not found' }), { status: 404 })
    const [status, body] = typeof reply === 'function' ? reply(options) : reply
    return new Response(JSON.stringify(body), { status })
  })
}

afterEach(() => vi.restoreAllMocks())

describe('api', () => {
  it('sends the login token when there is one', async () => {
    fakeBackend({ 'GET /users/me': [200, { id: 1, username: 'q' }] })
    setToken('abc')
    await api.me()
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer abc')
  })

  it('turns FastAPI errors into readable messages', async () => {
    fakeBackend({ 'POST /users': [409, { detail: 'Username q is taken' }] })
    await expect(api.signUp('q', 'password123')).rejects.toEqual(new ApiError(409, 'Username q is taken'))
  })

  it('reads validation errors too', async () => {
    fakeBackend({ 'POST /users': [422, { detail: [{ msg: 'String should have at least 8 characters' }] }] })
    await expect(api.signUp('q', 'short')).rejects.toThrow('at least 8 characters')
  })

  it('says so when the API is not running', async () => {
    global.fetch = vi.fn(async () => { throw new TypeError('Failed to fetch') })
    await expect(api.me()).rejects.toThrow('Could not reach the API')
  })
})

describe('StarRating', () => {
  it('reports the clicked number of stars', () => {
    const onRate = vi.fn()
    render(<StarRating value={2} onRate={onRate} />)
    fireEvent.click(screen.getByLabelText('4 stars'))
    expect(onRate).toHaveBeenCalledWith(4)
  })
})

function renderLoggedIn(page) {
  setToken('abc')
  return render(
    <MemoryRouter>
      <AuthProvider><RatingsProvider>{page}</RatingsProvider></AuthProvider>
    </MemoryRouter>,
  )
}

describe('Chat page', () => {
  it('asks you to log in first', () => {
    render(<MemoryRouter><AuthProvider><Chat /></AuthProvider></MemoryRouter>)
    expect(screen.getByText(/to chat with the movie assistant/)).toBeInTheDocument()
  })

  it('sends the conversation and shows the reply with posters', async () => {
    let sent
    fakeBackend({
      'GET /users/me': [200, { id: 1, username: 'quang', is_admin: false }],
      'GET /users/1/ratings': [200, []],
      'POST /chat': (options) => {
        sent = JSON.parse(options.body)
        return [200, { reply: 'Try The Dark Knight.', movies: [{ movie_id: 155, title: 'The Dark Knight', score: 1, poster: 'p.jpg' }] }]
      },
    })
    renderLoggedIn(<Chat />)

    const box = await screen.findByPlaceholderText('Ask for a movie...')
    fireEvent.change(box, { target: { value: 'a dark hero' } })
    fireEvent.click(screen.getByText('Send'))

    expect(await screen.findByText('Try The Dark Knight.')).toBeInTheDocument()
    expect(screen.getByAltText('The Dark Knight')).toBeInTheDocument()
    expect(sent.messages).toEqual([{ role: 'user', content: 'a dark hero' }])
  })

  it('shows API errors in the chat', async () => {
    fakeBackend({
      'GET /users/me': [200, { id: 1, username: 'quang', is_admin: false }],
      'GET /users/1/ratings': [200, []],
      'POST /chat': [503, { detail: 'Chat needs an OPENAI_API_KEY in the .env file.' }],
    })
    renderLoggedIn(<Chat />)
    fireEvent.change(await screen.findByPlaceholderText('Ask for a movie...'), { target: { value: 'hi there' } })
    fireEvent.click(screen.getByText('Send'))
    await waitFor(() => expect(screen.getByText(/OPENAI_API_KEY/)).toBeInTheDocument())
  })
})
