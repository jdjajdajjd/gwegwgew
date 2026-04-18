export type TelegramUser = {
  id: number | null
  firstName: string | null
  username: string | null
}

export function getTelegramWebApp() {
  return window.Telegram?.WebApp
}

export function prepareTelegramWebApp() {
  const webApp = getTelegramWebApp()
  webApp?.ready()
  webApp?.expand()
  return webApp
}

export function getTelegramUser(): TelegramUser {
  const user = getTelegramWebApp()?.initDataUnsafe?.user

  return {
    id: user?.id ?? null,
    firstName: user?.first_name ?? null,
    username: user?.username ?? null,
  }
}
