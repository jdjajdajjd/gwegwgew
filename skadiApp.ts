export type TabId = 'home' | 'signals' | 'profile' | 'settings'
export type PanelId =
  | 'search'
  | 'topup'
  | 'history'
  | 'withdraw'
  | 'verification'
  | 'referrals'
  | 'support'

export type Currency = 'USD' | 'EUR' | 'RUB' | 'UAH'
export type RiskMode = 'conservative' | 'balanced' | 'aggressive'
export type TargetProfile = 'x1.8-x2.5' | 'x2.5-x4.0' | 'x4.0-x6.0'
export type ExchangesMode = 'top3' | 'top5' | 'all' | 'custom'
export type ExchangeId = 'binance' | 'bybit' | 'okx' | 'bingx' | 'mexc' | 'kucoin'
export type PaymentMethod = 'cryptobot' | 'manual' | 'verification'
export type PaymentStatus = 'awaiting_payment' | 'pending_review' | 'approved' | 'rejected'
export type VerificationStatus = 'none' | 'verified'
export type VerificationMethod = 'none' | 'paid' | 'referrals'
export type DealsFilter = 'all' | 'today' | 'profit' | 'loss'
export type PaymentFilter = 'all' | 'approved' | 'pending_review' | 'awaiting_payment' | 'rejected'

export type SearchPrefs = {
  riskMode: RiskMode
  targetProfile: TargetProfile
  scanWindowSec: number
  exchangesMode: ExchangesMode
  selectedExchanges: ExchangeId[]
}

export type AppUser = {
  id: number | null
  firstName: string | null
  username: string | null
  balanceUsd: number | null
  acceptedTerms: boolean
  currency: Currency
}

export type Deal = {
  id: string
  pair: string
  pnlUsd: number | null
  time: string
  day: 'today' | 'older'
}

export type Payment = {
  id: string
  method: PaymentMethod
  currency: string
  amount: number | null
  status: PaymentStatus
  createdAt: string | null
}

export type Verification = {
  status: VerificationStatus
  method: VerificationMethod
  feeUsd: number
  requiredReferrals: number
  minBalanceUsd: number
  qualifiedReferrals: number
  inviteLink: string | null
}

export type AppState = {
  activeTab: TabId
  activePanel: PanelId | null
  onboardingComplete: boolean
  scannerActive: boolean
  strongOnly: boolean
  calmInterface: boolean
  user: AppUser
  supportUsername: string | null
  searchPrefs: SearchPrefs
  verification: Verification
  dealsFilter: DealsFilter
  paymentFilter: PaymentFilter
  deals: Deal[]
  payments: Payment[]
}

export type Action =
  | { type: 'completeOnboarding' }
  | { type: 'setTab'; tab: TabId }
  | { type: 'openPanel'; panel: PanelId }
  | { type: 'closePanel' }
  | { type: 'toggleScanner' }
  | { type: 'toggleStrongOnly' }
  | { type: 'toggleCalmInterface' }
  | { type: 'setCurrency'; currency: Currency }
  | { type: 'setRiskMode'; value: RiskMode }
  | { type: 'setTargetProfile'; value: TargetProfile }
  | { type: 'setScanWindow'; value: SearchPrefs['scanWindowSec'] }
  | { type: 'setExchangesMode'; value: ExchangesMode }
  | { type: 'toggleExchange'; value: ExchangeId }
  | { type: 'cycleRiskMode' }
  | { type: 'cycleTargetProfile' }
  | { type: 'cycleScanWindow' }
  | { type: 'cycleExchangesMode' }
  | { type: 'setDealsFilter'; filter: DealsFilter }
  | { type: 'setPaymentFilter'; filter: PaymentFilter }
  | {
      type: 'hydrateTelegramUser'
      payload: Pick<AppUser, 'id' | 'firstName' | 'username'>
    }

const riskModes: RiskMode[] = ['conservative', 'balanced', 'aggressive']
const targetProfiles: TargetProfile[] = ['x1.8-x2.5', 'x2.5-x4.0', 'x4.0-x6.0']
const exchangesModes: Exclude<ExchangesMode, 'custom'>[] = ['top3', 'top5', 'all']
const allExchanges: ExchangeId[] = ['binance', 'bybit', 'okx', 'bingx', 'mexc', 'kucoin']

