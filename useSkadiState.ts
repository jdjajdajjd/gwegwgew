import { useEffect, useReducer, useState } from 'react'
import { getTelegramUser, prepareTelegramWebApp } from '../lib/telegram'
import {
  currencyConvertUsd,
  formatLocalCurrency,
  getFilteredDeals,
  getFilteredPayments,
  getInitialState,
  skadiReducer,
  type AppState,
  type Action,
  type Deal,
  type Payment,
} from '../lib/skadiApp'

export type SkadiStateReturn = {
  state: AppState
  dispatch: React.Dispatch<Action>
  scannerBusy: boolean
  localBalance: string | null
  homeDeals: Deal[]
  filteredDeals: Deal[]
  filteredPayments: Payment[]
  handleScannerToggle: () => void
  openTopup: () => void
  closeTopup: () => void
  topupOpen: boolean
  historyOpen: boolean
  openHistory: () => void
  closeHistory: () => void
  emptyToast: boolean
  handleHistoryClick: () => void
  scannerHeadline: string
  scannerText: string
}

export function useSkadiState(): SkadiStateReturn {
  const [state, dispatch] = useReducer(skadiReducer, undefined, getInitialState)
  const [scannerBusy, setScannerBusy] = useState(false)
  const [topupOpen, setTopupOpen] = useState(false)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [emptyToast, setEmptyToast] = useState(false)

  useEffect(() => {
    prepareTelegramWebApp()
    const user = getTelegramUser()
    dispatch({
      type: 'hydrateTelegramUser',
      payload: {
        id: user.id,
        firstName: user.firstName,
        username: user.username,
      },
    })
  }, [])

  const filteredDeals = getFilteredDeals(state.deals, state.dealsFilter)
  const filteredPayments = getFilteredPayments(state.payments, state.paymentFilter)
  const localBalance =
    state.user.balanceUsd !== null
      ? formatLocalCurrency(currencyConvertUsd(state.user.balanceUsd, state.user.currency), state.user.currency)
      : null
  const homeDeals = state.deals.slice(0, 6)

  const scannerHeadline = scannerBusy
    ? state.scannerActive
      ? 'Останавливаем сканер...'
      : 'Запускаем сканер...'
    : state.scannerActive
      ? 'Поиск уже идет'
      : 'Готов к запуску'

  const scannerText = scannerBusy
    ? state.scannerActive
      ? 'Отключаем поток и мягко переводим систему в паузу.'
      : 'Поднимаем поиск, собираем среду и готовим поток сигналов.'
    : state.scannerActive
      ? 'Сканер работает в фоне. Лента сигналов откроется в соседней вкладке.'
      : 'Один запуск открывает весь рабочий сценарий.'

  const handleScannerToggle = () => {
    if (scannerBusy) return
    setScannerBusy(true)
    window.setTimeout(() => {
      dispatch({ type: 'toggleScanner' })
      setScannerBusy(false)
    }, 1400)
  }

  const handleHistoryClick = () => {
    if (filteredPayments.length === 0) {
      setEmptyToast(true)
      window.setTimeout(() => setEmptyToast(false), 2400)
    } else {
      setTopupOpen(false)
      setHistoryOpen(true)
    }
  }

  return {
    state,
    dispatch,
    scannerBusy,
    localBalance,
    homeDeals,
    filteredDeals,
    filteredPayments,
    handleScannerToggle,
    openTopup: () => setTopupOpen(true),
    closeTopup: () => setTopupOpen(false),
    topupOpen,
    historyOpen,
    openHistory: () => setHistoryOpen(true),
    closeHistory: () => setHistoryOpen(false),
    emptyToast,
    handleHistoryClick,
    scannerHeadline,
    scannerText,
  }
}
