import { computed, ref } from 'vue'
import { defectTypes, lines } from '../../entities/inspection'
import type { Defect, Inspection } from '../../entities/inspection'
import { numberLabel } from '../../shared/lib/format'

export function useAnalytics(readItems: () => Inspection[]) {
  const days = ref(30)
  const line = ref('')
  const type = ref('')
  const product = ref('')

  const products = computed(() => [...new Set(readItems().map(item => item.product))].sort((a, b) => a.localeCompare(b, 'ru')))
  const startDate = computed(() => {
    const result = new Date()
    result.setHours(0, 0, 0, 0)
    result.setDate(result.getDate() - days.value + 1)
    return result
  })
  const eligible = computed(() => readItems().filter(item => item.completedAt
    && new Date(item.completedAt) >= startDate.value
    && (!line.value || item.line === line.value)
    && (!product.value || item.product === product.value)))

  function matching(item: Inspection): Defect[] {
    return item.defects?.filter(defect => !type.value || defect.type === type.value) ?? []
  }

  const allDefects = computed(() => eligible.value.flatMap(matching))
  const affected = computed(() => eligible.value.filter(item => matching(item).length).length)
  const metrics = computed(() => [
    { label: 'Всего проверок', value: numberLabel.format(eligible.value.length) },
    { label: 'Доля с дефектами', value: numberLabel.format(eligible.value.length ? affected.value / eligible.value.length * 100 : 0) + '%' },
    { label: 'Найдено дефектов', value: numberLabel.format(allDefects.value.length) },
    { label: 'Среднее на изделие', value: numberLabel.format(eligible.value.length ? allDefects.value.length / eligible.value.length : 0) },
  ])

  const dayLabel = new Intl.DateTimeFormat('ru-RU', { day: '2-digit', month: '2-digit' })
  const dynamics = computed(() => {
    const step = days.value === 30 ? 3 : 1
    return Array.from({ length: Math.ceil(days.value / step) }, (_, index) => {
      const start = new Date(startDate.value)
      start.setDate(start.getDate() + index * step)
      const end = new Date(start)
      end.setDate(end.getDate() + step)
      return { label: dayLabel.format(start), value: eligible.value.reduce((sum, item) => {
        const date = new Date(item.completedAt!)
        return date >= start && date < end ? sum + matching(item).length : sum
      }, 0) }
    })
  })

  const types = computed(() => [...new Set([...defectTypes, ...readItems().flatMap(item => item.defects?.map(defect => defect.type) ?? [])])])
  const classes = computed(() => types.value.map(label =>
    ({ label, value: allDefects.value.filter(defect => defect.type === label).length })))
  const byLine = computed(() => lines.map(label =>
    ({ label, value: eligible.value.filter(item => item.line === label).flatMap(matching).length })))
  const mostRecent = computed(() => [...eligible.value].sort((a, b) => b.completedAt!.localeCompare(a.completedAt!))[0])
  const sample = computed(() => mostRecent.value ? matching(mostRecent.value) : [])
  const sampleGroups = computed(() => types.value.map(label => {
    const hits = sample.value.filter(defect => defect.type === label)
    return { label, count: hits.length, confidence: Math.max(0, ...hits.map(defect => defect.confidence)) }
  }).filter(group => group.count))
  const topLine = computed(() => byLine.value.reduce((best, item) => item.value > best.value ? item : best, byLine.value[0]))

  return { days, line, type, product, products, metrics, dynamics, classes, byLine, mostRecent, sampleGroups, topLine, types }
}
