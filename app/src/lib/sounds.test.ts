// The session's sounds mix with the music already playing (WP-29, the owner, 2026-10-26:
// "Keep Spotify music and Apple Podcasts playing"). "playback" stops other audio on iOS.
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  AUDIO_SESSION_TYPE, DEFAULT_SOUND_WAY, HELD_RELEASE_MS, RELEASE_AFTER_MS, WAKE_AHEAD_MS, audioReport, bell,
  declareMixing, letGoSessionSound, reportAudioOnce, restOver, setBells, setSoundLog, setSoundWay, tick, unlockAudio,
  wakeAhead,
} from './sounds'
import { DEFAULT_SETTINGS } from './settings'

const screens = import.meta.glob<string>('../screens/*.tsx', { query: '?raw', import: 'default', eager: true })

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
  class FakeContext {
    static made = 0
    state = 'suspended'
    closed = false
    constructor() {
      FakeContext.made += 1
    }
    resume() {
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

  afterEach(() => {
    setBells(true)
    setBells(false)
    setBells(true)
    vi.unstubAllGlobals()
  })

  it('off, a tap starts no sound at all', () => {
    vi.stubGlobal('window', { AudioContext: FakeContext })
    FakeContext.made = 0
    setBells(false)
    unlockAudio({} as Navigator)
    bell('finish')
    tick()
    expect(FakeContext.made).toBe(0)
    expect(audioReport({} as Navigator)).toEqual({ session: null, sound: 'not started', bells: false, way: DEFAULT_SOUND_WAY })
  })

  it('switched off during a session, the running sound is closed', () => {
    vi.stubGlobal('window', { AudioContext: FakeContext })
    setBells(true)
    unlockAudio({} as Navigator)
    expect(audioReport({} as Navigator).sound).toBe('running')
    setBells(false)
    expect(audioReport({} as Navigator).sound).toBe('not started')
  })
})

describe('the sound runs only while a bell or a beep plays (his choice, 2026-10-29)', () => {
  // No oscillators: building a sound throws inside play(), which a session survives, and
  // the hold and the release still run.
  class FakeContext {
    static resumes = 0
    state = 'suspended'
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
      return Promise.resolve()
    }
  }

  afterEach(() => {
    setSoundWay(DEFAULT_SOUND_WAY)
    setBells(false)
    setBells(true)
    setSoundLog(null)
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  // The way of 2026-10-29/30, still offered in Settings as "short".
  const start = async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: FakeContext })
    setSoundWay('short')
    FakeContext.resumes = 0
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
  }

  it('the first tap starts the sound, and it is let go right after', async () => {
    await start()
    expect(audioReport({} as Navigator).sound).toBe('running')
    await vi.advanceTimersByTimeAsync(RELEASE_AFTER_MS)
    expect(audioReport({} as Navigator).sound).toBe('suspended')
  })

  it('a later tap leaves the sound alone', async () => {
    await start()
    await vi.advanceTimersByTimeAsync(RELEASE_AFTER_MS)
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(FakeContext.resumes).toBe(1)
    expect(audioReport({} as Navigator).sound).toBe('suspended')
  })

  it('a beep wakes the sound and lets it go once the beep has ended', async () => {
    await start()
    await vi.advanceTimersByTimeAsync(RELEASE_AFTER_MS)
    tick()
    await vi.advanceTimersByTimeAsync(0)
    expect(audioReport({} as Navigator).sound).toBe('running')
    await vi.advanceTimersByTimeAsync(120 + RELEASE_AFTER_MS)
    expect(audioReport({} as Navigator).sound).toBe('suspended')
  })

  it('a long bell keeps the sound until its last strike has rung out', async () => {
    await start()
    bell('finish')
    await vi.advanceTimersByTimeAsync(2000)
    expect(audioReport({} as Navigator).sound).toBe('running')
    await vi.advanceTimersByTimeAsync(1500)
    expect(audioReport({} as Navigator).sound).toBe('suspended')
  })

  it('writes the starts and releases into the log, the first tap\'s start too', async () => {
    const lines: string[] = []
    setSoundLog((kind) => lines.push(kind))
    await start()
    await vi.advanceTimersByTimeAsync(RELEASE_AFTER_MS)
    tick()
    await vi.advanceTimersByTimeAsync(120 + RELEASE_AFTER_MS)
    expect(lines).toEqual(['sound started at the first tap', 'sound let go', 'sound woken for a bell', 'sound let go'])
  })
})

