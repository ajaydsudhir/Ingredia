import { useState, type FormEvent } from 'react'
import type { IngredientInput, IngredientItem } from '../api/types'
import { parseAllergies } from '../lib/allergies'

const LOW_CONFIDENCE = 0.6

interface Row {
  key: number
  name: string
  quantity: string
  confidence: number | null
}

export interface IngredientReviewProps {
  items: IngredientItem[]
  onConfirm: (items: IngredientInput[], dietaryNotes: string | null, allergies: string[]) => Promise<void>
}

export function IngredientReview({ items, onConfirm }: IngredientReviewProps) {
  const [nextKey, setNextKey] = useState(items.length)
  const [rows, setRows] = useState<Row[]>(() =>
    items.map((item, key) => ({
      key,
      name: item.name,
      quantity: item.quantity ?? '',
      confidence: item.confidence,
    })),
  )
  const [newName, setNewName] = useState('')
  const [dietaryNotes, setDietaryNotes] = useState('')
  const [allergies, setAllergies] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  function updateRow(key: number, patch: Partial<Row>) {
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...patch } : row)))
  }

  function removeRow(key: number) {
    setRows((current) => current.filter((row) => row.key !== key))
  }

  function addRow() {
    const name = newName.trim()
    if (!name) return
    setRows((current) => [...current, { key: nextKey, name, quantity: '', confidence: null }])
    setNextKey((key) => key + 1)
    setNewName('')
  }

  async function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const cleaned: IngredientInput[] = rows
      .filter((row) => row.name.trim())
      .map((row) => ({ name: row.name.trim(), quantity: row.quantity.trim() || null }))
    if (cleaned.length === 0) {
      setError('Add at least one ingredient before continuing.')
      return
    }
    setError(null)
    setSaving(true)
    try {
      await onConfirm(cleaned, dietaryNotes.trim() || null, parseAllergies(allergies))
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not save. Try again.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section aria-labelledby="review-heading">
      <h2 id="review-heading">Check your ingredients</h2>
      <p>Fix anything we got wrong. Remove what is not there, and add what we missed.</p>

      <form onSubmit={confirm}>
        <ul aria-label="Ingredients">
          {rows.map((row) => (
            <li key={row.key}>
              <label>
                Name
                <input
                  value={row.name}
                  onChange={(event) => updateRow(row.key, { name: event.target.value })}
                />
              </label>
              <label>
                Quantity
                <input
                  value={row.quantity}
                  onChange={(event) => updateRow(row.key, { quantity: event.target.value })}
                />
              </label>
              {row.confidence !== null && (
                <span className={row.confidence < LOW_CONFIDENCE ? 'badge low' : 'badge'}>
                  {row.confidence < LOW_CONFIDENCE
                    ? 'Low confidence, please check'
                    : `${Math.round(row.confidence * 100)}% sure`}
                </span>
              )}
              <button type="button" onClick={() => removeRow(row.key)}>
                Remove {row.name || 'item'}
              </button>
            </li>
          ))}
        </ul>

        <label>
          Add an ingredient
          <input
            value={newName}
            onChange={(event) => setNewName(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter') {
                event.preventDefault()
                addRow()
              }
            }}
          />
        </label>
        <button type="button" onClick={addRow} disabled={!newName.trim()}>
          Add
        </button>

        <label>
          Dietary notes
          <textarea
            rows={2}
            maxLength={500}
            placeholder="vegetarian, low sugar"
            value={dietaryNotes}
            onChange={(event) => setDietaryNotes(event.target.value)}
          />
        </label>
        <label>
          Allergies (comma separated)
          <input value={allergies} onChange={(event) => setAllergies(event.target.value)} />
        </label>

        <button type="submit" disabled={saving}>
          Confirm ingredients
        </button>
      </form>
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
