import { useEffect, useRef, type CSSProperties } from 'react'
import { Compass, Home, Settings, UserRound } from 'lucide-react'
import type { TabId } from '../../lib/skadiApp'

const navItems = [
  { id: 'home' as TabId, label: 'Главная', icon: Home },
  { id: 'signals' as TabId, label: 'Сигналы', icon: Compass },
  { id: 'profile' as TabId, label: 'Профиль', icon: UserRound },
  { id: 'settings' as TabId, label: 'Настройки', icon: Settings },
]

type BottomNavProps = {
  active: TabId
  onChange: (id: TabId) => void
}

export function BottomNav({ active, onChange }: BottomNavProps) {
  const activeIndex = navItems.findIndex((item) => item.id === active)
  const textRefs = useRef<(HTMLElement | null)[]>([])
  const itemRefs = useRef<(HTMLButtonElement | null)[]>([])

  useEffect(() => {
    const setLineWidth = () => {
      const activeItemElement = itemRefs.current[activeIndex]
      const activeTextElement = textRefs.current[activeIndex]
      if (!activeItemElement || !activeTextElement) return
      activeItemElement.style.setProperty('--lineWidth', `${activeTextElement.offsetWidth}px`)
    }

    setLineWidth()
    window.addEventListener('resize', setLineWidth)
    return () => window.removeEventListener('resize', setLineWidth)
  }, [activeIndex])

  return (
    <nav className="menu" role="navigation">
      {navItems.map(({ id, label, icon: IconComponent }, index) => {
        const isActive = index === activeIndex
        return (
          <button
            key={id}
            type="button"
            className={`menu__item${isActive ? ' active' : ''}`}
            onClick={() => onChange(id)}
            ref={(element) => { itemRefs.current[index] = element }}
            style={{ '--lineWidth': '0px' } as CSSProperties}
          >
            <div className="menu__icon">
              <IconComponent className="icon" size={19} strokeWidth={1.75} />
            </div>
            <strong
              className={`menu__text${isActive ? ' active' : ''}`}
              ref={(element) => { textRefs.current[index] = element }}
            >
              {label}
            </strong>
          </button>
        )
      })}
    </nav>
  )
}
