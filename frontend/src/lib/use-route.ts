import { useEffect, useState } from 'react'

export type Page = 'diretta' | 'evoluzione' | 'codice' | 'mente' | 'laboratorio' | 'sessione' | 'partite' | 'partita' | 'privacy'

export type Route = { page: Page; params: URLSearchParams }

/** The tabs in order. The slugs stay Italian in both languages: shared links keep working. */
export const PAGES: readonly Page[] = ['diretta', 'evoluzione', 'codice', 'mente', 'laboratorio']

/** Every page with an address: the tabs, one agent session (`#/sessione?id=30`), the bot's
    Lichess games (`#/partite`), one of them (`#/partita?id=AbCd1234`) and the privacy notice. */
const ROUTES: readonly Page[] = [...PAGES, 'sessione', 'partite', 'partita', 'privacy']

/** "#/codice?ref=gen-3&path=src/main.rs" → codice + its params; anything unknown is the live view. */
export function parse(hash: string): Route {
  const [path = '', query = ''] = hash.replace(/^#\/?/, '').split('?', 2)
  const name = path.replace(/\/+$/, '')
  const page = ROUTES.find((p) => p === name) ?? 'diretta'
  return { page, params: new URLSearchParams(query) }
}

/** The page in the URL hash: shareable links without any server-side routing. */
export function useRoute(): Route {
  const [hash, setHash] = useState(() => window.location.hash)
  useEffect(() => {
    const onChange = () => setHash(window.location.hash)
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return parse(hash)
}

/** The hash for a page with optional params, empty values dropped: href('codice', { ref: 'gen-3' }). */
export function href(page: Page, params: Record<string, string | null | undefined> = {}): string {
  const query = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) if (value) query.set(key, value)
  const base = page === 'diretta' ? '#/' : `#/${page}`
  const tail = query.toString()
  // Slashes in file paths stay readable in a shared link.
  return tail ? `${base}?${tail.replaceAll('%2F', '/')}` : base
}

/**
 * The pages visited in this tab, oldest first, so that a page outside the tabs can link back
 * to where the visitor came from, with its filters. A change that keeps the page (a filter
 * written with `replace`, the next session) updates the last entry instead of adding one,
 * and going back with the browser drops it.
 */
const trail: string[] = [window.location.hash]
window.addEventListener('hashchange', () => {
  const hash = window.location.hash
  const last = trail[trail.length - 1] ?? ''
  if (trail.length > 1 && trail[trail.length - 2] === hash) trail.pop()
  else if (parse(last).page === parse(hash).page) trail[trail.length - 1] = hash
  else trail.push(hash)
})

/** Where the visitor came from: the hash and its page, or null on a page opened directly. */
export function useCameFrom(): { hash: string; route: Route } | null {
  useRoute() // re-render on every change, when the trail has moved
  const hash = trail.length > 1 ? trail[trail.length - 2] : undefined
  return hash === undefined ? null : { hash: hash || '#/', route: parse(hash) }
}
