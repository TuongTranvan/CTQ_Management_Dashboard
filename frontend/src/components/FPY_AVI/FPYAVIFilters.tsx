import React from "react";
import type { FolderType, PeriodType } from "../../api/data_storage/FPY_AVI_api";

export type ProductLineType = "all" | "siplet" | "monaco";

export const PRODUCT_LINE_MACHINES: Record<Exclude<ProductLineType, "all">, string[]> = {
  siplet: ["AVI-S01", "AVI-S02", "AVI-S03", "AVI-S04", "AVI-S05"],
  monaco: ["AVI-A01", "AVI-A04", "AVI-A06"],
};

export interface FPYAVIFilterState {
  period: PeriodType;
  startDate: string;
  endDate: string;
  week: string;
  month: string;
  productLine: ProductLineType;
  device: string; // "all" hoặc tên jobspec / handler_pkg
  folderType: "all" | FolderType;
  machineId: string;
}

interface FPYAVIFiltersProps {
  filters: FPYAVIFilterState;
  machines: string[];
  devices: string[];
  loading: boolean;
  isSidebarOpen: boolean;
  onToggleSidebar: () => void;
  onChange: (next: Partial<FPYAVIFilterState>) => void;
  onRefresh: () => void;
}

export const FPYAVIFilters: React.FC<FPYAVIFiltersProps> = ({
  filters,
  machines,
  devices,
  loading,
  isSidebarOpen,
  onToggleSidebar,
  onChange,
  onRefresh,
}) => {
  const handleProductLineChange = (line: ProductLineType) => {
    onChange({
      productLine: line,
      machineId: "all",
      device: "all",
    });
  };

  return (
    <header className="bg-white border-b border-slate-200 px-6 py-4 flex flex-col gap-3 sticky top-0 z-20">
      {/* Hàng 1: Tiêu đề + Tab chọn dòng sản phẩm (All / Siplet / Monaco) + Nút Sync */}
      <div className="flex flex-wrap items-center justify-between gap-4">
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
              Giám sát tỷ lệ Pass / Fail theo dòng sản phẩm Siplet, Monaco &amp; từng Device
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Chọn dòng sản phẩm: Tất cả / Siplet / Monaco */}
          <div
            role="tablist"
            aria-label="Chọn dòng sản phẩm"
            className="inline-flex items-center gap-1 p-1 rounded-lg bg-slate-100 border border-slate-200"
          >
            {[
              { key: "all" as const, label: "Tất cả dòng" },
              { key: "siplet" as const, label: "Siplet (S01–S05)" },
              { key: "monaco" as const, label: "Monaco (A01, A04, A06)" },
            ].map((tab) => {
              const active = filters.productLine === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => handleProductLineChange(tab.key)}
                  className={`px-3 py-1.5 rounded-md text-xs font-bold transition-all cursor-pointer ${
                    active
                      ? "bg-emerald-700 text-white shadow-xs"
                      : "text-slate-600 hover:text-slate-900 hover:bg-white/60"
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={onRefresh}
            className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-md bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 disabled:opacity-50 transition-colors cursor-pointer"
          >
            <i
              className={`fas fa-sync-alt text-xs ${loading ? "fa-spin" : ""}`}
              aria-hidden="true"
            />
            <span>{loading ? "Đang đồng bộ..." : "Làm mới dữ liệu"}</span>
          </button>
        </div>
      </div>

      {/* Hàng 2: Bộ lọc chi tiết (Thời gian + Nguồn thư mục + Máy + Device) */}
      <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
        {/* 1. Loại thời gian */}
        <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded pl-2.5 pr-1 py-1.5">
          <i className="far fa-clock text-slate-500 text-xs" aria-hidden="true" />
          <select
            value={filters.period}
            onChange={(e) => onChange({ period: e.target.value as PeriodType })}
            aria-label="Loại thời gian"
            className="bg-transparent border-0 p-0 pr-7 text-xs font-semibold text-slate-800 focus:ring-0"
          >
            <option value="daily">Theo Ngày</option>
            <option value="custom">Khoảng Ngày</option>
            <option value="weekly">Theo Tuần</option>
            <option value="monthly">Theo Tháng</option>
          </select>
        </label>

        {/* 2. Giá trị thời gian */}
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

        {/* 3. Lọc theo nguồn dữ liệu (LotRec / LotRec-1stScan) */}
        <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded pl-2.5 pr-1 py-1.5">
          <i className="fas fa-folder-open text-slate-500 text-xs" aria-hidden="true" />
          <select
            value={filters.folderType}
            onChange={(e) =>
              onChange({ folderType: e.target.value as "all" | FolderType })
            }
            aria-label="Nguồn thư mục"
            className="bg-transparent border-0 p-0 pr-7 text-xs font-semibold text-slate-800 focus:ring-0"
          >
            <option value="all">Tất cả nguồn (LotRec &amp; 1stScan)</option>
            <option value="LotRec">LotRec (Final / Rescan)</option>
            <option value="LotRec-1stScan">LotRec-1stScan (1st Pass)</option>
          </select>
        </label>

        {/* 4. Chọn Máy AVI theo nhóm đã chọn */}
        <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded pl-2.5 pr-1 py-1.5">
          <i className="fas fa-microchip text-slate-500 text-xs" aria-hidden="true" />
          <select
            value={filters.machineId}
            onChange={(e) => onChange({ machineId: e.target.value })}
            aria-label="Chọn máy AVI"
            className="bg-transparent border-0 p-0 pr-7 text-xs font-semibold text-slate-800 focus:ring-0"
          >
            <option value="all">
              {filters.productLine === "siplet"
                ? `Tất cả máy Siplet (${machines.length})`
                : filters.productLine === "monaco"
                ? `Tất cả máy Monaco (${machines.length})`
                : `Tất cả máy AVI (${machines.length})`}
            </option>
            {machines.map((mId) => (
              <option key={mId} value={mId}>
                {mId}
              </option>
            ))}
          </select>
        </label>

        {/* 5. Chọn Device / Sản phẩm con (JobSpec / Handler Pkg) bên trong Siplet hoặc Monaco */}
        <label className="flex items-center gap-1.5 bg-slate-50 border border-slate-300 rounded pl-2.5 pr-1 py-1.5">
          <i className="fas fa-tag text-slate-500 text-xs" aria-hidden="true" />
          <select
            value={filters.device}
            onChange={(e) => onChange({ device: e.target.value })}
            aria-label="Chọn Device / Sản phẩm"
            className="bg-transparent border-0 p-0 pr-7 text-xs font-semibold text-slate-800 focus:ring-0 max-w-[260px]"
          >
            <option value="all">Tất cả Device ({devices.length})</option>
            {devices.map((dev) => (
              <option key={dev} value={dev}>
                {dev}
              </option>
            ))}
          </select>
        </label>
      </div>
    </header>
  );
};
