import { useEffect, useRef, useState, useCallback } from "react";
import axios from "axios";
import { toast } from "sonner";
import {
  Lightning,
  DownloadSimple,
  Users,
  ImageSquare,
  Gear,
  CircleNotch,
  CheckCircle,
  WarningCircle,
  Terminal,
} from "@phosphor-icons/react";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

const PHASE_LABEL = {
  queued: "Σε αναμονή",
  collecting: "Συλλογή topics",
  scanning: "Σάρωση",
  downloading: "Avatars",
  building: "Δημιουργία Excel",
  done: "Ολοκληρώθηκε",
};

export default function ExportDashboard() {
  const [maxTopics, setMaxTopics] = useState("");
  const [job, setJob] = useState(null);
  const [running, setRunning] = useState(false);
  const [logs, setLogs] = useState([]);
  const pollRef = useRef(null);
  const logEndRef = useRef(null);
  const lastMsg = useRef("");

  const pushLog = useCallback((msg) => {
    if (!msg || msg === lastMsg.current) return;
    lastMsg.current = msg;
    setLogs((l) => [...l.slice(-80), { t: new Date(), msg }]);
  }, []);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  useEffect(() => () => clearInterval(pollRef.current), []);

  const poll = useCallback(
    (jobId) => {
      pollRef.current = setInterval(async () => {
        try {
          const { data } = await axios.get(`${API}/export/status/${jobId}`);
          setJob(data);
          pushLog(data.message);
          if (data.status === "done") {
            clearInterval(pollRef.current);
            setRunning(false);
            toast.success("Η εξαγωγή ολοκληρώθηκε!");
          } else if (data.status === "error") {
            clearInterval(pollRef.current);
            setRunning(false);
            toast.error(data.message || "Κάτι πήγε στραβά");
          }
        } catch (e) {
          clearInterval(pollRef.current);
          setRunning(false);
          toast.error("Απώλεια σύνδεσης με τον server");
        }
      }, 1000);
    },
    [pushLog]
  );

  const startExport = async () => {
    setLogs([]);
    lastMsg.current = "";
    setJob(null);
    setRunning(true);
    try {
      const { data } = await axios.post(`${API}/export/start`, {
        max_topics: maxTopics ? parseInt(maxTopics, 10) : 0,
      });
      pushLog("Η εργασία ξεκίνησε…");
      poll(data.job_id);
    } catch (e) {
      setRunning(false);
      toast.error("Αποτυχία εκκίνησης εξαγωγής");
    }
  };

  const pct =
    job && job.total > 0
      ? Math.min(100, Math.round((job.processed / job.total) * 100))
      : running
      ? 3
      : 0;

  const done = job?.status === "done";
  const error = job?.status === "error";

  return (
    <div className="min-h-screen w-full bg-[#050505] font-body text-white flex items-center justify-center p-4 md:p-8">
      <div className="w-full max-w-5xl">
        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <div className="h-10 w-10 flex items-center justify-center bg-[#ffe500] text-black">
            <Lightning weight="fill" size={24} />
          </div>
          <div>
            <h1 className="font-head font-extrabold tracking-tighter text-2xl md:text-3xl leading-none">
              KITRINOMAVRO · MEMBERS EXPORT
            </h1>
            <p className="text-[#a1a1aa] text-sm mt-1 font-mono">
              Forum → Excel (.xlsx) · avatar + username
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
          {/* CONTROL PANEL */}
          <div className="md:col-span-4 flex flex-col gap-6 p-6 md:p-8 border border-white/10 bg-[#121212]">
            <div className="flex items-center gap-2 text-[#a1a1aa] text-xs uppercase tracking-widest font-mono">
              <Gear weight="bold" size={16} /> Ρυθμίσεις
            </div>

            <div>
              <label
                htmlFor="maxTopics"
                className="block text-sm font-medium mb-2"
              >
                Όριο topics{" "}
                <span className="text-[#a1a1aa]">(κενό = όλα)</span>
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
                Σαρώνει δημόσια topics και μαζεύει μοναδικά μέλη (username +
                avatar). Το φόρουμ δεν εκθέτει δημόσια λίστα μελών σε επισκέπτες.
              </p>
            </div>

            <button
              data-testid="start-export-btn"
              onClick={startExport}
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

          {/* TERMINAL / PROGRESS */}
          <div className="md:col-span-8 flex flex-col p-6 md:p-8 border border-white/10 bg-[#0a0a0a] relative overflow-hidden km-noise">
            {/* Metrics */}
            <div className="grid grid-cols-3 gap-3 mb-6 relative z-10">
              <Metric
                testid="metric-topics"
                icon={<Terminal weight="bold" size={16} />}
                label="TOPICS"
                value={job ? `${job.processed}/${job.total || "…"}` : "0/0"}
              />
              <Metric
                testid="metric-members"
                icon={<Users weight="bold" size={16} />}
                label="ΜΕΛΗ"
                value={job?.members_found ?? 0}
              />
              <Metric
                testid="metric-avatars"
                icon={<ImageSquare weight="bold" size={16} />}
                label="AVATARS"
                value={done ? job?.with_avatar ?? 0 : "—"}
              />
            </div>

            {/* Progress bar */}
            <div className="relative z-10 mb-6">
              <div className="flex justify-between items-center mb-2 font-mono text-xs">
                <span className="text-[#a1a1aa] uppercase tracking-widest">
                  {PHASE_LABEL[job?.phase] || "Αδρανές"}
                </span>
                <span
                  data-testid="progress-pct"
                  className="text-[#ffe500] font-bold"
                >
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
                  &gt; Πάτησε «Ξεκίνα εξαγωγή» για να αρχίσει η σάρωση…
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

            {/* Result / Download */}
            <div className="relative z-10 mt-6">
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
        </div>
      </div>
    </div>
  );
}

function Metric({ icon, label, value, testid }) {
  return (
    <div className="border border-white/10 bg-[#121212] p-3 md:p-4">
      <div className="flex items-center gap-1.5 text-[#a1a1aa] text-[10px] uppercase tracking-widest font-mono mb-1">
        {icon} {label}
      </div>
      <div
        data-testid={testid}
        className="font-mono font-bold text-xl md:text-2xl text-white"
      >
        {value}
      </div>
    </div>
  );
}
