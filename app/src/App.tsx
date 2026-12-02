// The app's frame (rebuild Phases 4 and 5: the offline shell over the owner's Phase 3
// design). Today, Check-in, Training, Insights and Settings over one inner scroller, with
// the tab bar docked below. Each page keeps its one colour family: the root carries the
// page's .fam-* class, so the tab bar takes the page's colour too.
//
// - Routes are #hashes (wouter's hash location): every page load is "/", which the
//   service worker answers from the precache, so the app opens with no connection.
// - With no access key saved, the first-open screen shows instead (screens/Welcome.tsx).
// - Today and its three detail screens (/readiness, /sleep, /strain) share the day shown
//   (lib/day.ts); Check-in is a sheet over Today; the page behind keeps its own colour.
// - Training shows the week and today's session before Start, the guided flow while it runs
//   and the save at its end (screens/TrainingTab.tsx); its "+" menu's screens have their own
//   addresses under /training/. While a session runs, the tab bar hides and an app update
//   waits; a session left open (a reload, an app kill) opens again at the next start.
// - The outbox sends what waits whenever the app is open (lib/outbox.ts).
// - Insights shows the engine's long view (Phase 8): a hub of cards, each screen with its own
//   address under /insights/; the data tables and the manual syncs are under /settings/data.
//
// The address can carry the appearance and less motion for the screenshot report:
// ?t=auto|light|dark &still (motion off, so a picture never catches a ring half-drawn).
import { useCallback, useEffect, useMemo, useRef, useState, type CSSProperties, type ReactElement } from 'react'
import { Redirect, Route, Router, Switch, useLocation } from 'wouter'
import { useHashLocation } from 'wouter/use-hash-location'
import { KEYS, setSetting, type HealthDB } from './db/schema'
import { cssVars, useMode, useReducedMotion, type ThemePref } from './design/theme'
import { PAGE_FAMILY, type Mode } from './design/tokens'
import { AppStateProvider, type AppState } from './lib/appState'
import { cacheKey, refresh, useCached, type Ctx } from './lib/cache'
import { pickFor, readPick, writePick, type Pick } from './lib/day'
import { localDay } from './lib/api'
import { refreshAlerts } from './lib/alerts'
import { useOutboxLoop } from './lib/outbox'
import { REREAD_AFTER_MS, bump } from './lib/refresh'
import { syncIfDue } from './lib/sync'
import { useAppSettings, type AppSettings } from './lib/settings'
import { setBells, setSoundWay } from './lib/sounds'
import { isStandalone } from './lib/standalone'
import { useLiveQuery } from 'dexie-react-hooks'
import { CheckIn, formPath } from './screens/CheckIn'
import { ReadinessScreen, SleepScreen, StrainScreen } from './screens/Details'
import { CardioScreen, Insights } from './screens/Insights'
import { DataScreen } from './screens/DataTables'
import { EngineScreen } from './screens/InsightsEngine'
import { FlexibilityScreen } from './screens/InsightsFlexibility'
import { FlexibilityCapture } from './screens/InsightsFlexibilityCapture'
import { MetabolismScreen } from './screens/InsightsMetabolism'
import { SleepArchScreen } from './screens/InsightsSleep'
import { TrendsScreen } from './screens/InsightsTrends'
import { WarningsScreen } from './screens/InsightsWarnings'
import { StrengthScreen } from './screens/InsightsStrength'
import { VoiceResultsScreen } from './screens/VoiceResults'
import { Settings, THEMES } from './screens/Settings'
import { OuraDone, ouraDoneResult } from './screens/OuraDone'
import { Today } from './screens/Today'
import { TrainingTab } from './screens/TrainingTab'
import { Welcome } from './screens/Welcome'
import { S } from './strings'
import { IconCheck, IconCheckin, IconInsights, IconSettings, IconToday, IconTraining } from './ui/icons'
import { ScreenBoundary } from './ui/ScreenBoundary'

