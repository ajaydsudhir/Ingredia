import { useState, type FormEvent } from 'react'
import type { DetectedIngredients, IngredientItem, RecipeIngredient } from '../api/types'
import { ACCEPTED_TYPES, validateImage } from '../lib/imageRules'
import { sameIngredient } from '../lib/ingredientMatch'

export interface AmountsOnHandProps {
  recipeIngredients: RecipeIngredient[]
  items: IngredientItem[]
  onSave: (items: IngredientItem[]) => Promise<void>
  onDetectImage: (file: File) => Promise<DetectedIngredients>
}

/**
 * Asks for an amount only where the user has a recipe ingredient but gave no amount for it.
 * The amount can be typed, or read from a photo that then fills the same boxes for review.
 */
export function AmountsOnHand({
  recipeIngredients,
  items,
  onSave,
  onDetectImage,
}: AmountsOnHandProps) {
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [file, setFile] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const needsAmount = items.filter(
    (item) =>
      !item.quantity?.trim() &&
      recipeIngredients.some((ingredient) => sameIngredient(ingredient.name, item.name)),
  )
  if (needsAmount.length === 0) return null

  function setDraft(name: string, value: string) {
    setDrafts((current) => ({ ...current, [name]: value }))
  }

  function chooseFile(candidate: File | undefined) {
    if (!candidate) return
    const problem = validateImage(candidate)
    setError(problem)
    setFile(problem ? null : candidate)
  }

  async function readPhoto(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const detected = await onDetectImage(file)
      for (const found of detected.items) {
        const target = needsAmount.find((item) => sameIngredient(item.name, found.name))
        if (target && found.quantity?.trim()) setDraft(target.name, found.quantity.trim())
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not read the photo. Try again.')
    } finally {
      setBusy(false)
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const updated = items.map((item) => {
      const amount = drafts[item.name]?.trim()
      return amount ? { ...item, quantity: amount } : item
    })
    setBusy(true)
    setError(null)
    try {
      await onSave(updated)
      setDrafts({})
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Could not save amounts. Try again.')
    } finally {
      setBusy(false)
    }
  }

  const hasDraft = Object.values(drafts).some((value) => value.trim() !== '')

  return (
    <section aria-label="Amounts you have">
      <h4>How much do you have?</h4>
      <p>Only for items you have but gave no amount for.</p>

      <form onSubmit={save}>
        {needsAmount.map((item) => (
          <label key={item.name}>
            Amount of {item.name}
            <input
              maxLength={50}
              value={drafts[item.name] ?? ''}
              onChange={(event) => setDraft(item.name, event.target.value)}
            />
          </label>
        ))}
        <button type="submit" disabled={busy || !hasDraft}>
          Save amounts
        </button>
      </form>

      <form onSubmit={readPhoto}>
        <label>
          Or photo that shows the amounts
          <input
            type="file"
            accept={ACCEPTED_TYPES.join(',')}
            onChange={(event) => chooseFile(event.target.files?.[0])}
          />
        </label>
        {file && <p>Selected: {file.name}</p>}
        <button type="submit" disabled={busy || !file}>
          Read amounts from photo
        </button>
      </form>

      {error && <p role="alert">{error}</p>}
    </section>
  )
}
