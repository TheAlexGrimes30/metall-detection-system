export const lines = ['Линия 1', 'Линия 2', 'Линия 3']
export const defectTypes = ['Трещина', 'Царапина', 'Раковина', 'Включение', 'Пятно'] as const
export const statuses = ['В работе', 'Ожидание', 'Завершено', 'Проверка', 'Архив', 'Ошибка'] as const

export type DefectType = typeof defectTypes[number]
export type Status = typeof statuses[number]

export interface Defect {
  type: string
  confidence: number
  box: [left: number, top: number, width: number, height: number]
}

export interface Inspection {
  id: string
  product: string
  line: string | null
  operator: string
  status: Status
  createdAt: string
  imageName?: string | null
  imageId?: string | null
  imageWidth?: number | null
  imageHeight?: number | null
  completedAt?: string | null
  durationSeconds?: number | null
  defects?: Defect[] | null
  boxUnit?: '%' | 'px'
  modelName?: string | null
  simulated?: boolean
}

export type InspectionImage = { url: string; width: number; height: number }

export const defectTone: Record<string, string> = {
  Трещина: 'red',
  Царапина: 'green',
  Раковина: 'blue',
  Включение: 'amber',
  Пятно: 'violet',
}

export function inspectionIsSimulated(item: Inspection) {
  return item.simulated ?? true
}
