import type { ReactNode } from 'react'

type PrimaryButtonProps = {
  children: ReactNode
  onClick?: () => void
  variant?: 'primary' | 'secondary' | 'ghost'
  busy?: boolean
  size?: 'sm' | 'md' | 'lg'
  fullWidth?: boolean
  type?: 'button' | 'submit'
  disabled?: boolean
}

export function PrimaryButton({
  children,
  onClick,
  variant = 'primary',
  busy = false,
  size = 'md',
  fullWidth = false,
  type = 'button',
  disabled = false,
}: PrimaryButtonProps) {
  const classes = [
    'primary-btn',
    `primary-btn--${variant}`,
    `primary-btn--${size}`,
    fullWidth ? 'primary-btn--full' : '',
    busy ? 'primary-btn--busy' : '',
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button type={type} className={classes} onClick={onClick} disabled={disabled || busy}>
      {busy ? <span className="primary-btn__spinner" /> : null}
      <span className="primary-btn__label">{children}</span>
    </button>
  )
}
