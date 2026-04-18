type DecorativeChromeAssetProps = {
  src: string
  alt: string
  className?: string
  size?: 'md' | 'lg' | 'xl'
  position?: 'right' | 'bottom-right' | 'center'
  priority?: boolean
}

export function DecorativeChromeAsset({
  src,
  alt,
  className = '',
  size = 'lg',
  position = 'right',
  priority = false,
}: DecorativeChromeAssetProps) {
  return (
    <div className={`decorative-asset decorative-asset--${size} decorative-asset--${position} ${className}`.trim()}>
      <img
        src={src}
        alt={alt}
        draggable={false}
        loading={priority ? 'eager' : 'lazy'}
        fetchPriority={priority ? 'high' : 'auto'}
        decoding={priority ? 'sync' : 'async'}
      />
    </div>
  )
}
