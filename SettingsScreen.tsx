import { useMemo, useState } from 'react'
import { ChevronLeft, ChevronRight, Globe2, Headphones, Search, SlidersHorizontal, Wallet } from 'lucide-react'
import { getTelegramWebApp } from '../lib/telegram'
import {
  currencyConvertUsd,
  exchangeDisplayNames,
  formatLocalCurrency,
  getSearchRiskLabel,
  getTargetProfileLabel,
  type AppState,
  type Action,
  type Currency,
  type ExchangeId,
  type ExchangesMode,
  type RiskMode,
  type TargetProfile,
} from '../lib/skadiApp'

const currencyCards: Currency[] = ['USD', 'EUR', 'RUB', 'UAH']
const riskOptions: RiskMode[] = ['conservative', 'balanced', 'aggressive']
const targetOptions: TargetProfile[] = ['x1.8-x2.5', 'x2.5-x4.0', 'x4.0-x6.0']
const presetOptions: Exclude<ExchangesMode, 'custom'>[] = ['all', 'top3', 'top5']
const exchangeOptions: ExchangeId[] = ['binance', 'bybit', 'okx', 'bingx', 'mexc', 'kucoin']

type SettingsSectionId = 'hub' | 'scanner' | 'exchanges' | 'currency' | 'interface' | 'support'

function SegmentedControl<T extends string>({
  value,
  options,
  getLabel,
  onChange,
}: {
  value: T
  options: readonly T[]
  getLabel: (v: T) => string
  onChange: (v: T) => void
}) {
  return (
    <div className="segmented">
      {options.map((option) => (
        <button
          key={option}
          type="button"
          className={`segmented__item${value === option ? ' active' : ''}`}
          onClick={() => onChange(option)}
        >
          {getLabel(option)}
        </button>
      ))}
    </div>
  )
}

type SettingsRowProps = {
  icon: React.ReactNode
  title: string
  summary: string
  onClick: () => void
}

function SettingsEntryRow({ icon, title, summary, onClick }: SettingsRowProps) {
  return (
    <button type="button" className="settings-entry" onClick={onClick}>
      <span className="settings-entry__icon">{icon}</span>
      <span className="settings-entry__copy">
        <strong>{title}</strong>
        <span>{summary}</span>
      </span>
      <ChevronRight size={16} strokeWidth={1.9} className="settings-entry__arrow" />
    </button>
  )
}

type SettingsScreenProps = {
  state: AppState
  dispatch: React.Dispatch<Action>
}

