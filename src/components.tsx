import { memo } from 'react'

export const StatusPill = memo(function StatusPill({ ok, label }: { ok?: boolean; label: string }) {
  return <span className={ok ? 'status-pill ok' : 'status-pill'}>{label}</span>
})

export const EmptyPanel = memo(function EmptyPanel({ title, text }: { title: string; text: string }) {
  return (
    <div className="panel-grid">
      <section className="config-card wide">
        <h2>{title}</h2>
        <p>{text}</p>
        <span className="dev-tag">Em desenvolvimento</span>
      </section>
    </div>
  )
})
