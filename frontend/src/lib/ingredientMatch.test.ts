import { describe, expect, it } from 'vitest'
import { normalizeIngredient, sameIngredient } from './ingredientMatch'

describe('sameIngredient', () => {
  it('ignores case, spacing and simple plurals', () => {
    expect(sameIngredient(' Eggs ', 'egg')).toBe(true)
    expect(sameIngredient('Tomatoes', 'tomato')).toBe(true)
    expect(sameIngredient('chicken  thighs', 'Chicken thigh')).toBe(true)
  })

  it('keeps different ingredients apart', () => {
    expect(sameIngredient('rice', 'rice noodles')).toBe(false)
    expect(sameIngredient('egg', 'eggplant')).toBe(false)
    expect(sameIngredient('glass', 'glas')).toBe(false)
  })

  it('never matches blank names', () => {
    expect(sameIngredient('  ', '')).toBe(false)
  })
})

describe('normalizeIngredient', () => {
  it('reduces words to a simple singular form', () => {
    expect(normalizeIngredient('Cherries')).toBe('cherry')
    expect(normalizeIngredient('Radishes')).toBe('radish')
    expect(normalizeIngredient('rice')).toBe('rice')
  })
})