export function SettingsScreen({ state, dispatch }: SettingsScreenProps) {
  const webApp = getTelegramWebApp()
  const [activeSection, setActiveSection] = useState<SettingsSectionId>('hub')

  const selectedExchangeNames = useMemo(
    () => state.searchPrefs.selectedExchanges.map((item) => exchangeDisplayNames[item]),
    [state.searchPrefs.selectedExchanges]
  )

  const exchangeSummary =
    state.searchPrefs.selectedExchanges.length === exchangeOptions.length
      ? 'Все площадки'
      : state.searchPrefs.selectedExchanges.length === 0
        ? 'Выбор не задан'
        : selectedExchangeNames.join(', ')

  const openSupport = () => {
    if (!state.supportUsername) return
    const username = state.supportUsername.replace('@', '')
    const url = `https://t.me/${username}`
    if (webApp) {
      webApp.openTelegramLink(url)
      return
    }
    window.open(url, '_blank', 'noopener,noreferrer')
  }

  const renderHub = () => (
    <div className="settings-hub">
      <div className="settings-hero">
        <span className="settings-hero__eyebrow">Настройки</span>
        <h3 className="settings-hero__title">Точный контроль без лишнего шума</h3>
        <p className="settings-hero__text">Параметры сканера, бирж, валюты и интерфейса собраны в отдельные разделы.</p>
      </div>

      <div className="settings-entry-list">
        <SettingsEntryRow
          icon={<Search size={18} strokeWidth={1.9} />}
          title="Сканер"
          summary={`${getSearchRiskLabel(state.searchPrefs.riskMode)} · ${getTargetProfileLabel(state.searchPrefs.targetProfile)}`}
          onClick={() => setActiveSection('scanner')}
        />
        <SettingsEntryRow
          icon={<Globe2 size={18} strokeWidth={1.9} />}
          title="Биржи"
          summary={exchangeSummary}
          onClick={() => setActiveSection('exchanges')}
        />
        <SettingsEntryRow
          icon={<Wallet size={18} strokeWidth={1.9} />}
          title="Валюта"
          summary={state.user.currency}
          onClick={() => setActiveSection('currency')}
        />
        <SettingsEntryRow
          icon={<SlidersHorizontal size={18} strokeWidth={1.9} />}
          title="Интерфейс"
          summary={`${state.strongOnly ? 'Только сильные' : 'Все сигналы'} · ${state.calmInterface ? 'Спокойный вид' : 'Полный вид'}`}
          onClick={() => setActiveSection('interface')}
        />
        <SettingsEntryRow
          icon={<Headphones size={18} strokeWidth={1.9} />}
          title="Поддержка"
          summary={state.supportUsername ?? 'Подключится позже'}
          onClick={() => setActiveSection('support')}
        />
      </div>
    </div>
  )

  const renderScanner = () => (
    <div className="settings-detail">
      <div className="settings-detail__card settings-detail__card--wide">
        <div className="settings-detail__head">
          <span>Риск</span>
          <strong>{getSearchRiskLabel(state.searchPrefs.riskMode)}</strong>
        </div>
        <SegmentedControl
          value={state.searchPrefs.riskMode}
          options={riskOptions}
          getLabel={getSearchRiskLabel}
          onChange={(value) => dispatch({ type: 'setRiskMode', value })}
        />
      </div>

      <div className="settings-detail__card settings-detail__card--wide">
        <div className="settings-detail__head">
          <span>Цель</span>
          <strong>{getTargetProfileLabel(state.searchPrefs.targetProfile)}</strong>
        </div>
        <SegmentedControl
          value={state.searchPrefs.targetProfile}
          options={targetOptions}
          getLabel={getTargetProfileLabel}
          onChange={(value) => dispatch({ type: 'setTargetProfile', value })}
        />
      </div>

      <div className="settings-detail__card settings-detail__card--wide">
        <div className="settings-detail__head">
          <span>Окно поиска</span>
          <strong>{state.searchPrefs.scanWindowSec} сек</strong>
        </div>
        <input
          className="range-slider"
          type="range"
          min={15}
          max={60}
          step={1}
          value={state.searchPrefs.scanWindowSec}
          onChange={(event) => dispatch({ type: 'setScanWindow', value: Number(event.target.value) })}
        />
        <div className="range-labels range-labels--wide">
          <span className={state.searchPrefs.scanWindowSec <= 20 ? 'active' : ''}>15 сек</span>
          <span className={state.searchPrefs.scanWindowSec > 20 && state.searchPrefs.scanWindowSec < 45 ? 'active' : ''}>
            {state.searchPrefs.scanWindowSec} сек
          </span>
          <span className={state.searchPrefs.scanWindowSec >= 45 ? 'active' : ''}>60 сек</span>
        </div>
      </div>
    </div>
  )

  const renderExchanges = () => (
    <div className="settings-detail">
      <div className="settings-detail__card settings-detail__card--wide">
        <div className="settings-detail__head">
          <span>Пресеты</span>
          <strong>{state.searchPrefs.selectedExchanges.length} выбрано</strong>
        </div>
        <div className="segmented">
          {presetOptions.map((option) => (
            <button
              key={option}
              type="button"
              className={`segmented__item${state.searchPrefs.exchangesMode === option ? ' active' : ''}`}
              onClick={() => dispatch({ type: 'setExchangesMode', value: option })}
            >
              {option === 'all' ? 'Все' : option === 'top3' ? 'Топ-3' : 'Топ-5'}
            </button>
          ))}
        </div>
      </div>

      <div className="settings-detail__card settings-detail__card--wide">
        <div className="settings-detail__head">
          <span>Биржи</span>
          <strong>{exchangeSummary}</strong>
        </div>
        <div className="exchange-chip-grid">
          {exchangeOptions.map((exchange) => {
            const active = state.searchPrefs.selectedExchanges.includes(exchange)
            return (
              <button
                key={exchange}
                type="button"
                className={`exchange-chip${active ? ' active' : ''}`}
                onClick={() => dispatch({ type: 'toggleExchange', value: exchange })}
              >
                <span className="exchange-chip__mark">{exchangeDisplayNames[exchange].slice(0, 1)}</span>
                <span>{exchangeDisplayNames[exchange]}</span>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )

  const renderCurrency = () => (
    <div className="settings-detail">
      <div className="settings-detail__card settings-detail__card--wide">
        <div className="settings-detail__head">
          <span>Основная валюта</span>
          <strong>{state.user.currency}</strong>
        </div>
        <div className="currency-grid">
          {currencyCards.map((item) => (
            <button
              key={item}
              type="button"
              className={`currency-card${state.user.currency === item ? ' active' : ''}`}
              onClick={() => dispatch({ type: 'setCurrency', currency: item })}
            >
              <span className="currency-card__code">{item}</span>
              <strong className="currency-card__amount">
                {formatLocalCurrency(currencyConvertUsd(150, item), item)}
              </strong>
            </button>
          ))}
        </div>
      </div>
    </div>
  )

  const renderInterface = () => (
    <div className="settings-detail">
      <div className="settings-detail__card settings-detail__card--wide">
        <div className="toggle-row">
          <div className="toggle-row__label">
            <h4 className="toggle-row__title">Только сильные сигналы</h4>
            <span className="toggle-row__note">Оставлять в ленте только уверенные входы.</span>
          </div>
          <button
            type="button"
            className={`toggle${state.strongOnly ? ' active' : ''}`}
            onClick={() => dispatch({ type: 'toggleStrongOnly' })}
            aria-label="Переключить сильные сигналы"
          >
            <span />
          </button>
        </div>
        <div className="toggle-row">
          <div className="toggle-row__label">
            <h4 className="toggle-row__title">Спокойный интерфейс</h4>
            <span className="toggle-row__note">Меньше визуального шума и мягче акценты.</span>
          </div>
          <button
            type="button"
            className={`toggle${state.calmInterface ? ' active' : ''}`}
            onClick={() => dispatch({ type: 'toggleCalmInterface' })}
            aria-label="Переключить спокойный интерфейс"
          >
            <span />
          </button>
        </div>
      </div>
    </div>
  )

  const renderSupport = () => (
    <div className="settings-detail">
      <div className="support-panel">
        <div className="support-panel__info">
          <span className="support-panel__label">Связь</span>
          <span className="support-panel__handle">{state.supportUsername ?? 'Подключится позже'}</span>
        </div>
        <button
          type="button"
          className="support-panel__button"
          onClick={openSupport}
          disabled={!state.supportUsername}
        >
          Открыть
        </button>
      </div>
    </div>
  )

  return (
    <>
      {activeSection === 'hub' ? (
        renderHub()
      ) : (
        <div className="settings-panel">
          <button type="button" className="settings-back" onClick={() => setActiveSection('hub')}>
            <ChevronLeft size={16} strokeWidth={2} />
            Назад
          </button>

          {activeSection === 'scanner' && renderScanner()}
          {activeSection === 'exchanges' && renderExchanges()}
          {activeSection === 'currency' && renderCurrency()}
          {activeSection === 'interface' && renderInterface()}
          {activeSection === 'support' && renderSupport()}
        </div>
      )}
    </>
  )
}
