// The voice check's recorder (2026-11-30): the microphone's own samples, as they arrive.
//
// Why the app records for itself. The measures of a voice check stand on the capture chain
// (docs/voice/voice_check_design_2026-11-30.md): a level in dB can be compared between two
// takes only when nothing between the voice and the file changes its gain, and a lossy
// codec moves the quality measures. The browser's own recorder (MediaRecorder) gives a
// compressed file, and a microphone opened with the default settings runs through the
// phone's voice processing, which has automatic gain. So this module:
// - asks for the microphone with echo cancellation OFF. On iOS that is the switch that
//   takes Apple's voice-processing unit, and its automatic gain, out of the path (WebKit
//   bug 179411); `autoGainControl` and `noiseSuppression` are asked off too, for the
//   browsers that know them. What the browser then REPORTS is sent with the take: the
//   engine marks a take "limited" unless the report says the processing was off.
// - reads the samples through an AudioWorklet and builds a 16-bit PCM WAV itself. Nothing
//   is compressed, and no sample is scaled.
// - measures the take by the clock as well as by its samples. WebKit can drop samples
//   under load; the engine compares the two and says so.
// - refuses a Bluetooth microphone by its name, before a take is recorded.
//
// The audio session. The app's bells play as "ambient" sound so that music keeps playing
// (lib/sounds.ts, WP-29). An ambient session cannot record, so the recorder asks for
// "play-and-record" while a take runs and gives "ambient" back when it ends.
//
// The phone holds no rule about a take. The level meter is a picture of the samples; the
// verdict (usable, limited, rejected) is the engine's.
import { declareMixing } from './sounds'

/** What the microphone is asked for. `voice_processing_off` in the take's report is true
 *  only when the browser reports `echoCancellation: false` back. */
export const CAPTURE: MediaStreamConstraints = {
  audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 },
  video: false,
}

export const RECORD_SESSION_TYPE = 'play-and-record'

export type RecorderFault = 'not_supported' | 'mic_refused' | 'bluetooth' | 'no_sound'

export class RecorderError extends Error {
  constructor(readonly fault: RecorderFault) {
    super(fault)
    this.name = 'RecorderError'
  }
}

/** What the recorder knows about how a take was captured, in the engine's field names
 *  (VoiceCapture). A field it cannot know is null: the engine stores "not known". */
export interface Capture {
  device: string | null
  voice_processing_off: boolean | null
  bluetooth: boolean | null
  track_settings: Record<string, unknown> | null
  context_sample_rate_hz: number | null
  clock_seconds: number | null
  app_version: string | null
}

export interface Take {
  wav: Uint8Array
  /** The take's length by its samples. */
  seconds: number
  sampleRate: number
  capture: Capture
}

export interface Recording {
  /** End the take and give it back. */
  stop(): Promise<Take>
  /** End the take and throw it away. */
  cancel(): void
}

/** A microphone that is not the phone's own, by the name the browser gives it: a Bluetooth
 *  headset, and a wired headset too (the iPhone names that one "Headset Microphone"). A
 *  check is recorded with the phone's own microphone only, so both are refused. */
export function isBluetooth(label: string): boolean {
  return /bluetooth|airpods|headset|hands-?free|buds|beats/i.test(label)
}

/** The mean-square level of some samples in dB re full scale; null for silence. */
export function levelDbfs(samples: Float32Array): number | null {
  if (samples.length === 0) return null
  let sum = 0
  for (let i = 0; i < samples.length; i++) sum += samples[i] * samples[i]
  return sum > 0 ? 10 * Math.log10(sum / samples.length) : null
}

export function join(chunks: readonly Float32Array[]): Float32Array {
  let length = 0
  for (const c of chunks) length += c.length
  const out = new Float32Array(length)
  let at = 0
  for (const c of chunks) {
    out.set(c, at)
    at += c.length
  }
  return out
}

/** The samples as a mono 16-bit PCM WAV file. A sample beyond full scale is held at full
 *  scale (the engine counts those as clipped); nothing else is changed. */
export function encodeWav(samples: Float32Array, sampleRate: number): Uint8Array {
  const data = samples.length * 2
  const buffer = new ArrayBuffer(44 + data)
  const view = new DataView(buffer)
  const text = (at: number, s: string) => {
    for (let i = 0; i < s.length; i++) view.setUint8(at + i, s.charCodeAt(i))
  }
  text(0, 'RIFF')
  view.setUint32(4, 36 + data, true)
  text(8, 'WAVE')
  text(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // mono
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  text(36, 'data')
  view.setUint32(40, data, true)
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(44 + i * 2, Math.round(s < 0 ? s * 32768 : s * 32767), true)
  }
  return new Uint8Array(buffer)
}

export function toBase64(bytes: Uint8Array): string {
  let binary = ''
  const step = 0x8000
  for (let i = 0; i < bytes.length; i += step) {
    binary += String.fromCharCode(...bytes.subarray(i, i + step))
  }
  return btoa(binary)
}

/** The worklet: every block of the microphone's samples is copied to the page. It is
 *  loaded from the page itself (a blob), so it needs no request; a browser that refuses a
 *  blob for a worklet gets the same code as a file (public/voice-tap.js, TAP_FILE). */
