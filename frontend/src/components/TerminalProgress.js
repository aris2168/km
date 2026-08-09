import { useEffect, useRef } from "react";
import { Terminal } from "@phosphor-icons/react";

const PHASE_LABEL = {
  queued: "Σε αναμονή",
  collecting: "Συλλογή topics",
  login: "Σύνδεση",
  scanning: "Σάρωση",
  downloading: "Avatars",
  building: "Δημιουργία Excel",
  done: "Ολοκληρώθηκε",
};

export default function TerminalProgress({ job, running, logs, metrics }) {
  const logEndRef = useRef(null);
  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const pct =
    job && job.total > 0
      ? Math.min(100, Math.round((job.processed / job.total) * 100))
      : running
      ? 3
      : 0;

  return (
    <div className="md:col-span-8 flex flex-col p-6 md:p-8 border border-white/10 bg-[#0a0a0a] relative overflow-hidden km-noise">
      {/* Metrics */}
      <div className="grid grid-cols-3 gap-3 mb-6 relative z-10">
        {metrics.map((m) => (
          <div
            key={m.label}
            className="border border-white/10 bg-[#121212] p-3 md:p-4"
          >
            <div className="flex items-center gap-1.5 text-[#a1a1aa] text-[10px] uppercase tracking-widest font-mono mb-1">
              {m.icon} {m.label}
            </div>
            <div
              data-testid={m.testid}
              className="font-mono font-bold text-xl md:text-2xl text-white"
            >
              {m.value}
            </div>
          </div>
        ))}
      </div>

      {/* Progress bar */}
      <div className="relative z-10 mb-6">
        <div className="flex justify-between items-center mb-2 font-mono text-xs">
          <span className="text-[#a1a1aa] uppercase tracking-widest">
            {PHASE_LABEL[job?.phase] || "Αδρανές"}
          </span>
          <span data-testid="progress-pct" className="text-[#ffe500] font-bold">
            {pct}%
          </span>
        </div>
        <div
          className="h-3 w-full bg-white/5 border border-white/10 overflow-hidden"
          role="progressbar"
          aria-valuenow={pct}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div
            className={`h-full bg-[#ffe500] transition-[width] duration-500 ease-out ${
              running ? "km-blink" : ""
            }`}
            style={{ width: `${pct}%` }}
          />
        </div>
      </div>

      {/* Terminal log */}
      <div className="flex items-center gap-2 text-[#a1a1aa] text-xs uppercase tracking-widest font-mono mb-2 relative z-10">
        <Terminal weight="bold" size={16} /> Live log
      </div>
      <div
        data-testid="log-terminal"
        aria-live="polite"
        className="km-scroll relative z-10 flex-1 min-h-[200px] max-h-[280px] overflow-y-auto bg-[#050505] border border-white/10 p-4 font-mono text-sm"
      >
        {logs.length === 0 && (
          <span className="text-white/30">
            &gt; Ξεκίνα την εξαγωγή για να αρχίσει η σάρωση…
          </span>
        )}
        {logs.map((l, i) => (
          <div key={i} className="km-log flex gap-2 leading-relaxed">
            <span className="text-[#ffe500]/60 shrink-0">
              {l.t.toLocaleTimeString("el-GR")}
            </span>
            <span className="text-white/90">{l.msg}</span>
          </div>
        ))}
        <div ref={logEndRef} />
      </div>
    </div>
  );
}
