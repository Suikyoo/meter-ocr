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

export async function applyZones(id) {
  const url = `/api/devices/${encodeURIComponent(id)}/zones/apply`
  const res = await fetch(url, { method: 'POST' })
  if (!res.ok) {
    let detail = ''
    try { detail = (await res.json()).detail } catch {}
    throw new Error(typeof detail === 'string' && detail ? detail : `HTTP ${res.status}`)
  }
  return res.json()
}

export async function saveTrainingData(id, photo, labels) {
  const url = `/api/devices/${encodeURIComponent(id)}/zones/training`
  const res = await fetch(url, {
    method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ photo, labels }),
  })
  if (!res.ok) {
    let detail = ''
    try { detail = (await res.json()).detail } catch {}
    throw new Error(typeof detail === 'string' && detail ? detail : `HTTP ${res.status}`)
  }
  return res.json()
}

// The version query changes with each new photo, so the browser never shows a stale one.
export function imageUrl(id, version) {
  return `/api/devices/${encodeURIComponent(id)}/image?v=${encodeURIComponent(version)}`
}
