export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message)
  }
}

export async function apiRequest(path: string, options: RequestInit = {}, token?: string) {
  const headers = new Headers(options.headers)
  if (token) headers.set('Authorization', 'Bearer ' + token)
  let response: Response
  try {
    response = await fetch('/api' + path, { ...options, headers, cache: 'no-store' })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, 'Сервер недоступен. Попробуйте ещё раз.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const fallback = response.status === 413 ? 'Размер изображения превышает 10 МиБ.'
      : response.status >= 500 ? 'Сервер недоступен. Попробуйте ещё раз.'
      : 'Не удалось выполнить запрос.'
    throw new ApiError(response.status, typeof body?.detail === 'string' ? body.detail : fallback)
  }
  return response
}
