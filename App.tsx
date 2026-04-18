import { useEffect, type ReactNode } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowUpRight, Headphones } from 'lucide-react'
import banknotesIcon from './assets/icons/black-chrome/banknotes.png'
import boltIcon from './assets/icons/black-chrome/bolt.png'
import dollarIcon from './assets/icons/black-chrome/dollar.png'
import moneyBagIcon from './assets/icons/black-chrome/money-bag.png'
import rocketIcon from './assets/icons/black-chrome/rocket.png'
import safeIcon from './assets/icons/black-chrome/safe.png'
import shieldIcon from './assets/icons/black-chrome/shield.png'
import './App.css'
import { getTelegramWebApp } from './lib/telegram'
import { currencyConvertUsd, formatLocalCurrency, paymentFilterLabels, type PanelId } from './lib/skadiApp'
import { useSkadiState } from './hooks/useSkadiState'
import { TopBar } from './components/layout/TopBar'
import { BottomNav } from './components/layout/BottomNav'
import { DecorativeChromeAsset } from './components/ui/DecorativeChromeAsset'
import { HomeScreen } from './screens/HomeScreen'
import { SignalsScreen } from './screens/SignalsScreen'
import { ProfileScreen } from './screens/ProfileScreen'
import { SettingsScreen } from './screens/SettingsScreen'
import { OnboardingScreen } from './screens/OnboardingScreen'

const payFilters = ['all', 'approved', 'pending_review', 'awaiting_payment', 'rejected'] as const

function PanelSheet({
  title,
  onClose,
  children,
}: {
  title: string
  onClose: () => void
  children: ReactNode
}) {
  return (
    <AnimatePresence>
      <motion.div
        className="sheet-backdrop"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
      >
        <motion.section
          className="sheet"
          initial={{ y: 40, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: 24, opacity: 0 }}
          transition={{ duration: 0.22, ease: 'easeOut' }}
          onClick={(event) => event.stopPropagation()}
        >
          <div className="sheet-handle" />
          <div className="sheet-head">
            <h3>{title}</h3>
            <button type="button" className="sheet-close" onClick={onClose}>
              Закрыть
            </button>
          </div>
          <div className="sheet-body">{children}</div>
        </motion.section>
      </motion.div>
    </AnimatePresence>
  )
}

function CenterModal({ onClose, children }: { onClose: () => void; children: ReactNode }) {
  return (
    <motion.div
      className="cmodal-backdrop"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.18 }}
      onClick={onClose}
    >
      <motion.div
        className="cmodal"
        initial={{ opacity: 0, scale: 0.88, y: 18 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.93, y: 10 }}
        transition={{ duration: 0.24, ease: [0.34, 1.56, 0.64, 1] }}
        onClick={(e) => e.stopPropagation()}
      >
        {children}
      </motion.div>
    </motion.div>
  )
}

function EmptyState({ title, text }: { title: string; text: string }) {
  return (
    <div className="empty-state">
      <h4>{title}</h4>
      <p>{text}</p>
    </div>
  )
}

const panelTitle: Record<PanelId, string> = {
  search: 'Поиск',
  topup: 'Пополнение',
  history: 'История',
  withdraw: 'Вывод',
  verification: 'Верификация',
  referrals: 'Приглашения',
  support: 'Поддержка',
}

const statusLabel: Record<string, string> = {
  approved: 'Зачислено',
  pending_review: 'На проверке',
  awaiting_payment: 'Ожидает оплаты',
  rejected: 'Отклонено',
}

const methodLabel: Record<string, string> = {
  cryptobot: 'CryptoBot',
  manual: 'Ручное',
  verification: 'Верификация',
}

