import { ExpandRow, Fact } from '@/components/expand-row'
import { useI18n } from '@/i18n/context'
import type { SessionRun } from '@/lib/api'
import { href } from '@/lib/use-route'

/** A run of sessions without a submission, as one line; each session opens from its details. */
export function SessionRunRow({ run }: { run: SessionRun }) {
  const { t, tn, f } = useI18n()
  const end = run.finished_at ?? run.created_at
  const sameDay = new Date(end).toDateString() === new Date(run.created_at).toDateString()
  const span = `${f.dateTime(run.created_at)} - ${sameDay ? f.time(end) : f.dateTime(end)}`
  return (
    <ExpandRow
      columns="grid-cols-[40px_minmax(0,1fr)_auto_16px]"
      line={
        <>
          <span className="font-mono text-[13px] font-medium text-muted-foreground">#{run.last_id}</span>
          <span className="min-w-0">
            <b className="block truncate text-[14px] font-medium text-muted-foreground">
              {t('run.title', { sessions: tn('count.sessions', run.count) })}
            </b>
            <span className="block truncate text-[12px] text-muted-foreground">
              #{run.first_id}-#{run.last_id} · {span}
            </span>
          </span>
          <span className="rounded-full bg-muted px-2 py-px text-[12px] font-semibold whitespace-nowrap text-muted-foreground">
            {t('run.status')}
          </span>
        </>
      }
    >
      <p className="text-muted-foreground">{t('run.text')}</p>
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1">
        <Fact label={t('detail.cost')}>{f.preciseMoney(run.cost_usd)}</Fact>
        {run.jobs_read.length > 0 && (
          <Fact label={t('job.sessionTitle')}>{t('job.readShort', { ids: run.jobs_read.map((id) => `#${id}`).join(', ') })}</Fact>
        )}
      </p>
      <div>
        <b className="block font-semibold">{t('run.sessions')}</b>
        <ul className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
          {run.sessions.map((s) => (
            <li key={s.id}>
              <a
                href={href('sessione', { id: String(s.id) })}
                title={`${f.dateTime(s.created_at)} · ${f.preciseMoney(s.cost_usd)}`}
                className="cursor-pointer font-mono text-[12px] font-medium text-live underline-offset-4 hover:underline"
              >
                #{s.id}
              </a>
            </li>
          ))}
        </ul>
      </div>
    </ExpandRow>
  )
}