export const exchangeSets: Record<Exclude<ExchangesMode, 'custom'>, ExchangeId[]> = {
  top3: ['binance', 'bybit', 'okx'],
  top5: ['binance', 'bybit', 'okx', 'bingx', 'mexc'],
  all: allExchanges,
}

export const exchangeDisplayNames: Record<ExchangeId, string> = {
  binance: 'Binance',
  bybit: 'Bybit',
  okx: 'OKX',
  bingx: 'BingX',
  mexc: 'MEXC',
  kucoin: 'KuCoin',
}

export const paymentStatusLabels: Record<PaymentStatus, string> = {
  awaiting_payment: 'Ожидает оплаты',
  pending_review: 'На проверке',
  approved: 'Зачислен',
  rejected: 'Отклонён',
}

export const dealsFilterLabels: Record<DealsFilter, string> = {
  all: 'Все',
  today: 'Сегодня',
  profit: 'Плюс',
  loss: 'Минус',
}

export const paymentFilterLabels: Record<PaymentFilter, string> = {
  all: 'Все',
  approved: 'Зачислен',
  pending_review: 'На проверке',
  awaiting_payment: 'Ожидает',
  rejected: 'Отклонён',
}

function cycleValue<T>(current: T, values: readonly T[]) {
  const currentIndex = values.indexOf(current)
  return values[(currentIndex + 1) % values.length]
}

function getPresetFromSelected(selectedExchanges: ExchangeId[]): ExchangesMode {
  const preset = (Object.entries(exchangeSets) as [Exclude<ExchangesMode, 'custom'>, ExchangeId[]][])
    .find(([, exchanges]) =>
      exchanges.length === selectedExchanges.length &&
      exchanges.every((item) => selectedExchanges.includes(item))
    )?.[0]

  return preset ?? 'custom'
}

export function currencyConvertUsd(amountUsd: number, target: Currency) {
  const rates: Record<Currency, number> = {
    USD: 1,
    EUR: 0.92,
    RUB: 100,
    UAH: 39,
  }

  return amountUsd * rates[target]
}

export function formatLocalCurrency(value: number, currency: Currency) {
  if (currency === 'RUB') return `${Math.round(value).toLocaleString('ru-RU')} ₽`
  if (currency === 'EUR') return `${value.toFixed(2)} €`
  if (currency === 'UAH') return `${Math.round(value).toLocaleString('uk-UA')} ₴`
  return `$${value.toFixed(2)}`
}

export function getSearchRiskLabel(mode: RiskMode) {
  return {
    conservative: 'Спокойный',
    balanced: 'Сбалансированный',
    aggressive: 'Агрессивный',
  }[mode]
}

export function getTargetProfileLabel(target: TargetProfile) {
  return {
    'x1.8-x2.5': 'Мягкий рост',
    'x2.5-x4.0': 'Основной фокус',
    'x4.0-x6.0': 'Сильный импульс',
  }[target]
}

export function getExchangesModeLabel(mode: ExchangesMode) {
  return {
    top3: 'Топ-3 биржи',
    top5: 'Топ-5 бирж',
    all: 'Все биржи',
    custom: 'Выбранные биржи',
  }[mode]
}

export function getScannerLabel(active: boolean) {
  return active ? 'Сканер работает' : 'Сканер остановлен'
}

export function getVerificationLabel(state: Verification) {
  if (state.status === 'verified') {
    return state.method === 'paid' ? 'Подтверждён через оплату' : 'Подтверждён через приглашения'
  }

  return 'Требуется подтверждение'
}

export function getFilteredDeals(deals: Deal[], filter: DealsFilter) {
  if (filter === 'today') return deals.filter((deal) => deal.day === 'today')
  if (filter === 'profit') return deals.filter((deal) => (deal.pnlUsd ?? 0) > 0)
  if (filter === 'loss') return deals.filter((deal) => (deal.pnlUsd ?? 0) < 0)
  return deals
}

export function getFilteredPayments(payments: Payment[], filter: PaymentFilter) {
  if (filter === 'all') return payments
  return payments.filter((payment) => payment.status === filter)
}

