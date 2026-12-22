// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { App } from './App'
import { defaults, independentPolicy } from './api'

const project = { id: '44444444-4444-4444-8444-444444444444', name: 'Checkout', description: null,
  governancePolicyId: independentPolicy, roles: ['member'], version: 1 }
const P = '/api/v1/projects/' + project.id
const fetchMock = vi.fn<typeof fetch>()
beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
  vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
})
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  fetchMock.mockReset()
})

function serve(created: unknown[]) {
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    if (url === '/api/v1/auth/session') return Response.json({ displayName: 'Riley', userId: 'r', expiresAt: '2099-01-01T00:00:00Z',
      canCreateProject: false, governancePolicyIds: [] })
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'c' })
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === P) return Response.json(project)

    if (url === P + '/execution' && init?.method === 'POST') {
      created.push(JSON.parse(String(init.body)))
      return Response.json({ id: 'j' })
    }
    if (url === P + '/execution') return Response.json({ projectId: project.id,
      profiles: [{ id:'web', label:'Checkout' }], cases: [{ id:'v1', label:'TC-1' }], jobs: [] })
    throw new Error('Unexpected request')
  })
}

test('execution submits only the selected profile and revision', async () => {
  const created: unknown[] = []
  serve(created)
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: ['/projects/' + project.id + '/execution'] })
  render(<RouterProvider router={router}/>)
  const button = await screen.findByRole('button', { name: 'Queue run' })
  expect(button.hasAttribute('disabled')).toBe(true)
  fireEvent.change(screen.getByLabelText('Local profile'), {target:{value:'web'}})
  fireEvent.change(screen.getByLabelText('Approved case'), {target:{value:'v1'}})
  fireEvent.click(button)
  await vi.waitFor(() => expect(created).toEqual([{action:'queue', profile:'web', caseVersionId:'v1'}]))
})
