import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router'
import { expect, test } from 'vitest'
import { App } from './App'

test('the application checks the session before showing any workspace data', () => {
  const markup = renderToStaticMarkup(<MemoryRouter initialEntries={['/projects']}><App /></MemoryRouter>)
  expect(markup).toContain('role="status"')
  expect(markup).toContain('Checking your session…')
  expect(markup).not.toContain('Projects')
})
