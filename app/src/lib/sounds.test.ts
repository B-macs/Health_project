// The session's sounds mix with the music already playing (WP-29, the owner, 2026-10-26:
// "Keep Spotify music and Apple Podcasts playing"). "playback" stops other audio on iOS.
//
// His logs of 2026-12-03: every stop of his music came when a countdown started the app's
// sound by itself after it was let go; a start from a tap never stopped it. The sound now
// stays on for the whole session (CLAUDE.md, Key Rule 27), and the other ways of playing it
// ("held", "short", "file") were removed the same day, his answer.
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  AUDIO_SESSION_TYPE, RELEASE_AFTER_MS, WAKE_AHEAD_MS, audioReport, bell, declareMixing, letGoSessionSound,
  reportAudioOnce, restOver, setBells, setSoundLog, tick, unlockAudio, wakeAhead,
} from './sounds'
import { DEFAULT_SETTINGS } from './settings'

const screens = import.meta.glob<string>('../screens/*.tsx', { query: '?raw', import: 'default', eager: true })

/** A made-up audio player: counts its starts, starts at once, and builds no sound (a
 *  sound that cannot be built is left out, which a session survives). */
class FakeContext {
  static made = 0
  static resumes = 0
  static last: FakeContext | null = null
  state = 'suspended'
  closed = false
  constructor() {
    FakeContext.made += 1
    FakeContext.last = this
  }
  resume() {
    FakeContext.resumes += 1
    this.state = 'running'
    return Promise.resolve()
  }
  suspend() {
    this.state = 'suspended'
    return Promise.resolve()
  }
  close() {
    this.closed = true
    return Promise.resolve()
  }
}

const sound = () => audioReport({} as Navigator).sound

/** Each test starts with no sound: the bells switched off and on again closes it. */
function reset(): void {
  setBells(false)
  setBells(true)
  setSoundLog(null)
  vi.useRealTimers()
  vi.unstubAllGlobals()
}

/** The first tap of a session, on a fake clock, with every log line kept. */
async function firstTap(nav: Navigator = {} as Navigator): Promise<string[]> {
  vi.useFakeTimers()
  vi.stubGlobal('window', { AudioContext: FakeContext })
  const lines: string[] = []
  setSoundLog((kind) => lines.push(kind))
  FakeContext.made = 0
  FakeContext.resumes = 0
  unlockAudio(nav)
  await vi.advanceTimersByTimeAsync(0)
  return lines
}

/** A rest's end as the session screen plays it: the sound woken ahead (nothing to do when it
 *  is on), the 3-2-1 and the rising pair. */
async function restEnd(): Promise<void> {
  wakeAhead(WAKE_AHEAD_MS)
  await vi.advanceTimersByTimeAsync(WAKE_AHEAD_MS)
  for (let i = 0; i < 3; i += 1) {
    tick()
    await vi.advanceTimersByTimeAsync(1000)
  }
  restOver()
  await vi.advanceTimersByTimeAsync(2100)
}

describe('the audio session', () => {
  it('declares sounds that mix with other audio, never a media player', () => {
    const audioSession = { type: 'auto' }
    unlockAudio({ audioSession } as unknown as Navigator)
    expect(audioSession.type).toBe('ambient')
    expect(AUDIO_SESSION_TYPE).not.toBe('playback')
  })

  it('a browser without the Audio Session API is left alone', () => {
    expect(() => unlockAudio({} as Navigator)).not.toThrow()
  })

  it('is declared at the start, before any sound exists (his report, 2026-10-29)', () => {
    const audioSession = { type: 'auto' }
    declareMixing({ audioSession } as unknown as Navigator)
    expect(audioSession.type).toBe('ambient')
    expect(audioReport({ audioSession } as unknown as Navigator).session).toBe('ambient')
  })

  it('reports a browser without the Audio Session API as null, not as a type', () => {
    expect(audioReport({} as Navigator).session).toBeNull()
  })
})

describe('the bells switch (his choice, 2026-10-29)', () => {
  afterEach(reset)

  it('off, a tap starts no sound at all', () => {
    vi.stubGlobal('window', { AudioContext: FakeContext })
    FakeContext.made = 0
    setBells(false)
    unlockAudio({} as Navigator)
    bell('finish')
    tick()
    expect(FakeContext.made).toBe(0)
    expect(audioReport({} as Navigator)).toEqual({ session: null, sound: 'not started', bells: false })
  })

  it('switched off during a session, the running sound is closed', async () => {
    await firstTap()
    expect(sound()).toBe('running')
    setBells(false)
    expect(sound()).toBe('not started')
    expect(FakeContext.last!.closed).toBe(true)
  })
})

