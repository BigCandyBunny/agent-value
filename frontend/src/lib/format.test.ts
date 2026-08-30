import { describe, expect, it } from 'vitest'

import { formatHour, formatMnok, formatNok } from './format'

describe('formatNok', () => {
  it('keeps öre precision for small amounts', () => {
    expect(formatNok('0.18')).toBe('0.1800 kr')
    expect(formatNok(0.0312)).toBe('0.0312 kr')
  })

  it('uses two decimals from 1 kr up', () => {
    expect(formatNok('12.5')).toBe('12.50 kr')
  })

  it('throws on a non-numeric string instead of rendering NaN', () => {
    expect(() => formatNok('not-a-number')).toThrow('not a finite NOK amount')
  })
})

describe('formatMnok', () => {
  it('formats millions with one decimal', () => {
    expect(formatMnok(14_200_000)).toBe('14.2 MNOK')
    expect(formatMnok(-1_800_000)).toBe('-1.8 MNOK')
  })

  it('throws on non-finite input', () => {
    expect(() => formatMnok(Number.NaN)).toThrow('not a finite NOK amount')
  })
})

describe('formatHour', () => {
  it('renders day and hour', () => {
    expect(formatHour(0)).toBe('d0 h00')
    expect(formatHour(50)).toBe('d2 h02')
  })
})
