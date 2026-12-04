import { useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { createApp, h, shallowRef } from 'vue'
import { useInspections } from '../../../entities/inspection'
import AnalyticsPage from './AnalyticsPage.vue'

export default function AnalyticsHost() {
  const { items } = useInspections()
  const container = useRef<HTMLDivElement>(null)
  const source = useRef(shallowRef(items))
  const navigate = useNavigate()

  useEffect(() => {
    const app = createApp({ render: () => h(AnalyticsPage, { items: source.current.value, onOpen: navigate }) })
    app.mount(container.current!)
    return () => app.unmount()
  }, [navigate])

  useEffect(() => {
    source.current.value = items
  }, [items])

  return <div className="analytics-page" ref={container} />
}
