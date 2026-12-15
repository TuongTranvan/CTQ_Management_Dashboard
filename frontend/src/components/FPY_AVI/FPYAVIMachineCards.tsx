import React, { useMemo } from "react";

interface FPYAVIMachineCardsProps {
  machines: any[] | Record<string, any> | null;
  selectedMachineId: string;
  loading?: boolean;
  onSelectMachine: (machineId: string) => void;
}

function getTierStyle(pct: number) {
  if (pct >= 98.0) return { bar: "bg-emerald-700", text: "text-emerald-700" };
  if (pct >= 96.5) return { bar: "bg-amber-600", text: "text-amber-700" };
  return { bar: "bg-red-700", text: "text-red-700" };
}

export const FPYAVIMachineCards: React.FC<FPYAVIMachineCardsProps> = ({
  machines,
  selectedMachineId,
  loading = false,
  onSelectMachine,
}) => {
  const normalizedMachines = useMemo(() => {
    if (!machines) return [];
    if (Array.isArray(machines)) return machines;
    if (Array.isArray(machines.items)) return machines.items;
    return [];
  }, [machines]);

  return (
    <section
      aria-label="Yield theo từng máy"
      className={`flex flex-col gap-4 transition-opacity ${
        loading ? "opacity-60" : "opacity-100"
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-lg font-bold text-slate-900">Yield hiện tại theo Máy</h2>
          {selectedMachineId !== "all" && (
            <span className="px-2.5 py-0.5 rounded-full bg-indigo-100 text-indigo-900 text-xs font-semibold">
              Đang lọc: {selectedMachineId}
            </span>
          )}
        </div>

        {selectedMachineId !== "all" && (
          <button
            type="button"
            onClick={() => onSelectMachine("all")}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100"
          >
            <i className="fas fa-times text-xs" aria-hidden="true" />
            <span>Xem tất cả máy</span>
          </button>
        )}
      </div>

      {normalizedMachines.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-md p-6 text-center text-sm text-slate-500">
          Chưa có dữ liệu thống kê theo máy trong khoảng thời gian này.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 items-stretch">
          {normalizedMachines.map((m, idx) => {
            // Backend trả về: machine_id, lot_count, total_units, reject_units, avg_yield
            const id = m.machine_id || `AVI-${idx + 1}`;
            const total = Number(m.total_units ?? 0);
            const fail = Number(m.reject_units ?? m.total_reject_units ?? 0);
            const pass = Math.max(0, total - fail);
            const yieldPct = Number(m.avg_yield ?? 0);
            const lotCount = Number(m.lot_count ?? 0);

            const isSelected = selectedMachineId === id;
            const tier = getTierStyle(yieldPct);

            return (
              <button
                key={id}
                type="button"
                onClick={() => onSelectMachine(isSelected ? "all" : id)}
                className={`bg-white rounded-md p-4 text-left flex flex-col justify-between gap-2 transition-colors ${
                  isSelected
                    ? "border-2 border-emerald-700 shadow-sm"
                    : "border border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="text-sm font-bold text-slate-900">{id}</span>
                  <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 text-[11px] font-semibold">
                    {lotCount} Lots
                  </span>
                </div>

                <div className="flex flex-col gap-0.5">
                  <span className={`text-2xl font-bold ${tier.text} tabular-nums`}>
                    {yieldPct.toFixed(2)}%
                  </span>
                  <span className="text-xs text-slate-500">
                    Tổng: {total.toLocaleString("en-US")} units
                  </span>
                </div>

                <div className="flex flex-col gap-1.5">
                  <div className="w-full h-1.5 rounded-full bg-slate-200 overflow-hidden">
                    <div
                      className={`h-full ${tier.bar} rounded-full`}
                      style={{ width: `${Math.min(100, yieldPct)}%` }}
                    />
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-500 tabular-nums">
                    <span>Pass: {pass.toLocaleString("en-US")}</span>
                    <span>NG: {fail.toLocaleString("en-US")}</span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
};
