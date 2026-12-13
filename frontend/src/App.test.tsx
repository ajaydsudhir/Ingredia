import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import App from './App'

vi.mock('./api/client', () => ({
  createSession: vi.fn().mockResolvedValue({ id: 's1', created_at: '2026-01-01T00:00:00Z' }),
  parseText: vi.fn(),
  detectImage: vi.fn(),
}))

describe('App', () => {
  it('shows the product name and the ingredient input once a session starts', async () => {
    render(<App />)
    expect(screen.getByRole('heading', { name: 'Ingredia' })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'What do you have?' })).toBeInTheDocument()
  })
})
