type BadgeStatus = 'active' | 'idle' | 'profit' | 'loss' | 'approved' | 'pending' | 'rejected' | 'missed'

type StatusBadgeProps = {
  status: BadgeStatus
  label?: string
}

const defaultLabels: Record<BadgeStatus, string> = {
  active: 'Активен',
  idle: 'Пауза',
  profit: 'Прибыль',
  loss: 'Убыток',
  approved: 'Зачислено',
  pending: 'На проверке',
  rejected: 'Отклонено',
  missed: 'Пропущен',
}

export function StatusBadge({ status, label }: StatusBadgeProps) {
  return (
    <span className={`status-badge status-badge--${status}`}>
      {label ?? defaultLabels[status]}
    </span>
  )
}
