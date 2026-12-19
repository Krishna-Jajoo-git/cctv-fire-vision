import { auth } from './firebase/firebaseConfig'

/** Source value the setup dialog uses for "the webcam on this device". */
export const BROWSER_SOURCE = 'browser'

const FRAME_GAP_MS = 300 // the detector samples 2 frames a second
const FRAME_WIDTH = 640 // the detector's input size

/** Stop functions of the webcams this tab is currently sending. */
const running = new Set<() => void>()

/** Ask for the webcam. Returns the media stream; throws an Error the dialog can show. */
export async function openWebcam(): Promise<MediaStream> {
  try {
    return await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: FRAME_WIDTH } }, audio: false })
  } catch {
    throw new Error('The webcam could not be opened. Allow camera access for this site and try again.')
  }
}

/**
 * Send webcam frames to a connected camera until it is removed or this tab closes.
 * Inputs: the backend URL, the camera's video_url (it carries the stream id and session),
 * the media stream and the sign-in token. Returns nothing.
 */
export function sendWebcam(apiBase: string, videoUrl: string, media: MediaStream, authToken: string | null) {
  const url = `${apiBase}${videoUrl.replace('/video?', '/frames?')}`
  const video = document.createElement('video')
  video.muted = true
  video.playsInline = true
  video.srcObject = media
  void video.play()
  const canvas = document.createElement('canvas')
  let stopped = false

  const stop = () => {
    stopped = true
    media.getTracks().forEach((t) => t.stop())
    running.delete(stop)
  }
  running.add(stop)

  /** Grab one frame, upload it, then schedule the next, so uploads never pile up. */
  const tick = async () => {
    if (stopped) return
    if (video.videoWidth) {
      canvas.width = FRAME_WIDTH
      canvas.height = Math.round((FRAME_WIDTH * video.videoHeight) / video.videoWidth)
      canvas.getContext('2d')?.drawImage(video, 0, 0, canvas.width, canvas.height)
      const blob = await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/jpeg', 0.8))
      if (blob && !stopped) {
        const token = auth?.currentUser ? await auth.currentUser.getIdToken() : authToken
        const headers: Record<string, string> = { 'Content-Type': 'image/jpeg' }
        if (token) headers.Authorization = `Bearer ${token}`
        try {
          const res = await fetch(url, { method: 'POST', headers, body: blob })
          if (res.status === 404) return stop() // the camera was removed
        } catch {
          // A dropped frame does not matter; the next tick tries again.
        }
      }
    }
    window.setTimeout(() => void tick(), FRAME_GAP_MS)
  }
  void tick()
}

/** Turn off every webcam this tab is sending, for example on sign-out. */
export function stopWebcams() {
  running.forEach((stop) => stop())
}
