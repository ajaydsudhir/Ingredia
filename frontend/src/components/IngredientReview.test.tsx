import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { IngredientItem } from '../api/types'
import { parseAllergies } from '../lib/allergies'
import { IngredientReview } from './IngredientReview'

const items: IngredientItem[] = [
  { name: 'rise', quantity: null, confidence: 0.9, source: 'image' },
  { name: 'milk', quantity: '1 l', confidence: 0.3, source: 'image' },
]

describe('IngredientReview', () => {
  it('lets the user correct, remove, and add items, then confirms the edited list', async () => {
    const user = userEvent.setup()
    const onConfirm = vi.fn().mockResolvedValue(undefined)
    render(<IngredientReview items={items} onConfirm={onConfirm} />)

    const names = screen.getAllByLabelText('Name')
    await user.clear(names[0])
    await user.type(names[0], 'rice')
    await user.click(screen.getByRole('button', { name: 'Remove milk' }))
    await user.type(screen.getByLabelText('Add an ingredient'), 'Eggs')
    await user.click(screen.getByRole('button', { name: 'Add' }))
    await user.type(screen.getByLabelText('Allergies (comma separated)'), 'Peanut, peanut, Shellfish')
    await user.click(screen.getByRole('button', { name: 'Confirm ingredients' }))

    expect(onConfirm).toHaveBeenCalledWith(
      [
        { name: 'rice', quantity: null },
        { name: 'Eggs', quantity: null },
      ],
      null,
      ['peanut', 'shellfish'],
    )
  })

  it('flags low-confidence detections and shows high confidence as a percentage', () => {
    render(<IngredientReview items={items} onConfirm={vi.fn()} />)
    expect(screen.getByText('90% sure')).toBeInTheDocument()
    expect(screen.getByText('Low confidence, please check')).toBeInTheDocument()
  })

  it('blocks confirming an empty list', async () => {
    const user = userEvent.setup()
    const onConfirm = vi.fn()
    render(<IngredientReview items={[]} onConfirm={onConfirm} />)
    await user.click(screen.getByRole('button', { name: 'Confirm ingredients' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Add at least one ingredient')
    expect(onConfirm).not.toHaveBeenCalled()
  })
})

describe('parseAllergies', () => {
  it('trims, lowercases, and removes duplicates and blanks', () => {
    expect(parseAllergies(' Peanut, , peanut ,Egg')).toEqual(['peanut', 'egg'])
  })
})
