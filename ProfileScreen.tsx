import { ChevronRight } from 'lucide-react'
import shieldIcon from '../assets/icons/black-chrome/shield.png'
import moneyBagIcon from '../assets/icons/black-chrome/money-bag.png'
import safeIcon from '../assets/icons/black-chrome/safe.png'
import { DecorativeChromeAsset } from '../components/ui/DecorativeChromeAsset'
import { StatusBadge } from '../components/ui/StatusBadge'
import { getVerificationLabel, type AppState, type Action, type Payment } from '../lib/skadiApp'

type ProfileScreenProps = {
  state: AppState
  dispatch: React.Dispatch<Action>
  localBalance: string | null
  filteredPayments: Payment[]
  onTopupOpen: () => void
  onHistoryClick: () => void
}

function getInitials(name: string | null): string {
  if (!name) return '?'
  return name
    .split(' ')
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase()
}

export function ProfileScreen({
  state,
  dispatch,
  localBalance,
  filteredPayments,
  onTopupOpen,
  onHistoryClick,
}: ProfileScreenProps) {
  const verLabel = getVerificationLabel(state.verification)
  const verStatus =
    state.verification.status === 'verified' ? 'approved' : 'pending'

  return (
    <>
      <div className="profile-user-row">
        <div className="profile-avatar">
          <span>{getInitials(state.user.firstName)}</span>
        </div>
        <div className="profile-user-info">
          <span className="profile-user-name">{state.user.firstName ?? 'Telegram аккаунт'}</span>
          {state.user.username && (
            <span className="profile-user-handle">@{state.user.username}</span>
          )}
        </div>
      </div>

      <div className="profile-stats">
        <div className="stat-card">
          <span className="stat-card__label">Баланс</span>
          <strong className="stat-card__value">
            {state.user.balanceUsd === null ? '$0.00' : `$${state.user.balanceUsd.toFixed(2)}`}
          </strong>
          {localBalance && <span className="stat-card__sub">{localBalance}</span>}
        </div>
        <div className="stat-card">
          <span className="stat-card__label">Валюта</span>
          <strong className="stat-card__value">{state.user.currency}</strong>
        </div>
        <div className="stat-card">
          <span className="stat-card__label">Статус</span>
          <StatusBadge status={verStatus} label={state.verification.status === 'verified' ? 'Верифицирован' : 'Нет'} />
        </div>
      </div>

      <div className={`verification-card${state.verification.status === 'verified' ? ' verified' : ''}`}>
        <div className="verification-card__layout">
          <div className="verification-card__copy">
            <div className="verification-card__head">
              <div>
                <span className="verification-card__kicker">Верификация</span>
                <h3 className="verification-card__title">{verLabel}</h3>
              </div>
              <button
                type="button"
                className="verification-card__cta"
                onClick={() => dispatch({ type: 'openPanel', panel: 'verification' })}
              >
                Открыть
                <ChevronRight size={14} strokeWidth={2} />
              </button>
            </div>
            <div className="verification-card__progress-row">
              <div className="verification-progress">
                <div
                  className="verification-progress__bar"
                  style={{
                    width: `${Math.min(
                      100,
                      (state.verification.qualifiedReferrals / Math.max(1, state.verification.requiredReferrals)) * 100
                    )}%`,
                  }}
                />
              </div>
              <span className="verification-card__count">
                {state.verification.qualifiedReferrals}/{state.verification.requiredReferrals} друзей
              </span>
            </div>
          </div>
          <div className="verification-card__visual">
            <DecorativeChromeAsset
              src={shieldIcon}
              alt="Verification protection"
              size="xl"
              position="center"
              className="verification-card__asset"
              priority
            />
          </div>
        </div>
      </div>

      <div className="profile-actions">
        <button type="button" className="profile-action-btn profile-action-btn--art" onClick={onTopupOpen}>
          <div className="profile-action-btn__layout">
            <div className="profile-action-btn__copy">
              <span>Пополнить</span>
              <strong>Баланс и сделки</strong>
            </div>
            <div className="profile-action-btn__visual">
              <DecorativeChromeAsset
                src={moneyBagIcon}
                alt="Top up balance"
                size="xl"
                position="center"
                className="profile-action-btn__asset"
                priority
              />
            </div>
          </div>
        </button>
        <button
          type="button"
          className="profile-action-btn profile-action-btn--art"
          onClick={() => dispatch({ type: 'openPanel', panel: 'withdraw' })}
        >
          <div className="profile-action-btn__layout">
            <div className="profile-action-btn__copy">
              <span>Вывести</span>
              <strong>Доступ и защита</strong>
            </div>
            <div className="profile-action-btn__visual">
              <DecorativeChromeAsset
                src={safeIcon}
                alt="Withdraw access"
                size="lg"
                position="center"
                className="profile-action-btn__asset profile-action-btn__asset--safe"
                priority
              />
            </div>
          </div>
        </button>
      </div>

      {filteredPayments.length > 0 && (
        <button type="button" className="profile-history-link" onClick={onHistoryClick}>
          <span>История платежей</span>
          <ChevronRight size={15} strokeWidth={2} />
        </button>
      )}
    </>
  )
}
