// Labels a zone can be saved under. "skip" leaves the zone out of the training data.
export const LABEL_CHOICES = [
  ...'0123456789'.split('').map((d) => ({ value: d, text: d })),
  { value: 'blank', text: 'blank (_)' },
  { value: 'unsure', text: 'unsure (?)' },
  { value: 'skip', text: 'skip' },
]

// What a zone starts as: what the classifier read, or skip when it was unsure or read nothing.
export function defaultLabel(box) {
  return box.digit && box.digit !== 'unsure' ? box.digit : 'skip'
}

// What the classifier read in a box: a digit, or a word for the two non-digit classes.
export function readLabel(digit) {
  if (digit == null) return '—'
  if (digit === 'blank') return '_'
  if (digit === 'unsure') return '?'
  return digit
}

export function confidenceLabel(conf) {
  if (conf == null) return '—'
  return `${Math.round(conf * 100)}%`
}

// Where the number badge for a box goes, in image pixels. It sits above the box's top-left corner
// and drops inside the box when there is no room above. Its size follows the image height so it
// stays readable when the photo is scaled down to a phone.
export function badgeFor(box, image) {
  const size = Math.max(14, image.height * 0.055)
  const x = Math.min(Math.max(box.x, 0), Math.max(image.width - size, 0))
  const above = box.y - size >= 0
  return { x, y: above ? box.y - size : Math.max(box.y, 0), size, above }
}

const MESSAGES = {
  no_image: {
    title: 'No photo yet',
    body: 'The meter has not sent a camera image. It sends one after it connects, then about once an hour.',
  },
  no_model: {
    title: 'Detector not installed',
    body: 'The server has no digit detection model. Add digits.onnx to the models folder and restart the app.',
  },
  none_found: {
    title: 'No digits found',
    body: 'The detector saw no digits in this photo. Check the camera view and lighting, then detect again.',
  },
}

export function statusMessage(status) {
  return MESSAGES[status] ?? { title: 'Zones unavailable', body: 'The server returned an unknown state. Try again.' }
}
