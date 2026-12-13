export function parseAllergies(raw: string): string[] {
  return [...new Set(raw.split(',').map((part) => part.trim().toLowerCase()).filter(Boolean))]
}
