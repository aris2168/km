import { useState } from "react";
import { Lightning, Users, SoccerBall } from "@phosphor-icons/react";
import MembersPanel from "@/components/MembersPanel";
import PredictionsPanel from "@/components/PredictionsPanel";

const TABS = [
  { id: "members", label: "ΜΕΛΗ → EXCEL", icon: Users },
  { id: "predictions", label: "ΠΡΟΒΛΕΨΕΙΣ → EXCEL", icon: SoccerBall },
];

export default function ExportDashboard() {
  const [tab, setTab] = useState("members");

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
              KITRINOMAVRO · EXPORT TOOLS
            </h1>
            <p className="text-[#a1a1aa] text-sm mt-1 font-mono">
              Forum → Excel (.xlsx)
            </p>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex gap-2 mb-4">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = tab === t.id;
            return (
              <button
                key={t.id}
                data-testid={`tab-${t.id}`}
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-2 px-5 py-3 font-mono text-xs md:text-sm uppercase tracking-widest border transition-[background-color,color,border-color] duration-150 ${
                  active
                    ? "bg-[#ffe500] text-black border-[#ffe500] font-bold"
                    : "bg-[#121212] text-[#a1a1aa] border-white/10 hover:text-white hover:border-white/30"
                }`}
              >
                <Icon weight={active ? "fill" : "bold"} size={18} />
                {t.label}
              </button>
            );
          })}
        </div>

        {tab === "members" ? <MembersPanel /> : <PredictionsPanel />}
      </div>
    </div>
  );
}
