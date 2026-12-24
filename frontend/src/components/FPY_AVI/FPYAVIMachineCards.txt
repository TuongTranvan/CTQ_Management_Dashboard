import React, { useMemo } from "react";
import { PRODUCT_LINE_MACHINES } from "./FPYAVIFilters";

interface FPYAVIMachineCardsProps {
  machines: any[] | Record<string, any> | null;
  selectedMachineId: string;
  loading?: boolean;
  onSelectMachine: (machineId: string) => void;
}

function getTierStyle(pct: number) {
  if (pct >= 80.0) return { bar: "bg-emerald-700", text: "text-emerald-700" };
  return { bar: "bg-red-700", text: "text-red-700" };
}

function getLineTag(machineId: string) {
  if (PRODUCT_LINE_MACHINES.siplet.includes(machineId)) {
    return { label: "Siplet", cls: "bg-blue-50 text-blue-700 border-blue-200" };
  }
  if (PRODUCT_LINE_MACHINES.monaco.includes(machineId)) {
    return { label: "Monaco", cls: "bg-purple-50 text-purple-700 border-purple-200" };
  }
  return null;
}

export const FPYAVIMachineCards: React.FC<FPYAVIMachineCardsProps> = ({
  machines,
  selectedMachineId,
  loading = false,
  onSelectMachine,
}) => {
  const normalizedMachines = useMemo(() => {
    const rawList = Array.isArray(machines)
      ? machines
      : Array.isArray(machines?.items)
      ? machines.items
      : [];

    // Gom nhóm theo machine_id (vì backend trả về từng dòng theo machine_id + folder_type)
    const grouped: Record<string, any> = {};
    rawList.forEach((item: any) => {
      const id = item.machine_id;
      if (!id) return;
      if (!grouped[id]) {
        grouped[id] = {
          machine_id: id,
          lot_count: 0,
          total_units: 0,
          reject_units: 0,
          yield_sum: 0,
          rows: 0,
          folders: [] as string[],
        };
      }
      grouped[id].lot_count += Number(item.lot_count ?? 0);
      grouped[id].total_units += Number(item.total_units ?? 0);
      grouped[id].reject_units += Number(item.reject_units ?? item.total_reject_units ?? 0);
      grouped[id].yield_sum += Number(item.avg_yield ?? 0);
      grouped[id].rows += 1;
      if (item.folder_type && !grouped[id].folders.includes(item.folder_type)) {
        grouped[id].folders.push(item.folder_type);
      }
    });

    return Object.values(grouped)
      .map((m) => {
        const pass = Math.max(0, m.total_units - m.reject_units);
        const computedYield =
          m.total_units > 0
            ? (pass / m.total_units) * 100
            : m.rows > 0
            ? m.yield_sum / m.rows
            : 0;
        return {
          ...m,
          avg_yield: computedYield,
        };
      })
      .sort((a, b) => a.machine_id.localeCompare(b.machine_id));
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
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-white border border-slate-300 text-slate-700 text-xs font-semibold hover:bg-slate-100 cursor-pointer"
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
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-stretch">
          {normalizedMachines.map((m) => {
            const id = m.machine_id;
            const total = Number(m.total_units ?? 0);
            const fail = Number(m.reject_units ?? 0);
            const pass = Math.max(0, total - fail);
            const yieldPct = Number(m.avg_yield ?? 0);
            const lotCount = Number(m.lot_count ?? 0);

            const isSelected = selectedMachineId === id;
            const tier = getTierStyle(yieldPct);
            const lineTag = getLineTag(id);

            return (
              <button
                key={id}
                type="button"
                onClick={() => onSelectMachine(isSelected ? "all" : id)}
                className={`bg-white rounded-md p-4 text-left flex flex-col justify-between gap-2 transition-colors cursor-pointer ${
                  isSelected
                    ? "border-2 border-emerald-700 shadow-sm"
                    : "border border-slate-200 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-center justify-between gap-1">
                  <div className="flex items-center gap-1.5">
                    <span className="text-sm font-bold text-slate-900">{id}</span>
                    {lineTag && (
                      <span
                        className={`px-1.5 py-0.5 rounded border text-[10px] font-semibold ${lineTag.cls}`}
                      >
                        {lineTag.label}
                      </span>
                    )}
                  </div>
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
