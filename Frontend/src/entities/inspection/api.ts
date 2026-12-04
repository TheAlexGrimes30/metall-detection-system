import { apiRequest, ApiError } from '../../shared/api/http'
import type { Inspection } from './types'

function inspectionPath(id: string) {
  return '/inspections/' + id.slice(2)
}

export function inspectionApi(token: string, onUnauthorized: () => void) {
  async function request(path: string, options?: RequestInit) {
    try {
      return await apiRequest(path, options, token)
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) onUnauthorized()
      throw error
    }
  }

  return {
    async list(signal: AbortSignal): Promise<Inspection[]> {
      return (await request('/inspections', { signal })).json()
    },
    async create(product: string, line: string, file?: File): Promise<Inspection> {
      const body = new FormData()
      body.append('product', product)
      body.append('line', line)
      if (file) body.append('file', file)
      return (await request('/inspections', { method: 'POST', body })).json()
    },
    async upload(id: string, file: File): Promise<Inspection> {
      const body = new FormData()
      body.append('file', file)
      return (await request(inspectionPath(id) + '/image', { method: 'PUT', body })).json()
    },
    async analyze(id: string): Promise<Inspection> {
      return (await request(inspectionPath(id) + '/analyze', { method: 'POST' })).json()
    },
    async image(id: string, signal: AbortSignal): Promise<Blob> {
      return (await request(inspectionPath(id) + '/image', { signal })).blob()
    },
  }
}
