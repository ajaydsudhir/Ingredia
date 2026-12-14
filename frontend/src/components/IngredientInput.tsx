import { useState, type DragEvent, type FormEvent } from 'react'
import type { DetectedIngredients } from '../api/types'
import { ACCEPTED_TYPES, validateImage } from '../lib/imageRules'

export interface IngredientInputProps {
  onParseText: (text: string) => Promise<DetectedIngredients>
  onDetectImage: (file: File) => Promise<DetectedIngredients>
  onDetected: (detected: DetectedIngredients) => void
}

type InputMode = 'text' | 'image'

export function IngredientInput({ onParseText, onDetectImage, onDetected }: IngredientInputProps) {
  // One input at a time: the user types a list or sends a photo, never both.
  const [mode, setMode] = useState<InputMode>('text')
  const [text, setText] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  function chooseMode(next: InputMode) {
    setMode(next)
    setError(null)
  }

  function chooseFile(candidate: File | undefined) {
    if (!candidate) return
    const problem = validateImage(candidate)
    setError(problem)
    setFile(problem ? null : candidate)
  }

  async function run(action: () => Promise<DetectedIngredients>) {
    setBusy(true)
    setError(null)
    try {
      onDetected(await action())
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Something went wrong. Try again.')
    } finally {
      setBusy(false)
    }
  }

  function submitText(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (text.trim()) void run(() => onParseText(text.trim()))
  }

  function submitImage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (file) void run(() => onDetectImage(file))
  }

  function drop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault()
    chooseFile(event.dataTransfer.files[0])
  }

  return (
    <section aria-labelledby="input-heading">
      <h2 id="input-heading">What do you have?</h2>

      <fieldset>
        <legend>Add ingredients by</legend>
        <label>
          <input
            type="radio"
            name="input-mode"
            value="text"
            checked={mode === 'text'}
            onChange={() => chooseMode('text')}
          />
          Typing
        </label>
        <label>
          <input
            type="radio"
            name="input-mode"
            value="image"
            checked={mode === 'image'}
            onChange={() => chooseMode('image')}
          />
          Photo
        </label>
      </fieldset>

      {mode === 'text' && (
        <form onSubmit={submitText}>
          <label htmlFor="ingredient-text">Type ingredients</label>
          <textarea
            id="ingredient-text"
            rows={3}
            maxLength={2000}
            placeholder="chicken, rice, half an onion"
            value={text}
            onChange={(event) => setText(event.target.value)}
          />
          <button type="submit" disabled={busy || !text.trim()}>
            Read ingredients
          </button>
        </form>
      )}

      {mode === 'image' && (
        <form onSubmit={submitImage}>
          <label
            className="dropzone"
            onDragOver={(event) => event.preventDefault()}
            onDrop={drop}
          >
            <span>Photo of your fridge or pantry (JPEG, PNG or WEBP, up to 5 MB)</span>
            <input
              type="file"
              accept={ACCEPTED_TYPES.join(',')}
              onChange={(event) => chooseFile(event.target.files?.[0])}
            />
          </label>
          {file && <p>Selected: {file.name}</p>}
          <button type="submit" disabled={busy || !file}>
            Detect from photo
          </button>
        </form>
      )}

      {busy && <output>Reading your ingredients…</output>}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
