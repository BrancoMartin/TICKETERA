import { useCallback, useEffect, useRef, useState } from "react";
import jsQR from "jsqr";
import { validateTicket } from "@/services/api";

type Status = "idle" | "valid" | "invalid" | "error";

const SECRET_KEY = "scanner_secret";

export default function ScannerPage() {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const rafRef = useRef<number | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const cooldownRef = useRef<number>(0);
  const lastCodeRef = useRef<string>("");

  const [secret, setSecret] = useState<string>("");
  const [secretInput, setSecretInput] = useState("");
  const [cameraOn, setCameraOn] = useState(false);
  const [status, setStatus] = useState<Status>("idle");
  const [message, setMessage] = useState(
    "Apuntá la cámara al código QR de la entrada"
  );

  useEffect(() => {
    const stored = sessionStorage.getItem(SECRET_KEY);
    if (stored) setSecret(stored);
    return () => {
      if (rafRef.current) cancelAnimationFrame(rafRef.current);
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);

  const saveSecret = () => {
    const value = secretInput.trim();
    if (!value) return;
    sessionStorage.setItem(SECRET_KEY, value);
    setSecret(value);
  };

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
      } catch (error) {
        setStatus("error");
        setMessage(
          error instanceof Error ? error.message : "Error al validar la entrada"
        );
      }
    },
    [secret]
  );

  const tick = useCallback(() => {
    const video = videoRef.current;
    const canvas = canvasRef.current;

    if (video && canvas && video.readyState === video.HAVE_ENOUGH_DATA) {
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const ctx = canvas.getContext("2d");
      if (ctx && video.videoWidth > 0) {
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
        const image = ctx.getImageData(0, 0, canvas.width, canvas.height);

        const code = jsQR(image.data, image.width, image.height);
        if (
          code &&
          code.data &&
          Date.now() > cooldownRef.current &&
          code.data !== lastCodeRef.current
        ) {
          lastCodeRef.current = code.data;
          void handleCode(code.data);
        }
      }
    }
    rafRef.current = requestAnimationFrame(tick);
  }, [handleCode]);

  const startCamera = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment" },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraOn(true);
      setStatus("idle");
      setMessage("Apuntá la cámara al código QR de la entrada");
      rafRef.current = requestAnimationFrame(tick);
    } catch {
      setStatus("error");
      setMessage("No se pudo acceder a la cámara");
    }
  };

  const stopCamera = () => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    setCameraOn(false);
  };

  const feedbackClasses: Record<Status, string> = {
    idle: "bg-gray-100 text-gray-800",
    valid: "bg-green-600 text-white",
    invalid: "bg-red-600 text-white",
    error: "bg-yellow-100 text-yellow-900",
  };

  if (!secret) {
    return (
      <div className="min-h-screen bg-[var(--background)] px-4 py-12">
        <main className="max-w-sm mx-auto">
          <h1 className="text-2xl font-bold text-[var(--foreground)] mb-4 text-center">
            Scanner
          </h1>
          <label className="block text-sm font-medium text-[var(--foreground)] mb-2">
            Token de scanner
          </label>
          <input
            type="password"
            value={secretInput}
            onChange={(e) => setSecretInput(e.target.value)}
            placeholder="SCANNER_SECRET"
            className="w-full rounded-md px-3 py-2 border border-gray-300 bg-white text-sm mb-4"
          />
          <button
            onClick={saveSecret}
            className="w-full rounded-md px-6 py-3 bg-[var(--foreground)] text-[var(--background)] font-medium"
          >
            Ingresar
          </button>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--background)] px-4 py-8">
      <main className="max-w-sm mx-auto">
        <h1 className="text-2xl font-bold text-[var(--foreground)] mb-4 text-center">
          Scanner
        </h1>

        <div
          className={`rounded-md p-6 mb-4 text-center ${feedbackClasses[status]}`}
        >
          <p className="text-lg font-semibold">{message}</p>
        </div>

        <div className="rounded-md overflow-hidden bg-black mb-4 aspect-square">
          <video
            ref={videoRef}
            playsInline
            muted
            className="w-full h-full object-cover"
          />
        </div>
        <canvas ref={canvasRef} className="hidden" />

        <div className="space-y-3">
          {cameraOn ? (
            <button
              onClick={stopCamera}
              className="w-full rounded-md px-6 py-3 bg-red-600 text-white font-medium"
            >
              Detener cámara
            </button>
          ) : (
            <button
              onClick={startCamera}
              className="w-full rounded-md px-6 py-3 bg-[var(--foreground)] text-[var(--background)] font-medium"
            >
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
            className="w-full rounded-md px-6 py-2 border border-gray-300 text-sm text-[var(--foreground)]"
          >
            Cambiar token
          </button>
        </div>
      </main>
    </div>
  );
}
