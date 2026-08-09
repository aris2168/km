import { useState } from "react";
import {
  Lightning,
  DownloadSimple,
  Users,
  ImageSquare,
  Gear,
  CircleNotch,
  CheckCircle,
  WarningCircle,
} from "@phosphor-icons/react";
import useJob, { API } from "@/hooks/useJob";
import TerminalProgress from "@/components/TerminalProgress";

export default function MembersPanel() {
  const [maxTopics, setMaxTopics] = useState("");
  const { job, running, logs, start } = useJob("export");
  const done = job?.status === "done";
  const error = job?.status === "error";

  const metrics = [
    {
      testid: "metric-topics",
      icon: <Gear weight="bold" size={16} />,
      label: "TOPICS",
      value: job ? `${job.processed}/${job.total || "…"}` : "0/0",
    },
    {
      testid: "metric-members",
      icon: <Users weight="bold" size={16} />,
      label: "ΜΕΛΗ",
      value: job?.members_found ?? 0,
    },
    {
      testid: "metric-avatars",
      icon: <ImageSquare weight="bold" size={16} />,
      label: "AVATARS",
      value: done ? job?.with_avatar ?? 0 : "—",
    },
  ];

  return (
    <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
      <div className="md:col-span-4 flex flex-col gap-6 p-6 md:p-8 border border-white/10 bg-[#121212]">
        <div className="flex items-center gap-2 text-[#a1a1aa] text-xs uppercase tracking-widest font-mono">
          <Gear weight="bold" size={16} /> Ρυθμίσεις
        </div>
        <div>
          <label htmlFor="maxTopics" className="block text-sm font-medium mb-2">
            Όριο topics <span className="text-[#a1a1aa]">(κενό = όλα)</span>
          </label>
          <input
            id="maxTopics"
            data-testid="max-topics-input"
            type="number"
            min="0"
            placeholder="όλα"
            value={maxTopics}
            onChange={(e) => setMaxTopics(e.target.value)}
            disabled={running}
            className="w-full bg-[#050505] border border-white/15 rounded-none px-4 py-3 font-mono text-white placeholder:text-white/30 focus:outline-none focus:border-[#ffe500] transition-colors disabled:opacity-50"
          />
          <p className="text-xs text-[#a1a1aa] mt-2 leading-relaxed">
            Σαρώνει δημόσια topics και μαζεύει μοναδικά μέλη (username + avatar).
            Το φόρουμ δεν εκθέτει δημόσια λίστα μελών σε επισκέπτες.
          </p>
        </div>
        <button
          data-testid="start-export-btn"
          onClick={() =>
            start({ max_topics: maxTopics ? parseInt(maxTopics, 10) : 0 })
          }
          disabled={running}
          className="group mt-auto inline-flex items-center justify-center gap-2 bg-[#ffe500] text-black font-head font-extrabold tracking-tight text-lg px-6 py-4 rounded-none km-shadow hover:bg-[#fff066] hover:-translate-y-1 hover:shadow-[6px_6px_0px_0px_#ffe500] transition-[transform,background-color,box-shadow] duration-150 disabled:opacity-60 disabled:translate-y-0 disabled:cursor-not-allowed"
        >
          {running ? (
            <>
              <CircleNotch weight="bold" size={22} className="animate-spin" />
              ΕΞΑΓΩΓΗ…
            </>
          ) : (
            <>
              <Lightning weight="fill" size={22} />
              ΞΕΚΙΝΑ ΕΞΑΓΩΓΗ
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
            data-testid="download-btn"
            href={`${API}/export/download/${job.id}`}
            className="flex items-center justify-between gap-3 bg-[#00ff66] text-black font-head font-extrabold tracking-tight px-6 py-4 rounded-none hover:-translate-y-1 hover:shadow-[6px_6px_0px_0px_#00ff66] transition-[transform,box-shadow] duration-150"
          >
            <span className="inline-flex items-center gap-2">
              <CheckCircle weight="fill" size={24} />
              ΚΑΤΕΒΑΣΕ EXCEL · {job.total_members} μέλη
            </span>
            <DownloadSimple weight="bold" size={26} />
          </a>
        )}
        {error && (
          <div
            data-testid="error-box"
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
