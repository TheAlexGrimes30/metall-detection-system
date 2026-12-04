import { useState } from 'react'
import { useInspections } from '../../entities/inspection'
import { csvDownload } from '../../shared/lib/csv'
import { dateLabel } from '../../shared/lib/format'

export function useHistory() {
  const { items } = useInspections()
  const [days, setDays] = useState('0')
  const [status, setStatus] = useState('')
  const start = new Date()
  start.setHours(0, 0, 0, 0)
  start.setDate(start.getDate() - Number(days) + 1)
  const archived = items.filter(item => item.status !== 'В работе' && item.status !== 'Ожидание')
  const filtered = archived.filter(item => (!status || item.status === status)
    && (days === '0' || new Date(item.createdAt) >= start))
  const recent = archived.filter(item => item.completedAt)
    .sort((a, b) => b.completedAt!.localeCompare(a.completedAt!)).slice(0, 3)

  function exportHistory() {
    csvDownload('inspection-history.csv', [
      ['ID', 'Дата', 'Изделие', 'Оператор', 'Статус', 'Дефекты'],
      ...filtered.map(item => [
        item.id, dateLabel.format(new Date(item.createdAt)), item.product, item.operator, item.status, item.defects?.length ?? '',
      ]),
    ])
  }

  return { days, setDays, status, setStatus, filtered, recent, exportHistory }
}
