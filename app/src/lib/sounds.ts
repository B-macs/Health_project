// The session's sounds (rebuild Phase 6), ported from the Streamlit training page's own
// (views/training.py, the athlete's requests of 2026-08-17 and 2026-10-13).
//
// THE SIGNAL IS HOW MANY STRIKES. Mid-set he holds a position with his eyes shut, so the
// bell says what comes next: 1 strike = another rep, 2 falling = swap sides, 3 falling =
// the set is over, 4 falling = the exercise is over. Which one a hold rings is the
// engine's (the walk's `ending`, sessions.hold_ending), never decided here. The rest's
// end is a RISING pair, and the 3-2-1 ticks are a short thin tone. Each bell that is
// followed by another rep is one short strike, so it dies before the next rep starts.
//
// iOS: audio starts only after a tap, so the first tap of the session unlocks it. The
// page's sounds MIX WITH OTHER AUDIO (WP-29, the owner, 2026-10-26: "Keep Spotify music
// and Apple Podcasts playing ... Play timer beeps over the background audio without
// stopping it"): the Audio Session API's "ambient" type (Safari 17). Safari offers no
// type that both mixes and plays with the silent switch on ("transient" is "ambient" in
// WebKit's DOMAudioSession.cpp), so the bells need silent mode off. Until 2026-10-26 the
// type was "playback", his choice of 2026-10-20 ("always play the bells over
// everything"), which stopped his music at the first tap. Web apps on iOS cannot vibrate.
//
// 2026-10-29, his report: Spotify still stops at his first tap in a session. The type is now
// also declared at the app's start, before any sound exists, and the first tap writes what
// the phone did into the debug log (seven taps on the version line in Settings): whether
// the browser offers the Audio Session API, the type it holds, and the sound's state.
// His log the same evening: "ambient" held at start and at the tap, the sound running a
// second later, and Spotify stopped all the same. So the bells can be switched off in
// Settings (his choice, "start with the first"): off, the app starts no sound at all.
// The second fix, the same evening ("Let's try both"): the sound runs only while a bell or
// a beep plays. The first tap starts it (iOS starts a sound only from a tap) and every
// sound lets it go again RELEASE_AFTER_MS after it ends, so the phone can give the music
// back between bells; later taps no longer wake it. The log notes the first few releases
// and wakes, which shows whether this phone lets a countdown wake the sound by itself.
//
// WP-42, his report of 2026-11-03: with headphones the music still stops at the end of a
// rest ("On the headphones, End of the rest"); on the loudspeaker it keeps playing. Two
// more ways to play the same sounds, chosen in Settings › Bells, for his test with
// headphones: "held" keeps the sound on from the first countdown beep until HELD_RELEASE_MS
// after the bell, so iOS starts and stops it once a rest instead of four times; "file"
// plays the same recipes (soundFiles.ts) as WAV files through an audio element, a
// different path through iOS. "short" is the way of 2026-10-30.
//
// His test of 2026-11-09 with AirPods: on "short" the log showed the sound started and
// stopped four times in 2.5 s at the end of a rest, and the music stopped at the second
// and third beep; on "held" the music kept playing ("Tested and held worked"). "held" is
// the way from then on (DEFAULT_SOUND_WAY); Settings › Bells still offers all three.
//
// His report of 2026-11-25: "The music stops again, I think because there is 2 beeps at the
// start, it's like the timer is not sounding on the 3 second but racing through and sounding
// both at 2 seconds". On the iPhone a sound that was let go takes up to about a second to
// start again. The "3" waited for that start, the "2" came while it was still starting and
// asked for a second start, and when the sound ran both beeps played at once. Three changes:
// the "held" way wakes the sound WAKE_AHEAD_MS before a countdown's next beep or bell
// (wakeAhead, called by the session screen), so the "3" plays on its second; there is never
// more than one start at a time; and a beep that could only play more than TICK_LATE_MS late
// is left out, so two beeps never sound as one. A bell is never left out.
//
// His report of 2026-12-02: "The beeper stops the music again, this time about a half a
// second before 3 starts". That is when the start made 2 s before the "3" ends: every stop
// of his music so far came as the sound STARTED, never at a beep of a running sound. The
// cause is inside the phone, and the log could not show it: it kept only the first 12
// starts and stops of each app start, so a stop later in a session left no line. Now every
// start and stop is written (MAX_NOTES), each start with how long it took, the Audio Session
// type the phone held just before it (the voice recorder asks "play-and-record" for a take,
// lib/recorder.ts) and the session's state; and "ambient" is declared again before every
// start, not only at the app's start and at a tap.
//
// His logs of 2026-12-03 (two more stops, "one at the 2 second mark when the countdown was
// only 5 seconds then I restarted the music and again it stopped at the 3 second mark"):
// the start at his first tap took 18 ms and the music played on; the start a countdown made
// by itself, 2 s before the end of a hold's 5-second slow start, took 759 ms, and the music
// stopped as it ended. Every stop on record came at a start that a countdown made after the
// sound was let go (2026-11-09, 11-25, 12-02, 12-03). So the sound now stays on for the
// whole session: the first tap starts it, a tap starts it again if the phone stopped it,
// and it is let go only when the session screen closes or the app goes to the background
// (letGoSessionSound, called by lib/useSessionSound.ts). A countdown still starts it when
// no tap has, so a bell is never lost. His test the same day: "This worked. sound continued
// with both loudspeaker and headphones". His answer to "Do we need the other options?":
// the "held", "short" and "file" ways are gone (Settings › Bells keeps On and Off only).
// CLAUDE.md, Key Rule 27: no countdown starts the session's sound.
//
// His report of 2026-12-04, after the other ways were removed: "the music stops now when I
// just use or open the health app". With the sound on for the whole session, a sound was
// left behind when a session screen closed or the app went to the background while the
// phone held it as "interrupted": the let-go acted only on a "running" sound, and outside a
// session screen nothing let it go at all. Safari starts an interrupted sound again by
// itself when the page comes back to the front, which is a start no tap made, the kind that
// stopped his music. Now: a sound the phone took away is let go too (suspend() also on
// "interrupted"); with no session screen open the app holds NO sound: it is closed when the
// last session screen closes (after the sound playing ends), when the app goes to the
// background or comes back to the front (watchAppSound, main.tsx), and when the phone
// starts it by itself; and every start the phone makes by itself is written in the log.
// The next session's first tap makes a new sound and starts it (a tap start).
import { BELLS, PARTIALS, REST_OVER, TICK, partialSeconds, type Ending, type Strike } from './soundFiles'

