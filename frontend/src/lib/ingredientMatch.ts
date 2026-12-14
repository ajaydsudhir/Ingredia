// Matches ingredient names across the recipe and the user's list. Deliberately simple:
// case, spacing and common English plurals are ignored. Other differences do not match.

function singular(word: string): string {
  if (word.length <= 3) return word
  if (word.endsWith('ies')) return `${word.slice(0, -3)}y`
  if (word.endsWith('oes')) return word.slice(0, -2)
  if (/(s|x|ch|sh)es$/.test(word)) return word.slice(0, -2)
  if (word.endsWith('s') && !word.endsWith('ss')) return word.slice(0, -1)
  return word
}

export function normalizeIngredient(name: string): string {
  return name.trim().toLowerCase().split(/\s+/).map(singular).join(' ')
}

export function sameIngredient(a: string, b: string): boolean {
  return normalizeIngredient(a) !== '' && normalizeIngredient(a) === normalizeIngredient(b)
}
