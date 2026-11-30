// The voice check's recorder: the file it builds, what it asks the microphone for, and what
// it reports about a take. The microphone, the audio context and the worklet are fakes; the
// phone itself is the owner's test.
import { afterEach, describe, expect, it, vi } from 'vitest'
import tapFile from '../../public/voice-tap.js?raw'
import {
  CAPTURE, RECORD_SESSION_TYPE, RecorderError, TAP_FILE, TAP_SOURCE, encodeWav, isBluetooth, join, levelDbfs,
  startRecording, toBase64,
  type RecorderHost,
} from './recorder'
import { AUDIO_SESSION_TYPE } from './sounds'

describe('the WAV the phone builds', () => {
  it('is 16-bit PCM, mono, at the rate it was recorded at', () => {
    const wav = encodeWav(new Float32Array([0, 0.5, -0.5, 1, -1]), 48000)
    const view = new DataView(wav.buffer)
    const text = (at: number) => String.fromCharCode(...wav.subarray(at, at + 4))
    expect([text(0), text(8), text(12), text(36)]).toEqual(['RIFF', 'WAVE', 'fmt ', 'data'])
    expect(view.getUint16(20, true)).toBe(1) // PCM: uncompressed
    expect(view.getUint16(22, true)).toBe(1) // mono
    expect(view.getUint32(24, true)).toBe(48000)
    expect(view.getUint16(34, true)).toBe(16)
    expect(view.getUint32(40, true)).toBe(10)
    expect(wav.length).toBe(44 + 10)
    expect(view.getUint32(4, true)).toBe(wav.length - 8)
  })

  it('keeps every sample as it was: nothing is scaled', () => {
    const view = new DataView(encodeWav(new Float32Array([0, 0.5, -0.5, 1, -1]), 48000).buffer)
    const read = (i: number) => view.getInt16(44 + i * 2, true)
    expect([read(0), read(1), read(2), read(3), read(4)]).toEqual([0, 16384, -16384, 32767, -32768])
  })

  it('holds a sample beyond full scale at full scale', () => {
    const view = new DataView(encodeWav(new Float32Array([1.7, -2.5]), 44100).buffer)
    expect([view.getInt16(44, true), view.getInt16(46, true)]).toEqual([32767, -32768])
  })

  it('goes to base64 and back unchanged, also when it is long', () => {
    const bytes = encodeWav(Float32Array.from({ length: 200_000 }, (_, i) => Math.sin(i / 7)), 48000)
    const back = Uint8Array.from(atob(toBase64(bytes)), (c) => c.charCodeAt(0))
    expect(back).toEqual(bytes)
  })
})

describe('the level meter', () => {
  it('reads a full-scale sine as about 3 dB under full scale, and half the amplitude 6 dB lower', () => {
    const sine = Float32Array.from({ length: 4800 }, (_, i) => Math.sin((2 * Math.PI * 100 * i) / 48000))
    expect(levelDbfs(sine)).toBeCloseTo(-3.01, 1)
    expect(levelDbfs(sine.map((s) => s / 2))! - levelDbfs(sine)!).toBeCloseTo(-6.02, 1)
  })

  it('has no level for silence or for nothing', () => {
    expect(levelDbfs(new Float32Array(100))).toBeNull()
    expect(levelDbfs(new Float32Array(0))).toBeNull()
  })

  it('joins the blocks in the order they came', () => {
    expect(Array.from(join([new Float32Array([1, 2]), new Float32Array([3]), new Float32Array([])]))).toEqual([1, 2, 3])
  })
})

describe('a Bluetooth microphone', () => {
  it.each(['AirPods Pro', 'Bluetooth Headset', 'Studio Beats', 'Galaxy Buds', 'Car Hands-Free'])('%s is one', (label) => {
    expect(isBluetooth(label)).toBe(true)
  })
  // A wired headset's microphone is named "Headset Microphone" on the iPhone. It is refused
  // with the same words: the check is recorded with the phone's own microphone only.
  it('a wired headset microphone is refused too', () => {
    expect(isBluetooth('Headset Microphone')).toBe(true)
  })
  it.each(['iPhone Microphone', 'MacBook Pro Microphone', 'Default', ''])('%s is not', (label) => {
    expect(isBluetooth(label)).toBe(false)
  })
})

// ── the take, through a fake microphone ─────────────────────────────────────

