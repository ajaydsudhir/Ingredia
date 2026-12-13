// Mirrors the backend limits in backend/src/ingredia/vision/images.py and config.py.
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024
export const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

export function validateImage(file: File): string | null {
  if (!ACCEPTED_TYPES.includes(file.type)) return 'Use a JPEG, PNG or WEBP image.'
  if (file.size > MAX_IMAGE_BYTES) return 'Image is larger than 5 MB. Try a smaller photo.'
  return null
}