describe('the sound stays on for the whole session (his logs, 2026-12-03)', () => {
  afterEach(reset)

  it('the first tap starts the sound, and no countdown, beep or bell starts it again', async () => {
    const lines = await firstTap()
    for (let rest = 0; rest < 5; rest += 1) {
      await restEnd()
      bell('done')
      await vi.advanceTimersByTimeAsync(60_000)
    }
    expect(FakeContext.resumes).toBe(1)
    expect(sound()).toBe('running')
    expect(lines).toEqual(['sound started at the first tap'])
  })

  it('two taps of one press (the screen and its button) start the sound once', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: FakeContext })
    FakeContext.resumes = 0
    unlockAudio({} as Navigator)
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(FakeContext.resumes).toBe(1)
  })

  it('a tap starts the sound again when the phone stopped it; a tap on a running sound does nothing', async () => {
    const lines = await firstTap()
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(FakeContext.resumes).toBe(1)
    FakeContext.last!.state = 'interrupted'
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(FakeContext.resumes).toBe(2)
    expect(sound()).toBe('running')
    expect(lines).toEqual(['sound started at the first tap', 'sound started again at a tap'])
  })

  it('the app going to the background lets the sound go at once; the next tap starts it', async () => {
    const lines = await firstTap()
    letGoSessionSound('the app went to the background', true)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('suspended')
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('running')
    expect(lines).toEqual(['sound started at the first tap', 'sound let go', 'sound started again at a tap'])
  })

  it('with no tap since it was let go, a countdown still starts it, so no bell is lost', async () => {
    const lines = await firstTap()
    letGoSessionSound('the app went to the background', true)
    await vi.advanceTimersByTimeAsync(0)
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('running')
    expect(lines).toContain('sound woken ahead of a beep')
    await vi.advanceTimersByTimeAsync(60_000)
    expect(sound()).toBe('running')
  })

  it('leaving the session screen lets the sound go after the bell has rung out', async () => {
    await firstTap()
    bell('finish')
    letGoSessionSound('the session screen closed')
    await vi.advanceTimersByTimeAsync(2000)
    expect(sound()).toBe('running')
    await vi.advanceTimersByTimeAsync(1500)
    expect(sound()).toBe('suspended')
  })

  it('leaving with no sound playing lets it go right after', async () => {
    await firstTap()
    letGoSessionSound('the session screen closed')
    await vi.advanceTimersByTimeAsync(RELEASE_AFTER_MS)
    expect(sound()).toBe('suspended')
  })

  it('a tap on a session screen right after leaving one keeps the sound on', async () => {
    await firstTap()
    letGoSessionSound('the session screen closed')
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(10_000)
    expect(sound()).toBe('running')
    expect(FakeContext.resumes).toBe(1)
  })

  // A new screen that plays a beep or a bell and forgets the hook would let a countdown
  // start the sound again: the fault that stopped his music.
  it('every screen that plays a beep or a bell keeps the sound on while it is open', () => {
    expect(Object.keys(screens).length).toBeGreaterThan(10)
    const SOUNDS = ['tick', 'bell', 'restOver', 'wakeAhead']
    const imported = (text: string) => (text.split(String.fromCharCode(10)).find((l) => l.includes("from '../lib/sounds'")) ?? '')
      .replace(/[{},]/g, ' ').split(' ')
    const playing = Object.entries(screens).filter(([, text]) => imported(text).some((name) => SOUNDS.includes(name)))
    expect(playing.map(([file]) => file)).toEqual(expect.arrayContaining(['../screens/Session.tsx', '../screens/VoiceCard.tsx']))
    for (const [file, text] of playing) expect(text, file).toContain('useSessionSound()')
  })

  it('the settings carry no choice of how the sound plays any more (his answer, 2026-12-03)', () => {
    expect(Object.keys(DEFAULT_SETTINGS)).not.toContain('soundWay')
    expect(screens['../screens/Settings.tsx']).not.toContain('soundWay')
  })
})

