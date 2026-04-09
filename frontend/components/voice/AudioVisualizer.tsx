"use client";

import { useRef, useEffect } from "react";
import { Room, Track, RemoteParticipant, RemoteTrackPublication } from "livekit-client";
import { debugError } from "../../lib/debugLog";

interface AudioVisualizerProps {
  room: Room | null;
  isConnected: boolean;
  onLevelsChange?: (levels: { micLevel: number; remoteLevel: number }) => void;
  showBars?: boolean;
}

export default function AudioVisualizer({
  room,
  isConnected,
  onLevelsChange,
  showBars = true,
}: AudioVisualizerProps) {
  const audioContextRef = useRef<AudioContext | null>(null);
  const micStreamRef = useRef<MediaStream | null>(null);
  const micAnalyserRef = useRef<AnalyserNode | null>(null);
  const remoteAnalysersRef = useRef<AnalyserNode[]>([]);
  const remoteSourcesRef = useRef<MediaElementAudioSourceNode[]>([]);
  const remoteAudioElementsRef = useRef<HTMLAudioElement[]>([]);
  const rafRef = useRef<number | null>(null);
  const micCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const remoteCanvasRef = useRef<HTMLCanvasElement | null>(null);

  const ensureAudioContext = async () => {
    if (!audioContextRef.current) {
      audioContextRef.current = new AudioContext();
    }
    if (audioContextRef.current.state === "suspended") {
      await audioContextRef.current.resume();
    }
    return audioContextRef.current;
  };

  const cleanupAudio = async () => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }

    remoteAudioElementsRef.current.forEach((el) => {
      try {
        el.pause();
        el.srcObject = null;
        el.remove();
      } catch {}
    });
    remoteAudioElementsRef.current = [];

    remoteSourcesRef.current.forEach((s) => {
      try {
        s.disconnect();
      } catch {}
    });
    remoteSourcesRef.current = [];

    remoteAnalysersRef.current.forEach((a) => {
      try {
        a.disconnect();
      } catch {}
    });
    remoteAnalysersRef.current = [];

    if (micAnalyserRef.current) {
      try {
        micAnalyserRef.current.disconnect();
      } catch {}
      micAnalyserRef.current = null;
    }

    if (micStreamRef.current) {
      micStreamRef.current.getTracks().forEach((t) => t.stop());
      micStreamRef.current = null;
    }

    if (audioContextRef.current) {
      try {
        await audioContextRef.current.close();
      } catch {}
      audioContextRef.current = null;
    }
  };

  const drawMeters = () => {
    const drawMeter = (canvas: HTMLCanvasElement | null, analyser: AnalyserNode | null) => {
      if (!canvas) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      const w = canvas.width;
      const h = canvas.height;
      ctx.clearRect(0, 0, w, h);

      if (!analyser) {
        const bgGradient = ctx.createLinearGradient(0, 0, w, 0);
        bgGradient.addColorStop(0, "rgba(241, 245, 249, 0.6)");
        bgGradient.addColorStop(1, "rgba(226, 232, 240, 0.6)");
        ctx.fillStyle = bgGradient;
        ctx.fillRect(0, 0, w, h);
        ctx.strokeStyle = "rgba(148, 163, 184, 0.3)";
        ctx.lineWidth = 1;
        ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
        return;
      }

      const buf = new Uint8Array(analyser.fftSize);
      analyser.getByteTimeDomainData(buf);

      let sum = 0;
      for (let i = 0; i < buf.length; i++) {
        const v = (buf[i] - 128) / 128;
        sum += v * v;
      }
      const rms = Math.sqrt(sum / buf.length);
      const level = Math.min(1, rms * 2.2);

      const bgGradient = ctx.createLinearGradient(0, 0, w, 0);
      bgGradient.addColorStop(0, "rgba(241, 245, 249, 0.6)");
      bgGradient.addColorStop(1, "rgba(226, 232, 240, 0.6)");
      ctx.fillStyle = bgGradient;
      ctx.fillRect(0, 0, w, h);

      const barW = Math.max(4, Math.floor(level * w));
      if (barW > 0) {
        const barGradient = ctx.createLinearGradient(0, 0, barW, 0);
        barGradient.addColorStop(0, "rgba(34, 197, 94, 1)");
        barGradient.addColorStop(0.5, "rgba(59, 130, 246, 1)");
        barGradient.addColorStop(1, "rgba(139, 92, 246, 1)");
        ctx.fillStyle = barGradient;
        ctx.fillRect(0, 0, barW, h);
        ctx.shadowBlur = 10;
        ctx.shadowColor = "rgba(34, 197, 94, 0.5)";
        ctx.fillRect(0, 0, barW, h);
        ctx.shadowBlur = 0;
      }

      ctx.strokeStyle = "rgba(148, 163, 184, 0.3)";
      ctx.lineWidth = 1;
      ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
    };

    drawMeter(micCanvasRef.current, micAnalyserRef.current);

    const remoteCanvas = remoteCanvasRef.current;
    if (remoteCanvas) {
      const ctx = remoteCanvas.getContext("2d");
      if (ctx) {
        const w = remoteCanvas.width;
        const h = remoteCanvas.height;
        ctx.clearRect(0, 0, w, h);

        if (remoteAnalysersRef.current.length === 0) {
          const bgGradient = ctx.createLinearGradient(0, 0, w, 0);
          bgGradient.addColorStop(0, "rgba(241, 245, 249, 0.6)");
          bgGradient.addColorStop(1, "rgba(226, 232, 240, 0.6)");
          ctx.fillStyle = bgGradient;
          ctx.fillRect(0, 0, w, h);
          ctx.strokeStyle = "rgba(148, 163, 184, 0.3)";
          ctx.lineWidth = 1;
          ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
        } else {
          let maxLevel = 0;
          for (const analyser of remoteAnalysersRef.current) {
            maxLevel = Math.max(maxLevel, getLevel(analyser));
          }

          const bgGradient = ctx.createLinearGradient(0, 0, w, 0);
          bgGradient.addColorStop(0, "rgba(241, 245, 249, 0.6)");
          bgGradient.addColorStop(1, "rgba(226, 232, 240, 0.6)");
          ctx.fillStyle = bgGradient;
          ctx.fillRect(0, 0, w, h);

          const barW = Math.max(4, Math.floor(maxLevel * w));
          if (barW > 0) {
            const barGradient = ctx.createLinearGradient(0, 0, barW, 0);
            barGradient.addColorStop(0, "rgba(59, 130, 246, 1)");
            barGradient.addColorStop(0.5, "rgba(139, 92, 246, 1)");
            barGradient.addColorStop(1, "rgba(236, 72, 153, 1)");
            ctx.fillStyle = barGradient;
            ctx.fillRect(0, 0, barW, h);
            ctx.shadowBlur = 10;
            ctx.shadowColor = "rgba(59, 130, 246, 0.5)";
            ctx.fillRect(0, 0, barW, h);
            ctx.shadowBlur = 0;
          }

          ctx.strokeStyle = "rgba(148, 163, 184, 0.3)";
          ctx.lineWidth = 1;
          ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
        }
      }
    }

    // Emit levels periodically
    const currentMicLevel = micAnalyserRef.current ? getLevel(micAnalyserRef.current) : 0;
    let currentRemoteLevel = 0;
    if (remoteAnalysersRef.current.length > 0) {
      for (const analyser of remoteAnalysersRef.current) {
        currentRemoteLevel = Math.max(currentRemoteLevel, getLevel(analyser));
      }
    }
    onLevelsChange?.({ micLevel: currentMicLevel, remoteLevel: currentRemoteLevel });

    rafRef.current = requestAnimationFrame(drawMeters);
  };

  const getLevel = (analyser: AnalyserNode) => {
    const buf = new Uint8Array(analyser.fftSize);
    analyser.getByteTimeDomainData(buf);
    let sum = 0;
    for (let i = 0; i < buf.length; i++) {
      const v = (buf[i] - 128) / 128;
      sum += v * v;
    }
    const rms = Math.sqrt(sum / buf.length);
    return Math.min(1, rms * 2.2);
  };

  useEffect(() => {
    if (!isConnected || !room) return;

    let mounted = true;

    const setupMicVisualizer = async () => {
      try {
        const ac = await ensureAudioContext();
        if (!mounted) return;

        if (!micStreamRef.current) {
          micStreamRef.current = await navigator.mediaDevices.getUserMedia({ audio: true });
        }
        if (!mounted) return;

        const micSource = ac.createMediaStreamSource(micStreamRef.current);
        const micAnalyser = ac.createAnalyser();
        micAnalyser.fftSize = 1024;
        micSource.connect(micAnalyser);
        micAnalyserRef.current = micAnalyser;

        if (!rafRef.current) {
          drawMeters();
        }
      } catch (error) {
        debugError("Failed to setup mic visualizer:", error);
        void cleanupAudio();
      }
    };

    void setupMicVisualizer();

    const handleTrackSubscribed = (track: Track, _publication: RemoteTrackPublication, _participant: RemoteParticipant) => {
      if (track.kind === "audio") {
        void (async () => {
          let audioEl: HTMLAudioElement | null = null;
          let source: MediaElementAudioSourceNode | null = null;
          let analyser: AnalyserNode | null = null;
          try {
            const ac = await ensureAudioContext();
            if (!mounted) return;

            audioEl = document.createElement("audio");
            audioEl.autoplay = true;
            track.attach(audioEl);
            audioEl.style.display = "none";
            document.body.appendChild(audioEl);
            remoteAudioElementsRef.current.push(audioEl);

            await new Promise<void>((resolve) => {
              if (audioEl!.readyState >= 2) {
                resolve();
              } else {
                audioEl!.addEventListener("canplay", () => resolve(), { once: true });
              }
            });

            if (!mounted) return;

            source = ac.createMediaElementSource(audioEl);
            analyser = ac.createAnalyser();
            analyser.fftSize = 1024;
            source.connect(analyser);
            analyser.connect(ac.destination);

            remoteSourcesRef.current.push(source);
            remoteAnalysersRef.current.push(analyser);
          } catch (error) {
            debugError("Failed to setup remote audio visualizer:", error);
            try {
              if (audioEl) {
                if (audioEl.parentNode) audioEl.remove();
                audioEl.pause();
                audioEl.srcObject = null;
                remoteAudioElementsRef.current = remoteAudioElementsRef.current.filter((el) => el !== audioEl);
              }
              if (source) {
                try {
                  source.disconnect();
                } catch (_) {}
                remoteSourcesRef.current = remoteSourcesRef.current.filter((s) => s !== source);
              }
              if (analyser) {
                try {
                  analyser.disconnect();
                } catch (_) {}
                remoteAnalysersRef.current = remoteAnalysersRef.current.filter((a) => a !== analyser);
              }
            } catch (_) {}
          }
        })();
      }
    };

    room.on("trackSubscribed", handleTrackSubscribed);

    room.remoteParticipants.forEach((participant: RemoteParticipant) => {
      participant.audioTrackPublications.forEach((publication: RemoteTrackPublication) => {
        if (publication.track) {
          handleTrackSubscribed(publication.track, publication, participant);
        }
      });
    });

    return () => {
      mounted = false;
      void cleanupAudio();
      room.off("trackSubscribed", handleTrackSubscribed);
    };
  }, [room, isConnected]);

  useEffect(() => {
    return () => {
      void cleanupAudio();
    };
  }, []);

  if (!showBars) {
    return null;
  }

  return (
    <div className="flex justify-between gap-6">
      <div className="flex-1">
        <div className="flex items-center gap-2 mb-2">
          <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
          <div className="text-sm font-semibold text-slate-700">Mic Input</div>
        </div>
        <div className="relative">
          <canvas
            ref={micCanvasRef}
            width={200}
            height={20}
            className="w-full h-5 rounded-lg shadow-inner"
          />
        </div>
      </div>
      <div className="flex-1">
        <div className="flex items-center gap-2 mb-2">
          <div className="w-2 h-2 rounded-full bg-blue-500 animate-pulse" />
          <div className="text-sm font-semibold text-slate-700">Remote Output</div>
        </div>
        <div className="relative">
          <canvas
            ref={remoteCanvasRef}
            width={200}
            height={20}
            className="w-full h-5 rounded-lg shadow-inner"
          />
        </div>
      </div>
    </div>
  );
}