export type { Ending } from './soundFiles'

type Ctx = AudioContext

let ctx: Ctx | null = null
let bellsOn = true
/** The sound has started once; from then on a countdown may start it by itself when no tap
 *  has started it again (iOS starts a sound from a tap first). */
let unlocked = false

/** How long after the last bell or beep ends a closed session screen lets the sound go. */
export const RELEASE_AFTER_MS = 500
let releaseTimer: ReturnType<typeof setTimeout> | null = null
/** The end of the longest sound playing: the sound is never let go before it. */
let busyUntil = 0
/** How long before a countdown's next beep or bell the sound is started when no tap has
 *  started it: longer than the iPhone takes to start a sound (about a second). */
export const WAKE_AHEAD_MS = 2000
/** A beep that could only play this long after it was due is left out. */
export const TICK_LATE_MS = 300
/** The start of the sound in progress: every sound waits for this one, never a second. */
let waking: Promise<void> | null = null

type SoundLog = (kind: string, detail: Record<string, unknown>) => void
let soundLog: SoundLog | null = null
let notes = 0
/** Sound lines written per app start: every start and stop of a long session, with a limit
 *  only against a fault that would fill the log. */
export const MAX_NOTES = 400
/** Starts of the sound in this app start, counted in the log. */
let starts = 0
/** Session screens open now (lib/useSessionSound.ts). With none open, the app holds no sound
 *  at all, so the phone has none to start by itself (his report, 2026-12-04). */
