import { useState } from "react";
import {
  Lightning,
  DownloadSimple,
  Users,
  SoccerBall,
  CheckCircle,
  ListChecks,
  Link as LinkIcon,
  CircleNotch,
  WarningCircle,
} from "@phosphor-icons/react";
import useJob, { API } from "@/hooks/useJob";
import TerminalProgress from "@/components/TerminalProgress";

export default function PredictionsPanel() {
  const [startUrl, setStartUrl] = useState("");
  const { job, running, logs, start } = useJob("predictions");
  const done = job?.status === "done";
  const error = job?.status === "error";

  const metrics = [
    {
      testid: "pred-metric-pages",
      icon: <ListChecks weight="bold" size={16} />,
      label: "ΣΕΛΙΔΕΣ",
      value: job ? `${job.processed}/${job.total || "…"}` : "0/0",
    },
    {
      testid: "pred-metric-users",
      icon: <Users weight="bold" size={16} />,
      label: "ΧΡΗΣΤΕΣ",
      value: job?.members_found ?? 0,
    },
    {
      testid: "pred-metric-valid",
      icon: <SoccerBall weight="bold" size={16} />,
      label: "ΠΡΟΒΛΕΨΕΙΣ",
      value: done ? job?.with_avatar ?? 0 : "—",
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
      <div className="md:col-span-4 flex flex-col gap-6 p-6 md:p-8 border border-white/10 bg-[#121212]">
        <div className="flex items-center gap-2 text-[#a1a1aa] text-xs uppercase tracking-widest font-mono">
          <LinkIcon weight="bold" size={16} /> Εύρος
        </div>
        <div>
          <label htmlFor="startUrl" className="block text-sm font-medium mb-2">
            Link πρώτης πρόβλεψης
          </label>
          <textarea
            id="startUrl"
            data-testid="start-url-input"
            rows={4}
            placeholder="Επικόλλησε το link του πρώτου post (π.χ. …&do=findComment&comment=1134203)"
            value={startUrl}
            onChange={(e) => setStartUrl(e.target.value)}
            disabled={running}
            className="w-full bg-[#050505] border border-white/15 rounded-none px-4 py-3 font-mono text-xs text-white placeholder:text-white/30 focus:outline-none focus:border-[#ffe500] transition-colors disabled:opacity-50 resize-none break-all"
          />
          <p className="text-xs text-[#a1a1aa] mt-2 leading-relaxed">
            Μαζεύει από αυτό το post μέχρι το τελευταίο του topic. Απαιτεί
            σύνδεση (γίνεται αυτόματα στο backend). Κρατά την τελευταία πρόβλεψη
            κάθε χρήστη, κανονικοποιημένη σε μορφή <b>2-1</b>.
          </p>
        </div>
        <button
          data-testid="start-predictions-btn"
          onClick={() => start({ start_url: startUrl.trim() })}
          disabled={running || !startUrl.trim()}
          className="group mt-auto inline-flex items-center justify-center gap-2 bg-[#ffe500] text-black font-head font-extrabold tracking-tight text-lg px-6 py-4 rounded-none km-shadow hover:bg-[#fff066] hover:-translate-y-1 hover:shadow-[6px_6px_0px_0px_#ffe500] transition-[transform,background-color,box-shadow] duration-150 disabled:opacity-60 disabled:translate-y-0 disabled:cursor-not-allowed"
        >
          {running ? (
            <>
              <CircleNotch weight="bold" size={22} className="animate-spin" />
              ΣΑΡΩΣΗ…
            </>
          ) : (
            <>
              <Lightning weight="fill" size={22} />
              ΜΑΖΕΨΕ ΠΡΟΒΛΕΨΕΙΣ
            </>
          )}
        </button>
      </div>

      <div className="md:col-span-8 flex flex-col gap-4">
        <TerminalProgress
          job={job}
          running={running}
          logs={logs}
          metrics={metrics}
        />
        {done && (
          <a
            data-testid="pred-download-btn"
            href={`${API}/predictions/download/${job.id}`}
            className="flex items-center justify-between gap-3 bg-[#00ff66] text-black font-head font-extrabold tracking-tight px-6 py-4 rounded-none hover:-translate-y-1 hover:shadow-[6px_6px_0px_0px_#00ff66] transition-[transform,box-shadow] duration-150"
          >
            <span className="inline-flex items-center gap-2">
              <CheckCircle weight="fill" size={24} />
              ΚΑΤΕΒΑΣΕ EXCEL · {job.total_members} χρήστες
            </span>
            <DownloadSimple weight="bold" size={26} />
          </a>
        )}
        {error && (
          <div
            data-testid="pred-error-box"
            className="flex items-center gap-2 bg-red-500/10 border border-red-500/40 text-red-300 px-4 py-3 font-mono text-sm"
          >
            <WarningCircle weight="fill" size={20} />
            {job.message}
          </div>
        )}
      </div>
    </div>
  );
}
