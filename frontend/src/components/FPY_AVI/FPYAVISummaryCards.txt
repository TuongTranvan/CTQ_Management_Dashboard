import React from "react";

interface FPYAVISummaryCardsProps {
  data: any;
  fallbackMachineCount?: number;
  fallbackAlertLotsCount?: number;
  loading?: boolean;
}

export const FPYAVISummaryCards: React.FC<FPYAVISummaryCardsProps> = ({
  data,
  fallbackMachineCount = 0,
  fallbackAlertLotsCount = 0,
  loading = false,
}) => {
  const src = data ?? {};

  // Backend trả về: total_lots, total_machines, total_units, total_reject_units, avg_yield
  const totalInspected = Number(src.total_units ?? 0);
  const totalReject = Number(src.total_reject_units ?? 0);
  const totalPass = Math.max(0, totalInspected - totalReject);

  const avgYield =
    src.avg_yield !== undefined && src.avg_yield !== null
      ? Number(src.avg_yield)
      : totalInspected > 0
      ? (totalPass / totalInspected) * 100
      : 0;

  const lotCount = Number(src.total_lots ?? 0);
  const machineCount = Number(src.total_machines ?? fallbackMachineCount);
  const alertLotsCount = Number(src.alert_lots ?? fallbackAlertLotsCount);

  const isTargetMet = avgYield >= 80.0;

  return (
    <section
      aria-label="Chỉ số tổng quan Yield"
      className={`grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 items-stretch transition-opacity ${
        loading ? "opacity-60" : "opacity-100"
      }`}
    >
      <article className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between gap-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-500">Yield trung bình</span>
          <span
            className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${
              isTargetMet ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"
            }`}
          >
            {isTargetMet ? "Đạt mục tiêu" : "Dưới mục tiêu"}
          </span>
        </div>
        <div className="flex items-baseline gap-2">
          <span
            className={`text-3xl font-bold tabular-nums ${
              isTargetMet ? "text-emerald-700" : "text-amber-700"
            }`}
          >
            {avgYield.toFixed(2)}%
          </span>
          <span className="text-xs text-slate-500 tabular-nums">Ngưỡng: 80.0%</span>
        </div>
      </article>

      <article className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between gap-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-500">Tổng sản lượng Pass</span>
          <i className="fas fa-check-circle text-emerald-700 text-sm" aria-hidden="true" />
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-3xl font-bold text-slate-900 tabular-nums">
            {totalPass.toLocaleString("en-US")}
          </span>
          <span className="text-xs text-slate-500 tabular-nums">
            / {totalInspected.toLocaleString("en-US")} units
          </span>
        </div>
      </article>

      <article className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between gap-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-500">Số Lot theo dõi</span>
          <i className="fas fa-box text-indigo-600 text-sm" aria-hidden="true" />
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-3xl font-bold text-slate-900 tabular-nums">
            {lotCount.toLocaleString("en-US")}
          </span>
          <span className="text-xs text-slate-500 tabular-nums">
            {machineCount > 0 ? `trên ${machineCount} máy AVI` : "Lot sản xuất"}
          </span>
        </div>
      </article>

      <article className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between gap-2">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-semibold text-slate-500">Lot cảnh báo / Lỗi</span>
          <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[11px] font-semibold">
            Cần kiểm tra
          </span>
        </div>
        <div className="flex items-baseline gap-2">
          <span className="text-3xl font-bold text-amber-700 tabular-nums">
            {alertLotsCount.toLocaleString("en-US")}
          </span>
          <span className="text-xs text-slate-500 tabular-nums">Yield dưới 80.0%</span>
        </div>
      </article>
    </section>
  );
};
