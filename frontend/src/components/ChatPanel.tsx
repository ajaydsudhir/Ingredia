import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { streamChat } from '../api/client'
import type { DetectedIngredients, IngredientItem, RecipeSuggestions } from '../api/types'
import { AmountsOnHand } from './AmountsOnHand'
import { RecipeCard } from './RecipeCard'

// The chat asks for suggestions on purpose: the chef only uses names, never amounts, here.
const SUGGEST_QUESTION = 'What can I cook?'

export interface ChatPanelProps {
  sessionId: string
  items: IngredientItem[]
  onSaveAmounts: (items: IngredientItem[]) => Promise<void>
  onDetectImage: (file: File) => Promise<DetectedIngredients>
}

export function ChatPanel({ sessionId, items, onSaveAmounts, onDetectImage }: ChatPanelProps) {
  const [question, setQuestion] = useState(SUGGEST_QUESTION)
  const [askedQuestion, setAskedQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [searching, setSearching] = useState<string | null>(null)
  const [recipes, setRecipes] = useState<RecipeSuggestions | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  // StrictMode runs effects twice in development. Suggest once per session.
  const suggested = useRef(false)

  const runChat = useCallback(
    async (message: string) => {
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
    },
    [sessionId],
  )

  useEffect(() => {
    if (suggested.current) return
    suggested.current = true
    void runChat(SUGGEST_QUESTION)
  }, [runChat])

  function ask(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void runChat(question.trim())
  }

  function selectRecipe(title: string) {
    void runChat(
      `Give the full recipe for "${title}". List every ingredient with its measure, then numbered steps.`,
    )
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
        <RecipeCard
          key={recipe.title}
          recipe={recipe}
          items={items}
          onSelect={selectRecipe}
          busy={busy}
        >
          <AmountsOnHand
            recipeIngredients={recipe.ingredients}
            items={items}
            onSave={onSaveAmounts}
            onDetectImage={onDetectImage}
          />
        </RecipeCard>
      ))}
    </section>
  )
}
