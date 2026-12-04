import type { ReactNode } from 'react'

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return <header className="page-header">
    <div><h1>{title}</h1><p>Metal Detection System · Контроль качества металлопроката</p></div>
    {children}
  </header>
}
