// Pure display helpers — unit-tested, no DOM.

/** Format a NOK amount (string or number) for display: "0.18 kr". */
export function formatNok(value: string | number): string {
  const n = typeof value === 'string' ? Number(value) : value
  if (!Number.isFinite(n)) {
    throw new Error(`not a finite NOK amount: ${value}`)
  }
  // Keep öre visible for small demo costs; two decimals once amounts grow.
  const decimals = Math.abs(n) < 1 ? 4 : 2
  return `${n.toFixed(decimals)} kr`
}

/** Format a NOK amount as millions: "14.2 MNOK" (one decimal). */
export function formatMnok(nok: number): string {
  if (!Number.isFinite(nok)) {
    throw new Error(`not a finite NOK amount: ${nok}`)
  }
  return `${(nok / 1_000_000).toFixed(1)} MNOK`
}

/** Hour offset → "d2 h04" style label for chart axes. */
export function formatHour(hour: number): string {
  const day = Math.floor(hour / 24)
  const h = Math.floor(hour % 24)
  return `d${day} h${String(h).padStart(2, '0')}`
}
