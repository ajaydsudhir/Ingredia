import { describe, expect, it } from 'vitest'
import { parseSse, readSse } from './sse'

describe('parseSse', () => {
  it('parses complete events and keeps the unfinished remainder', () => {
    const { events, rest } = parseSse('event: token\ndata: {"text":"hi"}\n\nevent: do')
    expect(events).toEqual([{ event: 'token', data: { text: 'hi' } }])
    expect(rest).toBe('event: do')
  })

  it('handles CRLF line endings', () => {
    const { events } = parseSse('event: done\r\ndata: {}\r\n\r\n')
    expect(events).toEqual([{ event: 'done', data: {} }])
  })
})

function streamOf(chunks: string[]): ReadableStream<Uint8Array> {
  const encoder = new TextEncoder()
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
      controller.close()
    },
  })
}

describe('readSse', () => {
  it('reassembles an event split across network chunks', async () => {
    const body = streamOf(['event: tok', 'en\ndata: {"text":', '"hello"}\n\n', 'event: done\ndata: {}\n\n'])
    const events = []
    for await (const event of readSse(body)) events.push(event)
    expect(events).toEqual([
      { event: 'token', data: { text: 'hello' } },
      { event: 'done', data: {} },
    ])
  })
})
