import type { ReactNode } from 'react'

type GlassCardProps = {
  children: ReactNode
  className?: string
  glow?: 'blue' | 'green' | 'red' | 'violet' | 'none'
  size?: 'default' | 'hero'
  onClick?: () => void
}

export function GlassCard({ children, className = '', glow = 'none', size = 'default', onClick }: GlassCardProps) {
  const glowClass = glow !== 'none' ? `glass-card--glow-${glow}` : ''
  const sizeClass = size === 'hero' ? 'glass-card--hero' : ''
  const classes = ['glass-card', glowClass, sizeClass, className].filter(Boolean).join(' ')

  return (
    <div className={classes} onClick={onClick} role={onClick ? 'button' : undefined}>
      {children}
    </div>
  )
}
