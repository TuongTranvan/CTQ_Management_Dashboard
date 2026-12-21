import React from "react";

interface FPYAVILotDetailProps {
  detail: any;
}

export const FPYAVILotDetail: React.FC<FPYAVILotDetailProps> = ({ detail }) => {
  if (!detail) return null;

  const lotNumber = detail.lot_number || "—";
  const sources: any[] = Array.isArray(detail.sources)
    ? detail.sources
    : detail.file_name || detail.passes
    ? [detail]
    : [];

  if (sources.length === 0) return null;

  return (
    <div className="px-6 py-5 bg-slate-50/90 border-t-2 border-emerald-700/20 flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <i className="fas fa-microscope text-emerald-700 text-base" aria-hidden="true" />
          <h3 className="text-base font-bold text-slate-900">
            Phân tích chi tiết Lot <span className="font-mono text-emerald-800">{lotNumber}</span>
          </h3>
        </div>
        <span className="text-xs text-slate-500">
          Tìm thấy dữ liệu từ <strong>{sources.length}</strong> nguồn file log
        </span>
      </div>

      {sources.map((src, sIdx) => {
        const passes = Array.isArray(src.passes) ? src.passes : [];
        const rejectSummary: Record<string, number | string> = src.reject_summary || {};
        const rejectBreakdown: Record<string, Record<string, number>> =
          src.reject_breakdown || {};

        const summaryEntries = Object.entries(rejectSummary);
        const breakdownCategories = Object.entries(rejectBreakdown);

        return (
          <div
            key={`${src.file_name}-${src.folder_type}-${sIdx}`}
            className="bg-white border border-slate-200 rounded-lg p-5 flex flex-col gap-5 shadow-2xs"
          >
            {/* 1. Header Metadata của Source */}
            <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-100">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`px-2.5 py-1 rounded text-xs font-bold ${
                    src.folder_type === "LotRec-1stScan"
                      ? "bg-amber-100 text-amber-900"
                      : "bg-indigo-100 text-indigo-900"
                  }`}
                >
                  {src.folder_type || "LotRec"}
                </span>
                <span className="text-sm font-bold text-slate-900">
                  Máy: {src.machine_id || "—"}
                </span>
                <span className="text-xs font-mono text-slate-500">
                  ({src.file_name || "—"})
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 tabular-nums">
                <span>
                  Lot Qty:{" "}
                  <strong className="text-slate-900">
                    {Number(src.lot_quantity ?? 0).toLocaleString("en-US")}
                  </strong>
                </span>
                <span>
                  Total Units:{" "}
                  <strong className="text-slate-900">
                    {Number(src.total_units ?? 0).toLocaleString("en-US")}
                  </strong>
                </span>
                <span>
                  Good:{" "}
                  <strong className="text-emerald-700">
                    {Number(src.total_good_units ?? 0).toLocaleString("en-US")}
                  </strong>
                </span>
                <span>
                  Reject:{" "}
                  <strong className="text-red-700">
                    {Number(src.total_reject_units ?? 0).toLocaleString("en-US")}
                  </strong>
                </span>
                <span>
                  Yield:{" "}
                  <strong
                    className={
                      Number(src.machine_yield ?? 0) >= 80
                        ? "text-emerald-700"
                        : "text-red-700"
                    }
                  >
                    {Number(src.machine_yield ?? 0).toFixed(2)}%
                  </strong>
                </span>
              </div>
            </div>

            {/* Thông tin phụ: Jobspec, Handler Pkg, Output Type, Time */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs bg-slate-50 p-3 rounded border border-slate-200/70">
              <div>
                <span className="text-slate-400 block">JobSpec / Device</span>
                <span className="font-semibold text-slate-800 break-all">
                  {src.jobspec || "—"}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Handler Pkg</span>
                <span className="font-semibold text-slate-800 break-all">
                  {src.handler_pkg || "—"}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Output Type / Rescan</span>
                <span className="font-semibold text-slate-800">
                  {src.output_type || "—"} · {src.rescan_cycle ?? 0} cycle
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Lot Time / Run Time</span>
                <span className="font-semibold text-slate-800 tabular-nums">
                  {src.lot_time ?? 0} phút / {src.run_time ?? 0} phút
                </span>
              </div>
            </div>

            {/* 2. Kết quả từng lần quét (Passes) */}
            {passes.length > 0 && (
              <div className="flex flex-col gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Kết quả từng lần quét (Pass / Rescan)
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  {passes.map((p: any, idx: number) => {
                    const total = Number(p.pass_total_units ?? 0);
                    const reject = Number(p.pass_reject_units ?? 0);
                    const pass = Math.max(0, total - reject);
                    const yieldPct = Number(p.pass_yield ?? 0);

                    return (
                      <div
                        key={idx}
                        className="px-3 py-1.5 rounded bg-slate-50 border border-slate-300 font-mono text-xs text-slate-800 tabular-nums"
                      >
                        <strong className="text-slate-900">
                          {p.pass_name || `Pass ${idx + 1}`}:
                        </strong>{" "}
                        {total > 0 ? (
                          <>
                            Pass{" "}
                            <span className="text-emerald-700 font-semibold">
                              {pass.toLocaleString("en-US")}
                            </span>{" "}
                            | NG{" "}
                            <span className="text-red-700 font-semibold">
                              {reject.toLocaleString("en-US")}
                            </span>{" "}
                            (<strong>{yieldPct.toFixed(2)}%</strong>)
                          </>
                        ) : (
                          <span className="text-slate-500">Xem tổng hợp bên trên</span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* 3. Tổng hợp Reject Summary */}
            {summaryEntries.length > 0 && (
              <div className="flex flex-col gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Tổng hợp nhóm lỗi (Reject Summary)
                </span>
                <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-2">
                  {summaryEntries.map(([key, val]) => {
                    const numVal = Number(val);
                    const hasError = !Number.isNaN(numVal) && numVal > 0;
                    return (
                      <div
                        key={key}
                        className={`px-2.5 py-2 rounded border text-xs flex items-center justify-between gap-2 ${
                          hasError
                            ? "bg-red-50/70 border-red-200 text-red-950"
                            : "bg-slate-50 border-slate-200 text-slate-600"
                        }`}
                      >
                        <span className="truncate font-medium" title={key}>
                          {key}
                        </span>
                        <span
                          className={`font-mono font-bold tabular-nums ${
                            hasError ? "text-red-700" : "text-slate-500"
                          }`}
                        >
                          {val}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* 4. Chi tiết từng lỗi & số lượng (Reject Break Down) */}
            <div className="flex flex-col gap-2.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-red-700 flex items-center gap-1.5">
                  <i className="fas fa-bug" aria-hidden="true" />
                  <span>Chi tiết từng lỗi &amp; số lượng (Reject Break Down)</span>
                </span>
              </div>

              {breakdownCategories.length === 0 ? (
                <p className="text-xs text-slate-500 italic">
                  Không có dữ liệu chi tiết lỗi (Reject Break Down) trong file này.
                </p>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 items-start">
                  {breakdownCategories.map(([category, defectsObj]) => {
                    const defectEntries = Object.entries(defectsObj || {}).sort(
                      (a, b) => Number(b[1]) - Number(a[1])
                    );
                    const categoryTotal = defectEntries.reduce(
                      (sum, [, cnt]) => sum + Number(cnt || 0),
                      0
                    );

                    return (
                      <div
                        key={category}
                        className="border border-slate-200 rounded-md overflow-hidden bg-slate-50/40"
                      >
                        <div className="px-3 py-2 bg-slate-100 border-b border-slate-200 flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-slate-800">
                            {category}
                          </span>
                          <span className="px-1.5 py-0.5 rounded bg-red-100 text-red-800 font-mono text-[11px] font-bold tabular-nums">
                            {categoryTotal.toLocaleString("en-US")} NG
                          </span>
                        </div>

                        <ul className="divide-y divide-slate-100 max-h-60 overflow-y-auto">
                          {defectEntries.map(([defectName, count]) => (
                            <li
                              key={defectName}
                              className="px-3 py-1.5 text-xs flex items-center justify-between gap-2 hover:bg-slate-50"
                            >
                              <span
                                className="text-slate-700 truncate"
                                title={defectName}
                              >
                                {defectName}
                              </span>
                              <span className="font-mono font-semibold text-red-700 tabular-nums shrink-0">
                                {Number(count).toLocaleString("en-US")}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
};
