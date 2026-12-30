import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'

export type Bar = { key: string; label: string; value: number; text: string; title: string }

/** Single-series columns from zero. Each bar can be hovered or focused for its exact figure. */
export function Bars({ bars, max, label }: { bars: Bar[]; max: number; label: string }) {
  const top = Math.max(max, 1)
  return (
    <figure aria-label={label}>
      <div className="flex h-32 items-end gap-0.5 border-b border-ruling">
        {bars.map((bar) => (
          <Tooltip key={bar.key}>
            <TooltipTrigger asChild>
              <button
                type="button" aria-label={`${bar.title}: ${bar.text}`}
                className="group flex h-full min-w-0 flex-1 cursor-default flex-col items-center justify-end outline-none"
              >
                <span
                  className="w-full max-w-7 rounded-t-[4px] bg-primary group-hover:opacity-75 group-focus-visible:ring-3 group-focus-visible:ring-ring/50"
                  style={{ height: `${Math.max((bar.value / top) * 100, bar.value > 0 ? 2 : 0)}%` }}
                />
              </button>
            </TooltipTrigger>
            <TooltipContent>{bar.title}: {bar.text}</TooltipContent>
          </Tooltip>
        ))}
      </div>
      <div aria-hidden className="mt-1 flex gap-0.5 text-xs text-muted-foreground">
        {bars.map((bar) => <span key={bar.key} className="flex-1 text-center">{bar.label}</span>)}
      </div>
    </figure>
  )
}
