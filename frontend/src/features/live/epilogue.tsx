/**
 * The Live page of a paused experiment (DECISIONS #37): the parts that stopped say so. The
 * referee tab closes the story, the spend is the experiment's total, the verdict card is the
 * referee's balance. The Lichess bot is the only thing that still moves, and the page opens on it.
 */
import { ArrowRight } from 'lucide-react'
import { Panel } from '@/components/panel'
import { useI18n } from '@/i18n/context'
import { type Lab, type Overview, useLab } from '@/lib/api'
import { href } from '@/lib/use-route'
import { pausedSince } from './format'

type Ready = Extract<Overview, { ready: true }>
type LabQuery = { isPending: boolean; isError: boolean; data: Lab | undefined }

/** Calendar days from the lab's start to the pause: 25 November to 17 December is 22. */
function daysBetween(from: string, to: string): number {
  const day = 86_400_000
  return Math.floor(new Date(to).getTime() / day) - Math.floor(new Date(from).getTime() / day)
}

/** In place of the last session: why the experiment stopped, its final numbers, where to read on. */
export function ClosingCard({ data }: { data: Ready }) {
  const { t, f } = useI18n()
  const lab = useLab()
  const since = pausedSince(data)
  const gen = data.champion.id
  const champion = data.generations.find((g) => g.id === gen)
  const elo = champion?.elo_absolute != null ? f.num(Math.round(champion.elo_absolute)) : null
  const started = lab.data?.started_at ?? null
  const days = started && since ? daysBetween(started, since) : null
  const last = data.current
  return (
    <Panel hue="gens" title={t('epilogue.title')}
           action={since && <span className="font-mono text-[11px] text-[var(--hue)]">{t('epilogue.since', { date: f.shortDate(since) })}</span>}>
      <h3 className="text-[22px] leading-snug font-semibold tracking-tight text-balance">
        {days && elo ? t('epilogue.headline', { days, elo }) : t('epilogue.headlineShort', { gen })}
      </h3>
      <p className="mt-2.5 max-w-[68ch] text-[15px] leading-relaxed">{t('epilogue.what', { gen })}</p>
      <p className="mt-2.5 max-w-[68ch] text-[15px] leading-relaxed">{t('epilogue.why', { gen })}</p>
      <dl className="my-5 grid grid-cols-2 gap-x-5 gap-y-3.5">
        <Fact value={f.num(gen)} label={t('epilogue.generations')} />
        <Fact value={f.num(data.experiments.total)}
              label={t('epilogue.sessions', { reflections: f.num(data.experiments.reflected ?? 0) })} />
        <LabFact lab={lab} pick={(d) => f.money(d.totals.spend_usd)} label={t('epilogue.spend')} />
        <LabFact lab={lab} pick={(d) => f.num(d.totals.lichess_games)} label={t('epilogue.lichess')} />
      </dl>
      <p className="flex flex-wrap gap-x-5 gap-y-2">
        <ReadOn to={href('evoluzione')} text={t('epilogue.toEvolution')} />
        {last && <ReadOn to={href('sessione', { id: String(last.id) })} text={t('epilogue.toSession', { id: last.id })} />}
        <ReadOn to={href('mente')} text={t('epilogue.toMind')} />
      </p>
    </Panel>
  )
}

function Fact({ value, label }: { value: string; label: string }) {
  return (
    <div className="min-w-0">
      <dd className="font-mono text-[22px] leading-tight font-medium tracking-[-0.02em] tabular-nums">{value}</dd>
      <dt className="text-[12px] text-muted-foreground">{label}</dt>
    </div>
  )
}

/** A number from `/api/lab`: a dash while it loads, nothing at all if the lab cannot be read. */
function LabFact({ lab, pick, label }: { lab: LabQuery; pick: (lab: Lab) => string; label: string }) {
  if (lab.isError) return null
  return <Fact value={lab.data ? pick(lab.data) : '–'} label={label} />
}

function ReadOn({ to, text }: { to: string; text: string }) {
  return (
    <a href={to} className="inline-flex cursor-pointer items-center gap-1.5 text-[13px] font-medium text-[var(--hue)] hover:underline">
      {text} <ArrowRight className="size-3.5" aria-hidden />
    </a>
  )
}

/** In place of the last verdict: how many changes the referee promoted, out of all it judged. */
export function BalancePanel({ data }: { data: Ready }) {
  const { t, f } = useI18n()
  const accepted = data.experiments.accepted ?? 0
  const rejected = data.experiments.rejected ?? 0
  const judged = accepted + rejected
  return (
    <Panel title={t('balance.title')} hue="verdict">
      <p className="flex items-baseline gap-2">
        <b className="font-mono text-[30px] leading-none font-medium tracking-[-0.05em] text-[var(--hue)] tabular-nums">{f.num(accepted)}</b>
        <span className="font-mono text-[13px] text-muted-foreground">{t('balance.of', { judged: f.num(judged) })}</span>
      </p>
      {judged > 0 && (
        <div className="mt-3.5 flex h-2.5 gap-0.5 overflow-hidden rounded-full" role="img"
             aria-label={t('balance.bar', { accepted: f.num(accepted), rejected: f.num(rejected) })}>
          <i className="block bg-good" style={{ flex: accepted }} />
          <i className="block bg-bad" style={{ flex: rejected }} />
        </div>
      )}
      <p className="mt-2 flex justify-between text-[12px] font-medium">
        <span className="text-good">{t('balance.accepted', { n: f.num(accepted) })}</span>
        <span className="text-bad">{t('balance.rejected', { n: f.num(rejected) })}</span>
      </p>
      <p className="mt-2.5 text-[12px] leading-normal text-muted-foreground">{t('balance.text', { gen: data.champion.id })}</p>
    </Panel>
  )
}

/** In place of today's spend: what the whole experiment cost. */
export function TotalSpendPanel({ data }: { data: Ready }) {
  const { t, tn, f } = useI18n()
  const lab = useLab()
  const since = pausedSince(data)
  const started = lab.data?.started_at
  const range = started && since ? `${f.shortDate(started)} - ${f.shortDate(since)}` : undefined
  return (
    <Panel title={t('spendTotal.title')} hue="spend" action={range && <span className="font-mono text-[11px] text-[var(--hue)]">{range}</span>}>
      {lab.isError ? (
        <p className="text-[13px] text-muted-foreground">{t('spendTotal.error')}</p>
      ) : (
        <>
          <p className="flex items-baseline gap-2">
            <b className="font-mono text-[30px] leading-none font-medium tracking-[-0.05em] text-[var(--hue)] tabular-nums">
              {lab.data ? f.money(lab.data.totals.spend_usd) : '–'}
            </b>
            <span className="font-mono text-[13px] text-muted-foreground">{t('spendTotal.inAll')}</span>
          </p>
          {lab.data && lab.data.totals.sessions > 0 && (
            <p className="mt-2.5 text-[12px] leading-normal text-muted-foreground">
              {t('spendTotal.perSession', {
                sessions: tn('count.sessions', lab.data.totals.sessions),
                each: f.preciseMoney(lab.data.totals.spend_usd / lab.data.totals.sessions),
              })}
            </p>
          )}
        </>
      )}
    </Panel>
  )
}
