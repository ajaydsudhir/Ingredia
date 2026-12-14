import { useEffect, useState } from 'react'
import { confirmIngredients, createSession, detectImage, parseText } from './api/client'
import type { ConfirmedIngredients, DetectedIngredients } from './api/types'
import { IngredientInput } from './components/IngredientInput'
import { ChatPanel } from './components/ChatPanel'
import { IngredientReview } from './components/IngredientReview'

export default function App() {
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [detected, setDetected] = useState<DetectedIngredients | null>(null)
  const [confirmed, setConfirmed] = useState<ConfirmedIngredients | null>(null)
  const [startError, setStartError] = useState<string | null>(null)

  useEffect(() => {
    createSession()
      .then((session) => setSessionId(session.id))
      .catch(() => setStartError('Could not reach the kitchen. Refresh to try again.'))
  }, [])

  return (
    <main>
      <h1>Ingredia</h1>
      <p>Tell us what is in your kitchen. We will find recipes.</p>

      {startError && <p role="alert">{startError}</p>}

      {sessionId && !detected && (
        <IngredientInput
          onParseText={(text) => parseText(sessionId, text)}
          onDetectImage={(file) => detectImage(sessionId, file)}
          onDetected={setDetected}
        />
      )}

      {sessionId && detected && !confirmed && (
        <IngredientReview
          items={detected.items}
          onConfirm={async (items, dietaryNotes, allergies) => {
            setConfirmed(await confirmIngredients(sessionId, items, dietaryNotes, allergies))
          }}
        />
      )}

      {confirmed && (
        <section aria-labelledby="confirmed-heading">
          <h2 id="confirmed-heading">Ingredients confirmed</h2>
          <p>{confirmed.items.items.length} ingredients saved.</p>
        </section>
      )}

      {sessionId && confirmed && (
        <ChatPanel
          sessionId={sessionId}
          items={confirmed.items.items}
          onSaveAmounts={async (items) => {
            setConfirmed(
              await confirmIngredients(
                sessionId,
                items.map((item) => ({ name: item.name, quantity: item.quantity })),
                confirmed.dietary_notes,
                confirmed.allergies,
              ),
            )
          }}
          onDetectImage={(file) => detectImage(sessionId, file)}
        />
      )}
    </main>
  )
}
