import { Plus } from 'lucide-react'

type TopBarProps = {
  showBalance?: boolean
  primaryBalance?: string
  secondaryBalance?: string | null
  onQuickTopup?: () => void
}

export function TopBar({
  showBalance = false,
  primaryBalance = '$0.00',
  secondaryBalance = null,
  onQuickTopup,
}: TopBarProps) {
  return (
    <header className="topbar">
      {showBalance ? (
        <div className="topbar-balance">
          <div className="topbar-balance__copy">
            <span className="topbar-balance__usd">{primaryBalance}</span>
            {secondaryBalance ? <span className="topbar-balance__local">{secondaryBalance}</span> : null}
          </div>
          <button type="button" className="topbar-balance__action" onClick={onQuickTopup} aria-label="Пополнить">
            <Plus size={14} strokeWidth={2.2} />
          </button>
        </div>
      ) : null}
      <div className="topbar-brand">
        <div className="brand-glyph" />
        <span className="topbar-name">skadi</span>
      </div>
    </header>
  )
}