export const TAP_NAME = 'voice-tap'
export const TAP_FILE = '/voice-tap.js'
export const TAP_SOURCE = `
class VoiceTap extends AudioWorkletProcessor {
  process(inputs) {
    const channel = inputs[0] && inputs[0][0]
    if (channel && channel.length) this.port.postMessage(channel.slice(0))
    return true
  }
}
registerProcessor('${TAP_NAME}', VoiceTap)
`

type SessionHost = Navigator & { audioSession?: { type: string } }

export interface RecorderHost {
  nav: Navigator
  /** Builds the audio context (a test passes a fake). */
  context: () => AudioContext
  now: () => number
  appVersion: string | null
}

function defaultHost(): RecorderHost {
  return {
    nav: navigator,
    context: () => {
      const Ctor = window.AudioContext ?? (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
      if (!Ctor) throw new RecorderError('not_supported')
      return new Ctor()
    },
    now: () => performance.now(),
    appVersion: typeof __APP_BUILD__ === 'undefined' ? null : `${__APP_BUILD__.number} (${__APP_BUILD__.commit})`,
  }
}

/** Start a take. `onLevel` gets the level of each tenth of a second, for the meter.
 *  Rejects with a RecorderError the screen can word. */
export async function startRecording(
  options: { onLevel?: (dbfs: number | null) => void; host?: Partial<RecorderHost> } = {},
): Promise<Recording> {
  const host = { ...defaultHost(), ...options.host }
  const session = (host.nav as SessionHost).audioSession
  const restore = () => declareMixing(host.nav)
  if (!host.nav.mediaDevices?.getUserMedia) throw new RecorderError('not_supported')
  if (session) session.type = RECORD_SESSION_TYPE

  let stream: MediaStream
  try {
    stream = await host.nav.mediaDevices.getUserMedia(CAPTURE)
  } catch {
    restore()
    throw new RecorderError('mic_refused')
  }
  const track = stream.getAudioTracks()[0]
  const release = () => {
    for (const t of stream.getTracks()) t.stop()
    restore()
  }
  if (!track) {
    release()
    throw new RecorderError('no_sound')
  }
  if (isBluetooth(track.label)) {
    release()
    throw new RecorderError('bluetooth')
  }

  let context: AudioContext
  let url: string | null = null
  try {
    context = host.context()
    if (!context.audioWorklet) throw new RecorderError('not_supported')
    const worklet = context.audioWorklet
    url = URL.createObjectURL(new Blob([TAP_SOURCE], { type: 'application/javascript' }))
    await worklet.addModule(url).catch(() => worklet.addModule(TAP_FILE))
  } catch (err) {
    release()
    throw err instanceof RecorderError ? err : new RecorderError('not_supported')
  } finally {
    if (url) URL.revokeObjectURL(url)
  }

  const chunks: Float32Array[] = []
  let first: number | null = null
  let last = 0
  let lastLength = 0
  let meter: Float32Array[] = []
  let metered = 0
  const source = context.createMediaStreamSource(stream)
  const tap = new AudioWorkletNode(context, TAP_NAME, {
    numberOfInputs: 1, numberOfOutputs: 1, channelCount: 1, channelCountMode: 'explicit',
  })
  // The tap is joined to the output through a silent gain, so the browser keeps pulling
  // samples through it; nothing is played.
  const silent = context.createGain()
  silent.gain.value = 0
  tap.port.onmessage = (event: MessageEvent<Float32Array>) => {
    const block = event.data
    const at = host.now()
    first ??= at
    last = at
    lastLength = block.length
    chunks.push(block)
    if (options.onLevel) {
      meter.push(block)
      metered += block.length
      if (metered >= context.sampleRate / 10) {
        options.onLevel(levelDbfs(join(meter)))
        meter = []
        metered = 0
      }
    }
  }
  source.connect(tap)
  tap.connect(silent)
  silent.connect(context.destination)
  if (context.state === 'suspended') await context.resume().catch(() => undefined)

  let ended = false
  const end = () => {
    if (ended) return
    ended = true
    tap.port.onmessage = null
    source.disconnect()
    tap.disconnect()
    silent.disconnect()
    void context.close().catch(() => undefined)
    release()
  }

  return {
    cancel: end,
    async stop(): Promise<Take> {
      const settings = track.getSettings ? { ...track.getSettings() } as Record<string, unknown> : null
      const label = track.label || null
      const rate = context.sampleRate
      end()
      const samples = join(chunks)
      if (samples.length === 0) throw new RecorderError('no_sound')
      const echo = settings?.echoCancellation
      return {
        wav: encodeWav(samples, rate),
        seconds: samples.length / rate,
        sampleRate: rate,
        capture: {
          device: label,
          voice_processing_off: echo === false ? true : echo === true ? false : null,
          bluetooth: label ? isBluetooth(label) : null,
          track_settings: settings,
          context_sample_rate_hz: rate,
          clock_seconds: first === null ? null : (last - first) / 1000 + lastLength / rate,
          app_version: host.appVersion,
        },
      }
    },
  }
}
