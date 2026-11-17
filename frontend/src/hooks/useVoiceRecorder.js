import { useEffect, useRef, useState } from 'react'

const MAX_SECONDS = 120
// Chrome/Firefox пишут webm, Safari — mp4
const TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus']

/*
  Запись голосового: start() -> stop() отдаёт { file, duration }, cancel() — без отправки.
  Работает только по https или на localhost (так требует браузер).
*/
export function useVoiceRecorder() {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const recorder = useRef(null)
  const chunks = useRef([])
  const startedAt = useRef(0)
  const finish = useRef(null)
  const timer = useRef(null)

  const supported = typeof window !== 'undefined' && Boolean(navigator.mediaDevices?.getUserMedia && window.MediaRecorder)

  function cleanup() {
    clearInterval(timer.current)
    recorder.current?.stream.getTracks().forEach((track) => track.stop())
    recorder.current = null
    setRecording(false)
    setSeconds(0)
  }

  useEffect(() => cleanup, [])

  async function start() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const mimeType = TYPES.find((type) => MediaRecorder.isTypeSupported(type)) || ''
    const rec = new MediaRecorder(stream, mimeType ? { mimeType } : undefined)
    chunks.current = []
    rec.ondataavailable = (event) => event.data.size && chunks.current.push(event.data)
    rec.onstop = () => {
      const type = rec.mimeType || 'audio/webm'
      const ext = type.includes('mp4') ? 'm4a' : type.includes('ogg') ? 'ogg' : 'webm'
      const blob = new Blob(chunks.current, { type })
      const duration = Math.max(1, Math.round((Date.now() - startedAt.current) / 1000))
      finish.current?.({ file: new File([blob], `voice.${ext}`, { type }), duration })
      finish.current = null
      cleanup()
    }
    recorder.current = rec
    startedAt.current = Date.now()
    rec.start()
    setRecording(true)
    timer.current = setInterval(() => {
      const passed = Math.round((Date.now() - startedAt.current) / 1000)
      setSeconds(passed)
      if (passed >= MAX_SECONDS) rec.stop()
    }, 250)
  }

  function stop() {
    return new Promise((resolve) => {
      if (!recorder.current) return resolve(null)
      finish.current = resolve
      recorder.current.stop()
    })
  }

  function cancel() {
    finish.current = null
    if (recorder.current) {
      recorder.current.onstop = () => cleanup()
      recorder.current.stop()
    }
  }

  return { supported, recording, seconds, start, stop, cancel }
}
