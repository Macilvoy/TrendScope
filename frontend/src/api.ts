const API = 'http://127.0.0.1:8000/api'

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`)
  if (!response.ok) throw new Error(`API error ${response.status}`)
  return response.json()
}
export async function postJson<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}))
    throw new Error(payload.detail || `API error ${response.status}`)
  }
  return response.json()
}
export type Game = {
  id: number; platform: 'roblox' | 'fortnite'; external_id: string; name: string
  creator_name?: string | null; category?: string | null; thumbnail_url?: string | null
  url?: string | null; is_watched: boolean; first_seen_at: string; last_seen_at: string
}
export type Summary = {
  total_games: number; roblox_games: number; fortnite_islands: number
  watched_games: number; latest_games: Game[]
}
