import { useI18n } from '@/i18n/context'
import type { Overview } from '@/lib/api'
import { href } from '@/lib/use-route'
import { cn } from '@/lib/utils'
import { PHASES, pausedSince } from './format'

type Ready = Extract<Overview, { ready: true }>

/** The generation in office, what is racing to replace it, whether we are live, the phases by name. */
export function TopBar({ data, connected }: { data: Ready; connected: boolean }) {
  const { t, f } = useI18n()
  const since = pausedSince(data)
  const phaseIndex = Math.max(0, PHASES.indexOf(data.phase))
  const champion = data.champion.id
  const racing = data.on_trial ?? (data.current && ['running', 'judging'].includes(data.current.status) ? data.current : null)
  const frozen = data.agent === 'frozen'
  const live = connected && data.agent !== 'paused' && !frozen
  const session = data.current?.status === 'running' ? data.current : null
  return (
    <header className="col-span-full flex flex-wrap items-center gap-x-4 gap-y-2.5">
      <div className="flex flex-col gap-0.5 sm:flex-row sm:items-baseline sm:gap-3">
        <h1 className="text-[24px] font-semibold tracking-tight">{t('top.generation', { n: champion })}</h1>
        <p className="text-[14px] text-muted-foreground">
          {champion === 0
            ? t('top.noChampion')
            : racing
              ? t('top.racing', { id: racing.id, next: champion + 1 })
              : frozen
                ? t('top.frozen')
                : t('top.waiting')}
        </p>
      </div>
      <span
        className={cn(
          'inline-flex h-[24px] items-center gap-[7px] text-[13px] font-medium',
          live ? 'text-live' : 'text-muted-foreground',
        )}
      >
        <i className={cn('size-[7px] rounded-full bg-current', live && 'animate-pulse')} />
        {!connected ? t('top.disconnected') : frozen ? (since ? t('agent.frozenSince', { date: f.longDate(since) }) : t('agent.frozen')) : data.agent === 'paused' ? t('agent.paused') : t('top.live')}
      </span>
      {session && (
        <a href={href('sessione', { id: String(session.id) })}
           className="cursor-pointer font-mono text-[12px] font-medium text-live underline-offset-4 hover:underline">
          {t('top.session', { id: session.id })}
        </a>
      )}
      <ol aria-label={t('top.phases')} className="flex items-center font-mono text-[11px] tracking-[0.04em] text-muted-foreground sm:ml-auto">
        {PHASES.map((p, i) => (
          <li
            key={p}
            aria-current={i === phaseIndex ? 'step' : undefined}
            className={cn(
              'items-center gap-1.5 whitespace-nowrap',
              i === phaseIndex ? 'flex font-medium text-foreground' : 'hidden sm:flex',
              i > 0 && 'sm:before:mx-2 sm:before:h-px sm:before:w-3.5 sm:before:bg-border sm:before:content-[""]',
            )}
          >
            <i className={cn('size-1.5 rounded-full', i < phaseIndex ? 'bg-muted-foreground' : i === phaseIndex ? 'bg-c-verdict' : 'bg-border')} />
            {t(`phase.${p}`)}
          </li>
        ))}
      </ol>
    </header>
  )
}
