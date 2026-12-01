import type { BmoState } from './types'
import faceError from './assets/faces/error.png'
import faceListening from './assets/faces/listening.png'
import faceSpeaking01 from './assets/faces/speaking-01.png'
import faceSpeaking02 from './assets/faces/speaking-02.png'
import faceSpeaking03 from './assets/faces/speaking-03.png'
import faceThinking from './assets/faces/thinking.png'

export const faceAtlasModules = import.meta.glob('./assets/bmo_faces/**/*.{png,jpg,jpeg,webp}', {
  eager: true,
  import: 'default',
}) as Record<string, string>

export type FaceFrame = { file: string; src: string }

export const faceAtlas = Object.entries(faceAtlasModules).reduce<Record<string, FaceFrame[]>>((acc, [path, src]) => {
  const match = path.match(/^\.\/assets\/bmo_faces\/([^/]+)\/(.+)$/i)
  if (!match) return acc
  const [, state, file] = match
  if (!acc[state]) {
    acc[state] = []
  }
  acc[state].push({ file, src })
  return acc
}, {})

for (const state of Object.keys(faceAtlas)) {
  faceAtlas[state].sort((left, right) => left.file.localeCompare(right.file, 'en', { numeric: true, sensitivity: 'base' }))
}

export function resolveFaceFrames(state: BmoState, fallback: string[]) {
  const frames = faceAtlas[state]?.map((frame) => frame.src) ?? []
  return frames.length > 0 ? frames : fallback
}

export const faceFramesByState: Record<BmoState, string[]> = {
  idle: resolveFaceFrames('idle', [faceListening]),
  listening: resolveFaceFrames('listening', [faceListening]),
  thinking: resolveFaceFrames('thinking', [faceThinking]),
  speaking: resolveFaceFrames('speaking', [faceSpeaking01, faceSpeaking02, faceSpeaking03, faceSpeaking02]),
  error: resolveFaceFrames('error', [faceError]),
}

export const faceFrameDelayByState: Record<BmoState, number> = {
  idle: 500,
  listening: 500,
  thinking: 500,
  speaking: 280,
  error: 500,
}

export const statusByState: Record<BmoState, string> = {
  idle: 'Aguardando Hey BMO',
  listening: 'Escutando...',
  thinking: 'Pensando...',
  speaking: 'Falando...',
  error: 'BMO encontrou um problema',
}