// His report of 2026-12-02: "The beeper stops the music again, this time about a half a
// second before 3 starts". The log kept only the first 12 starts and stops of an app start,
// so a stop later in a session left no line to read.
describe('every start of the sound is in the log (his report, 2026-12-02)', () => {
  class FakeContext {
    state = 'suspended'
    resume() {
      this.state = 'running'
      return Promise.resolve()
    }
    suspend() {
      this.state = 'suspended'
      return Promise.resolve()
    }
    close() {
      return Promise.resolve()
    }
  }

  afterEach(() => {
    setSoundWay(DEFAULT_SOUND_WAY)
    setBells(false)
    setBells(true)
    setSoundLog(null)
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  const begin = async (audioSession: { type: string; state?: string }) => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: FakeContext })
    vi.stubGlobal('navigator', { audioSession })
    setSoundWay('held')                             // the way that lets the sound go between bells
    const lines: { kind: string; detail: Record<string, unknown> }[] = []
    setSoundLog((kind, detail) => lines.push({ kind, detail }))
    unlockAudio({ audioSession } as unknown as Navigator)
    await vi.advanceTimersByTimeAsync(HELD_RELEASE_MS)
    return lines
  }

  it('a long session: every start and stop is written, past the first twelve', async () => {
    const lines = await begin({ type: 'ambient', state: 'inactive' })
    for (let rest = 0; rest < 30; rest += 1) {
      wakeAhead(WAKE_AHEAD_MS)
      await vi.advanceTimersByTimeAsync(WAKE_AHEAD_MS + HELD_RELEASE_MS)
    }
    expect(lines.filter((l) => l.kind === 'sound woken ahead of a beep')).toHaveLength(30)
    expect(lines.filter((l) => l.kind === 'sound let go')).toHaveLength(31)
    // Counted over the app start: the first tap's start, then one more for each wake.
    const counted = lines.map((l) => l.detail.start).filter((n): n is number => typeof n === 'number')
    expect(counted).toHaveLength(31)
    expect(counted.slice(1).every((n, i) => n === counted[i] + 1)).toBe(true)
  })

  it('"ambient" is declared again before every start, and the log says what it was', async () => {
    const audioSession = { type: 'ambient', state: 'inactive' }
    const lines = await begin(audioSession)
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

describe('the headphone test ways (WP-42, his report of 2026-11-03)', () => {
  // "On the headphones, End of the rest": the music stops after the 3-2-1 beeps.
  class FakeContext {
    static resumes = 0
    static made = 0
    state = 'suspended'
    constructor() {
      FakeContext.made += 1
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
      return Promise.resolve()
    }
  }

  afterEach(() => {
    setSoundWay(DEFAULT_SOUND_WAY)
    setBells(false)
    setBells(true)
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  const restEnd = async () => {
    for (let i = 0; i < 3; i += 1) {
      tick()
      await vi.advanceTimersByTimeAsync(1000)
    }
    restOver()
    await vi.advanceTimersByTimeAsync(2100)
  }

  const started = async (way: 'short' | 'held') => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: FakeContext })
    setSoundWay(way)
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(HELD_RELEASE_MS)
    FakeContext.resumes = 0
  }

  it('short: the end of a rest starts the sound four times', async () => {
    await started('short')
    await restEnd()
    expect(FakeContext.resumes).toBe(4)
  })

  it('held: the sound starts once at the first beep and stays on through the bell', async () => {
    await started('held')
    await restEnd()
    expect(FakeContext.resumes).toBe(1)
    expect(audioReport({} as Navigator)).toMatchObject({ sound: 'running', way: 'held' })
    await vi.advanceTimersByTimeAsync(HELD_RELEASE_MS)
    expect(audioReport({} as Navigator).sound).toBe('suspended')
  })

  it('file: the sounds play as audio files and the live sound never starts', async () => {
    const played: string[] = []
    let files = 0
    class FakeAudio {
      muted = false
      preload = ''
      currentTime = 0
      constructor(public src: string) {}
      play() {
        if (!this.muted) played.push(this.src)
        return Promise.resolve()
      }
      pause() {}
    }
    vi.stubGlobal('window', { AudioContext: FakeContext })
    vi.stubGlobal('Audio', FakeAudio)
    vi.stubGlobal('URL', { createObjectURL: () => `blob:${(files += 1)}` })
    FakeContext.made = 0
    setSoundWay('file')
    unlockAudio({} as Navigator)
    await Promise.resolve()
    expect(files).toBe(6)
    tick()
    restOver()
    bell('done')
    expect(played).toHaveLength(3)
    expect(new Set(played).size).toBe(3)
    expect(FakeContext.made).toBe(0)
    expect(audioReport({} as Navigator).way).toBe('file')
  })

  it('an unknown way reads as the default', () => {
    setSoundWay('loud' as never)
    expect(audioReport({} as Navigator).way).toBe(DEFAULT_SOUND_WAY)
  })

  it('the whole session is the way unless Settings says otherwise (his log, 2026-12-03)', () => {
    expect(DEFAULT_SOUND_WAY).toBe('session')
    expect(DEFAULT_SETTINGS.soundWay).toBe('session')
  })
})

// His report of 2026-11-25: "it's like the timer is not sounding on the 3 second but racing
// through and sounding both at 2 seconds". On the iPhone a sound that was let go takes about
// a second to start again; the fake phone below starts it after START_MS.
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

  afterEach(() => {
    setSoundWay(DEFAULT_SOUND_WAY)
    setBells(false)
    setBells(true)
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  /** The first tap has started the sound, and it has been let go again. */
  const letGo = async (way: 'short' | 'held' = 'held') => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: SlowContext })
    setSoundWay(way)
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(START_MS + HELD_RELEASE_MS)
    expect(audioReport({} as Navigator).sound).toBe('suspended')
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

  it('held: the sound is woken ahead of the countdown, so the 3 plays on its second', async () => {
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

  it('held: a wake ahead keeps the sound on until the beep it was woken for', async () => {
    await letGo()
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(START_MS + 600)
    expect(audioReport({} as Navigator).sound).toBe('running')
  })

  it('a bell is never left out, even when it waited for the start', async () => {
    await letGo()
    bell('finish')
    await vi.advanceTimersByTimeAsync(START_MS)
    expect(SlowContext.beeps).toBeGreaterThan(0)
  })

  it('no wake ahead before the first tap, and none in the short way', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: SlowContext })
    SlowContext.resumes = 0
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(START_MS)
    expect(SlowContext.resumes).toBe(0)
    setBells(false)
    setBells(true)
    await letGo('short')
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(START_MS)
    expect(SlowContext.resumes).toBe(0)
  })
})