let screensOpen = 0
/** Until this time a change of the sound to "running" is the app's own start; after it, the
 *  phone started the sound by itself. */
let ownStartUntil = 0
/** How long after a start of the app's own its "running" state change may still arrive. */
export const OWN_START_MS = 1000

/** Where every start and stop of the sound is written (the debug log). */
export function setSoundLog(log: SoundLog | null): void {
  soundLog = log
}

function note(kind: string, detail: Record<string, unknown>): void {
  if (!soundLog || notes >= MAX_NOTES) return
  notes += 1
  soundLog(kind, detail)
}

function dropRelease(): void {
  if (releaseTimer !== null) clearTimeout(releaseTimer)
  releaseTimer = null
}

/** The Settings switch (KEYS.bells). Off closes the sound, so the phone's audio is let go
 *  at once, and no tap or countdown starts it again until the bells are on. */
export function setBells(on: boolean): void {
  bellsOn = on
  if (on) return
  unlocked = false
  busyUntil = 0
  waking = null
  dropRelease()
  if (ctx) {
    const closing = ctx
    ctx = null
    void closing.close().catch(() => undefined)
  }
}

function context(): Ctx | null {
  if (!bellsOn || typeof window === 'undefined') return null
  const Audio = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
  if (!Audio) return null
  if (!ctx) {
    const made = new Audio()
    ctx = made
    // Safari's own state when the phone takes the sound away ("interrupted"), and every start
    // the phone makes by itself: written down. With no session screen open, a start the phone
    // made is closed at once (his report, 2026-12-04).
    made.onstatechange = () => {
      if (made !== ctx) return
      if (made.state === 'running') {
        if (Date.now() <= ownStartUntil) return
        note('the phone started the sound by itself', { screen_open: screensOpen > 0, ...sessionNow() })
        if (screensOpen === 0) closeSound('the phone started it with no session screen open')
        return
      }
      if (!['suspended', 'closed'].includes(made.state)) note('sound state', { sound: made.state, ...sessionNow() })
    }
  }
  return ctx
}

/** The Audio Session type: sounds that mix with the music already playing (WP-29). */
export const AUDIO_SESSION_TYPE = 'ambient'

type AudioSessionLike = { type: string; state?: string }
type SessionHost = Navigator & { audioSession?: AudioSessionLike }

/** The phone's Audio Session, if the browser has the API. */
function audioSessionOf(nav: Navigator | undefined = typeof navigator === 'undefined' ? undefined : navigator): AudioSessionLike | undefined {
  return (nav as SessionHost | undefined)?.audioSession
}

/** For the log: the Audio Session's type and state at this moment. */
function sessionNow(): Record<string, unknown> {
  const session = audioSessionOf()
  return session ? { type: session.type, session: session.state ?? null } : { type: null }
}

/** Declare sounds that mix with other audio. Call at the app's start, before any sound. */
export function declareMixing(nav: Navigator | undefined = typeof navigator === 'undefined' ? undefined : navigator): void {
  const session = audioSessionOf(nav)
  if (session) session.type = AUDIO_SESSION_TYPE
}

/** Start the sound: one start at a time, which every sound waits for. A refused start
 *  still lets the sounds try. "ambient" is declared again first: the type can have changed
 *  since the last start (the voice recorder's "play-and-record"), and the log line says what
 *  it was (his report, 2026-12-02). */
