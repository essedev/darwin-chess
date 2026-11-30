/**
 * Visit statistics with Umami, self-hosted on `analytics.esse.dev` like esse.dev: no cookies and
 * nothing stored on the device, so no consent banner. The script loads after the page and only
 * on the production domain: development, `vite preview` and browser tests never send anything.
 * The domain is allowed by the CSP in `darwin/api/app.py`.
 *
 * Pageviews are sent by hand. Umami follows `pushState` and `replaceState` only, while the site
 * moves between pages through the hash (`#/codice`): its own tracking would miss every tab and
 * count the live view's arena/Lichess switch, which rewrites the URL with `replaceState`.
 */
import { parse, type Route } from './use-route'

const PRODUCTION_HOST = 'darwin.esse.dev'
// Neutral names for the script and the collect endpoint (TRACKER_SCRIPT_NAME and
// COLLECT_API_ENDPOINT on the server): Umami's defaults are in the ad blockers' lists.
const ORIGIN = 'https://analytics.esse.dev'
const WEBSITE_ID = 'd8524630-c51b-40b8-9f0d-d9ee9f355777'

type EventData = Record<string, string | number | boolean>
type Payload = { url: string; referrer?: string } & Record<string, unknown>

declare global {
  interface Window {
    umami?: { track: (event?: string | ((payload: Payload) => Payload), data?: EventData) => void }
  }
}

/** The event names, so a typo does not become a new event in the dashboard. */
export type TrackEvent = 'outbound'

// `navigator.webdriver` is set by Playwright and similar tools: their runs stay out of the numbers.
const ON = location.hostname === PRODUCTION_HOST && !navigator.webdriver

/** Sends an event to Umami, if it is there. */
export function track(name: TrackEvent, data?: EventData) {
  window.umami?.track(name, data)
}

/**
 * The address a page is counted under: one per page, plus the session or game it shows. The
 * other params (the generation and file on the code page, the filters of the games list) are
 * views of the same page and would split its numbers.
 */
function pagePath({ page, params }: Route): string {
  if (page === 'diretta') return '/'
  const id = params.get('id')
  return (page === 'sessione' || page === 'partita') && id ? `/${page}/${id}` : `/${page}`
}

let lastPath: string | null = null

/** A pageview when the page changes, with the previous page as its referrer. */
function pageview() {
  const path = pagePath(parse(location.hash))
  if (path === lastPath) return
  const previous = lastPath
  lastPath = path
  window.umami?.track((payload) => ({
    ...payload,
    url: `${location.origin}${path}`,
    // The first view keeps the payload's referrer: the site the visitor came from.
    ...(previous === null ? {} : { referrer: `${location.origin}${previous}` }),
  }))
}

/** Links that leave the site (Lichess, GitHub), counted by host. */
function onClick(event: MouseEvent) {
  const link = event.target instanceof Element ? event.target.closest('a[href]') : null
  if (link instanceof HTMLAnchorElement && link.host !== location.host) {
    track('outbound', { host: link.hostname })
  }
}

function load() {
  const script = document.createElement('script')
  script.src = `${ORIGIN}/stats.js`
  script.defer = true
  script.dataset.websiteId = WEBSITE_ID
  script.dataset.autoTrack = 'false'
  script.addEventListener('load', () => {
    pageview()
    addEventListener('hashchange', pageview)
    document.addEventListener('click', onClick)
  })
  document.head.append(script)
}

/** Loads the Umami script once the page has loaded, so a slow analytics server never delays it. */
export function loadAnalytics() {
  if (!ON) return
  if (document.readyState === 'complete') load()
  else addEventListener('load', load, { once: true })
}
