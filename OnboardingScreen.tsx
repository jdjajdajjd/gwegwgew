import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import useEmblaCarousel from 'embla-carousel-react'
import rocketIcon from '../assets/icons/black-chrome/rocket.png'
import banknotesIcon from '../assets/icons/black-chrome/banknotes.png'
import shieldIcon from '../assets/icons/black-chrome/shield.png'
import { DecorativeChromeAsset } from '../components/ui/DecorativeChromeAsset'

type OnboardingSlide = {
  id: string
  title: string
  text: string
  assetSrc: string
  assetAlt: string
  accentClass: string
}

const onboardingSlides: OnboardingSlide[] = [
  {
    id: 'intro',
    title: 'Skadi ищет сильные входы.',
    text: 'Запуск сканера открывает спокойный поток самых важных движений.',
    assetSrc: rocketIcon,
    assetAlt: 'Scanner launch',
    accentClass: 'ob-accent--money',
  },
  {
    id: 'clarity',
    title: 'Только то, что стоит открыть.',
    text: 'Сканер убирает шум и оставляет сделки, где действительно есть потенциал.',
    assetSrc: banknotesIcon,
    assetAlt: 'Signal value',
    accentClass: 'ob-accent--bolt',
  },
  {
    id: 'start',
    title: 'Доступ, баланс и контроль в одном месте.',
    text: 'Рабочий терминал, где сигналы, деньги и статус аккаунта собраны вместе.',
    assetSrc: shieldIcon,
    assetAlt: 'Protected access',
    accentClass: 'ob-accent--shield',
  },
]

type OnboardingScreenProps = {
  onFinish: () => void
}

export function OnboardingScreen({ onFinish }: OnboardingScreenProps) {
  const [emblaRef, emblaApi] = useEmblaCarousel({ loop: false })
  const [activeIndex, setActiveIndex] = useState(0)

  useEffect(() => {
    if (!emblaApi) return
    const onSelect = () => setActiveIndex(emblaApi.selectedScrollSnap())
    onSelect()
    emblaApi.on('select', onSelect)
    return () => {
      emblaApi.off('select', onSelect)
    }
  }, [emblaApi])

  const slide = onboardingSlides[activeIndex]
  const isFirst = activeIndex === 0
  const isLast = activeIndex === onboardingSlides.length - 1

  return (
    <div className="ob-shell">
      <div className={`ob-ambient ${slide.accentClass}`} />

      <div className="ob-progress">
        {onboardingSlides.map((item, index) => (
          <button
            key={item.id}
            type="button"
            aria-label={`Шаг ${index + 1}`}
            className={`ob-prog-seg${index === activeIndex ? ' active' : index < activeIndex ? ' done' : ''}`}
            onClick={() => emblaApi?.scrollTo(index)}
          />
        ))}
      </div>

      <div className="ob-viewport" ref={emblaRef}>
        <div className="ob-track">
          {onboardingSlides.map((item, index) => (
            <div key={item.id} className={`ob-slide ob-slide--${index + 1}`}>
              <div className="ob-slide-art">
                <DecorativeChromeAsset
                  src={item.assetSrc}
                  alt={item.assetAlt}
                  size="xl"
                  position="center"
                  className="ob-slide-art__asset"
                  priority={index === 0}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={slide.id}
          className="ob-content"
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -12 }}
          transition={{ duration: 0.22, ease: 'easeOut' }}
        >
          <h1>{slide.title}</h1>
          <p>{slide.text}</p>
        </motion.div>
      </AnimatePresence>

      <div className="ob-actions">
        <button
          type="button"
          className="ob-btn-primary"
          onClick={isLast ? onFinish : () => emblaApi?.scrollNext()}
        >
          {isLast ? 'Открыть' : 'Далее'}
        </button>
        <div className="ob-sub-actions">
          {!isFirst && (
            <button type="button" className="ob-btn-ghost" onClick={() => emblaApi?.scrollPrev()}>
              Назад
            </button>
          )}
          {!isLast && (
            <button type="button" className="ob-btn-ghost" onClick={onFinish}>
              Пропустить
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
