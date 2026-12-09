import { apiRequest, ApiError } from '../../shared/api/http'
import type { Inspection, InspectionResult, InspectionState } from './types'

export function inspectionApi(token: string, onUnauthorized: () => void) {
  async function request(path: string, options: RequestInit) {
    try {
      return await apiRequest(path, options, token)
    } catch (error) {
      if (!options.signal?.aborted && error instanceof ApiError && error.status === 401) {
        onUnauthorized()
      }
      throw error
    }
  }

  return {
    async list(signal: AbortSignal): Promise<Inspection[]> {
      return (await request('/inspections', { signal })).json()
    },
    async create(file: File, signal: AbortSignal): Promise<{ inspection_id: number }> {
      const body = new FormData()
      body.append('file', file)
      return (await request('/image/upload', { method: 'POST', body, signal })).json()
    },
    async status(id: string, signal: AbortSignal): Promise<InspectionState> {
      return (await request('/inspections/' + id + '/status', { signal })).json()
    },
    async result(id: string, signal: AbortSignal): Promise<InspectionResult> {
      return (await request('/inspections/' + id + '/result', { signal })).json()
    },
    async image(id: string, signal: AbortSignal): Promise<Blob> {
      return (await request('/image/' + encodeURIComponent(id), { signal })).blob()
    },
  }
}

export type InspectionApi = ReturnType<typeof inspectionApi>
