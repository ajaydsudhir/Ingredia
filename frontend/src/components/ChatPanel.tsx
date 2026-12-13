import { useState, type FormEvent } from 'react'
import { streamChat } from '../api/client'
import type { RecipeSuggestions } from '../api/types'
import { RecipeCard } from './RecipeCard'

export interface ChatPanelProps {
  sessionId: string
}

export function ChatPanel({ sessionId }: ChatPanelProps) {
  const [question, setQuestion] = useState('What can I cook?')
  const [askedQuestion, setAskedQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [searching, setSearching] = useState<string | null>(null)
  const [recipes, setRecipes] = useState<RecipeSuggestions | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function runChat(message: string) {
    setAskedQuestion(message)
    setBusy(true)
    setAnswer('')
    setRecipes(null)
    setError(null)
    try {
      await streamChat(sessionId, message, {
        onToken: (text) => setAnswer((current) => current + text),
        onToolStart: (query) => setSearching(query),
        onToolEnd: () => setSearching(null),
        onRecipes: setRecipes,
        onError: setError,
      })
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Connection lost. Try again.')
    } finally {
      setSearching(null)
      setBusy(false)
    }
  }

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void runChat(question.trim())
  }

  return (
    <section aria-labelledby="chat-heading">
      <h2 id="chat-heading">Recipes</h2>
      <form onSubmit={ask}>
        <label htmlFor="chat-question">Ask the chef</label>
        <input
          id="chat-question"
          value={question}
          maxLength={2000}
          onChange={(event) => setQuestion(event.target.value)}
        />
        <button type="submit" disabled={busy || !question.trim()}>
          Ask
        </button>
      </form>

      {searching && <output>Searching the web for “{searching}”…</output>}
      {answer && <p aria-live="polite">{answer}</p>}
      {error && (
        <div role="alert">
          <p>{error}</p>
          <button type="button" disabled={busy} onClick={() => void runChat(askedQuestion)}>
            Try again
          </button>
        </div>
      )}

      {recipes?.allergy_note && <p className="allergy-note">{recipes.allergy_note}</p>}
      {recipes?.recipes.length === 0 && <p>No recipes matched. Try different ingredients.</p>}
      {recipes?.recipes.map((recipe) => (
        <RecipeCard key={recipe.title} recipe={recipe} />
      ))}
    </section>
  )
}
