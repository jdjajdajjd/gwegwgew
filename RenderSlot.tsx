import { useState } from 'react'

export type RenderSlotName =
  | 'scanner-hero'
  | 'signals-empty'
  | 'onboarding-1'
  | 'onboarding-2'
  | 'onboarding-3'
  | 'verification'
  | 'topup'

type RenderSlotProps = {
  name: RenderSlotName
  size?: 'sm' | 'md' | 'lg' | 'fill'
  glow?: boolean
  className?: string
}

const fallbackConfig: Record<RenderSlotName, { gradient: string; animation: string }> = {
  'scanner-hero': {
    gradient: `
      radial-gradient(ellipse 70% 60% at 50% 55%, rgba(139, 111, 208, 0.38) 0%, transparent 65%),
      radial-gradient(ellipse 55% 45% at 60% 40%, rgba(91, 155, 213, 0.28) 0%, transparent 60%),
      radial-gradient(ellipse 40% 50% at 35% 65%, rgba(88, 190, 208, 0.18) 0%, transparent 55%)
    `,
    animation: 'slotFloat',
  },
  'signals-empty': {
    gradient: `
      radial-gradient(ellipse 60% 55% at 45% 52%, rgba(88, 190, 208, 0.32) 0%, transparent 62%),
      radial-gradient(ellipse 45% 40% at 65% 40%, rgba(78, 201, 138, 0.18) 0%, transparent 55%),
      radial-gradient(ellipse 35% 45% at 30% 60%, rgba(91, 155, 213, 0.14) 0%, transparent 50%)
    `,
    animation: 'slotFloat',
  },
  'onboarding-1': {
    gradient: `
      radial-gradient(ellipse 65% 60% at 50% 50%, rgba(201, 109, 172, 0.42) 0%, transparent 65%),
      radial-gradient(ellipse 50% 45% at 65% 38%, rgba(139, 111, 208, 0.3) 0%, transparent 58%),
      radial-gradient(ellipse 40% 50% at 32% 64%, rgba(91, 155, 213, 0.18) 0%, transparent 52%)
    `,
    animation: 'slotFloat',
  },
  'onboarding-2': {
    gradient: `
      radial-gradient(ellipse 65% 58% at 50% 50%, rgba(91, 155, 213, 0.4) 0%, transparent 64%),
      radial-gradient(ellipse 48% 44% at 62% 40%, rgba(88, 190, 208, 0.28) 0%, transparent 56%),
      radial-gradient(ellipse 38% 48% at 34% 62%, rgba(78, 201, 138, 0.16) 0%, transparent 50%)
    `,
    animation: 'slotFloat',
  },
  'onboarding-3': {
    gradient: `
      radial-gradient(ellipse 62% 56% at 50% 50%, rgba(139, 111, 208, 0.36) 0%, transparent 63%),
      radial-gradient(ellipse 48% 42% at 60% 38%, rgba(201, 109, 172, 0.26) 0%, transparent 55%),
      radial-gradient(ellipse 36% 46% at 35% 63%, rgba(88, 190, 208, 0.16) 0%, transparent 50%)
    `,
    animation: 'slotFloat',
  },
  verification: {
    gradient: `
      radial-gradient(ellipse 60% 55% at 50% 50%, rgba(139, 111, 208, 0.38) 0%, transparent 62%),
      radial-gradient(ellipse 44% 40% at 63% 38%, rgba(201, 109, 172, 0.24) 0%, transparent 54%),
      radial-gradient(ellipse 34% 44% at 34% 63%, rgba(91, 155, 213, 0.14) 0%, transparent 48%)
    `,
    animation: 'slotFloat',
  },
  topup: {
    gradient: `
      radial-gradient(ellipse 62% 56% at 50% 50%, rgba(91, 155, 213, 0.38) 0%, transparent 63%),
      radial-gradient(ellipse 46% 42% at 62% 38%, rgba(88, 190, 208, 0.28) 0%, transparent 55%),
      radial-gradient(ellipse 36% 46% at 33% 63%, rgba(78, 201, 138, 0.16) 0%, transparent 50%)
    `,
    animation: 'slotFloat',
  },
}

const sizeClass: Record<NonNullable<RenderSlotProps['size']>, string> = {
  sm: 'render-slot--sm',
  md: 'render-slot--md',
  lg: 'render-slot--lg',
  fill: 'render-slot--fill',
}

export function RenderSlot({ name, size = 'md', glow = false, className = '' }: RenderSlotProps) {
  const [imgFailed, setImgFailed] = useState(false)
  const config = fallbackConfig[name]
  const classes = ['render-slot', sizeClass[size], glow ? 'render-slot--glow' : '', className].filter(Boolean).join(' ')

  if (imgFailed) {
    return (
      <div
        className={classes}
        data-slot={name}
        style={{
          background: config.gradient,
          animationName: config.animation,
        }}
      />
    )
  }

  return (
    <div className={classes} data-slot={name}>
      <img
        src={`/renders/${name}.webp`}
        alt=""
        draggable={false}
        onError={() => setImgFailed(true)}
        style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
      />
    </div>
  )
}
