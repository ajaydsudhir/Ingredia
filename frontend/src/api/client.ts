import type {
  ApiErrorBody,
  ConfirmedIngredients,
  DetectedIngredients,
  IngredientInput,
  RecipeSuggestions,
} from './types'
import { readSse, type SseEvent } from './sse'

export const API_BASE: string = import.meta.env.VITE_API_URL ?? ''

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function failureMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as Partial<ApiErrorBody>
    return body.error?.message ?? `Request failed (${response.status})`
  } catch {
    return `Request failed (${response.status})`
  }
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { Accept: 'application/json', ...init.headers },
  })
  if (!response.ok) throw new ApiError(response.status, await failureMessage(response))
  return (await response.json()) as T
}

export function createSession(): Promise<{ id: string; created_at: string }> {
  return requestJson('/api/v1/sessions', { method: 'POST' })
}

export function parseText(sessionId: string, text: string): Promise<DetectedIngredients> {
  return requestJson(`/api/v1/sessions/${sessionId}/ingredients/parse`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
}

export function detectImage(sessionId: string, file: File): Promise<DetectedIngredients> {
  const form = new FormData()
  form.append('file', file)
  return requestJson(`/api/v1/sessions/${sessionId}/ingredients/detect`, {
    method: 'POST',
    body: form,
  })
}

export function confirmIngredients(
  sessionId: string,
  items: IngredientInput[],
  dietaryNotes: string | null,
  allergies: string[],
): Promise<ConfirmedIngredients> {
  return requestJson(`/api/v1/sessions/${sessionId}/ingredients`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ items, dietary_notes: dietaryNotes, allergies }),
  })
}

export interface ChatHandlers {
  onToken?: (text: string) => void
  onToolStart?: (query: string) => void
  onToolEnd?: () => void
  onRecipes?: (recipes: RecipeSuggestions) => void
  onError?: (message: string) => void
}

/** Stream a chat turn. Resolves when the server sends `done` or closes the stream. */
export async function streamChat(
  sessionId: string,
  message: string,
  handlers: ChatHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE}/api/v1/sessions/${sessionId}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({ message }),
    signal,
  })
  if (!response.ok) throw new ApiError(response.status, await failureMessage(response))
  if (!response.body) throw new ApiError(response.status, 'Empty response from server')

  for await (const event of readSse(response.body)) {
    dispatch(event, handlers)
  }
}

function dispatch(event: SseEvent, handlers: ChatHandlers): void {
  const data = event.data as Record<string, unknown>
  switch (event.event) {
    case 'token':
      handlers.onToken?.(String(data.text))
      break
    case 'tool_start':
      handlers.onToolStart?.(String(data.query ?? ''))
      break
    case 'tool_end':
      handlers.onToolEnd?.()
      break
    case 'recipes':
      handlers.onRecipes?.(data as unknown as RecipeSuggestions)
      break
    case 'error':
      handlers.onError?.(String(data.message))
      break
    default:
      break
  }
}
