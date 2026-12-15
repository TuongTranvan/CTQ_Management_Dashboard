import React from "react";

interface FPYAVILotDetailProps {
  detail: any;
}

export const FPYAVILotDetail: React.FC<FPYAVILotDetailProps> = ({ detail }) => {
  if (!detail) return null;

  const lotNumber = detail.lot_number || "—";
  const machineId = detail.machine_id || "";
  const passes = Array.isArray(detail.passes) ? detail.passes : new Array();

  return (
    <div className="px-6 py-4 bg-slate-50 border-t border-slate-200 flex flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-2">
        <i className="fas fa-bug text-indigo-600 text-sm" aria-hidden="true" />
        <span className="text-sm font-bold text-slate-900">
          Chi tiết các lần quét Lot {lotNumber} ({machineId}):
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        {passes.length > 0 ? (
          passes.map((p: any, idx: number) => {
            const total = Number(p.pass_total_units ?? 0);
            const reject = Number(p.pass_reject_units ?? 0);
            const pass = Math.max(0, total - reject);
            const yieldPct = Number(p.pass_yield ?? 0);

            return (
              <span
                key={idx}
                className="px-2.5 py-1 rounded bg-white border border-slate-300 font-mono text-xs text-slate-800 tabular-nums"
              >
                <strong>{p.pass_name || `Pass ${idx + 1}`}:</strong> Pass{" "}
                {pass.toLocaleString("en-US")} | NG {reject} (
                {yieldPct.toFixed(2)}%)
              </span>
            );
          })
        ) : (
          <span className="text-xs text-slate-500">
            Chưa có dữ liệu phân tích chi tiết cho Lot này.
          </span>
        )}
      </div>
    </div>
  );
};
