// Mirrors the backend Pydantic schemas. Keep in sync with backend/src/ingredia/schemas.py.

export type IngredientSource = 'text' | 'image' | 'user_edit'

export interface IngredientItem {
  name: string
  quantity: string | null
  confidence: number | null
  source: IngredientSource
}

export interface DetectedIngredients {
  items: IngredientItem[]
}

export interface ConfirmedIngredients {
  dietary_notes: string | null
  allergies: string[]
  items: DetectedIngredients
}

export interface IngredientInput {
  name: string
  quantity?: string | null
}

export interface RecipeSource {
  title: string
  url: string
}

export interface RecipeIngredient {
  name: string
  measure: string
}

export interface Recipe {
  title: string
  why_recommended: string
  uses: string[]
  missing: string[]
  sources: RecipeSource[]
  ingredients: RecipeIngredient[]
  steps: string[]
  unsourced: boolean
}

export interface RecipeSuggestions {
  recipes: Recipe[]
  allergy_note: string | null
}

export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown; request_id: string | null }
}