function wake(c: Ctx, why: string, nav?: Navigator): Promise<void> {
  if (waking) return waking
  const asked = Date.now()
  const before = audioSessionOf(nav)?.type ?? null
  declareMixing(nav)
  starts += 1
  const n = starts
  ownStartUntil = Number.POSITIVE_INFINITY
  const started: Promise<void> = c.resume()
    .then(
      () => {
        if (ctx === c) unlocked = true
        note(why, { start: n, start_ms: Date.now() - asked, type_before: before, sound: c.state, ...sessionNow() })
      },
      () => note('the sound could not start', { start: n, why, ...sessionNow() }),
    )
    .finally(() => {
      ownStartUntil = Date.now() + OWN_START_MS
      if (waking === started) waking = null
    })
  waking = started
  return started
}

/** Close the sound: the phone's audio is let go and nothing is left that the phone could
 *  start again by itself. The next tap on a session screen makes a new sound. */
function closeSound(why: string): void {
  dropRelease()
  if (!ctx) return
  const closing = ctx
  ctx = null
  unlocked = false
  waking = null
  busyUntil = 0
  void closing.close().then(() => note('sound closed', { why, ...sessionNow() }), () => undefined)
}

/** A tap on a session screen: declare sounds that mix with other audio, and start the sound
 *  if it is not on (the first tap, or after the phone stopped it). A start from a tap is
 *  quick and kept his music playing (his log, 2026-12-03). A let-go still to come is
 *  dropped: a tap means a session screen is in use. */
export function unlockAudio(nav: Navigator | undefined = typeof navigator === 'undefined' ? undefined : navigator): void {
  declareMixing(nav)
  const c = context()
  if (!c) return
  dropRelease()
  if (c.state === 'running' || waking !== null) return
  void wake(c, unlocked ? 'sound started again at a tap' : 'sound started at the first tap', nav)
}

export function audioState(): string {
  return ctx?.state ?? 'not started'
}

/** For the debug log: the Audio Session type the phone holds (null: the browser has no
 *  Audio Session API) and the sound's state. */
export function audioReport(nav: Navigator = navigator): { session: string | null; sound: string; bells: boolean } {
  const session = (nav as SessionHost).audioSession
  return { session: session ? session.type : null, sound: audioState(), bells: bellsOn }
}

let reported = false

/** The first tap's report, once per app start, and again a second later, when the sound
 *  has had time to start. */
export function reportAudioOnce(log: (detail: Record<string, unknown>) => void, nav: Navigator = navigator): void {
  if (reported) return
  reported = true
  log({ at: 'first tap', ...audioReport(nav) })
  setTimeout(() => log({ at: 'a second later', ...audioReport(nav) }), 1000)
}

/** Play one sound `seconds` long, starting the sound first if it is not on. A sound with
 *  `dropLateMs` is left out when it could only start that much after it was due (a beep;
 *  never a bell), so two beeps never sound as one (his report, 2026-11-25). */
function play(build: (c: Ctx, out: AudioNode) => void, seconds: number, dropLateMs: number | null = null): void {
  const c = context()
  if (!c) return
  const due = Date.now()
  const go = () => {
    const late = Date.now() - due
    if (dropLateMs !== null && late > dropLateMs) {
      note('a late beep was left out', { late_ms: late })
      return
    }
    try {
      build(c, c.destination)
    } catch {
      // a sound that cannot play must never stop the session
    }
    busyUntil = Math.max(busyUntil, Date.now() + seconds * 1000)
  }
  if (c.state === 'running' && waking === null) {
    go()
    return
  }
  void wake(c, 'sound woken for a bell').then(go)
}

/** Start the sound before a countdown's next beep or bell, `ms` from now, when no tap has
 *  started it since it was let go (the app came back from the background with a countdown
 *  running), so the beep plays on its second. Called by the session screens; nothing to do
 *  while the sound is on, and nothing before the first start. */
export function wakeAhead(ms: number): void {
  if (!unlocked || ms <= 0) return
  const c = context()
  if (!c || (c.state === 'running' && waking === null)) return
  void wake(c, 'sound woken ahead of a beep')
}

/** Let the sound go (suspend it) once the sound playing has ended, or at once (`now`) when
 *  the app goes to the background from a session screen, before the phone stops the page.
 *  The next tap starts it again. When the last session screen closes, the sound is closed
 *  instead (sessionScreenClosed). */
