import type { ReactNode } from 'react'
import type { IngredientItem, Recipe } from '../api/types'
import { sameIngredient } from '../lib/ingredientMatch'
import { isSafeUrl } from '../lib/url'

export interface RecipeCardProps {
  recipe: Recipe
  /** The user's own ingredients, used to show how much they have of each recipe item. */
  items: IngredientItem[]
  /** Set on suggestions. Asks the chef for this recipe's full ingredient list and steps. */
  onSelect?: (title: string) => void
  busy?: boolean
  children?: ReactNode
}

export function RecipeCard({ recipe, items, onSelect, busy = false, children }: RecipeCardProps) {
  const isFull = recipe.ingredients.length > 0

  return (
    <article className="recipe-card">
      <h3>{recipe.title}</h3>
      <p>{recipe.why_recommended}</p>
      {recipe.unsourced && <p className="badge low">No verified source for this recipe</p>}

      <p>
        <strong>You have:</strong> {recipe.uses.join(', ') || 'none listed'}
      </p>
      {recipe.missing.length > 0 && (
        <p>
          <strong>You need:</strong> {recipe.missing.join(', ')}
        </p>
      )}

      {isFull && (
        <>
          <h4>Ingredients</h4>
          <ul>
            {recipe.ingredients.map((ingredient, index) => {
              const yours = items.find((item) => sameIngredient(item.name, ingredient.name))
              return (
                <li key={index}>
                  {ingredient.measure && <strong>{ingredient.measure} </strong>}
                  {ingredient.name}
                  {yours?.quantity && <> (you have {yours.quantity})</>}
                </li>
              )
            })}
          </ul>
          {children}
        </>
      )}

      {recipe.sources.length > 0 && (
        <p>
          <strong>Sources:</strong>{' '}
          {recipe.sources.map((source) =>
            isSafeUrl(source.url) ? (
              <a key={source.url} href={source.url} target="_blank" rel="noopener noreferrer">
                {source.title}
              </a>
            ) : (
              <span key={source.url}>{source.title}</span>
            ),
          )}
        </p>
      )}

      {recipe.steps.length > 0 && (
        <ol>
          {recipe.steps.map((step, index) => (
            <li key={index}>{step}</li>
          ))}
        </ol>
      )}

      {!isFull && onSelect && (
        <button type="button" disabled={busy} onClick={() => onSelect(recipe.title)}>
          Show full recipe
        </button>
      )}
    </article>
  )
}
