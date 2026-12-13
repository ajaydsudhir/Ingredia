import type { Recipe } from '../api/types'
import { isSafeUrl } from '../lib/url'

export function RecipeCard({ recipe }: { recipe: Recipe }) {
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
    </article>
  )
}