// His log of 2026-12-03: "one at the 2 second mark when the countdown was only 5 seconds then
// I restarted the music and again it stopped at the 3 second mark". The start from his first
// tap took 18 ms and the music played on; the start a countdown made by itself took 759 ms
// and the music stopped. The "session" way keeps the sound on, so no countdown starts it.
describe('the whole session way (his log, 2026-12-03)', () => {
  class FakeContext {
    static resumes = 0
    static last: FakeContext | null = null
    state = 'suspended'
    constructor() {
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
      return Promise.resolve()
    }
  }

  afterEach(() => {
    setSoundWay(DEFAULT_SOUND_WAY)
    setBells(false)
    setBells(true)
    setSoundLog(null)
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  const lines: string[] = []
  const tapped = async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: FakeContext })
    setSoundWay('session')
    lines.length = 0
    setSoundLog((kind) => lines.push(kind))
    FakeContext.resumes = 0
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
  }
  const sound = () => audioReport({} as Navigator).sound

  /** A rest's end: the sound woken ahead (as the screen asks), the 3-2-1 and the bell. */
  const restEnd = async () => {
    wakeAhead(WAKE_AHEAD_MS)
    await vi.advanceTimersByTimeAsync(WAKE_AHEAD_MS)
    for (let i = 0; i < 3; i += 1) {
      tick()
      await vi.advanceTimersByTimeAsync(1000)
    }
    restOver()
    await vi.advanceTimersByTimeAsync(2100)
  }

  it('the first tap starts the sound, and no countdown starts it again', async () => {
    await tapped()
    for (let rest = 0; rest < 5; rest += 1) {
      await restEnd()
      await vi.advanceTimersByTimeAsync(60_000)
    }
    expect(FakeContext.resumes).toBe(1)
    expect(sound()).toBe('running')
    expect(lines).toEqual(['sound started at the first tap'])
  })

  it('a tap starts the sound again when the phone stopped it; a tap on a running sound does nothing', async () => {
    await tapped()
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(FakeContext.resumes).toBe(1)
    FakeContext.last!.state = 'interrupted'
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(FakeContext.resumes).toBe(2)
    expect(sound()).toBe('running')
    expect(lines).toContain('sound started again at a tap')
  })

  it('the app going to the background lets the sound go at once; the next tap starts it', async () => {
    await tapped()
    letGoSessionSound('the app went to the background', true)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('suspended')
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('running')
    expect(lines).toEqual(['sound started at the first tap', 'sound let go', 'sound started again at a tap'])
  })

  it('with no tap since it was let go, a countdown still starts it, so no bell is lost', async () => {
    await tapped()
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
    await tapped()
    bell('finish')
    letGoSessionSound('the session screen closed')
    await vi.advanceTimersByTimeAsync(2000)
    expect(sound()).toBe('running')
    await vi.advanceTimersByTimeAsync(1500)
    expect(sound()).toBe('suspended')
  })

  it('a tap on a session screen right after leaving one keeps the sound on', async () => {
    await tapped()
    letGoSessionSound('the session screen closed')
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(10_000)
    expect(sound()).toBe('running')
    expect(FakeContext.resumes).toBe(1)
  })

  it('the other ways keep their own release: the session screen does not let them go', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { AudioContext: FakeContext })
    setSoundWay('held')
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    letGoSessionSound('the app went to the background', true)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('running')
    await vi.advanceTimersByTimeAsync(HELD_RELEASE_MS)
    expect(sound()).toBe('suspended')
    unlockAudio({} as Navigator)
    await vi.advanceTimersByTimeAsync(0)
    expect(sound()).toBe('suspended')             // a later tap leaves a held sound alone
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
})
