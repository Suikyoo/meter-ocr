async function getJson(url) {
  const res = await fetch(url)
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`)
  return res.json()
}

export function fetchDevices() {
  return getJson('/api/devices')
}

export function fetchConsumption(id, period, anchor) {
  const q = new URLSearchParams({ period })
  if (anchor) q.set('anchor', anchor)
  return getJson(`/api/devices/${encodeURIComponent(id)}/consumption?${q}`)
}

export function fetchZones(id) {
  return getJson(`/api/devices/${encodeURIComponent(id)}/zones`)
}

export async function redetectZones(id) {
  const url = `/api/devices/${encodeURIComponent(id)}/zones/detect`
  const res = await fetch(url, { method: 'POST' })
  if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`)
  return res.json()
}

// The version query changes with each new photo, so the browser never shows a stale one.
export function imageUrl(id, version) {
  return `/api/devices/${encodeURIComponent(id)}/image?v=${encodeURIComponent(version)}`
}
