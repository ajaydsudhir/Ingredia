import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { IngredientItem, RecipeIngredient } from '../api/types'
import { AmountsOnHand } from './AmountsOnHand'

const recipeIngredients: RecipeIngredient[] = [
  { name: 'Rice', measure: '1 cup' },
  { name: 'eggs', measure: '2' },
  { name: 'soy sauce', measure: '2 tbsp' },
]

const rice: IngredientItem = { name: 'rice', quantity: null, confidence: null, source: 'user_edit' }
const eggs: IngredientItem = { name: 'egg', quantity: null, confidence: null, source: 'user_edit' }

describe('AmountsOnHand', () => {
  it('renders nothing when every matching item already has an amount', () => {
    const { container } = render(
      <AmountsOnHand
        recipeIngredients={recipeIngredients}
        items={[{ ...rice, quantity: '2 cups' }]}
        onSave={vi.fn()}
        onDetectImage={vi.fn()}
      />,
    )
    expect(container).toBeEmptyDOMElement()
  })

  it('does not ask for items the user does not have', () => {
    render(
      <AmountsOnHand
        recipeIngredients={recipeIngredients}
        items={[rice]}
        onSave={vi.fn()}
        onDetectImage={vi.fn()}
      />,
    )
    expect(screen.getByLabelText('Amount of rice')).toBeInTheDocument()
    expect(screen.queryByLabelText('Amount of soy sauce')).not.toBeInTheDocument()
  })

  it('matches plural recipe names to singular item names', () => {
    render(
      <AmountsOnHand
        recipeIngredients={recipeIngredients}
        items={[eggs]}
        onSave={vi.fn()}
        onDetectImage={vi.fn()}
      />,
    )
    expect(screen.getByLabelText('Amount of egg')).toBeInTheDocument()
  })

  it('fills the amount boxes from a photo, then saves what the user reviewed', async () => {
    const user = userEvent.setup()
    const onDetectImage = vi.fn().mockResolvedValue({
      items: [{ name: 'Rice', quantity: '1 kg', confidence: 0.9, source: 'image' }],
    })
    const onSave = vi.fn().mockResolvedValue(undefined)
    render(
      <AmountsOnHand
        recipeIngredients={recipeIngredients}
        items={[rice]}
        onSave={onSave}
        onDetectImage={onDetectImage}
      />,
    )

    const photo = new File(['x'], 'pantry.png', { type: 'image/png' })
    await user.upload(screen.getByLabelText('Or photo that shows the amounts'), photo)
    await user.click(screen.getByRole('button', { name: 'Read amounts from photo' }))

    await waitFor(() => expect(screen.getByLabelText('Amount of rice')).toHaveValue('1 kg'))
    expect(onDetectImage).toHaveBeenCalledWith(photo)

    await user.click(screen.getByRole('button', { name: 'Save amounts' }))
    await waitFor(() =>
      expect(onSave).toHaveBeenCalledWith([{ ...rice, quantity: '1 kg' }]),
    )
  })

  it('shows an error when saving fails', async () => {
    const user = userEvent.setup()
    const onSave = vi.fn().mockRejectedValue(new Error('Could not save.'))
    render(
      <AmountsOnHand
        recipeIngredients={recipeIngredients}
        items={[rice]}
        onSave={onSave}
        onDetectImage={vi.fn()}
      />,
    )
    await user.type(screen.getByLabelText('Amount of rice'), '2 cups')
    await user.click(screen.getByRole('button', { name: 'Save amounts' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Could not save.')
  })
})
