import React, { useMemo, useState } from "react";
import { PRODUCT_LINE_MACHINES } from "./FPYAVIFilters";

type YieldFilterType = "all" | "pass" | "fail";

interface FPYAVILotTableProps {
  lots: any[];
  selectedLotNumber: string;
  onSelectLot: (lotNumber: string) => void;
  children?: React.ReactNode;
}

const FILTER_TABS: { key: YieldFilterType; label: string }[] = [
  { key: "all", label: "Tất cả" },
  { key: "pass", label: "Đạt (≥85%)" },
  { key: "fail", label: "Thấp (<85%)" },
];

function getTier(pct: number) {
  if (pct >= 85.0) {
    return {
      key: "pass" as const,
      label: "ĐẠT",
      badge: "bg-emerald-700 text-emerald-50",
      bar: "bg-emerald-700",
      text: "text-emerald-700",
    };
  }
  return {
    key: "fail" as const,
    label: "THẤP",
    badge: "bg-red-100 text-red-900",
    bar: "bg-red-700",
    text: "text-red-700",
  };
}

function getLineName(machineId: string) {
  if (PRODUCT_LINE_MACHINES.siplet.includes(machineId)) return "Siplet";
  if (PRODUCT_LINE_MACHINES.monaco.includes(machineId)) return "Monaco";
  return "AVI";
}

export const FPYAVILotTable: React.FC<FPYAVILotTableProps> = ({
  lots,
  selectedLotNumber,
  onSelectLot,
  children,
}) => {
  const [searchQuery, setSearchQuery] = useState("");
  const [yieldFilter, setYieldFilter] = useState<YieldFilterType>("all");

  const filteredLots = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return (lots || []).filter((l) => {
      const lotNumber = String(l.lot_number || "");
      const model = String(l.jobspec || l.handler_pkg || l.model_name || "");
      const machineId = String(l.machine_id || "");
      const folderType = String(l.folder_type || "");
      const yieldPct = Number(l.machine_yield ?? l.fpy_rate ?? 0);
      const tier = getTier(yieldPct).key;

      const matchYield = yieldFilter === "all" || tier === yieldFilter;
      const matchSearch =
        !q ||
        lotNumber.toLowerCase().includes(q) ||
        model.toLowerCase().includes(q) ||
        machineId.toLowerCase().includes(q) ||
        folderType.toLowerCase().includes(q);

      return matchYield && matchSearch;
    });
  }, [lots, searchQuery, yieldFilter]);

  return (
    <section className="bg-white border border-slate-200 rounded-md overflow-hidden flex flex-col">
      {/* Toolbar */}
      <div className="px-6 py-4 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-0.5">
          <h2 className="text-lg font-bold text-slate-900">Chi tiết Yield từng Lot theo Máy</h2>
          <p className="text-xs text-slate-500">
            Nhấp vào một dòng Lot để xem chi tiết từng lần quét (First Pass / Rescan) và bảng chi tiết từng lỗi
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex items-center">
            <i
              className="fas fa-search text-slate-400 text-xs absolute left-3 pointer-events-none"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm mã Lot hoặc Device..."
              className="w-64 rounded border border-slate-300 bg-white pl-9 pr-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-700 focus:ring-1 focus:ring-emerald-700 focus:outline-none"
            />
          </div>

          <div
            role="tablist"
            aria-label="Lọc theo trạng thái Yield"
            className="inline-flex items-center gap-1 p-1 rounded bg-slate-100 border border-slate-200"
          >
            {FILTER_TABS.map((tab) => {
              const active = yieldFilter === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setYieldFilter(tab.key)}
                  className={`px-2.5 py-1 rounded-sm text-xs font-semibold transition-colors cursor-pointer ${active
                      ? "bg-white text-slate-900 border border-slate-300 shadow-2xs"
                      : "text-slate-600 hover:text-slate-900"
                    }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Data Table (Giới hạn 5 dòng + cuộn dọc + sticky header) */}
      <div className="overflow-auto max-h-[250px] relative">
        <table className="w-full text-left border-collapse">
          <thead className="sticky top-0 z-10 bg-slate-50 shadow-2xs">
            <tr className="bg-slate-50 border-b border-slate-200">
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                Mã Lot
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                Máy / Dòng
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                Nguồn
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                Device (Jobspec)
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider text-right">
                Tổng KT
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider text-right">
                Pass
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider text-right">
                Fail (NG)
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider w-44">
                Machine Yield (%)
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
                Trạng thái
              </th>
              <th className="px-4 py-2.5 text-[11px] font-semibold text-slate-500 uppercase tracking-wider text-right">
                Thời gian
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200">

            {filteredLots.length === 0 ? (
              <tr>
                <td colSpan={10} className="px-6 py-8 text-center text-sm text-slate-500">
                  Không có dữ liệu Lot phù hợp với bộ lọc hiện tại.
                </td>
              </tr>
            ) : (
              filteredLots.map((l, idx) => {
                const lotNumber = l.lot_number || "";
                const machineId = l.machine_id || "—";
                const folderType = l.folder_type || "LotRec";
                const model = l.jobspec || l.handler_pkg || l.model_name || "—";
                const total = Number(l.total_units ?? 0);
                const fail = Number(l.total_reject_units ?? 0);
                const pass = Math.max(0, total - fail);
                const yieldPct = Number(l.machine_yield ?? l.fpy_rate ?? 0);
                const updatedAt = String(l.end_datetime || l.start_datetime || "—")
                  .replace("T", " ")
                  .slice(0, 19);

                const tier = getTier(yieldPct);
                const isSelected = lotNumber === selectedLotNumber;
                const lineName = getLineName(machineId);

                return (
                  <tr
                    key={`${lotNumber}-${machineId}-${folderType}-${idx}`}
                    onClick={() => onSelectLot(lotNumber)}
                    className={`cursor-pointer transition-colors ${isSelected ? "bg-emerald-50/70" : "hover:bg-slate-50"
                      }`}
                  >
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-900 font-semibold">
                      {lotNumber}
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-1.5">
                        <span className="text-sm font-semibold text-slate-900">{machineId}</span>
                        <span className="px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 text-[11px] font-semibold">
                          {lineName}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-semibold ${folderType === "LotRec-1stScan"
                            ? "bg-amber-50 text-amber-800 border border-amber-200"
                            : "bg-indigo-50 text-indigo-800 border border-indigo-200"
                          }`}
                      >
                        {folderType}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 text-xs font-medium text-slate-700">{model}</td>
                    <td className="px-4 py-2.5 text-sm text-slate-900 text-right tabular-nums">
                      {total.toLocaleString("en-US")}
                    </td>
                    <td className="px-4 py-2.5 text-sm text-emerald-700 font-semibold text-right tabular-nums">
                      {pass.toLocaleString("en-US")}
                    </td>
                    <td className="px-4 py-2.5 text-sm text-red-700 font-semibold text-right tabular-nums">
                      {fail.toLocaleString("en-US")}
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <div className="flex-1 h-2 rounded-full bg-slate-200 overflow-hidden">
                          <div
                            className={`h-full ${tier.bar} rounded-full`}
                            style={{ width: `${Math.min(100, yieldPct)}%` }}
                          />
                        </div>
                        <span
                          className={`text-xs font-bold ${tier.text} tabular-nums w-14 text-right`}
                        >
                          {yieldPct.toFixed(2)}%
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold ${tier.badge}`}
                      >
                        {tier.label}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-slate-500 text-right tabular-nums">
                      {updatedAt}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Footer Chi tiết Lot & Chi tiết từng lỗi */}
      {children}
    </section>
  );
};