interface FakeOptions {
  label?: string
  settings?: Record<string, unknown>
  refuse?: boolean
  worklet?: boolean
  /** The browser refuses a worklet from a blob (it must come from a file). */
  blobRefused?: boolean
  sampleRate?: number
}

function fakeHost(options: FakeOptions = {}) {
  const rate = options.sampleRate ?? 48000
  const stopped: string[] = []
  const track = {
    label: options.label ?? 'iPhone Microphone',
    stop: () => stopped.push('track'),
    getSettings: () => options.settings ?? { echoCancellation: false, sampleRate: rate, channelCount: 1 },
  }
  const asked: MediaStreamConstraints[] = []
  const audioSession = { type: 'ambient' }
  const sessionTypes: string[] = []
  const nav = {
    audioSession: new Proxy(audioSession, {
      set(target, key, value) {
        if (key === 'type') sessionTypes.push(value as string)
        return Reflect.set(target, key, value)
      },
    }),
    mediaDevices: {
      getUserMedia: async (constraints: MediaStreamConstraints) => {
        asked.push(constraints)
        if (options.refuse) throw new DOMException('denied', 'NotAllowedError')
        return { getAudioTracks: () => [track], getTracks: () => [track] }
      },
    },
  } as unknown as Navigator
  let port: { onmessage: ((event: MessageEvent<Float32Array>) => void) | null } | null = null
  const node = () => ({ connect: () => undefined, disconnect: () => undefined })
  const modules: string[] = []
  const context = {
    sampleRate: rate,
    state: 'running',
    destination: {},
    audioWorklet: options.worklet === false ? undefined : {
      addModule: async (url: string) => {
        modules.push(url)
        if (options.blobRefused && url.startsWith('blob:')) throw new DOMException('refused', 'AbortError')
      },
    },
    createMediaStreamSource: () => node(),
    createGain: () => ({ ...node(), gain: { value: 1 } }),
    close: async () => { stopped.push('context') },
    resume: async () => undefined,
  }
  let clock = 1000
  const host: Partial<RecorderHost> = {
    nav, context: () => context as unknown as AudioContext, now: () => clock, appVersion: '1.2.3 (abc1234)',
  }
  /** `seconds` of sound arrive, in blocks of 128 samples, as the clock runs `clockSeconds`. */
  const feed = (seconds: number, clockSeconds: number = seconds, amplitude = 0.25) => {
    const blocks = Math.round((seconds * rate) / 128)
    for (let i = 0; i < blocks; i++) {
      clock += (clockSeconds * 1000) / blocks
      port!.onmessage?.({ data: new Float32Array(128).fill(amplitude) } as MessageEvent<Float32Array>)
    }
  }
  vi.stubGlobal('AudioWorkletNode', class {
    port = { onmessage: null as ((event: MessageEvent<Float32Array>) => void) | null }
    constructor() { port = this.port }
    connect() { return undefined }
    disconnect() { return undefined }
  })
  vi.stubGlobal('URL', { createObjectURL: () => 'blob:tap', revokeObjectURL: () => undefined })
  return { host, feed, asked, sessionTypes, stopped, audioSession, modules }
}

afterEach(() => vi.unstubAllGlobals())

