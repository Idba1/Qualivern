import { renderToStaticMarkup } from 'react-dom/server'
import { expect, test } from 'vitest'
import { App } from './App'

test('the empty application shell can render without a running API', () => {
  expect(renderToStaticMarkup(<App />)).toBe('<main></main>')
})
