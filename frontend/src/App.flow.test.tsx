import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import App from './App'

// Mock backend: the same routes and response shapes the FastAPI app returns.
const SSE = [
  'event: tool_start\ndata: {"query":"chicken rice recipe"}\n\n',
  'event: token\ndata: {"text":"Try fried rice."}\n\n',
  'event: tool_end\ndata: {}\n\n',
  'event: recipes\ndata: {"allergy_note":null,"recipes":[{"title":"Fried rice","why_recommended":"Uses rice.","uses":["chicken","rice"],"missing":["soy sauce"],"sources":[{"title":"Kitchen","url":"https://kitchen.example/fried-rice"}],"ingredients":[],"steps":[],"unsourced":false}]}\n\n',
  'event: done\ndata: {}\n\n',
].join('')

const FULL_SSE = [
  'event: recipes\ndata: {"allergy_note":null,"recipes":[{"title":"Fried rice","why_recommended":"Uses rice.","uses":["chicken","rice"],"missing":["soy sauce"],"sources":[{"title":"Kitchen","url":"https://kitchen.example/fried-rice"}],"ingredients":[{"name":"chicken","measure":"200 g"},{"name":"rice","measure":"1 cup"}],"steps":["Cook the rice."],"unsourced":false}]}\n\n',
  'event: done\ndata: {}\n\n',
].join('')

function mockBackend(requests: Array<{ method: string; path: string; body: unknown }>) {
  return vi.fn(async (input: string, init?: RequestInit) => {
    const path = new URL(input, 'http://api.test').pathname
    const method = init?.method ?? 'GET'
    const body = typeof init?.body === 'string' ? JSON.parse(init.body) : init?.body
    requests.push({ method, path, body })

    if (method === 'POST' && path === '/api/v1/sessions') {
      return Response.json({ id: 's1', created_at: '2026-01-01T00:00:00Z' }, { status: 201 })
    }
    if (method === 'POST' && path.endsWith('/ingredients/parse')) {
      return Response.json({
        items: [
          { name: 'chicken', quantity: null, confidence: null, source: 'text' },
          { name: 'rise', quantity: null, confidence: null, source: 'text' },
        ],
      })
    }
    if (method === 'PUT' && path.endsWith('/ingredients')) {
      const saved = body as { items: Array<{ name: string; quantity: string | null }> }
      return Response.json({
        dietary_notes: null,
        allergies: [],
        items: {
          items: saved.items.map((item) => ({
            name: item.name,
            quantity: item.quantity ?? null,
            confidence: null,
            source: 'user_edit',
          })),
        },
      })
    }
    if (method === 'POST' && path.endsWith('/chat')) {
      const asksFullRecipe = String((body as { message: string }).message).startsWith(
        'Give the full recipe',
      )
      return new Response(asksFullRecipe ? FULL_SSE : SSE, {
        headers: { 'Content-Type': 'text/event-stream' },
      })
    }
    return Response.json({ error: { code: 'http_404', message: 'Not Found' } }, { status: 404 })
  })
}

describe('Ingredia flow (mock backend)', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('goes from typed ingredients to sourced recipes', async () => {
    const requests: Array<{ method: string; path: string; body: unknown }> = []
    vi.stubGlobal('fetch', mockBackend(requests))
    const user = userEvent.setup()
    render(<App />)

    await user.type(await screen.findByLabelText('Type ingredients'), 'chicken, rise')
    await user.click(screen.getByRole('button', { name: 'Read ingredients' }))

    // Correct the misread item, then confirm.
    const names = await screen.findAllByLabelText('Name')
    await user.clear(names[1])
    await user.type(names[1], 'rice')
    await user.click(screen.getByRole('button', { name: 'Confirm ingredients' }))

    // Suggestions start on their own once ingredients are confirmed.
    expect(await screen.findByRole('heading', { name: 'Fried rice' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Kitchen' })).toHaveAttribute(
      'href',
      'https://kitchen.example/fried-rice',
    )
    expect(screen.getByText('Try fried rice.')).toBeInTheDocument()

    const confirm = requests.find((r) => r.method === 'PUT')
    expect(confirm?.body).toMatchObject({ items: [{ name: 'chicken' }, { name: 'rice' }] })
  })

  it('chooses a recipe, then saves the amount of an item the user has', async () => {
    const requests: Array<{ method: string; path: string; body: unknown }> = []
    vi.stubGlobal('fetch', mockBackend(requests))
    const user = userEvent.setup()
    render(<App />)

    await user.type(await screen.findByLabelText('Type ingredients'), 'chicken, rise')
    await user.click(screen.getByRole('button', { name: 'Read ingredients' }))
    const names = await screen.findAllByLabelText('Name')
    await user.clear(names[1])
    await user.type(names[1], 'rice')
    await user.click(screen.getByRole('button', { name: 'Confirm ingredients' }))

    await user.click(await screen.findByRole('button', { name: 'Show full recipe' }))

    expect(await screen.findByText('200 g')).toBeInTheDocument()
    expect(screen.queryByLabelText('Amount of rice')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Amount of chicken'), '1 kg')
    await user.click(screen.getByRole('button', { name: 'Save amounts' }))

    await waitFor(() => {
      const puts = requests.filter((r) => r.method === 'PUT')
      expect(puts.at(-1)?.body).toMatchObject({
        items: [
          { name: 'chicken', quantity: '1 kg' },
          { name: 'rice', quantity: null },
        ],
      })
    })
    expect(await screen.findByText(/\(you have 1 kg\)/)).toBeInTheDocument()
  })
})
