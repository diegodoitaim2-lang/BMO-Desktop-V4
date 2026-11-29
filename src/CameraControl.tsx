import { useEffect, useRef, useState } from 'react'
import { Camera } from 'lucide-react'

export function CameraControl({ onPhoto }: { onPhoto: (url: string) => void }) {
  const [open, setOpen] = useState(false)
  return open
    ? <CameraPreview onClose={() => setOpen(false)} onPhoto={onPhoto} />
    : <button title="Abrir câmera" aria-label="Abrir câmera" onClick={() => setOpen(true)}><Camera size={20} /></button>
}

function CameraPreview({ onClose, onPhoto }: { onClose: () => void; onPhoto: (url: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const video = useRef<HTMLVideoElement>(null)
  const [ready, setReady] = useState(false)
  const [error, setError] = useState('')
  const close = useRef(onClose)
  useEffect(() => {
    dialog.current?.showModal()
    let active = true
    let stream: MediaStream | undefined
    function stop() {
      active = false
      stream?.getTracks().forEach(track => track.stop())
    }
    function hide() {
      if (document.hidden) {
        stop()
        close.current()
      }
    }
    async function start() {
      try {
        if (!active || document.hidden) return
        stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false })
        if (!active || !video.current) return stop()
        video.current.srcObject = stream
      } catch {
        if (active) setError('Câmera indisponível. Verifique o dispositivo e a permissão.')
      }
    }
    void Promise.resolve().then(start)
    document.addEventListener('visibilitychange', hide)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', hide)
    }
  }, [])
  function capture() {
    const source = video.current
    if (!source?.videoWidth || !source.videoHeight) return
    const canvas = document.createElement('canvas')
    canvas.width = source.videoWidth
    canvas.height = source.videoHeight
    const context = canvas.getContext('2d')
    if (!context) return
    context.drawImage(source, 0, 0)
    onPhoto(canvas.toDataURL('image/jpeg', 0.85))
    onClose()
  }
  return <dialog ref={dialog} onCancel={onClose} className="camera-preview" aria-label="Prévia da câmera">
    <video ref={video} autoPlay muted playsInline onLoadedData={() => setReady(true)} />
    <span role="status">{error || 'Prévia local. A foto fica anexada até você enviar.'}</span>
    <button disabled={!ready || !!error} onClick={capture}>Tirar foto</button>
    <button onClick={onClose}>Fechar câmera</button>
  </dialog>
}