export function letGoSessionSound(why: string, now = false): void {
  if (!ctx) return
  const c = ctx
  dropRelease()
  const go = () => {
    releaseTimer = null
    // A sound the phone took away ("interrupted") is let go too: left as it is, Safari starts
    // it again by itself when the app comes back (his report, 2026-12-04).
    if (ctx !== c || c.state === 'suspended' || c.state === 'closed') return
    const was = c.state
    void c.suspend().then(() => note('sound let go', { why, was, sound: c.state, ...sessionNow() }), () => undefined)
  }
  if (now) {
    go()
    return
  }
  releaseTimer = setTimeout(go, Math.max(0, busyUntil - Date.now()) + RELEASE_AFTER_MS)
}

/** A session screen opened (lib/useSessionSound.ts): a close still to come is dropped. */
export function sessionScreenOpened(): void {
  screensOpen += 1
  dropRelease()
}

/** A session screen closed. When it was the last one, the sound is closed once the sound
 *  playing has ended: outside a session the app holds no sound (his report, 2026-12-04). */
export function sessionScreenClosed(): void {
  screensOpen = Math.max(0, screensOpen - 1)
  if (screensOpen > 0 || !ctx) return
  dropRelease()
  releaseTimer = setTimeout(() => {
    releaseTimer = null
    if (screensOpen === 0) closeSound('the session screen closed')
  }, Math.max(0, busyUntil - Date.now()) + RELEASE_AFTER_MS)
}

/** For the whole app, whatever the screen (main.tsx): with no session screen open, a sound
 *  left behind is closed when the app goes to the background and when it comes back to the
 *  front. A session screen lets its own sound go (useSessionSound). */
export function watchAppSound(doc: Document = document): () => void {
  const onVisibility = () => {
    if (screensOpen > 0 || !ctx) return
    closeSound(doc.visibilityState === 'hidden'
      ? 'the app went to the background with no session screen open'
      : 'the app came back with no session screen open')
  }
  doc.addEventListener('visibilitychange', onVisibility)
  return () => doc.removeEventListener('visibilitychange', onVisibility)
}

// ─── The sounds ─────────────────────────────────────────────────────────────────────

/** A plain tone: the 3-2-1 ticks. Thin and short, so it never sounds like a bell. */
export function tick(): void {
  play((c, out) => {
    const o = c.createOscillator()
    const g = c.createGain()
    o.connect(g)
    g.connect(out)
    o.type = 'sine'
    o.frequency.value = TICK.frequency
    g.gain.setValueAtTime(TICK.volume, c.currentTime)
    g.gain.exponentialRampToValueAtTime(0.001, c.currentTime + TICK.seconds)
    o.start(c.currentTime)
    o.stop(c.currentTime + TICK.seconds)
  }, TICK.seconds, TICK_LATE_MS)
}

/** One struck-bell hit: mildly inharmonic partials, the higher ones decaying fastest. */
function strike(s: Strike): void {
  play((c, out) => {
    const t0 = c.currentTime + s.at
    for (const p of PARTIALS) {
      const o = c.createOscillator()
      const g = c.createGain()
      o.connect(g)
      g.connect(out)
      o.type = 'sine'
      o.frequency.setValueAtTime(s.root * p.r, t0)
      g.gain.setValueAtTime(0.0001, t0)
      g.gain.linearRampToValueAtTime(s.volume * p.g, t0 + 0.002)
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + s.length * p.d)
      o.start(t0)
      o.stop(t0 + partialSeconds(s, p))
    }
  }, s.at + s.length + 0.02)
}

/** The bell a hold rings at its end, by the engine's ending. */
export function bell(ending: Ending): void {
  for (const s of BELLS[ending]) strike(s)
}

/** The rest's end: a rising pair, so it is never the hold's swap. */
export function restOver(): void {
  for (const s of REST_OVER) strike(s)
}
