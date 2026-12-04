import { useState } from 'react'
import { useInspectionImage, useInspections } from '../../entities/inspection'
import type { Inspection } from '../../entities/inspection'
import { csvDownload } from '../../shared/lib/csv'

export function useDetection(item: Inspection) {
  const { upload, analyze } = useInspections()
  const preview = useInspectionImage(item)
  const [busy, setBusy] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')

  async function run() {
    if (busy || uploading) return
    setBusy(true)
    setError('')
    try {
      await analyze(item.id)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Не удалось запустить анализ.')
    } finally {
      setBusy(false)
    }
  }

  async function uploadImage(file: File) {
    setUploading(true)
    setError('')
    try {
      await upload(file, item.id)
    } finally {
      setUploading(false)
    }
  }

  function exportDetections() {
    if (!item.defects) return
    const unit = item.boxUnit ?? '%'
    csvDownload(item.id + '-defects.csv', [
      ['Инспекция', 'Класс', 'Уверенность', ...['Слева', 'Сверху', 'Ширина', 'Высота'].map(value => value + ' (' + unit + ')')],
      ...item.defects.map(defect => [item.id, defect.type, defect.confidence, ...defect.box]),
    ])
  }

  return { busy, uploading, error, preview, run, uploadImage, exportDetections }
}