export function getInitialState(): AppState {
  return {
    activeTab: 'home',
    activePanel: null,
    onboardingComplete: false,
    scannerActive: false,
    strongOnly: true,
    calmInterface: true,
    user: {
      id: null,
      firstName: null,
      username: null,
      balanceUsd: null,
      acceptedTerms: true,
      currency: 'USD',
    },
    supportUsername: null,
    searchPrefs: {
      riskMode: 'balanced',
      targetProfile: 'x2.5-x4.0',
      scanWindowSec: 30,
      exchangesMode: 'top3',
      selectedExchanges: exchangeSets.top3,
    },
    verification: {
      status: 'none',
      method: 'none',
      feeUsd: 150,
      requiredReferrals: 3,
      minBalanceUsd: 150,
      qualifiedReferrals: 0,
      inviteLink: null,
    },
    dealsFilter: 'all',
    paymentFilter: 'all',
    deals: [],
    payments: [],
  }
}

export function skadiReducer(state: AppState, action: Action): AppState {
  switch (action.type) {
    case 'completeOnboarding':
      return {
        ...state,
        onboardingComplete: true,
      }
    case 'setTab':
      return {
        ...state,
        activeTab: action.tab,
        activePanel: null,
      }
    case 'openPanel':
      return {
        ...state,
        activePanel: action.panel,
      }
    case 'closePanel':
      return {
        ...state,
        activePanel: null,
      }
    case 'toggleScanner':
      return {
        ...state,
        scannerActive: !state.scannerActive,
      }
    case 'toggleStrongOnly':
      return {
        ...state,
        strongOnly: !state.strongOnly,
      }
    case 'toggleCalmInterface':
      return {
        ...state,
        calmInterface: !state.calmInterface,
      }
    case 'setCurrency':
      return {
        ...state,
        user: {
          ...state.user,
          currency: action.currency,
        },
      }
    case 'setRiskMode':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          riskMode: action.value,
        },
      }
    case 'setTargetProfile':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          targetProfile: action.value,
        },
      }
    case 'setScanWindow':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          scanWindowSec: Math.max(15, Math.min(60, action.value)),
        },
      }
    case 'setExchangesMode':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          exchangesMode: action.value,
          selectedExchanges:
            action.value === 'custom'
              ? state.searchPrefs.selectedExchanges
              : exchangeSets[action.value],
        },
      }
    case 'toggleExchange': {
      const nextSelected = state.searchPrefs.selectedExchanges.includes(action.value)
        ? state.searchPrefs.selectedExchanges.filter((item) => item !== action.value)
        : [...state.searchPrefs.selectedExchanges, action.value]

      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          selectedExchanges: nextSelected,
          exchangesMode: getPresetFromSelected(nextSelected),
        },
      }
    }
    case 'cycleRiskMode':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          riskMode: cycleValue(state.searchPrefs.riskMode, riskModes),
        },
      }
    case 'cycleTargetProfile':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          targetProfile: cycleValue(state.searchPrefs.targetProfile, targetProfiles),
        },
      }
    case 'cycleScanWindow':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          scanWindowSec: state.searchPrefs.scanWindowSec >= 60 ? 15 : state.searchPrefs.scanWindowSec + 15,
        },
      }
    case 'cycleExchangesMode':
      return {
        ...state,
        searchPrefs: {
          ...state.searchPrefs,
          exchangesMode: cycleValue(state.searchPrefs.exchangesMode === 'custom' ? 'top3' : state.searchPrefs.exchangesMode, exchangesModes),
          selectedExchanges: exchangeSets[
            cycleValue(state.searchPrefs.exchangesMode === 'custom' ? 'top3' : state.searchPrefs.exchangesMode, exchangesModes)
          ],
        },
      }
    case 'setDealsFilter':
      return {
        ...state,
        dealsFilter: action.filter,
      }
    case 'setPaymentFilter':
      return {
        ...state,
        paymentFilter: action.filter,
      }
    case 'hydrateTelegramUser':
      return {
        ...state,
        user: {
          ...state.user,
          id: action.payload.id,
          firstName: action.payload.firstName,
          username: action.payload.username,
        },
      }
    default:
      return state
  }
}
