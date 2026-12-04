import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import type { Session, User } from '../session'
import { inspectionApi } from './api'
import { readInspections, simulateDetection } from './demo'
import { lines } from './types'
import type { Inspection, InspectionImage } from './types'

interface InspectionStore {
  items: Inspection[]
  pending: boolean
  error: string
  retry: () => void
  create: (product: string, line: string) => Promise<Inspection>
  upload: (file: File, id?: string) => Promise<Inspection>
  analyze: (id: string) => Promise<void>
  images?: Record<string, InspectionImage>
  readImage?: (id: string, signal: AbortSignal) => Promise<Blob>
}

const Store = createContext<InspectionStore | null>(null)
const demoKey = 'novoforge.inspections.v1.demo'

export function useInspections() {
  const store = useContext(Store)
  if (!store) throw new Error('InspectionProvider is required')
  return store
}

function ApiProvider({ token, onUnauthorized, children }: {
  token: string; onUnauthorized: () => void; children: ReactNode
}) {
  const active = useRef(true)
  const api = useMemo(() => inspectionApi(token, () => {
    if (active.current) onUnauthorized()
  }), [token, onUnauthorized])
  const [items, setItems] = useState<Inspection[]>([])
  const [pending, setPending] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    active.current = true
    return () => { active.current = false }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    setPending(true)
    setError('')
    api.list(controller.signal).then(result => {
      if (!controller.signal.aborted) setItems(result)
    }).catch((reason: unknown) => {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Не удалось загрузить инспекции.')
    }).finally(() => {
      if (!controller.signal.aborted) setPending(false)
    })
    return () => controller.abort()
  }, [api, attempt])

  function apply(item: Inspection) {
    setItems(current => current.some(entry => entry.id === item.id)
      ? current.map(entry => entry.id === item.id ? item : entry)
      : [item, ...current])
    return item
  }

  const store: InspectionStore = {
    items, pending, error,
    retry: () => setAttempt(current => current + 1),
    create: async (product, line) => apply(await api.create(product, line)),
    upload: async (file, id) => apply(id ? await api.upload(id, file) : await api.create(file.name, lines[0], file)),
    analyze: async id => { apply(await api.analyze(id)) },
    readImage: api.image,
  }
  return <Store.Provider value={store}>{children}</Store.Provider>
}

function DemoProvider({ user, children }: { user: User; children: ReactNode }) {
  const [items, setItems] = useState(() => readInspections(demoKey))
  const [images, setImages] = useState<Record<string, InspectionImage>>({})
  const nextId = useRef(Math.max(815, ...items.map(item => Number(item.id.slice(2)))) + 1)
  const urls = useRef(new Map<string, string>())
  const mounted = useRef(true)

  useEffect(() => {
    try { localStorage.setItem(demoKey, JSON.stringify(items)) } catch {
      // The demo can still run when browser storage is unavailable.
    }
  }, [items])
  useEffect(() => {
    mounted.current = true
    const current = urls.current
    return () => {
      mounted.current = false
      for (const url of current.values()) URL.revokeObjectURL(url)
      current.clear()
    }
  }, [])

  function newInspection(product: string, line: string): Inspection {
    return {
      id: 'S-' + String(nextId.current++).padStart(4, '0'),
      product, line, operator: user.name, status: 'Ожидание', createdAt: new Date().toISOString(),
    }
  }

  async function create(product: string, line: string) {
    const item = newInspection(product, line)
    setItems(current => [item, ...current])
    return item
  }

  async function upload(file: File, id?: string) {
    if (file.type !== 'image/png' && file.type !== 'image/jpeg') throw new Error('Выберите изображение PNG или JPEG.')
    const url = URL.createObjectURL(file)
    const image = new Image()
    image.src = url
    try {
      await image.decode()
    } catch {
      URL.revokeObjectURL(url)
      throw new Error('Не удалось прочитать изображение. Выберите другой файл.')
    }
    const source = id ? items.find(entry => entry.id === id) : newInspection(file.name, lines[0])
    if (!source || !mounted.current) {
      URL.revokeObjectURL(url)
      throw new Error('Инспекция недоступна.')
    }
    const item: Inspection = {
      ...source, imageName: file.name, status: 'В работе',
      defects: undefined, completedAt: undefined, durationSeconds: undefined,
    }
    const previousUrl = urls.current.get(item.id)
    if (previousUrl) URL.revokeObjectURL(previousUrl)
    urls.current.set(item.id, url)
    setImages(current => ({ ...current, [item.id]: { url, width: image.naturalWidth, height: image.naturalHeight } }))
    setItems(current => id ? current.map(entry => entry.id === id ? item : entry) : [item, ...current])
    return item
  }

  async function analyze(id: string) {
    const start = performance.now()
    const source = urls.current.get(id)
    await new Promise(resolve => window.setTimeout(resolve, 750))
    if (!mounted.current || source !== urls.current.get(id)) return
    setItems(current => current.map(item => item.id === id && item.imageName
      ? {
          ...item,
          status: 'Завершено',
          completedAt: new Date().toISOString(),
          durationSeconds: (performance.now() - start) / 1000,
          defects: simulateDetection(item.imageName),
        }
      : item))
  }

  return <Store.Provider value={{ items, pending: false, error: '', retry: () => {}, create, upload, analyze, images }}>
    {children}
  </Store.Provider>
}

export function InspectionProvider({ session, user, onUnauthorized, children }: {
  session: Session; user: User; onUnauthorized: () => void; children: ReactNode
}) {
  return session.mode === 'demo' ? <DemoProvider user={user}>{children}</DemoProvider>
    : <ApiProvider token={session.token} onUnauthorized={onUnauthorized}>{children}</ApiProvider>
}

export function useInspectionImage(item: Inspection) {
  const { images, readImage } = useInspections()
  const { id, imageId, imageWidth, imageHeight } = item
  const [loaded, setLoaded] = useState<{ imageId: string; image?: InspectionImage; error?: string }>()
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!readImage || !imageId || !imageWidth || !imageHeight) return
    const controller = new AbortController()
    let url: string | undefined
    readImage(id, controller.signal).then(blob => {
      if (controller.signal.aborted) return
      url = URL.createObjectURL(blob)
      setLoaded({ imageId, image: { url, width: imageWidth, height: imageHeight } })
    }).catch((error: unknown) => {
      if (!controller.signal.aborted) {
        setLoaded({ imageId, error: error instanceof Error ? error.message : 'Изображение недоступно.' })
      }
    })
    return () => {
      controller.abort()
      if (url) URL.revokeObjectURL(url)
    }
  }, [readImage, id, imageId, imageWidth, imageHeight, attempt])

  const retry = useCallback(() => {
    setLoaded(undefined)
    setAttempt(current => current + 1)
  }, [])
  const current = loaded && loaded.imageId === imageId ? loaded : undefined
  return {
    image: images?.[id] ?? current?.image,
    error: current?.error,
    loading: !!imageId && !current,
    retry,
  }
}
