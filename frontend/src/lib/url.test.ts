import { describe, expect, it } from 'vitest'
import { isSafeUrl } from './url'

describe('isSafeUrl', () => {
  it('allows http and https only', () => {
    expect(isSafeUrl('https://example.com')).toBe(true)
    expect(isSafeUrl('http://example.com')).toBe(true)
    expect(isSafeUrl('javascript:alert(1)')).toBe(false)
    expect(isSafeUrl('data:text/html,hi')).toBe(false)
    expect(isSafeUrl('not a url')).toBe(false)
  })
})
