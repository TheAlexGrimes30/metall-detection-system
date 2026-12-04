import { apiRequest } from '../../shared/api/http'

export interface User {
  id: number
  name: string
}

export type Session = { mode: 'demo' } | { mode: 'api'; token: string }

const sessionKey = 'novoforge.session'
export const demoUser: User = { id: 0, name: 'Демопользователь' }

export function readSession(): Session | null {
  try {
    const session = JSON.parse(sessionStorage.getItem(sessionKey) ?? 'null')
    if (session?.mode === 'demo') return { mode: 'demo' }
    if (session?.mode === 'api' && typeof session.token === 'string') return session
  } catch {
    // Start signed out when storage is disabled or unreadable.
  }
  return null
}

export function writeSession(session: Session | null) {
  try {
    if (session) sessionStorage.setItem(sessionKey, JSON.stringify(session))
    else sessionStorage.removeItem(sessionKey)
  } catch {
    // The session remains available in memory until the tab is reloaded.
  }
}

export async function login(username: string, password: string): Promise<string> {
  const response = await apiRequest('/auth/token', {
    method: 'POST',
    body: new URLSearchParams({ username, password }),
  })
  const data = await response.json()
  if (typeof data.access_token !== 'string') throw new Error('В ответе сервера отсутствует токен.')
  return data.access_token
}

export async function getProfile(token: string, signal?: AbortSignal): Promise<User> {
  const response = await apiRequest('/auth/me', { signal }, token)
  const data = await response.json()
  if (typeof data.id !== 'number' || typeof data.name !== 'string') {
    throw new Error('Сервер вернул неполные данные профиля.')
  }
  return { id: data.id, name: data.name }
}

export function tokenExpiry(token: string): number | null {
  try {
    const payload = JSON.parse(atob(token.split('.')[1].replaceAll('-', '+').replaceAll('_', '/')))
    return typeof payload.exp === 'number' ? payload.exp * 1000 : null
  } catch {
    return null
  }
}
