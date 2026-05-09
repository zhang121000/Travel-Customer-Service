export function authHeaders(token) {
  const h = { 'Content-Type': 'application/json' }
  if (token) h['Authorization'] = `Bearer ${token}`
  return h
}

export async function parseBody(resp) {
  const text = await resp.text()
  try { return JSON.parse(text) }
  catch { return { detail: text.substring(0, 200) || `服务器错误 (${resp.status})` } }
}
