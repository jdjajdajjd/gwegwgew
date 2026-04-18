export {}

declare global {
  interface Window {
    Telegram?: {
      WebApp?: {
        ready: () => void
        expand: () => void
        openTelegramLink: (url: string) => void
        initDataUnsafe?: {
          user?: {
            id?: number
            first_name?: string
            username?: string
          }
        }
      }
    }
  }
}