describe('a take', () => {
  it('asks the microphone for raw sound: echo cancellation, gain control and noise suppression off', async () => {
    const fake = fakeHost()
    const recording = await startRecording({ host: fake.host })
    expect(fake.asked).toEqual([CAPTURE])
    expect(CAPTURE.audio).toMatchObject({ echoCancellation: false, autoGainControl: false, noiseSuppression: false })
    recording.cancel()
  })

  it('is the samples that arrived, at the context’s rate, with what the phone reported', async () => {
    const fake = fakeHost()
    const recording = await startRecording({ host: fake.host })
    fake.feed(2)
    const take = await recording.stop()
    expect(take.sampleRate).toBe(48000)
    expect(take.seconds).toBeCloseTo(2, 2)
    expect(take.wav.length).toBe(44 + Math.round(2 * 48000 / 128) * 128 * 2)
    expect(new DataView(take.wav.buffer).getInt16(44, true)).toBe(Math.round(0.25 * 32767))
    expect(take.capture).toMatchObject({
      device: 'iPhone Microphone', voice_processing_off: true, bluetooth: false,
      context_sample_rate_hz: 48000, app_version: '1.2.3 (abc1234)',
      track_settings: { echoCancellation: false, sampleRate: 48000, channelCount: 1 },
    })
    expect(take.capture.clock_seconds).toBeCloseTo(2, 1)
  })

  it('says the voice processing was on when the phone reports it on, and "not known" when it says nothing', async () => {
    const on = fakeHost({ settings: { echoCancellation: true } })
    const a = await startRecording({ host: on.host })
    on.feed(1)
    expect((await a.stop()).capture.voice_processing_off).toBe(false)
    const silent = fakeHost({ settings: { sampleRate: 48000 } })
    const b = await startRecording({ host: silent.host })
    silent.feed(1)
    expect((await b.stop()).capture.voice_processing_off).toBeNull()
  })

  it('reports the clock beside the samples, so lost sound can be seen', async () => {
    const fake = fakeHost()
    const recording = await startRecording({ host: fake.host })
    fake.feed(2, 3) // two seconds of sound arrived while three seconds passed
    const take = await recording.stop()
    expect(take.seconds).toBeCloseTo(2, 2)
    expect(take.capture.clock_seconds).toBeCloseTo(3, 1)
  })

  it('records as "play-and-record" and gives the bells’ own session type back', async () => {
    const fake = fakeHost()
    const recording = await startRecording({ host: fake.host })
    expect(fake.audioSession.type).toBe(RECORD_SESSION_TYPE)
    fake.feed(1)
    await recording.stop()
    expect(fake.audioSession.type).toBe(AUDIO_SESSION_TYPE)
    expect(fake.sessionTypes).toEqual([RECORD_SESSION_TYPE, AUDIO_SESSION_TYPE])
    expect(fake.stopped).toEqual(expect.arrayContaining(['track', 'context']))
  })

  it('shows the meter the level of each tenth of a second', async () => {
    const fake = fakeHost()
    const levels: (number | null)[] = []
    const recording = await startRecording({ host: fake.host, onLevel: (l) => levels.push(l) })
    fake.feed(1, 1, 0.5)
    recording.cancel()
    expect(levels.length).toBeGreaterThanOrEqual(8)
    expect(levels[0]).toBeCloseTo(-6.02, 1)
  })

  it('refuses a Bluetooth microphone before a take, and lets the microphone go', async () => {
    const fake = fakeHost({ label: 'AirPods Pro' })
    await expect(startRecording({ host: fake.host })).rejects.toMatchObject({ fault: 'bluetooth' })
    expect(fake.stopped).toContain('track')
    expect(fake.audioSession.type).toBe(AUDIO_SESSION_TYPE)
  })

  it('names a refused microphone, a browser without the worklet, and a take with no sound', async () => {
    const refused = fakeHost({ refuse: true })
    await expect(startRecording({ host: refused.host })).rejects.toBeInstanceOf(RecorderError)
    await expect(startRecording({ host: refused.host })).rejects.toMatchObject({ fault: 'mic_refused' })
    expect(refused.audioSession.type).toBe(AUDIO_SESSION_TYPE)
    const old = fakeHost({ worklet: false })
    await expect(startRecording({ host: old.host })).rejects.toMatchObject({ fault: 'not_supported' })
    expect(old.stopped).toContain('track')
    const quiet = fakeHost()
    const recording = await startRecording({ host: quiet.host })
    await expect(recording.stop()).rejects.toMatchObject({ fault: 'no_sound' })
  })

  it('loads the worklet from the page, and from its file when the browser refuses that', async () => {
    const usual = fakeHost()
    ;(await startRecording({ host: usual.host })).cancel()
    expect(usual.modules).toEqual(['blob:tap'])
    const strict = fakeHost({ blobRefused: true })
    const recording = await startRecording({ host: strict.host })
    expect(strict.modules).toEqual(['blob:tap', TAP_FILE])
    strict.feed(1)
    expect((await recording.stop()).seconds).toBeCloseTo(1, 2)
  })

  it('the worklet file is the same code as the one the page carries', () => {
    expect(TAP_FILE).toBe('/voice-tap.js')
    expect(tapFile.replace(/\r\n/g, '\n').trim()).toBe(TAP_SOURCE.trim())
  })

  it('stops taking samples once it has ended', async () => {
    const fake = fakeHost()
    const recording = await startRecording({ host: fake.host })
    fake.feed(1)
    const take = await recording.stop()
    fake.feed(1)
    expect(take.seconds).toBeCloseTo(1, 2)
    recording.cancel() // a second end changes nothing
    expect(fake.stopped.filter((s) => s === 'context')).toHaveLength(1)
  })
})
