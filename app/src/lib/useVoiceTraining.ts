// The voice training as this phone shows it (2026-12-02): the engine's answer for today
// (GET /api/voice/training, which also carries the French grade ladder), with what this phone
// did and the engine has not answered yet. Used by the training's page, its cards, its VHI-10
// and the ladder's test; kept here so those screens never import each other.
import { useLiveQuery } from 'dexie-react-hooks'
import { useEffect } from 'react'
import { KEYS, getSetting } from '../db/schema'
import { localDay } from './api'
import { useApp } from './appState'
import { useCached } from './cache'
import {
  VOICE_TRAINING, forgetWrites, keepPending, readPending, readWaiting, settledWrites, stillPending, withPending,
  type VoiceTraining,
} from './voiceTraining'

/** The training as this phone shows it: the engine's answer for today, with what this phone
 *  did and the engine has not answered yet. Undefined while nothing for today is at hand. */
export function useVoiceTraining() {
  const { store, ctx } = useApp()
  const view = useCached<VoiceTraining>(store, VOICE_TRAINING, null, ctx, { today: true })
  const today = localDay()
  const data = view.data && view.data.date === today ? view.data : undefined
  const pending = useLiveQuery(() => readPending(store), [store]) ?? []
  const recordedOn = useLiveQuery(() => getSetting<string | null>(store, KEYS.voiceCheckRecorded, null), [store]) ?? null
  // Drop what the engine's answer has: a card it counted, an earlier day's entries.
  useEffect(() => {
    if (!data) return
    const keep = stillPending(data, pending)
    if (keep.length !== pending.length) void keepPending(store, keep)
  }, [data, pending, store])
  // A write reaching the engine does not make a screen read again: read again once each of
  // this page's writes has its answer, so an answer or a card moves the page on.
  const waiting = useLiveQuery(() => readWaiting(store), [store]) ?? []
  const settled = useLiveQuery(() => settledWrites(store, waiting), [store, waiting.join(',')]) ?? []
  const { again } = view
  useEffect(() => {
    if (!settled.length) return
    void forgetWrites(store, settled).then(again)
  }, [settled.join(','), store, again])
  return { view, data, shown: data ? withPending(data, pending, recordedOn) : undefined }
}
