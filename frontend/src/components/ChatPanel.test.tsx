import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { ChatHandlers } from '../api/client'
import { ChatPanel } from './ChatPanel'

vi.mock('../api/client', () => ({
  streamChat: vi.fn(),
}))

const { streamChat } = await import('../api/client')

const recipes = {
  allergy_note: null,
  recipes: [
    {
      title: 'Fried rice',
      why_recommended: 'Uses rice and egg.',
      uses: ['rice', 'egg'],
      missing: ['soy sauce'],
      sources: [{ title: 'Good Recipes', url: 'https://example.com/fried-rice' }],
      steps: [],
      unsourced: false,
    },
    {
      title: 'Mystery bowl',
      why_recommended: 'Uses rice.',
      uses: ['rice'],
      missing: [],
      sources: [{ title: 'Bad link', url: 'javascript:alert(1)' }],
      steps: ['Boil rice'],
      unsourced: true,
    },
  ],
}

describe('ChatPanel', () => {
  it('streams text, shows search status, and renders recipes with safe source links', async () => {
    vi.mocked(streamChat).mockImplementation(async (_id, _msg, handlers: ChatHandlers) => {
      handlers.onToolStart?.('rice recipes')
      handlers.onToken?.('Here are ')
      handlers.onToken?.('two ideas.')
      handlers.onToolEnd?.()
      handlers.onRecipes?.(recipes)
    })
    const user = userEvent.setup()
    render(<ChatPanel sessionId="s1" />)

    await user.click(screen.getByRole('button', { name: 'Ask' }))

    expect(await screen.findByText('Here are two ideas.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Fried rice' })).toBeInTheDocument()
    const link = screen.getByRole('link', { name: 'Good Recipes' })
    expect(link).toHaveAttribute('href', 'https://example.com/fried-rice')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(screen.queryByRole('link', { name: 'Bad link' })).not.toBeInTheDocument()
    expect(screen.getByText('No verified source for this recipe')).toBeInTheDocument()
    expect(screen.getByText('Boil rice')).toBeInTheDocument()
  })

  it('shows the error event message', async () => {
    vi.mocked(streamChat).mockImplementation(async (_id, _msg, handlers: ChatHandlers) => {
      handlers.onError?.('Could not produce recipes.')
    })
    const user = userEvent.setup()
    render(<ChatPanel sessionId="s1" />)
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not produce recipes.')
  })

  it('retries the same question after an error', async () => {
    vi.mocked(streamChat)
      .mockImplementationOnce(async (_id, _msg, handlers: ChatHandlers) => {
        handlers.onError?.('Recipe agent failed. Please try again.')
      })
      .mockImplementationOnce(async (_id, _msg, handlers: ChatHandlers) => {
        handlers.onRecipes?.({ allergy_note: null, recipes: [recipes.recipes[0]] })
      })
    const user = userEvent.setup()
    render(<ChatPanel sessionId="s1" />)

    await user.click(screen.getByRole('button', { name: 'Ask' }))
    await user.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('heading', { name: 'Fried rice' })).toBeInTheDocument()
    expect(vi.mocked(streamChat).mock.calls[1][1]).toBe('What can I cook?')
  })
})
