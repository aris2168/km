import { useEffect, useRef, useState, useCallback } from "react";
import axios from "axios";
import { toast } from "sonner";

const API = `${process.env.REACT_APP_BACKEND_URL}/api`;

/**
 * Shared polling hook for background export jobs.
 * @param {string} kind - "export" (members) or "predictions"
 */
export default function useJob(kind) {
  const [job, setJob] = useState(null);
  const [running, setRunning] = useState(false);
  const [logs, setLogs] = useState([]);
  const pollRef = useRef(null);
  const lastMsg = useRef("");

  const pushLog = useCallback((msg) => {
    if (!msg || msg === lastMsg.current) return;
    lastMsg.current = msg;
    setLogs((l) => [...l.slice(-80), { t: new Date(), msg }]);
  }, []);

  useEffect(() => () => clearInterval(pollRef.current), []);

  const poll = useCallback(
    (jobId) => {
      pollRef.current = setInterval(async () => {
        try {
          const { data } = await axios.get(`${API}/${kind}/status/${jobId}`);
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
    [kind, pushLog]
  );

  const start = useCallback(
    async (payload) => {
      setLogs([]);
      lastMsg.current = "";
      setJob(null);
      setRunning(true);
      try {
        const { data } = await axios.post(`${API}/${kind}/start`, payload);
        pushLog("Η εργασία ξεκίνησε…");
        poll(data.job_id);
      } catch (e) {
        setRunning(false);
        toast.error(
          e?.response?.data?.detail || "Αποτυχία εκκίνησης εξαγωγής"
        );
      }
    },
    [kind, poll, pushLog]
  );

  return { job, running, logs, start };
}

export { API };
