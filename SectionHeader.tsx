type SectionHeaderProps = {
  label: string
  action?: string
  onAction?: () => void
}

export function SectionHeader({ label, action, onAction }: SectionHeaderProps) {
  return (
    <div className="section-header">
      <div className="section-header__left">
        <span className="section-header__label">{label}</span>
      </div>
      {action && onAction && (
        <button type="button" className="section-header__action" onClick={onAction}>
          {action}
        </button>
      )}
    </div>
  )
}
