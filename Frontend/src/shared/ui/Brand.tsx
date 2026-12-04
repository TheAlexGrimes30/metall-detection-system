export function Brand({ eyebrow = 'DETECTION SYSTEM' }: { eyebrow?: string }) {
  return <div className="brand">
    <div className="brand-name"><span className="brand-mark" aria-hidden="true" />NovoForge AI</div>
    <span className="brand-caption">{eyebrow}</span>
  </div>
}