// His report of 2026-12-02: "The beeper stops the music again, this time about a half a
// second before 3 starts". The log kept only the first 12 starts and stops of an app start,
// so a stop later in a session left no line to read.
describe('every start of the sound is in the log (his report, 2026-12-02)', () => {
  afterEach(reset)

  it('a long session: every start and stop is written, past the first twelve', async () => {
    const audioSession = { type: 'ambient', state: 'inactive' }
    vi.stubGlobal('navigator', { audioSession })
    await firstTap({ audioSession } as unknown as Navigator)
    const lines: string[] = []
    const details: Record<string, unknown>[] = []
    setSoundLog((kind, detail) => {
      lines.push(kind)
      details.push(detail)
    })
    for (let away = 0; away < 30; away += 1) {
      letGoSessionSound('the app went to the background', true)
      await vi.advanceTimersByTimeAsync(0)
      unlockAudio({ audioSession } as unknown as Navigator)
      await vi.advanceTimersByTimeAsync(0)
    }
    expect(lines.filter((l) => l === 'sound let go')).toHaveLength(30)
    expect(lines.filter((l) => l === 'sound started again at a tap')).toHaveLength(30)
    const counted = details.map((d) => d.start).filter((n): n is number => typeof n === 'number')
    expect(counted).toHaveLength(30)
    expect(counted.slice(1).every((n, i) => n === counted[i] + 1)).toBe(true)
  })

  it('"ambient" is declared again before every start, and the log says what it was', async () => {
    const audioSession = { type: 'ambient', state: 'inactive' }
    vi.stubGlobal('navigator', { audioSession })
    await firstTap({ audioSession } as unknown as Navigator)
    const lines: { kind: string; detail: Record<string, unknown> }[] = []
    setSoundLog((kind, detail) => lines.push({ kind, detail }))
    letGoSessionSound('the app went to the background', true)
    await vi.advanceTimersByTimeAsync(0)
    audioSession.type = 'play-and-record'          // the voice recorder's type for a take
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(0)
    expect(audioSession.type).toBe('ambient')
    expect(lines.find((l) => l.kind === 'sound woken ahead of a beep')?.detail).toMatchObject({
      type_before: 'play-and-record', type: 'ambient', session: 'inactive', sound: 'running',
    })
  })
})

describe('the first tap report', () => {
  afterEach(() => vi.useRealTimers())

  it('logs once per app start: at the tap and a second later', () => {
    vi.useFakeTimers()
    const lines: Record<string, unknown>[] = []
    const nav = { audioSession: { type: 'ambient' } } as unknown as Navigator
    reportAudioOnce((d) => lines.push(d), nav)
    reportAudioOnce((d) => lines.push(d), nav)
    expect(lines).toEqual([expect.objectContaining({ at: 'first tap', session: 'ambient' })])
    vi.advanceTimersByTime(1000)
    expect(lines.map((d) => d.at)).toEqual(['first tap', 'a second later'])
  })
})

// His report of 2026-11-25: "it's like the timer is not sounding on the 3 second but racing
// through and sounding both at 2 seconds". On the iPhone a sound takes about a second to
// start; the fake phone below starts it after START_MS. With the sound on for the whole
// session this happens only when a countdown has to start it (no tap since it was let go).
describe('a slow start of the sound, as on the iPhone (2026-11-25)', () => {
  const START_MS = 1200
  class SlowContext {
    static resumes = 0
    static beeps = 0
    state = 'suspended'
    currentTime = 0
    destination = {}
    resume() {
      SlowContext.resumes += 1
      return new Promise<void>((done) => setTimeout(() => {
        this.state = 'running'
        done()
      }, START_MS))
    }
    suspend() {
      this.state = 'suspended'
      return Promise.resolve()
    }
    close() {
      return Promise.resolve()
    }
    createOscillator() {
      return { connect() {}, start() { SlowContext.beeps += 1 }, stop() {}, type: '', frequency: { value: 0, setValueAtTime() {} } }
    }
    createGain() {
      return { connect() {}, gain: { setValueAtTime() {}, exponentialRampToValueAtTime() {}, linearRampToValueAtTime() {} } }
    }
  }

  afterEach(reset)

  /** The first tap has started the sound, and the app went to the background. */
  const letGo = async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: SlowContext })
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(START_MS)
    letGoSessionSound('the app went to the background', true)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('suspended')
    SlowContext.resumes = 0
    SlowContext.beeps = 0
  }

  it('two beeps that wait for the same start never sound together: the late one is left out', async () => {
    await letGo()
    tick()                                        // the "3": the sound starts
    await vi.advanceTimersByTimeAsync(1000)
    tick()                                        // the "2", while the sound is still starting
    await vi.advanceTimersByTimeAsync(START_MS)
    expect(SlowContext.resumes).toBe(1)
    expect(SlowContext.beeps).toBe(1)
  })

  it('the sound is started ahead of the countdown, so the 3 plays on its second', async () => {
    await letGo()
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(WAKE_AHEAD_MS)
    tick()
    expect(SlowContext.beeps).toBe(1)             // at once, no start to wait for
    await vi.advanceTimersByTimeAsync(1000)
    tick()
    expect(SlowContext.beeps).toBe(2)
    expect(SlowContext.resumes).toBe(1)
  })

  it('a bell is never left out, even when it waited for the start', async () => {
    await letGo()
    bell('finish')
    await vi.advanceTimersByTimeAsync(START_MS)
    expect(SlowContext.beeps).toBeGreaterThan(0)
  })

  it('no start ahead of a countdown before the first start of the session', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: SlowContext })
    SlowContext.resumes = 0
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(START_MS)
    expect(SlowContext.resumes).toBe(0)
  })
})
