import rocketIcon from '../assets/icons/black-chrome/rocket.png'
import boltIcon from '../assets/icons/black-chrome/bolt.png'
import { RenderSlot } from '../components/slots/RenderSlot'
import { DecorativeChromeAsset } from '../components/ui/DecorativeChromeAsset'
import { SectionHeader } from '../components/ui/SectionHeader'
import { StatusBadge } from '../components/ui/StatusBadge'
import type { AppState, Deal } from '../lib/skadiApp'

type HomeScreenProps = {
  state: AppState
  scannerBusy: boolean
  homeDeals: Deal[]
  scannerHeadline: string
  scannerText: string
  handleScannerToggle: () => void
}

export function HomeScreen({
  state,
  scannerBusy,
  homeDeals,
  scannerHeadline,
  scannerText,
  handleScannerToggle,
}: HomeScreenProps) {
  return (
    <>
      <section className={`hero-card${state.scannerActive ? ' active' : ' idle'}${scannerBusy ? ' busy' : ''}`}>
        <div className="hero-card__glow" />
        <div className="hero-card__body hero-card__body--split">
          <div className="hero-card__copy">
            <div className="hero-card__controls">
              <div className="scanner-state">
                <span className={`scanner-dot${state.scannerActive ? ' active' : ' idle'}`} />
                <span>{state.scannerActive ? 'Сканер активен' : 'Сканер неактивен'}</span>
              </div>
              <button
                type="button"
                className={`scanner-cta${scannerBusy ? ' busy' : ''}`}
                onClick={handleScannerToggle}
              >
                <span className="scanner-cta__label">
                  {scannerBusy
                    ? state.scannerActive ? 'Остановка' : 'Запуск'
                    : state.scannerActive ? 'Остановить' : 'Запустить'}
                </span>
                <span className="scanner-cta__visual">
                  <span className="scanner-cta__ring" />
                  <span className="scanner-cta__core" />
                </span>
              </button>
            </div>

            <div className="hero-card__text">
              <h2 className="hero-card__headline">{scannerHeadline}</h2>
              <p className="hero-card__desc">{scannerText}</p>
            </div>
          </div>

          <div className="hero-card__art">
            <div className="hero-card__render-area">
              <RenderSlot name="scanner-hero" size="fill" glow={state.scannerActive} />
            </div>
            <DecorativeChromeAsset
              src={rocketIcon}
              alt="Scanner launch"
              size="xl"
              position="bottom-right"
              className="hero-card__asset"
              priority
            />
          </div>
        </div>
      </section>

      <section className="home-signals">
        <SectionHeader label="Сигналы" />

        {homeDeals.length === 0 ? (
          <div className="home-signals__empty-layout">
            <div className="home-signals__empty-copy">
              <p className="home-signals__empty-title">
                {state.scannerActive ? 'Ждём первый сильный импульс' : 'История появится после запуска'}
              </p>
              <p className="home-signals__empty">
                {state.scannerActive
                  ? 'Как только сканер увидит сильное движение, сигнал появится здесь в первую очередь.'
                  : 'Запустите сканер, и блок начнёт расти вниз по мере появления новых входов.'}
              </p>
            </div>
            <div className="home-signals__empty-art">
              <DecorativeChromeAsset
                src={boltIcon}
                alt="Signal pulse"
                size="lg"
                position="center"
                className="home-signals__empty-asset"
              />
            </div>
          </div>
        ) : (
          <div className="signal-rows">
            {homeDeals.slice(0, 3).map((deal) => (
              <article key={deal.id} className="signal-row">
                <div className="signal-row__left">
                  <span className="signal-row__pair">{deal.pair}</span>
                  <span className="signal-row__time">{deal.time}</span>
                </div>
                <StatusBadge
                  status={deal.pnlUsd === null ? 'missed' : deal.pnlUsd > 0 ? 'profit' : 'loss'}
                  label={
                    deal.pnlUsd === null
                      ? 'Пропущен'
                      : `${deal.pnlUsd > 0 ? '+' : ''}$${deal.pnlUsd}`
                  }
                />
              </article>
            ))}
          </div>
        )}
      </section>
    </>
  )
}