type Tab = keyof typeof PAGE_FAMILY
const TABS: { key: Tab; path: string; icon: () => ReactElement }[] = [
  { key: 'today', path: '/', icon: IconToday },
  { key: 'checkin', path: '/checkin', icon: IconCheckin },
  { key: 'training', path: '/training', icon: IconTraining },
  { key: 'insights', path: '/insights', icon: IconInsights },
  { key: 'settings', path: '/settings', icon: IconSettings },
]

/** The tab an address belongs to: the detail screens are Today's. */
export function tabOf(location: string): Tab {
  if (['/readiness', '/sleep', '/strain', '/voice'].includes(location)) return 'today'
  if (location.startsWith('/training/')) return 'training'
  if (location.startsWith('/insights/')) return 'insights'
  if (location.startsWith('/settings/')) return 'settings'
  return TABS.find((t) => t.path === location)?.key ?? 'today'
}

/** Today's check-in is in the store (or saved on this phone): its tab carries a check (the
 *  owner, 2026-10-21: "otherwise check in should be marked as complete"). Read from the
 *  saved form answer, which a save updates at once. */
function useCheckedInToday(store: HealthDB): boolean {
  const path = formPath(localDay())
  const row = useLiveQuery(() => store.cache.get(cacheKey(path, null)), [store, path])
  return !!(row?.body as { existing?: boolean } | undefined)?.existing
}

function TabBar({ tab, onTab, checkedIn }: { tab: Tab; onTab: (path: string) => void; checkedIn: boolean }) {
  return (
    <nav className="tabbar" aria-label={S.app}>
      <div className="tabbar__inner">
        {TABS.map(({ key, path, icon: Icon }) => (
          <button key={key} className={`tab${tab === key ? ' tab--on' : ''}`}
            aria-current={tab === key ? 'page' : undefined} onClick={() => onTab(path)}>
            <Icon />
            <span className="tab__label">{S.nav[key]}</span>
            {key === 'checkin' && checkedIn && (
              <>
                <span className="tab__badge" aria-hidden="true" data-testid="checkin-badge"><IconCheck /></span>
                <span className="sr-only">{S.checkin.doneToday}</span>
              </>
            )}
          </button>
        ))}
      </div>
    </nav>
  )
}

type ShellProps = {
  store: HealthDB
  settings: AppSettings
  ctx: Ctx
  vars: Record<string, string>
  mode: Mode
  theme: ThemePref
  reduced: boolean
  resume: boolean
}

