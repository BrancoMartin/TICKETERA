import { useCallback, useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { validateTicket } from "@/services/api";

type Status = "idle" | "valid" | "invalid" | "error";

const SECRET_KEY = "scanner_secret";
const SCAN_INTERVAL_MS = 180;
const RESET_DELAY_MS = 3000;
const DEFAULT_MESSAGE = "Apuntá la cámara al código QR de la entrada";

interface WakeLockSentinelLike {
  release(): Promise<void>;
}

function getWakeLock() {
  return (
    navigator as Navigator & {
      wakeLock?: { request(type: "screen"): Promise<WakeLockSentinelLike> };
    }
  ).wakeLock;
}

export default function ScannerPage() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rafRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const wakeLockRef = useRef<WakeLockSentinelLike | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const cooldownRef = useRef<number>(0);
  const lastCodeRef = useRef<string>("");
  const lastScanRef = useRef<number>(0);
  const resetTimerRef = useRef<number | null>(null);

  const [secret, setSecret] = useState<string>("");
  const [secretInput, setSecretInput] = useState("");
  const [cameraOn, setCameraOn] = useState(false);
  const [torchOn, setTorchOn] = useState(false);
  const [torchAvailable, setTorchAvailable] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [detail, setDetail] = useState("");
  const [message, setMessage] = useState(DEFAULT_MESSAGE);

  const playTone = useCallback((frequency: number, duration: number) => {
    const ctx = audioCtxRef.current;
    if (!ctx) return;
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = "square";
    oscillator.frequency.value = frequency;
    gain.gain.value = 0.15;
    oscillator.connect(gain);
    gain.connect(ctx.destination);
    oscillator.start();
    oscillator.stop(ctx.currentTime + duration);
  }, []);

  const signal = useCallback(
    (next: Status) => {
      if (next === "valid") {
        navigator.vibrate?.(120);
        playTone(880, 0.12);
      } else if (next === "invalid") {
        navigator.vibrate?.([90, 60, 90]);
        playTone(200, 0.28);
      } else if (next === "error") {
        navigator.vibrate?.([40, 40, 40]);
      }
    },
    [playTone],
  );

  const scheduleReset = useCallback(() => {
    if (resetTimerRef.current) window.clearTimeout(resetTimerRef.current);
    resetTimerRef.current = window.setTimeout(() => {
      setStatus("idle");
      setDetail("");
      setMessage(DEFAULT_MESSAGE);
    }, RESET_DELAY_MS);
  }, []);

  const handleCode = useCallback(
    async (code: string) => {
      cooldownRef.current = Date.now() + 2500;
      try {
        const result = await validateTicket(code, secret);
        if (result.valid) {
          setStatus("valid");
          setMessage(result.message || "Entrada validada - acceso permitido");
        } else {
          setStatus("invalid");
          setMessage(result.message || "Entrada inválida");
        }
        const meta = [result.ticket_status, result.ticket_id?.slice(0, 8)]
          .filter(Boolean)
          .join(" · ");
        setDetail(meta);
        signal(result.valid ? "valid" : "invalid");
      } catch (error) {
        setStatus("error");
        setDetail("");
        setMessage(
          error instanceof Error ? error.message : "Error al validar la entrada",
        );
        signal("error");
      }
      scheduleReset();
    },
    [secret, signal, scheduleReset],
  );

  const tick = useCallback(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;
    const now = Date.now();

    if (
      video &&
      canvas &&
      video.readyState === video.HAVE_ENOUGH_DATA &&
      now - lastScanRef.current >= SCAN_INTERVAL_MS
    ) {
      lastScanRef.current = now;
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext("2d");
      if (ctx && video.videoWidth > 0) {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const image = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const code = jsQR(image.data, image.width, image.height);
        if (
          code?.data &&
          now > cooldownRef.current &&
          code.data !== lastCodeRef.current
        ) {
          lastCodeRef.current = code.data;
          void handleCode(code.data);
        }
      }
    }
    rafRef.current = requestAnimationFrame(tick);
  }, [handleCode]);

  const ensureAudio = useCallback(() => {
    if (!audioCtxRef.current) {
      const Ctor =
        window.AudioContext ??
        (window as unknown as { webkitAudioContext?: typeof AudioContext })
          .webkitAudioContext;
      if (Ctor) audioCtxRef.current = new Ctor();
    }
    void audioCtxRef.current?.resume();
  }, []);

  const acquireWakeLock = useCallback(async () => {
    const wakeLock = getWakeLock();
    if (!wakeLock || document.visibilityState !== "visible") return;
    try {
      wakeLockRef.current = await wakeLock.request("screen");
    } catch {
      wakeLockRef.current = null;
    }
  }, []);

  const releaseWakeLock = useCallback(async () => {
    try {
      await wakeLockRef.current?.release();
    } catch {
      wakeLockRef.current = null;
    }
    wakeLockRef.current = null;
  }, []);

  const startCamera = async () => {
    ensureAudio();
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: "environment" },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      const track = stream.getVideoTracks()[0];
      const caps = track?.getCapabilities?.() as
        | (MediaTrackCapabilities & { torch?: boolean })
        | undefined;
      setTorchAvailable(Boolean(caps?.torch));
      setCameraOn(true);
      setStatus("idle");
      setMessage(DEFAULT_MESSAGE);
      await acquireWakeLock();
      rafRef.current = requestAnimationFrame(tick);
    } catch {
      setStatus("error");
      setMessage("No se pudo acceder a la cámara");
    }
  };

  const stopCamera = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    void releaseWakeLock();
    setTorchOn(false);
    setTorchAvailable(false);
    setCameraOn(false);
  }, [releaseWakeLock]);

  const toggleTorch = async () => {
    const track = streamRef.current?.getVideoTracks()[0];
    if (!track) return;
    const next = !torchOn;
    try {
      await track.applyConstraints({
        advanced: [{ torch: next } as unknown as MediaTrackConstraintSet],
      });
      setTorchOn(next);
    } catch {
      setTorchAvailable(false);
    }
  };

  useEffect(() => {
    const stored = sessionStorage.getItem(SECRET_KEY);
    if (stored) setSecret(stored);
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      if (resetTimerRef.current) window.clearTimeout(resetTimerRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
      void wakeLockRef.current?.release();
    };
  }, []);

  const saveSecret = () => {
    const value = secretInput.trim();
    if (!value) return;
    sessionStorage.setItem(SECRET_KEY, value);
    setSecret(value);
  };

  const feedbackClasses: Record<Status, string> = {
    idle: "bg-[var(--cream)] text-[var(--ink)] border-2 border-[var(--ink)]",
    valid: "bg-[var(--green)] text-[var(--cream)] border-2 border-[var(--ink)]",
    invalid: "bg-[var(--red)] text-[var(--cream)] border-2 border-[var(--ink)]",
    error: "bg-[var(--gold)] text-[var(--ink)] border-2 border-[var(--ink)]",
  };

  if (!secret) {
    return (
      <div className="flex min-h-[100dvh] flex-col px-4 py-12 pb-[max(3rem,env(safe-area-inset-bottom))]">
        <main className="mx-auto w-full max-w-sm">
          <div className="rw-panel px-6 py-8">
            <p className="rw-eyebrow text-center">Personal del evento</p>
            <h1 className="rw-display mb-6 mt-2 text-center text-3xl text-[var(--ink)]">
              Scanner
            </h1>
            <label className="mb-2 block text-sm font-bold text-[var(--ink)]">
              Token de scanner
            </label>
            <input
              type="password"
              value={secretInput}
              onChange={(e) => setSecretInput(e.target.value)}
              placeholder="SCANNER_SECRET"
              autoComplete="off"
              enterKeyHint="go"
              onKeyDown={(e) => {
                if (e.key === "Enter") saveSecret();
              }}
              className="mb-4 w-full rounded-xl border-2 border-[var(--ink-soft)] bg-[#fffdf6] px-4 py-3 text-base text-[var(--ink)] focus:border-[var(--purple)] focus:outline-none"
            />
            <button
              onClick={saveSecret}
              className="rw-button w-full"
            >
              Ingresar
            </button>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="flex min-h-[100dvh] flex-col px-4 py-6 pb-[max(1.5rem,env(safe-area-inset-bottom))]">
      <main className="mx-auto flex w-full max-w-sm flex-1 flex-col">
        <h1 className="rw-display mb-4 text-center text-3xl text-[var(--ink)]">
          Scanner
        </h1>

        <div
          role="status"
          aria-live="polite"
          className={`mb-4 rounded-2xl p-5 text-center transition-colors ${feedbackClasses[status]}`}
        >
          <p className="text-lg font-semibold">{message}</p>
          {detail && (
            <p className="mt-1 text-xs uppercase tracking-wide opacity-80">
              {detail}
            </p>
          )}
        </div>

        <div className="relative mb-4 aspect-square overflow-hidden rounded-2xl border-4 border-[var(--ink)] bg-black">
          <video
            ref={videoRef}
            playsInline
            muted
            className="h-full w-full object-cover"
          />
          <div className="pointer-events-none absolute inset-6 rounded-xl border-2 border-[var(--gold)]" />
          {!cameraOn && (
            <div className="absolute inset-0 flex items-center justify-center px-6 text-center text-sm text-white/80">
              Cámara apagada
            </div>
          )}
        </div>
        <canvas ref={canvasRef} className="hidden" />

        <div className="mt-auto space-y-3">
          {cameraOn ? (
            <div className="flex gap-3">
              <button
                onClick={stopCamera}
                className="rw-button flex-1 bg-[var(--red)]"
              >
                Detener cámara
              </button>
              {torchAvailable && (
                <button
                  onClick={toggleTorch}
                  className={`rw-button px-6 ${
                    torchOn
                      ? "bg-[var(--gold)] text-[var(--ink)]"
                      : "bg-[var(--cream)] text-[var(--ink)]"
                  }`}
                >
                  Linterna
                </button>
              )}
            </div>
          ) : (
            <button onClick={startCamera} className="rw-button w-full">
              Iniciar cámara
            </button>
          )}

          <button
            onClick={() => {
              sessionStorage.removeItem(SECRET_KEY);
              setSecret("");
              setSecretInput("");
              stopCamera();
            }}
            className="w-full rounded-full border-2 border-[var(--ink)] px-6 py-3 text-sm font-semibold text-[var(--ink)] active:opacity-80"
          >
            Cambiar token
          </button>
        </div>
      </main>
    </div>
  );
}
