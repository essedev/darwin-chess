import { useState } from 'react'
import { StateNote } from '@/components/page'
import { useI18n } from '@/i18n/context'
import { useLichess, useLiveStream, useOverview } from '@/lib/api'
import { History } from './history'
import { SideCards } from './side-cards'
import { Stage, type Tab } from './stage'
import { TopBar } from './top-bar'

/**
 * Three columns that end at about the same height: how strong the champion is and the last
 * generations on the left, the game in the middle, the verdict, the spend and the last three
 * results on the right. Nothing here grows with the history: that lives on the Evolution page.
 */
export function LiveView() {
  const { t } = useI18n()
  const overview = useOverview()
  const data = overview.data
  const { events, game, connected } = useLiveStream(data?.ready ? data.events : [])
  const lichess = useLichess()
  // null until the visitor picks one: then the referee, or Lichess while only the bot plays or
  // the experiment is paused (DECISIONS #37).
  const [picked, setPicked] = useState<Tab | null>(() => (window.location.hash === '#lichess' ? 'lichess' : null))
  const choose = (next: Tab) => {
    setPicked(next)
    // The Lichess tab has its own address, so a link can open the dashboard on it.
    window.history.replaceState(null, '', next === 'lichess' ? '#lichess' : window.location.pathname)
  }

  if (overview.isPending) return <Notice art="loading" title={t('live.loading')} />
  if (overview.isError) return <Notice art="error" title={t('live.apiDown.title')} text={t('live.apiDown.text')} />
  if (!data?.ready) return <Notice art="empty" title={t('live.notStarted.title')} text={t('live.notStarted.text')} />
  const refereeIdle = !game && !data.on_trial
  const frozen = data.agent === 'frozen' && refereeIdle
  const tab: Tab = picked ?? (frozen || (refereeIdle && lichess.data?.live) ? 'lichess' : 'arena')

  return (
    <main className="mx-auto grid w-full max-w-[1440px] flex-1 grid-cols-1 content-start gap-x-8 gap-y-7 px-4 pt-4 pb-10 sm:px-8 sm:pt-6 lg:grid-cols-[minmax(0,1fr)_300px] xl:grid-cols-[280px_minmax(0,1fr)_320px]">
      <TopBar data={data} connected={connected} />
      <History data={data} events={events} lichess={lichess.data?.performance[data.champion.id]} />
      <Stage data={data} game={game} events={events} lichess={lichess} tab={tab} onTab={choose} />
      <SideCards data={data} tab={tab} lichess={lichess} />
    </main>
  )
}

/** The whole page in one state: loading, the API down, the lab not started yet. */
function Notice({ title, text, art }: { title: string; text?: string; art: 'loading' | 'error' | 'empty' }) {
  return (
    <main className="flex flex-1 items-center justify-center p-4">
      <StateNote big art={art} tone={art === 'error' ? 'bad' : 'muted'} title={title} text={text} />
    </main>
  )
}
