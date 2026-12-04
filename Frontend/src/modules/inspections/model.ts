import { useNavigate } from 'react-router-dom'
import { useInspections } from '../../entities/inspection'
import { numberLabel } from '../../shared/lib/format'

export function useInspectionsPage() {
  const { items, create, upload } = useInspections()
  const navigate = useNavigate()
  const active = items.filter(item => item.status === 'В работе' || item.status === 'Ожидание')
  const finished = items.filter(item => item.status !== 'В работе' && item.status !== 'Ожидание')
  const today = new Date().toDateString()
  const done = finished.filter(item => item.status === 'Завершено' && item.completedAt
    && new Date(item.completedAt).toDateString() === today)
  const timed = done.filter(item => item.durationSeconds != null)
  const average = timed.length ? timed.reduce((total, item) => total + item.durationSeconds!, 0) / timed.length : 0
  const recent = items.filter(item => item.imageName).slice(0, 5)
  const priority = items.filter(item => item.status === 'Проверка').slice(0, 2)
  const metrics: [string, string | number][] = [
    ['Активные сессии', active.length], ['Завершено сегодня', done.length],
    ['Найдено дефектов', done.reduce((total, item) => total + (item.defects?.length ?? 0), 0)],
    ['Среднее время', numberLabel.format(average) + ' с'],
  ]

  return {
    activeCount: active.length, current: [...active, ...finished].slice(0, Math.max(active.length, 4)),
    recent, priority, metrics,
    async createInspection(product: string, line: string) {
      const item = await create(product, line)
      navigate('/detection/' + item.id)
    },
    async uploadImage(file: File) {
      const item = await upload(file)
      navigate('/detection/' + item.id)
    },
  }
}