function Shell(p: ShellProps) {
  const [location, navigate] = useLocation()
  const tab = tabOf(location)
  const scroller = useRef<HTMLElement>(null)
  const stage = useRef<HTMLDivElement>(null)
  const [pick, setPick] = useState<Pick | null>(readPick)
  const sessionRow = useLiveQuery(() => p.store.session.get('current'), [p.store])
  // The Oura login's result page (rebuild Phase 9), read once from the address it opened on.
  const [ouraResult, setOuraResult] = useState<string | null>(() => ouraDoneResult(window.location.hash))

  // A session left open by a reload or an app kill opens again.
  useEffect(() => {
    if (p.resume) navigate('/training', { replace: true })
    // only at the start
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Today's check-in form is read at the start, so the sheet opens with no connection later.
  const { store, ctx } = p
  useEffect(() => {
    if (ctx.key) void refresh(store, formPath(localDay()), null, ctx).catch(() => undefined)
  }, [store, ctx])
  const checkedIn = useCheckedInToday(store)

  const go = useCallback((path: string) => {
    navigate(path)
    scroller.current?.scrollTo(0, 0)
  }, [navigate])
  const showDay = useCallback((day: string | null) => {
    const next = pickFor(day)
    writePick(next)
    setPick(next)
  }, [])
  const alerts = p.settings.alerts
  const state = useMemo<AppState>(() => ({ store, ctx, reduced: p.reduced, pick, showDay, go, alerts }),
    [store, ctx, p.reduced, pick, showDay, go, alerts])

  // The engine's device sync (Phase 9, H57): asked at every open and each return to the
  // front, whatever the screen; it runs only when the engine, as the background writer, says
  // one is due (lib/sync.ts), and every screen reads again when it has run.
  // Back at the front after a while, every screen also reads again (lib/refresh.ts).
  useEffect(() => {
    if (!ctx.key) return
    let hiddenAt = 0
    const ask = () => {
      if (document.visibilityState !== 'visible') {
        hiddenAt = Date.now()
        return
      }
      void syncIfDue(ctx)
      if (hiddenAt && Date.now() - hiddenAt >= REREAD_AFTER_MS) bump()
      hiddenAt = 0
    }
    ask()
    document.addEventListener('visibilitychange', ask)
    return () => document.removeEventListener('visibilitychange', ask)
  }, [ctx])

  // The status-bar band shows once the page has moved (.statusband); no render per scroll.
  useEffect(() => {
    const el = scroller.current
    const box = stage.current
    if (!el || !box) return
    const onScroll = () => box.classList.toggle('stage--scrolled', el.scrollTop > 4)
    onScroll()
    el.addEventListener('scroll', onScroll, { passive: true })
    return () => el.removeEventListener('scroll', onScroll)
  }, [p.settings.key, ouraResult])

  // The engine's own mode on every page (H2): a line only when it reads a saved copy.
  const status = useCached<{ offline: boolean; datastore_built_at: string | null }>(store, '/api/status', null, ctx)

  // The timer alerts' subscription again at every start (iOS has no event when it changes).
  useEffect(() => {
    if (ctx.key) void refreshAlerts(store, ctx)
    // once a start, with the key
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ctx.key])

  // The bells switch in Settings, followed live (lib/sounds.ts).
  useEffect(() => setBells(p.settings.bells), [p.settings.bells])
  useEffect(() => setSoundWay(p.settings.soundWay), [p.settings.soundWay])

  // The result page needs no key: on iOS the login can come back in Safari, which does not
  // share the Home Screen app's storage. "Open Settings" leaves it for the app itself.
  if (ouraResult !== null) {
    return (
      <div className={`app app--${p.mode} fam-${PAGE_FAMILY.settings}`} style={p.vars as CSSProperties}>
        <OuraDone result={ouraResult} onDone={() => {
          window.history.replaceState(null, '', '/#/settings')
          setOuraResult(null)
        }} />
      </div>
    )
  }

  if (!p.settings.key) {
    return (
      <div className={`app app--${p.mode} fam-${PAGE_FAMILY.settings}`} style={p.vars as CSSProperties}>
        <main className="scroller">
          <Welcome store={p.store} standalone={isStandalone()} installSkipped={p.settings.installSkipped} />
        </main>
      </div>
    )
  }

  const today = (
    <div className={`fam-${PAGE_FAMILY.today}`}>
      <Today />
    </div>
  )
  // The tab bar hides only while a session runs (the overview before Start keeps it).
  const inSession = tab === 'training' && !!sessionRow
  const classes = `app app--${p.mode} fam-${PAGE_FAMILY[tab]}${inSession ? ' app--session' : ''}`
  return (
    <AppStateProvider value={state}>
      <div className={classes} style={p.vars as CSSProperties}>
        {/* The screen area: the screens, and the Check-in sheet over them, above the bar. */}
        <div className="stage" ref={stage}>
        <div className="statusband" aria-hidden="true" />
        <main className="scroller" ref={scroller}>
          {status.data?.offline && (
            <p className="alert" role="status" data-testid="engine-offline">
              {status.data.datastore_built_at ? S.status.offline(status.data.datastore_built_at) : S.status.offlineUnknown}
            </p>
          )}
          <ScreenBoundary key={location} title={S.nav[tab]}>
            <Switch>
              <Route path="/">{today}</Route>
              <Route path="/checkin">{today}</Route>
              <Route path="/readiness"><ReadinessScreen /></Route>
              <Route path="/sleep"><SleepScreen /></Route>
              <Route path="/strain"><StrainScreen /></Route>
              <Route path="/voice"><VoiceResultsScreen /></Route>
              <Route path="/training"><TrainingTab /></Route>
              <Route path="/training/day"><TrainingTab extra="day" /></Route>
              <Route path="/training/daily"><TrainingTab extra="daily" /></Route>
              <Route path="/training/daily/:date">{(params) => <TrainingTab extra="daily" day={params.date} />}</Route>
              <Route path="/training/yoga"><TrainingTab extra="yoga" /></Route>
              <Route path="/training/yoga/:slug">{(params) => <TrainingTab extra="yoga" slug={params.slug} />}</Route>
              <Route path="/training/outdoor"><TrainingTab extra="outdoor" /></Route>
              <Route path="/training/accessory"><TrainingTab extra="accessory" /></Route>
              <Route path="/training/egym"><TrainingTab extra="egym" /></Route>
              <Route path="/training/voice"><TrainingTab extra="voice" /></Route>
              <Route path="/training/voice/check"><TrainingTab extra="voice-check" /></Route>
              <Route path="/training/voice/day/:n/:card">{(params) => <TrainingTab extra="voice-card" slug={params.card} day={params.n} />}</Route>
              <Route path="/training/voice/practice/:card">{(params) => <TrainingTab extra="voice-card" slug={params.card} />}</Route>
              <Route path="/training/voice/vhi10/:when">{(params) => <TrainingTab extra="voice-vhi10" slug={params.when} />}</Route>
              <Route path="/training/voice/ladder/test"><TrainingTab extra="voice-ladder-test" /></Route>
              <Route path="/training/voice/ladder/:test">{(params) => <TrainingTab extra="voice-ladder-recording" slug={params.test} />}</Route>
              <Route path="/insights"><Insights /></Route>
              <Route path="/insights/strength"><StrengthScreen /></Route>
              <Route path="/insights/metabolism"><MetabolismScreen /></Route>
              <Route path="/insights/flexibility"><FlexibilityScreen /></Route>
              <Route path="/insights/flexibility/capture"><FlexibilityCapture /></Route>
              <Route path="/insights/cardio"><CardioScreen /></Route>
              <Route path="/insights/engine"><EngineScreen /></Route>
              <Route path="/insights/warnings"><WarningsScreen /></Route>
              <Route path="/insights/trends"><TrendsScreen /></Route>
              <Route path="/insights/sleep"><SleepArchScreen /></Route>
              <Route path="/settings/data"><DataScreen /></Route>
              <Route path="/settings">
                <Settings store={p.store} ctx={p.ctx} theme={p.theme}
                  onTheme={(t) => void setSetting(p.store, KEYS.theme, t)} />
              </Route>
              <Route>
                <Redirect to="/" replace />
              </Route>
            </Switch>
          </ScreenBoundary>
        </main>
        {tab === 'checkin' && <CheckIn onClose={() => go('/')} />}
        </div>
        {!inSession && <TabBar tab={tab} onTab={go} checkedIn={checkedIn} />}
      </div>
    </AppStateProvider>
  )
}

export function App({ store, initial, resume }: { store: HealthDB; initial: AppSettings; resume: boolean }) {
  const settings = useAppSettings(store, initial)
  const query = useMemo(() => new URLSearchParams(window.location.search), [])
  const forced = query.get('t')
  const theme = THEMES.includes(forced as ThemePref) ? (forced as ThemePref) : settings.theme
  const mode = useMode(theme)
  const reduced = useReducedMotion() || query.has('still')
  const vars = useMemo(() => cssVars(mode, reduced), [mode, reduced])
  const ctx = useMemo<Ctx>(() => ({ key: settings.key, engineDown: settings.engineDown }),
    [settings.key, settings.engineDown])
  useOutboxLoop(store, ctx)

  // The page behind the app, the status bar and the browser chrome take the app's colours.
  useEffect(() => {
    const root = document.documentElement
    root.style.background = vars['--bg']
    root.style.colorScheme = mode
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', vars['--bg'])
  }, [vars, mode])

  return (
    <Router hook={useHashLocation}>
      <Shell store={store} settings={settings} ctx={ctx} vars={vars} mode={mode} theme={theme}
        reduced={reduced} resume={resume} />
    </Router>
  )
}