function App() {
  const {
    state,
    dispatch,
    scannerBusy,
    localBalance,
    homeDeals,
    filteredDeals,
    filteredPayments,
    handleScannerToggle,
    openTopup,
    closeTopup,
    topupOpen,
    historyOpen,
    closeHistory,
    emptyToast,
    handleHistoryClick,
    scannerHeadline,
    scannerText,
  } = useSkadiState()

  const webApp = getTelegramWebApp()

  useEffect(() => {
    ;[rocketIcon, banknotesIcon, shieldIcon, moneyBagIcon, safeIcon, boltIcon].forEach((src) => {
      const img = new Image()
      img.decoding = 'async'
      img.src = src
    })
  }, [])

  const topbarPrimaryBalance =
    state.user.balanceUsd === null
      ? '$0.00'
      : state.user.currency === 'USD'
        ? `$${state.user.balanceUsd.toFixed(2)}`
        : formatLocalCurrency(currencyConvertUsd(state.user.balanceUsd, state.user.currency), state.user.currency)

  const topbarSecondaryBalance =
    state.user.balanceUsd === null || state.user.currency === 'USD'
      ? null
      : `$${state.user.balanceUsd.toFixed(2)}`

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

  return (
    <div className="app-shell">
      <div className="app-frame">
        {!state.onboardingComplete ? (
          <OnboardingScreen onFinish={() => dispatch({ type: 'completeOnboarding' })} />
        ) : (
          <>
            <TopBar
              showBalance={state.activeTab === 'home'}
              primaryBalance={topbarPrimaryBalance}
              secondaryBalance={topbarSecondaryBalance}
              onQuickTopup={openTopup}
            />

            <main className="screen">
              <AnimatePresence mode="wait">
                <motion.div
                  key={state.activeTab}
                  className="screen-stack"
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -6 }}
                  transition={{ duration: 0.22, ease: 'easeOut' }}
                >
                  {state.activeTab === 'home' && (
                    <HomeScreen
                      state={state}
                      scannerBusy={scannerBusy}
                      homeDeals={homeDeals}
                      scannerHeadline={scannerHeadline}
                      scannerText={scannerText}
                      handleScannerToggle={handleScannerToggle}
                    />
                  )}

                  {state.activeTab === 'signals' && (
                    <SignalsScreen
                      state={state}
                      dispatch={dispatch}
                      filteredDeals={filteredDeals}
                    />
                  )}

                  {state.activeTab === 'profile' && (
                    <ProfileScreen
                      state={state}
                      dispatch={dispatch}
                      localBalance={localBalance}
                      filteredPayments={filteredPayments}
                      onTopupOpen={openTopup}
                      onHistoryClick={handleHistoryClick}
                    />
                  )}

                  {state.activeTab === 'settings' && (
                    <SettingsScreen state={state} dispatch={dispatch} />
                  )}
                </motion.div>
              </AnimatePresence>
            </main>

            <BottomNav
              active={state.activeTab}
              onChange={(tab) => dispatch({ type: 'setTab', tab })}
            />

            <AnimatePresence>
              {topupOpen && (
                <CenterModal key="topup" onClose={closeTopup}>
                  <p className="cmodal-label">Пополнение</p>
                  <div className="cmodal-options">
                    <button type="button" className="cmodal-option">
                      <div>
                        <strong>Оплата картой</strong>
                        <span>Visa, Mastercard, МИР</span>
                      </div>
                      <DecorativeChromeAsset
                        src={banknotesIcon}
                        alt="Card payment"
                        size="lg"
                        position="bottom-right"
                        className="cmodal-option__asset"
                      />
                    </button>
                    <button type="button" className="cmodal-option">
                      <div>
                        <strong>Crypto</strong>
                        <span>USDT и TON</span>
                      </div>
                      <DecorativeChromeAsset
                        src={dollarIcon}
                        alt="Crypto payment"
                        size="lg"
                        position="bottom-right"
                        className="cmodal-option__asset"
                      />
                    </button>
                  </div>
                  <div className="cmodal-divider" />
                  <div className="cmodal-history-wrap">
                    <AnimatePresence>
                      {emptyToast && (
                        <motion.div
                          className="empty-toast"
                          initial={{ opacity: 0, y: 6 }}
                          animate={{ opacity: 1, y: 0 }}
                          exit={{ opacity: 0, y: -4 }}
                          transition={{ duration: 0.18 }}
                        >
                          Пополнений не было
                        </motion.div>
                      )}
                    </AnimatePresence>
                    <button type="button" className="cmodal-history-btn" onClick={handleHistoryClick}>
                      История платежей
                    </button>
                  </div>
                </CenterModal>
              )}
            </AnimatePresence>

            <AnimatePresence>
              {historyOpen && (
                <CenterModal key="history" onClose={closeHistory}>
                  <p className="cmodal-label">История платежей</p>
                  <div className="cmodal-payment-list">
                    {filteredPayments.map((payment) => (
                      <div key={payment.id} className="cmodal-payment-row">
                        <div className="cmodal-payment-row__left">
                          <strong>{payment.amount !== null ? `$${payment.amount}` : '—'}</strong>
                          <span>{methodLabel[payment.method] ?? payment.method} · {payment.currency}</span>
                        </div>
                        <span className={`cmodal-payment-status ${payment.status}`}>
                          {statusLabel[payment.status] ?? payment.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </CenterModal>
              )}
            </AnimatePresence>

            {state.activePanel ? (
              <PanelSheet
                title={panelTitle[state.activePanel]}
                onClose={() => dispatch({ type: 'closePanel' })}
              >
                {state.activePanel === 'search' && (
                  <div className="sheet-stack">
                    <EmptyState
                      title="Параметры поиска"
                      text="Все настройки сканера теперь находятся в разделе «Настройки»."
                    />
                  </div>
                )}

                {state.activePanel === 'topup' && (
                  <div className="sheet-stack">
                    <div className="option-list">
                      <button type="button" className="option-card">
                        <div>
                          <strong>Оплата картой</strong>
                          <span>Visa, Mastercard, МИР</span>
                        </div>
                        <DecorativeChromeAsset
                          src={banknotesIcon}
                          alt="Card payment"
                          size="lg"
                          position="bottom-right"
                          className="option-card__asset"
                        />
                      </button>
                      <button type="button" className="option-card">
                        <div>
                          <strong>Crypto</strong>
                          <span>USDT и TON</span>
                        </div>
                        <DecorativeChromeAsset
                          src={dollarIcon}
                          alt="Crypto payment"
                          size="lg"
                          position="bottom-right"
                          className="option-card__asset"
                        />
                      </button>
                    </div>
                  </div>
                )}

                {state.activePanel === 'withdraw' && (
                  <div className="sheet-stack">
                    <div className="option-list">
                      <button
                        type="button"
                        className="option-card"
                        onClick={() => dispatch({ type: 'openPanel', panel: 'verification' })}
                      >
                        <div>
                          <strong>Подтвердить доступ</strong>
                          <span>Оплата или друзья</span>
                        </div>
                        <DecorativeChromeAsset
                          src={safeIcon}
                          alt="Secure withdraw access"
                          size="lg"
                          position="bottom-right"
                          className="option-card__asset"
                        />
                      </button>
                      <div className="option-card static">
                        <ArrowUpRight size={18} strokeWidth={1.8} />
                        <div>
                          <strong>Создать заявку</strong>
                          <span>Скоро</span>
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {state.activePanel === 'verification' && (
                  <div className="sheet-stack">
                    <div className="sheet-grid">
                      <div className="sheet-stat">
                        <span>Стоимость</span>
                        <strong>${state.verification.feeUsd}</strong>
                      </div>
                      <div className="sheet-stat">
                        <span>Друзья</span>
                        <strong>{state.verification.requiredReferrals}</strong>
                      </div>
                      <div className="sheet-stat">
                        <span>Мин. баланс</span>
                        <strong>${state.verification.minBalanceUsd}</strong>
                      </div>
                      <button
                        type="button"
                        className="sheet-stat"
                        onClick={() => dispatch({ type: 'openPanel', panel: 'referrals' })}
                      >
                        <span>Прогресс</span>
                        <strong>
                          {state.verification.qualifiedReferrals}/{state.verification.requiredReferrals}
                        </strong>
                      </button>
                    </div>
                  </div>
                )}

                {state.activePanel === 'referrals' && (
                  <div className="sheet-stack">
                    <div className="referral-box">
                      <span>Прогресс</span>
                      <strong>
                        {state.verification.qualifiedReferrals}/{state.verification.requiredReferrals}
                      </strong>
                    </div>
                    <EmptyState title="Ссылка" text="Появится после подключения backend." />
                  </div>
                )}

                {state.activePanel === 'history' && (
                  <div className="sheet-stack">
                    <div className="chips-row">
                      {payFilters.map((filter) => (
                        <button
                          key={filter}
                          type="button"
                          className={`chip${state.paymentFilter === filter ? ' active' : ''}`}
                          onClick={() => dispatch({ type: 'setPaymentFilter', filter })}
                        >
                          {paymentFilterLabels[filter]}
                        </button>
                      ))}
                    </div>
                    {filteredPayments.length === 0 ? (
                      <EmptyState title="Пусто" text="История появится здесь." />
                    ) : null}
                  </div>
                )}

                {state.activePanel === 'support' && (
                  <div className="sheet-stack">
                    <div className="option-list">
                      <button
                        type="button"
                        className="option-card"
                        onClick={openSupport}
                        disabled={!state.supportUsername}
                      >
                        <Headphones size={18} strokeWidth={1.8} />
                        <div>
                          <strong>{state.supportUsername ?? 'Поддержка'}</strong>
                          <span>
                            {state.supportUsername ? 'Открыть чат' : 'Появится из backend.'}
                          </span>
                        </div>
                      </button>
                    </div>
                  </div>
                )}
              </PanelSheet>
            ) : null}
          </>
        )}
      </div>
    </div>
  )
}

export default App
