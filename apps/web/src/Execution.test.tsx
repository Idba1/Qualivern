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
  let draft: {profile: string; tag: string} | null = null
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input)
    if (url === '/api/v1/auth/session') return Response.json({ displayName: 'Riley', userId: 'r', expiresAt: '2099-01-01T00:00:00Z',
      canCreateProject: false, governancePolicyIds: [] })
    if (url === '/api/v1/auth/csrf') return Response.json({ csrfToken: 'c' })
    if (url === '/api/v1/me/appearance') return Response.json(defaults)
    if (url === P) return Response.json(project)

    if (url === P + '/execution' && init?.method === 'POST') {
      const payload = JSON.parse(String(init.body))
      created.push(payload)
      if (payload.action === 'save_draft') draft = {profile: payload.profile, tag: '"version-1"'}
      return Response.json({ id: 'j' })
    }
    if (url === P + '/execution') return Response.json({ projectId: project.id,
      draft, profiles: [{ id:'web', label:'Checkout' }, {id:'api', label:'GET /orders/42 · [masked]'}], cases: [{ id:'v1', label:'TC-1' }], jobs: [] })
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


test('saving and restoring a masked profile never queues a request', async () => {
  const created: unknown[] = []
  serve(created)
  const router = createMemoryRouter([{ path: '*', element: <App/> }], { initialEntries: ['/projects/' + project.id + '/execution'] })
  render(<RouterProvider router={router}/>)
  const select = await screen.findByLabelText('Local profile')
  fireEvent.change(select, {target:{value:'api'}})
  fireEvent.click(screen.getByRole('button', {name:'Save API draft'}))
  await screen.findByText('Private draft · GET /orders/42 · [masked]')
  expect(screen.queryByRole('button', {name:'Replace API draft'})).toBeNull()
  expect(screen.queryByRole('button', {name:'Use saved request'})).toBeNull()
  fireEvent.change(screen.getByLabelText('Local profile'), {target:{value:'web'}})
  fireEvent.click(screen.getByRole('button', {name:'Use saved request'}))
  expect((screen.getByLabelText('Local profile') as HTMLSelectElement).value).toBe('api')
  expect(screen.getByRole('button', {name:'Queue run'}).hasAttribute('disabled')).toBe(true)
  expect(created).toEqual([{ action:'save_draft', profile:'api' }])
})
