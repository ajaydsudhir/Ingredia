export interface SseEvent {
  event: string
  data: unknown
}

/**
 * Parse Server-Sent Events from a text buffer.
 * Returns complete events and the unparsed remainder, so callers can feed
 * chunks as they arrive without splitting events.
 */
export function parseSse(buffer: string): { events: SseEvent[]; rest: string } {
  const normalized = buffer.replace(/\r\n/g, '\n')
  const blocks = normalized.split('\n\n')
  const rest = blocks.pop() ?? ''
  const events: SseEvent[] = []
  for (const block of blocks) {
    let event = 'message'
    const dataLines: string[] = []
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
    }
    if (dataLines.length > 0) {
      events.push({ event, data: JSON.parse(dataLines.join('\n')) })
    }
  }
  return { events, rest }
}

/** Read a streaming response body and yield each SSE event as it completes. */
export async function* readSse(body: ReadableStream<Uint8Array>): AsyncGenerator<SseEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const parsed = parseSse(buffer)
      buffer = parsed.rest
      yield* parsed.events
    }
    buffer += decoder.decode()
    const tail = parseSse(buffer + '\n\n')
    yield* tail.events
  } finally {
    reader.releaseLock()
  }
}
