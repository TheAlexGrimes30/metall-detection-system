import { useRef, useState } from 'react'

export function UploadButton({ onUpload, disabled, label = 'Загрузить изображение' }: {
  onUpload: (file: File) => Promise<void>; disabled?: boolean; label?: string
}) {
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function select(file?: File) {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      await onUpload(file)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Не удалось загрузить изображение.')
    } finally {
      setBusy(false)
    }
  }

  return <div className="upload">
    <button className="primary" type="button" disabled={disabled || busy} onClick={() => input.current?.click()}>
      {busy ? 'Читаем изображение…' : label}
    </button>
    <input ref={input} type="file" accept="image/png,image/jpeg" hidden onChange={event => {
      void select(event.currentTarget.files?.[0])
      event.currentTarget.value = ''
    }} />
    {error && <span className="error-text" role="alert">{error}</span>}
  </div>
}
