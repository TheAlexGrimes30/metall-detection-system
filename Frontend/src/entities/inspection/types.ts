export type InspectionStatus = 'Ожидание' | 'В работе' | 'Завершено' | 'Ошибка'

export interface InspectionState {
  id: number
  status: InspectionStatus
}

export interface Inspection extends InspectionState {
  product: string | null
  line: string | null
  operator: string
  created_at: string
  completed_at: string | null
  duration_seconds: number | null
  image_in_id: string | null
  image_out_id: string | null
}

export interface InspectionResult {
  id: number
  image_in_id: string | null
  image_out_id: string | null
  completed_at: string
  duration_seconds: number | null
  ml_model_id: number | null
  defects: { type: string; confidence: number; box: [number, number, number, number] }[]
  box_unit: 'px'
}
