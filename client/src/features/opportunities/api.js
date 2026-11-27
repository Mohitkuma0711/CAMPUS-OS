const API_URL = (import.meta.env.VITE_JOB_SCRAPER_API_URL || 'http://localhost:8000').replace(/\/$/, '')

export async function opportunityRequest(path, { method = 'GET', body, token } = {}) {
  const headers = {}
  let requestBody = body

  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    requestBody = JSON.stringify(body)
  }
  if (token) headers.Authorization = `Bearer ${token}`

  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: requestBody,
  })

  let data
  try {
    data = await response.json()
  } catch {
    data = null
  }

  if (!response.ok) {
    const detail = data?.detail || data?.error || `Request failed (${response.status})`
    throw new Error(Array.isArray(detail) ? detail.map((item) => item.msg).join(', ') : detail)
  }

  return data
}
