import React from "react";
import type { PeriodType } from "../../api/data_storage/FPY_AVI_api";

export interface FPYAVIFilterState {
  period: PeriodType;
  startDate: string; // YYYY-MM-DD (dùng cho daily và custom)
  endDate: string;   // YYYY-MM-DD (dùng cho custom)
  week: string;      // YYYY-Www (dùng cho weekly)
  month: string;     // YYYY-MM (dùng cho monthly)
  machineId: string;
}

interface FPYAVIFiltersProps {
  filters: FPYAVIFilterState;
  machines: string[]; // Danh sách mã máy lấy từ API
  loading: boolean;
  isSidebarOpen: boolean;
  onToggleSidebar: () => void;
  onChange: (next: Partial<FPYAVIFilterState>) => void;
  onRefresh: () => void;
}

export const FPYAVIFilters: React.FC<FPYAVIFiltersProps> = ({
  filters,
  machines,
  loading,
  isSidebarOpen,
  onToggleSidebar,
  onChange,
  onRefresh,
}) => {
  return (
    <header className="bg-white border-b border-slate-200 px-6 py-4 flex flex-wrap items-center justify-between gap-4 sticky top-0 z-20">
      {/* Nút đóng/mở Sidebar + Tiêu đề */}
      <div className="flex items-center gap-3.5">
        <button
          type="button"
          onClick={onToggleSidebar}
          title={isSidebarOpen ? "Ẩn menu" : "Mở menu"}
          className="w-10 h-10 rounded-xl bg-white border border-slate-200/80 shadow-sm flex items-center justify-center text-[#1b2559] hover:text-[#4318ff] hover:border-[#4318ff]/30 transition-all cursor-pointer flex-shrink-0"
        >
          <i
            className={`fa-solid ${
              isSidebarOpen ? "fa-indent" : "fa-bars"
            } text-sm`}
          />
        </button>

        <div className="w-10 h-10 rounded-md bg-emerald-700 flex items-center justify-center text-white shrink-0">
          <i className="fas fa-chart-bar text-lg" aria-hidden="true" />
        </div>
        <div className="flex flex-col">
          <h1 className="text-lg font-bold text-slate-900 tracking-tight">
            THEO DÕI YIELD THEO LOT &amp; MÁY
          </h1>
          <p className="text-xs text-slate-500">
            Giám sát tỷ lệ Pass / Fail theo từng Lot sản xuất trên dây chuyền AVI
          </p>
        </div>
      </div>

      {/* Bộ lọc thời gian & Máy */}
      <div className="flex flex-wrap items-center gap-2">
        {/* 1. Chọn loại thời gian */}
        <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5">
          <i className="far fa-clock text-slate-500 text-xs" aria-hidden="true" />
          <select
            value={filters.period}
            onChange={(e) => onChange({ period: e.target.value as PeriodType })}
            aria-label="Loại thời gian"
            className="bg-transparent border-0 p-0 pr-4 text-xs font-semibold text-slate-800 focus:ring-0"
          >
            <option value="daily">Theo Ngày (Hôm nay)</option>
            <option value="custom">Khoảng Ngày</option>
            <option value="weekly">Theo Tuần</option>
            <option value="monthly">Theo Tháng</option>
          </select>
        </label>

        {/* 2. Ô nhập giá trị thời gian tương ứng */}
        {filters.period === "daily" && (
          <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5">
            <span className="text-[11px] font-semibold text-slate-500">Ngày:</span>
            <input
              type="date"
              value={filters.startDate}
              onChange={(e) =>
                onChange({ startDate: e.target.value, endDate: e.target.value })
              }
              className="bg-transparent border-0 p-0 text-xs font-semibold text-slate-800 focus:ring-0"
            />
          </label>
        )}

        {filters.period === "custom" && (
          <div className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5">
            <span className="text-[11px] font-semibold text-slate-500">Từ:</span>
            <input
              type="date"
              value={filters.startDate}
              max={filters.endDate}
              onChange={(e) => onChange({ startDate: e.target.value })}
              className="bg-transparent border-0 p-0 text-xs font-semibold text-slate-800 focus:ring-0"
            />
            <span className="text-slate-400">→</span>
            <span className="text-[11px] font-semibold text-slate-500">Đến:</span>
            <input
              type="date"
              value={filters.endDate}
              min={filters.startDate}
              onChange={(e) => onChange({ endDate: e.target.value })}
              className="bg-transparent border-0 p-0 text-xs font-semibold text-slate-800 focus:ring-0"
            />
          </div>
        )}

        {filters.period === "weekly" && (
          <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5">
            <span className="text-[11px] font-semibold text-slate-500">Tuần:</span>
            <input
              type="week"
              value={filters.week}
              onChange={(e) => onChange({ week: e.target.value })}
              className="bg-transparent border-0 p-0 text-xs font-semibold text-slate-800 focus:ring-0"
            />
          </label>
        )}

        {filters.period === "monthly" && (
          <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5">
            <span className="text-[11px] font-semibold text-slate-500">Tháng:</span>
            <input
              type="month"
              value={filters.month}
              onChange={(e) => onChange({ month: e.target.value })}
              className="bg-transparent border-0 p-0 text-xs font-semibold text-slate-800 focus:ring-0"
            />
          </label>
        )}

        {/* 3. Chọn Máy AVI (Dữ liệu động từ API) */}
        <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded px-2.5 py-1.5">
          <i className="fas fa-microchip text-slate-500 text-xs" aria-hidden="true" />
          <select
            value={filters.machineId}
            onChange={(e) => onChange({ machineId: e.target.value })}
            aria-label="Chọn máy AVI"
            className="bg-transparent border-0 p-0 pr-4 text-xs font-semibold text-slate-800 focus:ring-0"
          >
            <option value="all">Tất cả máy AVI ({machines.length})</option>
            {machines.map((mId) => (
              <option key={mId} value={mId}>
                {mId}
              </option>
            ))}
          </select>
        </label>

        {/* 4. Nút đồng bộ / làm mới */}
        <button
          type="button"
          disabled={loading}
          onClick={onRefresh}
          className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 disabled:opacity-50 transition-colors"
        >
          <i
            className={`fas fa-sync-alt text-xs ${loading ? "fa-spin" : ""}`}
            aria-hidden="true"
          />
          <span>{loading ? "Đang đồng bộ..." : "Làm mới dữ liệu"}</span>
        </button>
      </div>
    </header>
  );
};
