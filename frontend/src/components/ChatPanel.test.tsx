import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import type { ChatHandlers } from '../api/client'
import type { IngredientItem, RecipeSuggestions } from '../api/types'
import { ChatPanel } from './ChatPanel'

vi.mock('../api/client', () => ({
  streamChat: vi.fn(),
}))

const { streamChat } = await import('../api/client')

const items: IngredientItem[] = [
  { name: 'rice', quantity: null, confidence: null, source: 'user_edit' },
  { name: 'egg', quantity: '3', confidence: null, source: 'user_edit' },
]

const recipes: RecipeSuggestions = {
  allergy_note: null,
  recipes: [
    {
      title: 'Fried rice',
      why_recommended: 'Uses rice and egg.',
      uses: ['rice', 'egg'],
      missing: ['soy sauce'],
      sources: [{ title: 'Good Recipes', url: 'https://example.com/fried-rice' }],
      ingredients: [],
      steps: [],
      unsourced: false,
    },
    {
      title: 'Mystery bowl',
      why_recommended: 'Uses rice.',
      uses: ['rice'],
      missing: [],
      sources: [{ title: 'Bad link', url: 'javascript:alert(1)' }],
      ingredients: [],
      steps: [],
      unsourced: true,
    },
  ],
}

const fullRecipe: RecipeSuggestions = {
  allergy_note: null,
  recipes: [
    {
      title: 'Fried rice',
      why_recommended: 'Uses rice and egg.',
      uses: ['rice', 'egg'],
      missing: ['soy sauce'],
      sources: [{ title: 'Good Recipes', url: 'https://example.com/fried-rice' }],
      ingredients: [
        { name: 'rice', measure: '1 cup' },
        { name: 'egg', measure: '2' },
        { name: 'soy sauce', measure: '2 tbsp' },
      ],
      steps: ['Cook the rice.', 'Fry it with egg.'],
      unsourced: false,
    },
  ],
}

function setup(overrides: Partial<React.ComponentProps<typeof ChatPanel>> = {}) {
  const props = {
    sessionId: 's1',
    items,
    onSaveAmounts: vi.fn().mockResolvedValue(undefined),
    onDetectImage: vi.fn(),
    ...overrides,
  }
  render(<ChatPanel {...props} />)
  return props
}

describe('ChatPanel', () => {
  beforeEach(() => {
    vi.mocked(streamChat).mockReset()
  })

  it('suggests recipes automatically, once, when it opens', async () => {
    vi.mocked(streamChat).mockImplementation(async (_id, _msg, handlers: ChatHandlers) => {
      handlers.onRecipes?.(recipes)
    })
    setup()

    expect(await screen.findByRole('heading', { name: 'Fried rice' })).toBeInTheDocument()
    expect(streamChat).toHaveBeenCalledTimes(1)
    expect(vi.mocked(streamChat).mock.calls[0][1]).toBe('What can I cook?')
  })

  it('streams text, shows search status, and renders recipes with safe source links', async () => {
    vi.mocked(streamChat).mockImplementation(async (_id, _msg, handlers: ChatHandlers) => {
      handlers.onToolStart?.('rice recipes')
      handlers.onToken?.('Here are ')
      handlers.onToken?.('two ideas.')
      handlers.onToolEnd?.()
      handlers.onRecipes?.(recipes)
    })
    setup()

    expect(await screen.findByText('Here are two ideas.')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Fried rice' })).toBeInTheDocument()
    const link = screen.getByRole('link', { name: 'Good Recipes' })
    expect(link).toHaveAttribute('href', 'https://example.com/fried-rice')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(screen.queryByRole('link', { name: 'Bad link' })).not.toBeInTheDocument()
    expect(screen.getByText('No verified source for this recipe')).toBeInTheDocument()
  })

  it('asks for the full recipe when a suggestion is chosen', async () => {
    const user = userEvent.setup()
    vi.mocked(streamChat)
      .mockImplementationOnce(async (_id, _msg, handlers: ChatHandlers) => {
        handlers.onRecipes?.(recipes)
      })
      .mockImplementationOnce(async (_id, _msg, handlers: ChatHandlers) => {
        handlers.onRecipes?.(fullRecipe)
      })
    setup()

    const [firstChoice] = await screen.findAllByRole('button', { name: 'Show full recipe' })
    await user.click(firstChoice)

    expect(await screen.findByText('1 cup')).toBeInTheDocument()
    expect(screen.getByText('Cook the rice.')).toBeInTheDocument()
    expect(vi.mocked(streamChat).mock.calls[1][1]).toContain('Give the full recipe for "Fried rice"')
  })

  it('shows the error event message', async () => {
    vi.mocked(streamChat).mockImplementation(async (_id, _msg, handlers: ChatHandlers) => {
      handlers.onError?.('Could not produce recipes.')
    })
    setup()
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
    setup()

    await user.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(await screen.findByRole('heading', { name: 'Fried rice' })).toBeInTheDocument()
    expect(vi.mocked(streamChat).mock.calls[1][1]).toBe('What can I cook?')
  })

  it('asks only for the amount of a recipe item the user has but gave no amount for', async () => {
    const user = userEvent.setup()
    vi.mocked(streamChat).mockImplementation(async (_id, _msg, handlers: ChatHandlers) => {
      handlers.onRecipes?.(fullRecipe)
    })
    const { onSaveAmounts } = setup()

    expect(await screen.findByLabelText('Amount of rice')).toBeInTheDocument()
    expect(screen.queryByLabelText('Amount of egg')).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Amount of soy sauce')).not.toBeInTheDocument()

    await user.type(screen.getByLabelText('Amount of rice'), '2 cups')
    await user.click(screen.getByRole('button', { name: 'Save amounts' }))

    await waitFor(() =>
      expect(onSaveAmounts).toHaveBeenCalledWith([
        { ...items[0], quantity: '2 cups' },
        items[1],
      ]),
    )
  })
})
