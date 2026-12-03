// The session's sounds as numbers (WP-42): what each bell and beep is made of. The bells
// are drawn live from these recipes (sounds.ts). The "file" way of WP-42, which played the
// same recipes as WAV files, was removed on 2026-12-03 with the other ways (his answer):
// the sound stays on for the whole session (CLAUDE.md, Key Rule 27).

/** One partial of a struck bell: its ratio to the root, its loudness and how long it
 *  rings, as a share of the strike's length. The higher ones decay fastest. */
export type Partial = { r: number; g: number; d: number }

export const PARTIALS: readonly Partial[] = [
  { r: 1.0, g: 1.0, d: 1.0 },
  { r: 2.0, g: 0.55, d: 0.62 },
  { r: 2.76, g: 0.38, d: 0.42 },
  { r: 4.07, g: 0.22, d: 0.28 },
  { r: 5.4, g: 0.14, d: 0.18 },
]

/** One struck-bell hit: root frequency (Hz), start (s), loudness, length (s). */
export type Strike = { root: number; at: number; volume: number; length: number }

export type Ending = 'continue' | 'switch' | 'finish' | 'done'

const D6 = 1174.7
const C6 = 1046.5
const G5 = 784.0
const E5 = 659.3
const C5 = 523.3

/** The bell a hold rings at its end, by the engine's ending: 1 strike = another rep,
 *  2 falling = swap sides, 3 falling = the set is over, 4 falling = the exercise is over. */
export const BELLS: Readonly<Record<Ending, readonly Strike[]>> = {
  continue: [{ root: D6, at: 0, volume: 0.9, length: 0.45 }],
  switch: [
    { root: D6, at: 0, volume: 0.95, length: 1.2 },
    { root: G5, at: 0.16, volume: 1.0, length: 1.9 },
  ],
  finish: [
    { root: C6, at: 0, volume: 0.9, length: 1.0 },
    { root: G5, at: 0.18, volume: 0.95, length: 1.2 },
    { root: C5, at: 0.36, volume: 1.0, length: 2.6 },
  ],
  done: [
    { root: C6, at: 0, volume: 0.9, length: 1.0 },
    { root: G5, at: 0.18, volume: 0.95, length: 1.1 },
    { root: E5, at: 0.36, volume: 0.95, length: 1.2 },
    { root: C5, at: 0.54, volume: 1.0, length: 2.8 },
  ],
}

/** The rest's end: a rising pair, so it is never the hold's swap. */
export const REST_OVER: readonly Strike[] = [
  { root: G5, at: 0, volume: 0.95, length: 1.5 },
  { root: D6, at: 0.16, volume: 1.0, length: 1.9 },
]

/** The 3-2-1 tick: a thin, short tone, so it never sounds like a bell. */
export const TICK = { frequency: 880, volume: 0.35, seconds: 0.12 }

/** How long a strike's partial sounds, its tail included. */
export function partialSeconds(s: Strike, p: Partial): number {
  return s.length * p.d + 0.02
}
