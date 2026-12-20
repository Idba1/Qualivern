// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults } from './api'
import { providerUrl } from './Providers'

const session = {
  displayName: 'Test User', userId: 'test-account', expiresAt: '2099-01-01T00:00:00Z',
  canCreateProject: false, governancePolicyIds: [],
}
const fetchMock = vi.fn<typeof fetch>()
const pwd = 'synthetic test input'

function mount(path: string, signedIn = false, enabled = true) {
  fetchMock.mockImplementation(async (url, init) => {
    const response = (data: unknown, status = 200) => Response.json(data, {status})
    switch (url) {
      case '/api/v1/auth/session':
        if (init?.method === 'DELETE') throw new TypeError('Offline')
        return signedIn ? response(session) : response({ code: 'invalid_session' }, 401)
      case '/api/v1/auth/csrf': return response({ csrfToken: 'challenge' })
      case '/api/v1/me/appearance': return response(defaults)
      case '/api/v1/auth/oauth/providers': return response({ google: enabled, github: enabled })
      case '/api/v1/auth/oauth/links': return response({ google: false, github: true })
      case '/api/v1/auth/oauth/google/start':
        return response({ code: 'invalid_credentials' }, 401)
      case '/api/v1/auth/oauth/github/start':
        return response({ authorizationUrl: 'https://example.org/wrong', flowId: 'opaque' })
      default: throw new Error('Unexpected request')
    }
  })
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: [path] })
  render(<RouterProvider router={router}/>)
  return router
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
})

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  fetchMock.mockReset()
  localStorage.clear()
})

const proof = '?state=synthetic&code_challenge=example&code_challenge_method=S256'
const google = 'https://accounts.google.com/o/oauth2/v2/auth'
const github = 'https://github.com/login/oauth/authorize'

test('only the expected HTTPS provider and PKCE authorization URL are accepted', () => {
  expect(providerUrl('google', google+proof)).toBe(google+proof)
  expect(providerUrl('github', github+proof)).toBe(github+proof)
  for (const url of [google+proof, github, github+'?state=only', github+proof+'&client_secret=unexpected',
    github+proof+'#fragment', 'https://github.com.example.org/login/oauth/authorize'+proof]) {
    expect(() => providerUrl('github', url)).toThrow()
  }
})

test('missing configuration keeps both options visible and password login available', async () => {
  mount('/', false, false)
  await screen.findByText(/unavailable until configured/)
  for (const name of ['Continue with Google', 'Continue with GitHub']) {
    expect(screen.getByRole('button', {name}).hasAttribute('disabled')).toBe(true)
  }
  expect(screen.getByRole('button', {name: 'Sign in'}).hasAttribute('disabled')).toBe(false)
})

test('sign-in starts with browser CSRF and no password or bearer, rejects a foreign redirect', async () => {
  const user = userEvent.setup()
  mount('/')
  const control = await screen.findByRole('button', {name: 'Continue with GitHub'})
  await waitFor(() => expect(control.hasAttribute('disabled')).toBe(false))
  await user.click(control)
  await screen.findByText(/could not be processed/)
  const [url, request] = fetchMock.mock.calls.at(-1)!
  expect(url).toBe('/api/v1/auth/oauth/github/start')
  expect(request?.method).toBe('POST')
  expect(JSON.parse(String(request?.body))).toEqual({ channel: 'web', intent: 'login' })
  expect(new Headers(request?.headers).get('X-CSRF-Token')).toBe('challenge')
  expect(new Headers(request?.headers).has('Authorization')).toBe(false)
  expect(localStorage.length).toBe(0)
})

test('the untrusted callback marker cannot create a session', async () => {
  const router = mount('/?oauth=signed_in')
  await screen.findByText(/couldn’t finish authorization/)
  expect(router.state.location.search).toBe('')
  expect(screen.queryByText('Project workspaces')).toBeNull()
  expect(fetchMock.mock.calls.some(([url]) => url === '/api/v1/auth/oauth/links')).toBe(false)
})

test('linking requires a password and an invalid retry cannot log out the current user', async () => {
  const user = userEvent.setup()
  const router = mount('/?oauth=conflict', true)
  await screen.findByText(/identity is already linked/)
  expect(router.state.location.pathname).toBe('/account')
  expect(router.state.location.search).toBe('')
  await screen.findByText('Linked')
  expect(screen.queryByRole('button', {name: 'Link GitHub'})).toBeNull()
  await user.click(await screen.findByRole('button', {name: 'Link Google'}))
  const input = screen.getByLabelText('Current password') as HTMLInputElement
  await user.type(input, pwd)
  await user.click(screen.getByRole('button', {name: 'Continue to Google'}))
  await screen.findByText(/password was not accepted/)
  const [url, request] = fetchMock.mock.calls.at(-1)!
  expect(url).toBe('/api/v1/auth/oauth/google/start')
  expect(JSON.parse(String(request?.body))).toEqual({ channel: 'web', intent: 'link', password: pwd })
  expect(input.value).toBe('')
  expect(localStorage.length).toBe(0)
  expect(screen.queryByRole('heading', {name:'Sign in to Qualivern'})).toBeNull()
})

test('offline logout blocks cookie restoration until server revocation is confirmed', async () => {
  const user = userEvent.setup()
  mount('/account', true)
  await screen.findByText('Linked')
  await user.click(screen.getByRole('button', {name: 'Sign out of workspace'}))
  await screen.findByText(/Server sign-out is still pending/)
  expect(screen.queryByText('Linked')).toBeNull()
  expect(localStorage.getItem('qv:pending-logout')).toBe('pending')
  cleanup()
  fetchMock.mockClear()
  mount('/account', true)
  await screen.findByRole('button', {name:'Finish signing out'})
  expect(fetchMock).not.toHaveBeenCalled()
})
