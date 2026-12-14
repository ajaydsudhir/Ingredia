import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { IngredientInput } from './IngredientInput'
import { MAX_IMAGE_BYTES } from '../lib/imageRules'

const detected = { items: [{ name: 'rice', quantity: null, confidence: null, source: 'text' as const }] }

function setup() {
  const onParseText = vi.fn().mockResolvedValue(detected)
  const onDetectImage = vi.fn().mockResolvedValue(detected)
  const onDetected = vi.fn()
  render(
    <IngredientInput onParseText={onParseText} onDetectImage={onDetectImage} onDetected={onDetected} />,
  )
  return { onParseText, onDetectImage, onDetected }
}

describe('IngredientInput', () => {
  it('shows one input at a time: the text box or the photo, never both', () => {
    setup()
    expect(screen.getByLabelText('Type ingredients')).toBeInTheDocument()
    expect(document.querySelector('input[type="file"]')).toBeNull()

    fireEvent.click(screen.getByLabelText('Photo'))

    expect(screen.queryByLabelText('Type ingredients')).not.toBeInTheDocument()
    expect(document.querySelector('input[type="file"]')).not.toBeNull()
  })

  it('does not ask for quantities', () => {
    setup()
    expect(screen.queryByLabelText(/quantity/i)).not.toBeInTheDocument()
  })

  it('sends typed text and reports the parsed items', async () => {
    const user = userEvent.setup()
    const { onParseText, onDetected } = setup()

    await user.type(screen.getByLabelText('Type ingredients'), 'chicken, rice')
    await user.click(screen.getByRole('button', { name: 'Read ingredients' }))

    await waitFor(() => expect(onDetected).toHaveBeenCalledWith(detected))
    expect(onParseText).toHaveBeenCalledWith('chicken, rice')
  })

  it('rejects an oversize image without calling the API', async () => {
    const { onDetectImage } = setup()
    const big = new File(['x'], 'fridge.png', { type: 'image/png' })
    Object.defineProperty(big, 'size', { value: MAX_IMAGE_BYTES + 1 })

    fireEvent.click(screen.getByLabelText('Photo'))
    fireEvent.change(document.querySelector('input[type="file"]') as HTMLInputElement, {
      target: { files: [big] },
    })

    expect(await screen.findByRole('alert')).toHaveTextContent('larger than 5 MB')
    expect(screen.getByRole('button', { name: 'Detect from photo' })).toBeDisabled()
    expect(onDetectImage).not.toHaveBeenCalled()
  })

  it('rejects a non-image file type', async () => {
    setup()
    const pdf = new File(['%PDF'], 'list.pdf', { type: 'application/pdf' })
    fireEvent.click(screen.getByLabelText('Photo'))
    fireEvent.change(document.querySelector('input[type="file"]') as HTMLInputElement, {
      target: { files: [pdf] },
    })
    expect(await screen.findByRole('alert')).toHaveTextContent('JPEG, PNG or WEBP')
  })

  it('shows the API error message when parsing fails', async () => {
    const user = userEvent.setup()
    const onParseText = vi.fn().mockRejectedValue(new Error('Model unavailable'))
    render(
      <IngredientInput
        onParseText={onParseText}
        onDetectImage={vi.fn()}
        onDetected={vi.fn()}
      />,
    )
    await user.type(screen.getByLabelText('Type ingredients'), 'rice')
    await user.click(screen.getByRole('button', { name: 'Read ingredients' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Model unavailable')
  })
})
