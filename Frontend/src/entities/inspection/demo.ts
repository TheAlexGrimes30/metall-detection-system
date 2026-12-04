import { lines } from './types'
import type { Defect, Inspection, Status } from './types'

const exampleDefects: Defect[] = [
  { type: 'Трещина', confidence: 0.98, box: [3, 5, 27, 20] },
  { type: 'Царапина', confidence: 0.94, box: [3, 28, 23, 20] },
  { type: 'Включение', confidence: 0.91, box: [3, 51, 27, 20] },
  { type: 'Трещина', confidence: 0.90, box: [53, 12, 21, 17] },
  { type: 'Царапина', confidence: 0.88, box: [62, 42, 24, 21] },
  { type: 'Трещина', confidence: 0.85, box: [48, 70, 28, 18] },
  { type: 'Раковина', confidence: 0.86, box: [34, 30, 20, 25] },
  { type: 'Пятно', confidence: 0.82, box: [70, 64, 18, 19] },
]

export function simulateDetection(imageName: string): Defect[] {
  const variant = Array.from(imageName).reduce((sum, char) => sum + char.codePointAt(0)!, 0) % 4
  return exampleDefects.slice(0, [6, 3, 8, 0][variant])
}

function seedInspections(): Inspection[] {
  const examples: [string, string, string, Status, number, number?][] = [
    ['Лист 1.5 мм', lines[0], 'Иван Петров', 'В работе', 0],
    ['Рулон', lines[1], 'Анна Сидорова', 'В работе', 0],
    ['Стальной лист', lines[0], 'Иван Петров', 'Ожидание', 0],
    ['Лист оцинк.', lines[2], 'Анна Сидорова', 'Завершено', 0, 3],
    ['Рулон', lines[0], 'Иван Петров', 'Завершено', 0, 0],
    ['Стальной лист', lines[1], 'Д. Волков', 'Ошибка', 1],
    ['Оцинк. лист', lines[1], 'Иван Петров', 'Проверка', 1, 6],
    ['Стальной лист', lines[0], 'С. Кузнецов', 'Архив', 2, 1],
    ['Рулон', lines[2], 'Анна Сидорова', 'Проверка', 3, 8],
    ['Стальной лист', lines[0], 'Иван Петров', 'Завершено', 5, 0],
    ['Лист оцинк.', lines[2], 'Д. Волков', 'Завершено', 8, 8],
    ['Рулон', lines[1], 'С. Кузнецов', 'Архив', 12, 4],
    ['Лист 1.5 мм', lines[0], 'Иван Петров', 'Завершено', 17, 3],
    ['Оцинк. лист', lines[1], 'Анна Сидорова', 'Завершено', 20, 0],
    ['Стальной лист', lines[2], 'Д. Волков', 'Архив', 25, 6],
  ]

  const now = new Date()
  return examples.map(([product, line, operator, status, daysAgo, count], index) => {
    const date = new Date(now)
    date.setDate(date.getDate() - daysAgo)
    date.setMinutes(date.getMinutes() - 1 - index)
    const id = `S-${String(815 - index).padStart(4, '0')}`
    const durationSeconds = 10 + index % 5
    const offset = index < 4 ? 0 : index % exampleDefects.length
    return {
      id, product, line, operator, status,
      createdAt: date.toISOString(),
      ...(count === undefined ? {} : {
        imageName: `${id}.png`,
        completedAt: new Date(date.getTime() + durationSeconds * 1000).toISOString(),
        durationSeconds,
        defects: [...exampleDefects.slice(offset), ...exampleDefects.slice(0, offset)].slice(0, count),
      }),
    }
  })
}

export function readInspections(key: string): Inspection[] {
  try {
    const saved = localStorage.getItem(key)
    if (saved) {
      const parsed: unknown = JSON.parse(saved)
      if (Array.isArray(parsed)) return parsed
    }
  } catch {
    // The workspace can still run when browser storage is unavailable.
  }
  return seedInspections()
}
