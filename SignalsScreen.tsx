import { ChevronRight } from 'lucide-react'
import boltIcon from '../assets/icons/black-chrome/bolt.png'
import { DecorativeChromeAsset } from '../components/ui/DecorativeChromeAsset'
import { SectionHeader } from '../components/ui/SectionHeader'
import { StatusBadge } from '../components/ui/StatusBadge'
import {
  dealsFilterLabels,
  getSearchRiskLabel,
  type AppState,
  type Action,
  type Deal,
} from '../lib/skadiApp'

const dealFilters = ['all', 'today', 'profit', 'loss'] as const

type SignalsScreenProps = {
  state: AppState
  dispatch: React.Dispatch<Action>
  filteredDeals: Deal[]
}

export function SignalsScreen({ state, dispatch, filteredDeals }: SignalsScreenProps) {
  return (
    <>
      <div className="signals-banner">
        <div className="signals-banner__left">
          <span className={`scanner-dot${state.scannerActive ? ' active' : ' idle'}`} />
          <span className="signals-banner__label">
            {state.scannerActive ? 'Поиск активен' : 'Поиск приостановлен'}
          </span>
        </div>
        <span className={`mode-pill${state.scannerActive ? ' active' : ''}`}>
          {getSearchRiskLabel(state.searchPrefs.riskMode)}
        </span>
      </div>

      <div className="chips-row">
        {dealFilters.map((filter) => (
          <button
            key={filter}
            type="button"
            className={`chip${state.dealsFilter === filter ? ' active' : ''}`}
            onClick={() => dispatch({ type: 'setDealsFilter', filter })}
          >
            {dealsFilterLabels[filter]}
          </button>
        ))}
      </div>

      <SectionHeader
        label="Сигналы"
        action="Настроить"
        onAction={() => dispatch({ type: 'setTab', tab: 'settings' })}
      />

      {filteredDeals.length === 0 ? (
        <div className="signals-empty">
          <div className="signals-empty__slot">
            <DecorativeChromeAsset
              src={boltIcon}
              alt="Signal pulse"
              size="xl"
              position="center"
              className="signals-empty__asset"
            />
          </div>
          <div className="signals-empty__text">
            <h4>{state.scannerActive ? 'Сигналов пока нет' : 'Поиск не запущен'}</h4>
            <p>
              {state.scannerActive
                ? 'Сканер уже в работе. Как только рынок даст сильное движение, вход появится здесь.'
                : 'Запустите сканер на главной, чтобы лента начала собирать сигналы.'}
            </p>
          </div>
        </div>
      ) : (
        <div className="signal-list">
          {filteredDeals.map((deal) => (
            <article key={deal.id} className="signal-card">
              <div className="signal-card__main">
                <span className="signal-card__pair">{deal.pair}</span>
                <span className="signal-card__time">{deal.time}</span>
              </div>
              <div className="signal-card__right">
                <StatusBadge
                  status={deal.pnlUsd === null ? 'missed' : deal.pnlUsd > 0 ? 'profit' : 'loss'}
                  label={
                    deal.pnlUsd === null
                      ? 'Без PnL'
                      : `${deal.pnlUsd > 0 ? '+' : ''}$${deal.pnlUsd}`
                  }
                />
                <ChevronRight size={14} strokeWidth={1.75} className="signal-card__arrow" />
              </div>
            </article>
          ))}
        </div>
      )}
    </>
  )
}
