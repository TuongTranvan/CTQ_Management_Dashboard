import { useEffect, useState, useMemo } from "react";
import { useOutletContext } from "react-router-dom";
import {
  fetchSPIFilters,
  fetchSPISummaryTrend,
  fetchSPIPareto,
  fetchSPIParetoDrilldown,
  fetchSPIDefectDetails,
  type SPISummary,
  type SPIDailyTrend,
  type SPILinePerf,
  type SPIUnitDefect,
  type SPICompDefect,
  type SPIParetoMachineItem,
  type SPIParetoLotItem,
  type SPIDefectDetailItem,
} from "../api/spi/spiApi";

interface LayoutContext {
  isSidebarOpen: boolean;
  toggleSidebar: () => void;
}

type TabType = "overview" | "analysis" | "defects";

interface ParetoItem {
  label: string;
  subLabel?: string;
  value: number;
  pct: number;
  cum_pct: number;
}

function ParetoChart({
  title,
  subtitle,
  items,
  barColor,
  loading,
  onBarClick,
}: {
  title: string;
  subtitle: string;
  items: ParetoItem[];
  barColor: string;
  loading: boolean;
  onBarClick: (item: ParetoItem) => void;
}) {
  if (loading && !items.length) {
    return (
      <div className="bg-white rounded-2xl p-6 shadow-xs border border-slate-200/90">
        <h3 className="text-base font-bold text-slate-900">{title}</h3>
        <p className="text-xs text-slate-500 mb-4">{subtitle}</p>
        <div className="h-[260px] flex items-center justify-center text-slate-400 text-sm">
          Đang tải biểu đồ Pareto...
        </div>
      </div>
    );
  }

  if (!items.length) {
    return (
      <div className="bg-white rounded-2xl p-6 shadow-xs border border-slate-200/90">
        <h3 className="text-base font-bold text-slate-900">{title}</h3>
        <p className="text-xs text-slate-500 mb-4">{subtitle}</p>
        <div className="h-[260px] flex items-center justify-center text-slate-400 text-sm">
          Chưa có dữ liệu lỗi trong khoảng thời gian này
        </div>
      </div>
    );
  }

  const width = 620;
  const height = 270;
  const padLeft = 46;
  const padRight = 46;
  const padTop = 26;
  const padBottom = 64;

  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const maxVal = Math.max(1, ...items.map((i) => i.value));

  const slotW = plotW / items.length;
  const barW = Math.min(34, slotW * 0.58);

  const points = items.map((item, idx) => {
    const cx = padLeft + slotW * idx + slotW / 2;
    const barH = (item.value / maxVal) * plotH;
    const barY = padTop + plotH - barH;
    const lineY = padTop + plotH - (item.cum_pct / 100) * plotH;
    return { ...item, cx, barY, barH, lineY };
  });

  const polyPoints = points.map((p) => `${p.cx},${p.lineY}`).join(" ");

  return (
    <div className="bg-white rounded-2xl p-6 shadow-xs border border-slate-200/90">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <h3 className="text-base font-bold text-slate-900">{title}</h3>
          <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
        <div className="flex items-center gap-3 text-[11px] font-bold">
          <span className="flex items-center gap-1.5 text-slate-600">
            <span
              className="w-2.5 h-2.5 rounded-xs inline-block"
              style={{ backgroundColor: barColor }}
            />
            Số lượng lỗi
          </span>
          <span className="flex items-center gap-1.5 text-amber-600">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" />
            Tích lũy (%)
          </span>
        </div>
      </div>

      <div className="w-full overflow-x-auto">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-[275px]">
          {[0, 0.25, 0.5, 0.75, 1].map((ratio, idx) => {
            const y = padTop + ratio * plotH;
            const leftVal = Math.round(maxVal * (1 - ratio));
            const rightVal = Math.round(100 * (1 - ratio));
            return (
              <g key={idx}>
                <line
                  x1={padLeft}
                  y1={y}
                  x2={width - padRight}
                  y2={y}
                  stroke="#e2e8f0"
                  strokeDasharray="3 3"
                />
                <text
                  x={padLeft - 6}
                  y={y + 3}
                  textAnchor="end"
                  className="fill-slate-400 text-[9px] font-mono"
                >
                  {leftVal.toLocaleString()}
                </text>
                <text
                  x={width - padRight + 6}
                  y={y + 3}
                  textAnchor="start"
                  className="fill-amber-600 text-[9px] font-mono"
                >
                  {rightVal}%
                </text>
              </g>
            );
          })}

          <line
            x1={padLeft}
            y1={padTop + plotH * 0.2}
            x2={width - padRight}
            y2={padTop + plotH * 0.2}
            stroke="#f59e0b"
            strokeWidth="1"
            strokeDasharray="5 4"
            opacity="0.6"
          />

          {points.map((p) => (
            <g
              key={p.label}
              onClick={() => onBarClick(p)}
              className="cursor-pointer group"
            >
              <rect
                x={p.cx - barW / 2}
                y={p.barY}
                width={barW}
                height={Math.max(2, p.barH)}
                rx={4}
                fill={barColor}
                className="opacity-85 group-hover:opacity-100 transition-opacity"
              />
              <text
                x={p.cx}
                y={p.barY - 5}
                textAnchor="middle"
                className="fill-slate-700 text-[9px] font-bold font-mono"
              >
                {p.value.toLocaleString()}
              </text>
              <text
                x={p.cx}
                y={padTop + plotH + 14}
                textAnchor="end"
                transform={`rotate(-28, ${p.cx}, ${padTop + plotH + 14})`}
                className="fill-slate-700 text-[10px] font-semibold group-hover:fill-indigo-600"
              >
                {p.label.length > 14 ? `${p.label.slice(0, 14)}…` : p.label}
              </text>
            </g>
          ))}

          {points.length > 1 && (
            <polyline
              fill="none"
              stroke="#f59e0b"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              points={polyPoints}
            />
          )}

          {points.map((p) => (
            <g
              key={`pt-${p.label}`}
              onClick={() => onBarClick(p)}
              className="cursor-pointer"
            >
              <circle
                cx={p.cx}
                cy={p.lineY}
                r="3.8"
                fill="#ffffff"
                stroke="#d97706"
                strokeWidth="2"
              />
              <text
                x={p.cx}
                y={p.lineY - 7}
                textAnchor="middle"
                className="fill-amber-700 text-[8.5px] font-bold"
              >
                {Math.round(p.cum_pct)}%
              </text>
            </g>
          ))}
        </svg>
      </div>
    </div>
  );
}

const DEVICE_LABELS: Record<string, string> = {
  A: "Monaco2",
  S: "Siplet",
};

function formatDeviceName(code?: string): string {
  if (!code) return "ALL";
  const upper = code.trim().toUpperCase();
  return DEVICE_LABELS[upper] || code;
}

export default function SPIDashboardPage() {
  const { isSidebarOpen, toggleSidebar } = useOutletContext<LayoutContext>();

  const [machines, setMachines] = useState<string[]>([]);
  const [models, setModels] = useState<string[]>([]);
  const [lanes, setLanes] = useState<string[]>([]);

  const [startDate, setStartDate] = useState<string>("");
  const [endDate, setEndDate] = useState<string>("");
  const [selectedModel, setSelectedModel] = useState<string>("");
  const [selectedMachine, setSelectedMachine] = useState<string>("ALL");
  const [selectedLane, setSelectedLane] = useState<string>("ALL");
  const [lotFilterInput, setLotFilterInput] = useState<string>("");
  const [appliedLotFilter, setAppliedLotFilter] = useState<string>("");

  // State hover cho biểu đồ xu hướng ngày
  const [hoveredPointIdx, setHoveredPointIdx] = useState<number | null>(null);

  // Filter riêng cho Tab 3 (Chi tiết tọa độ Pad)
  const [selectedDefectType, setSelectedDefectType] = useState<string>("ALL");
  const [selectedCompFilter, setSelectedCompFilter] = useState<string>("");
  const [searchKeyword, setSearchKeyword] = useState<string>("");

  const [activeTab, setActiveTab] = useState<TabType>("overview");
  const [page, setPage] = useState<number>(1);
  const pageSize = 50;

  const [loadingSummary, setLoadingSummary] = useState<boolean>(true);
  const [loadingPareto, setLoadingPareto] = useState<boolean>(true);
  const [loadingDetails, setLoadingDetails] = useState<boolean>(false);

  const [summary, setSummary] = useState<SPISummary | null>(null);
  const [dailyTrend, setDailyTrend] = useState<SPIDailyTrend[]>([]);
  const [linePerf, setLinePerf] = useState<SPILinePerf[]>([]);
  const [unitDefects, setUnitDefects] = useState<SPIUnitDefect[]>([]);
  const [compDefects, setCompDefects] = useState<SPICompDefect[]>([]);

  const [defectRows, setDefectRows] = useState<SPIDefectDetailItem[]>([]);
  const [totalDefects, setTotalDefects] = useState<number>(0);

  // Drill-down Modal
  const [drillModalOpen, setDrillModalOpen] = useState<boolean>(false);
  const [drillKind, setDrillKind] = useState<"defect" | "component">("defect");
  const [drillTarget, setDrillTarget] = useState<string>("");
  const [drillTitle, setDrillTitle] = useState<string>("");
  const [drillLoading, setDrillLoading] = useState<boolean>(false);
  const [drillByMachine, setDrillByMachine] = useState<SPIParetoMachineItem[]>([]);
  const [drillByLot, setDrillByLot] = useState<SPIParetoLotItem[]>([]);

  // Modal chi tiết tọa độ 1 Pad ở Tab 3
  const [selectedPadModal, setSelectedPadModal] =
    useState<SPIDefectDetailItem | null>(null);

  useEffect(() => {
    fetchSPIFilters()
      .then((res) => {
        const modelList = res.models || [];
        setMachines(res.machines || []);
        setModels(modelList);
        setLanes(res.lanes || []);

        // Tự động chọn Device đầu tiên để bắt buộc lọc theo Device trước
        if (modelList.length > 0) {
          setSelectedModel(modelList[0]);
        }

        if (res.max_date) {
          setEndDate(res.max_date);
          const dMax = new Date(res.max_date);
          dMax.setDate(dMax.getDate() - 6);
          const defaultStart = dMax.toISOString().slice(0, 10);
          setStartDate(
            res.min_date && defaultStart < res.min_date
              ? res.min_date
              : defaultStart
          );
        }
      })
      .catch(console.error);
  }, []);

  // Danh sách máy thực tế chạy Device đang chọn (lấy từ linePerf trả về theo Device)
  // Lọc danh sách máy thuộc Device đang chọn từ danh sách tổng (không bị mất máy khi chọn 1 máy)
  const availableMachines = useMemo(() => {
    if (!selectedModel) return machines;
    const targetCode = selectedModel.trim().toUpperCase();
    return machines
      .filter((m) => {
        const parts = m.toUpperCase().split("-");
        return parts.length > 1 && parts[1].startsWith(targetCode);
      })
      .sort();
  }, [machines, selectedModel]);


  // API 1: Tải KPI + Xu hướng ngày + Hiệu suất Line (chỉ chạy khi đã có ngày và đã chọn Device)
  useEffect(() => {
    if (!startDate || !endDate || !selectedModel) return;
    let cancelled = false;
    setLoadingSummary(true);

    fetchSPISummaryTrend({
      start_date: startDate,
      end_date: endDate,
      line: "ALL",
      machine: selectedMachine,
      model: selectedModel,
      lane: selectedLane,
      lot: appliedLotFilter || undefined,
    })
      .then((res) => {
        if (cancelled) return;
        setSummary(res.summary);
        setDailyTrend(res.daily_trend);
        setLinePerf(res.line_performance);
      })
      .catch(console.error)
      .finally(() => {
        if (!cancelled) setLoadingSummary(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    startDate,
    endDate,
    selectedModel,
    selectedMachine,
    selectedLane,
    appliedLotFilter,
  ]);

  // API 2: Tải song song 2 biểu đồ Pareto
  useEffect(() => {
    if (!startDate || !endDate || !selectedModel) return;
    let cancelled = false;
    setLoadingPareto(true);

    fetchSPIPareto({
      start_date: startDate,
      end_date: endDate,
      line: "ALL",
      machine: selectedMachine,
      model: selectedModel,
      lane: selectedLane,
      lot: appliedLotFilter || undefined,
    })
      .then((res) => {
        if (cancelled) return;
        setUnitDefects(res.unit_defects);
        setCompDefects(res.comp_defects);
      })
      .catch(console.error)
      .finally(() => {
        if (!cancelled) setLoadingPareto(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    startDate,
    endDate,
    selectedModel,
    selectedMachine,
    selectedLane,
    appliedLotFilter,
  ]);

  // API 3: Chỉ tải bảng tọa độ Pad khi bấm sang Tab 3
  useEffect(() => {
    if (!startDate || !endDate || !selectedModel || activeTab !== "defects")
      return;
    let cancelled = false;
    setLoadingDetails(true);

    fetchSPIDefectDetails({
      start_date: startDate,
      end_date: endDate,
      line: "ALL",
      machine: selectedMachine,
      model: selectedModel,
      lane: selectedLane,
      lot: appliedLotFilter || undefined,
      defect_type: selectedDefectType,
      comp_id: selectedCompFilter || undefined,
      search: searchKeyword || undefined,
      page,
      page_size: pageSize,
    })
      .then((res) => {
        if (cancelled) return;
        setDefectRows(res.items);
        setTotalDefects(res.total);
      })
      .catch(console.error)
      .finally(() => {
        if (!cancelled) setLoadingDetails(false);
      });

    return () => {
      cancelled = true;
    };
  }, [
    startDate,
    endDate,
    selectedModel,
    selectedMachine,
    selectedLane,
    appliedLotFilter,
    selectedDefectType,
    selectedCompFilter,
    searchKeyword,
    page,
    activeTab,
  ]);

  const handleParetoDrillDown = async (
    kind: "defect" | "component",
    item: ParetoItem
  ) => {
    setDrillKind(kind);
    setDrillTarget(item.label);
    setDrillModalOpen(true);
    setDrillLoading(true);
    setDrillTitle(
      kind === "defect"
        ? `Phân bổ lỗi "${item.label}" (${item.value.toLocaleString()} units — ${item.pct}%)`
        : `Phân bổ linh kiện "${item.label}" (${item.value.toLocaleString()} fails — ${item.pct}%)`
    );
    setDrillByMachine([]);
    setDrillByLot([]);

    try {
      const res = await fetchSPIParetoDrilldown(kind, item.label, {
        start_date: startDate,
        end_date: endDate,
        line: "ALL",
        machine: selectedMachine,
        model: selectedModel,
        lane: selectedLane,
        lot: appliedLotFilter || undefined,
      });
      setDrillByMachine(res.by_machine || []);
      setDrillByLot(res.by_lot || []);
    } catch (e) {
      console.error(e);
    } finally {
      setDrillLoading(false);
    }
  };

  const handleJumpToPadCoordinates = (lotRow: SPIParetoLotItem) => {
    setDrillModalOpen(false);
    setLotFilterInput(lotRow.lot);
    setAppliedLotFilter(lotRow.lot);
    if (drillKind === "defect") {
      setSelectedDefectType(drillTarget);
      setSelectedCompFilter("");
    } else {
      setSelectedDefectType("ALL");
      setSelectedCompFilter(drillTarget);
    }
    setPage(1);
    setActiveTab("defects");
  };

  const resetFilters = () => {
    setSelectedModel(models.length > 0 ? models[0] : "");
    setSelectedMachine("ALL");
    setSelectedLane("ALL");
    setLotFilterInput("");
    setAppliedLotFilter("");
    setSelectedDefectType("ALL");
    setSelectedCompFilter("");
    setSearchKeyword("");
    setPage(1);
  };

  const svgChartData = useMemo(() => {
    if (!dailyTrend.length) {
      return {
        fpyPoints: "",
        pyPoints: "",
        circles: [],
        minY: 90,
        width: 680,
        height: 210,
      };
    }
    const width = 680;
    const height = 210;
    const padX = 42;
    const padY = 24;

    const minVal = Math.min(
      ...dailyTrend.map((d) => Math.min(d.fpy_rate, d.pass_yield_rate)),
      95
    );
    const minY = Math.max(0, Math.floor(minVal - 2));
    const maxY = 100;
    const rangeY = Math.max(1, maxY - minY);

    const stepX =
      dailyTrend.length > 1 ? (width - padX * 2) / (dailyTrend.length - 1) : 0;

    const circles = dailyTrend.map((d, idx) => {
      const x = dailyTrend.length === 1 ? width / 2 : padX + idx * stepX;
      const yFpy =
        height - padY - ((d.fpy_rate - minY) / rangeY) * (height - padY * 2);
      const yPy =
        height -
        padY -
        ((d.pass_yield_rate - minY) / rangeY) * (height - padY * 2);
      return { x, yFpy, yPy, ...d };
    });

    const fpyPoints = circles.map((c) => `${c.x},${c.yFpy}`).join(" ");
    const pyPoints = circles.map((c) => `${c.x},${c.yPy}`).join(" ");
    return { fpyPoints, pyPoints, circles, minY, width, height };
  }, [dailyTrend]);

  const defectParetoItems: ParetoItem[] = useMemo(
    () =>
      unitDefects.map((u) => ({
        label: u.defect_type,
        value: u.fail_units,
        pct: u.pct,
        cum_pct: u.cum_pct,
      })),
    [unitDefects]
  );

  const compParetoItems: ParetoItem[] = useMemo(
    () =>
      compDefects.map((c) => ({
        label: c.comp_id,
        subLabel: c.main_defect,
        value: c.fail_comps,
        pct: c.pct,
        cum_pct: c.cum_pct,
      })),
    [compDefects]
  );

  const totalPages = Math.max(1, Math.ceil(totalDefects / pageSize));
  const hoveredPoint =
    hoveredPointIdx !== null ? svgChartData.circles[hoveredPointIdx] : null;

  return (
    <div className="flex-1 flex flex-col min-w-0 overflow-y-auto bg-[#f1f5f9] text-slate-800">
      {/* HEADER */}
      <header className="bg-white border-b border-slate-200 px-6 lg:px-8 py-4 flex flex-col md:flex-row md:items-center md:justify-between gap-4 sticky top-0 z-20 shadow-xs">
        <div className="flex items-center gap-3.5">
          <button
            type="button"
            onClick={toggleSidebar}
            title={isSidebarOpen ? "Ẩn menu" : "Mở menu"}
            className="w-10 h-10 rounded-xl bg-slate-100 hover:bg-indigo-50 text-slate-700 hover:text-indigo-600 flex items-center justify-center transition cursor-pointer"
          >
            <i
              className={`fa-solid ${
                isSidebarOpen ? "fa-indent" : "fa-bars"
              } text-sm`}
            />
          </button>

          <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-md shadow-indigo-200">
            <i className="fa-solid fa-microchip text-lg" />
          </div>

          <div>
            <h1 className="text-xl lg:text-2xl font-extrabold text-slate-900 tracking-tight">
              SPI Smart Analytics Dashboard
            </h1>
            <p className="text-xs text-slate-500 font-medium">
              Solder Paste Inspection — FPY, Pass Yield & Pareto Defect Analysis
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
            <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            \\v1cifsn1\v1smtlog\$\SPI_Dashboard_DB
          </span>
        </div>
      </header>

      <main className="flex-1 p-6 lg:p-8 space-y-6 max-w-[1600px] w-full mx-auto">
        {/* FILTER BAR: Thời gian -> Device (Bắt buộc) -> Máy -> Lane -> Lot */}
        <div className="bg-white rounded-2xl p-4 shadow-xs border border-slate-200/90 flex flex-wrap items-end gap-3.5">
          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">
              1. Từ ngày
            </label>
            <input
              type="date"
              value={startDate}
              max={endDate || undefined}
              onChange={(e) => {
                const newStart = e.target.value;
                setStartDate(newStart);
                if (endDate && newStart > endDate) {
                  setEndDate(newStart);
                }
                setPage(1);
              }}
              className="px-3 py-1.5 text-sm border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:border-indigo-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">
              Đến ngày
            </label>
            <input
              type="date"
              value={endDate}
              min={startDate || undefined}
              onChange={(e) => {
                const newEnd = e.target.value;
                setEndDate(newEnd);
                if (startDate && newEnd < startDate) {
                  setStartDate(newEnd);
                }
                setPage(1);
              }}
              className="px-3 py-1.5 text-sm border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:border-indigo-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-[11px] font-bold text-indigo-600 uppercase mb-1">
              2. Device / Model <span className="text-rose-500">*</span>
            </label>
            <select
              value={selectedModel}
              onChange={(e) => {
                setSelectedModel(e.target.value);
                setSelectedMachine("ALL");
                setSelectedLane("ALL");
                setLotFilterInput("");
                setAppliedLotFilter("");
                setPage(1);
              }}
              className="px-3 pr-8 py-1.5 text-sm font-semibold border-2 border-indigo-200 focus:border-indigo-500 rounded-xl bg-indigo-50/40 min-w-[165px] outline-none"
            >
              {models.length === 0 ? (
                <option value="">Đang tải Device...</option>
              ) : (
                models.map((md) => (
                  <option key={md} value={md}>
                    {formatDeviceName(md)}
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">
              3. Máy SPI
            </label>
            <select
              value={selectedMachine}
              disabled={!selectedModel}
              onChange={(e) => {
                setSelectedMachine(e.target.value);
                setSelectedLane("ALL");
                setPage(1);
              }}
              className="px-3 pr-8 py-1.5 text-sm border border-slate-200 rounded-xl bg-slate-50 min-w-[155px] outline-none disabled:opacity-50"
            >
              <option value="ALL">
                {selectedModel ? "Tất cả Máy" : "Chọn Device trước"}
              </option>
              {availableMachines.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">
              4. Lane
            </label>
            <select
              value={selectedLane}
              disabled={!selectedModel}
              onChange={(e) => {
                setSelectedLane(e.target.value);
                setPage(1);
              }}
              className="px-3 pr-8 py-1.5 text-sm border border-slate-200 rounded-xl bg-slate-50 min-w-[140px] whitespace-nowrap outline-none disabled:opacity-50"
            >
              <option value="ALL">Tất cả Lane</option>
              {lanes.map((l) => (
                <option key={l} value={l}>
                  Lane {l}
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-[215px]">
            <label className="block text-[11px] font-bold text-slate-500 uppercase mb-1">
              5. Lọc theo Lot
            </label>
            <div className="flex gap-1.5">
              <input
                type="text"
                disabled={!selectedModel}
                placeholder="Nhập mã Lot + Enter..."
                value={lotFilterInput}
                onChange={(e) => setLotFilterInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    setAppliedLotFilter(lotFilterInput.trim());
                    setPage(1);
                  }
                }}
                className="w-full px-3 py-1.5 text-sm border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:border-indigo-500 outline-none disabled:opacity-50"
              />
              <button
                type="button"
                disabled={!selectedModel}
                onClick={() => {
                  setAppliedLotFilter(lotFilterInput.trim());
                  setPage(1);
                }}
                className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold cursor-pointer disabled:opacity-50"
              >
                Lọc
              </button>
            </div>
          </div>

          <button
            type="button"
            onClick={resetFilters}
            className="px-3.5 py-1.5 text-sm font-semibold text-slate-600 bg-slate-100 hover:bg-slate-200 rounded-xl transition cursor-pointer ml-auto flex items-center gap-1.5"
          >
            <i className="fa-solid fa-rotate-left text-xs" />
            Đặt lại
          </button>
        </div>


        {/* 4 KPI SUMMARY CARDS */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          <div className="bg-white rounded-2xl p-5 shadow-xs border border-slate-200/90 border-l-4 border-l-emerald-500">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-400 uppercase">
                First Pass Yield (FPY)
              </span>
              <span className="w-8 h-8 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center">
                <i className="fa-solid fa-circle-check" />
              </span>
            </div>
            <div className="text-3xl font-extrabold text-slate-900 mt-2">
              {loadingSummary ? "..." : `${(summary?.fpy_rate ?? 0).toFixed(2)}%`}
            </div>
            <div className="mt-2 text-xs font-medium text-slate-500">
              Pass:{" "}
              <b className="text-emerald-600">
                {(summary?.fpy_pass_units ?? 0).toLocaleString()}
              </b>{" "}
              / {(summary?.total_units ?? 0).toLocaleString()} units
            </div>
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-xs border border-slate-200/90 border-l-4 border-l-indigo-600">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-400 uppercase">
                Final Pass Yield (PY)
              </span>
              <span className="w-8 h-8 rounded-lg bg-indigo-50 text-indigo-600 flex items-center justify-center">
                <i className="fa-solid fa-award" />
              </span>
            </div>
            <div className="text-3xl font-extrabold text-slate-900 mt-2">
              {loadingSummary
                ? "..."
                : `${(summary?.pass_yield_rate ?? 0).toFixed(2)}%`}
            </div>
            <div className="mt-2 text-xs font-medium text-slate-500">
              Pass:{" "}
              <b className="text-indigo-600">
                {(summary?.py_pass_units ?? 0).toLocaleString()}
              </b>{" "}
              / {(summary?.total_units ?? 0).toLocaleString()} units
            </div>
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-xs border border-slate-200/90 border-l-4 border-l-sky-500">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-400 uppercase">
                Sản lượng kiểm tra
              </span>
              <span className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center">
                <i className="fa-solid fa-layer-group" />
              </span>
            </div>
            <div className="text-3xl font-extrabold text-slate-900 mt-2">
              {loadingSummary
                ? "..."
                : (summary?.total_units ?? 0).toLocaleString()}
            </div>
            <div className="mt-2 text-xs font-medium text-slate-500">
              Tổng số Lot:{" "}
              <b className="text-sky-600">
                {(summary?.total_lots ?? 0).toLocaleString()}
              </b>{" "}
              lots
            </div>
          </div>

          <div className="bg-white rounded-2xl p-5 shadow-xs border border-slate-200/90 border-l-4 border-l-rose-500">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-slate-400 uppercase">
                Tổng Unit Lỗi (FPY Fail)
              </span>
              <span className="w-8 h-8 rounded-lg bg-rose-50 text-rose-600 flex items-center justify-center">
                <i className="fa-solid fa-triangle-exclamation" />
              </span>
            </div>
            <div className="text-3xl font-extrabold text-rose-600 mt-2">
              {loadingSummary
                ? "..."
                : (summary?.fpy_fail_units ?? 0).toLocaleString()}
            </div>
            <div className="mt-2 text-xs font-medium text-slate-500">
              Final Fail:{" "}
              <b className="text-slate-700">
                {(summary?.py_fail_units ?? 0).toLocaleString()}
              </b>{" "}
              units
            </div>
          </div>
        </div>

        {/* NAVIGATION TABS */}
        <div className="bg-white p-1.5 rounded-2xl border border-slate-200/90 inline-flex gap-1.5 shadow-xs">
          <button
            type="button"
            onClick={() => setActiveTab("overview")}
            className={`px-4 py-2 rounded-xl text-sm font-bold transition cursor-pointer flex items-center gap-2 ${
              activeTab === "overview"
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <i className="fa-solid fa-chart-line" />
            Tổng Quan & Pareto
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("analysis")}
            className={`px-4 py-2 rounded-xl text-sm font-bold transition cursor-pointer flex items-center gap-2 ${
              activeTab === "analysis"
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <i className="fa-solid fa-ranking-star" />
            Bảng Thống Kê Lỗi
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("defects")}
            className={`px-4 py-2 rounded-xl text-sm font-bold transition cursor-pointer flex items-center gap-2 ${
              activeTab === "defects"
                ? "bg-indigo-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            <i className="fa-solid fa-table-list" />
            Chi Tiết Tọa Độ Pad (X / Y)
          </button>
        </div>

        {/* TAB 1: TỔNG QUAN & BIỂU ĐỒ PARETO */}
        {activeTab === "overview" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 bg-white rounded-2xl p-6 shadow-xs border border-slate-200/90 relative">
                <div className="flex items-center justify-between mb-4">
                  <div>
                    <h3 className="text-base font-bold text-slate-900">
                      Xu hướng FPY (%) & Final Pass Yield (%) theo ngày
                    </h3>
                    <p className="text-xs text-slate-500">
                      Di chuột vào từng điểm ngày để xem chi tiết Device, Máy, Lot & Sản lượng
                    </p>
                  </div>
                  <div className="flex items-center gap-3 text-xs font-bold">
                    <span className="flex items-center gap-1.5 text-emerald-600">
                      <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
                      FPY
                    </span>
                    <span className="flex items-center gap-1.5 text-indigo-600">
                      <span className="w-2.5 h-2.5 rounded-full bg-indigo-600" />
                      Pass Yield
                    </span>
                  </div>
                </div>

                {loadingSummary && !dailyTrend.length ? (
                  <div className="h-[230px] flex items-center justify-center text-slate-400 text-sm">
                    Đang tải biểu đồ xu hướng...
                  </div>
                ) : dailyTrend.length === 0 ? (
                  <div className="h-[230px] flex items-center justify-center text-slate-400 text-sm">
                    Chưa có dữ liệu trong khoảng ngày này
                  </div>
                ) : (
                  <div
                    className="w-full overflow-x-auto relative"
                    onMouseLeave={() => setHoveredPointIdx(null)}
                  >
                    {/* TOOLTIP NỔI KHI DI CHUỘT VÀO ĐIỂM NGÀY */}
                    {hoveredPoint && (
                      <div
                        className="pointer-events-none absolute z-30 top-1 right-2 bg-slate-900/95 text-white rounded-xl p-3 text-xs shadow-xl border border-slate-700 min-w-[235px] space-y-1.5"
                      >
                        <div className="flex items-center justify-between border-b border-slate-700 pb-1">
                          <span className="font-extrabold text-amber-400">
                            Ngày: {hoveredPoint.date}
                          </span>
                          <span className="text-[11px] bg-indigo-600/60 px-2 py-0.5 rounded-md font-bold">
                            Device: {formatDeviceName(selectedModel)}
                          </span>
                        </div>
                        <div className="text-[11px] text-slate-300 space-y-0.5">
                          <div>
                            Máy SPI:{" "}
                            <b className="text-white">
                              {selectedMachine === "ALL"
                                ? "Tất cả máy"
                                : selectedMachine}
                            </b>{" "}
                            | Lane:{" "}
                            <b className="text-white">
                              {selectedLane === "ALL" ? "Tất cả" : selectedLane}
                            </b>
                          </div>
                          <div>
                            Lot:{" "}
                            <b className="text-sky-300 font-mono">
                              {appliedLotFilter || "Tất cả Lot trong ngày"}
                            </b>
                          </div>
                        </div>
                        <div className="grid grid-cols-2 gap-2 pt-1 border-t border-slate-700/80 font-mono">
                          <div>
                            <span className="text-[10px] text-slate-400 block">
                              FPY Rate
                            </span>
                            <b className="text-emerald-400 text-sm">
                              {hoveredPoint.fpy_rate.toFixed(2)}%
                            </b>
                          </div>
                          <div>
                            <span className="text-[10px] text-slate-400 block">
                              Final Pass Yield
                            </span>
                            <b className="text-indigo-300 text-sm">
                              {hoveredPoint.pass_yield_rate.toFixed(2)}%
                            </b>
                          </div>
                          <div>
                            <span className="text-[10px] text-slate-400 block">
                              Tổng kiểm tra
                            </span>
                            <b>
                              {(hoveredPoint.total_units ?? 0).toLocaleString()}{" "}
                              units
                            </b>
                          </div>
                          <div>
                            <span className="text-[10px] text-slate-400 block">
                              FPY Fail
                            </span>
                            <b className="text-rose-400">
                              {(hoveredPoint.fail_units ?? 0).toLocaleString()}{" "}
                              units
                            </b>
                          </div>
                        </div>
                      </div>
                    )}

                    <svg
                      viewBox={`0 0 ${svgChartData.width} ${svgChartData.height}`}
                      className="w-full h-[230px] overflow-visible"
                    >
                      {[0, 0.5, 1].map((ratio, idx) => {
                        const yPos = 24 + ratio * (svgChartData.height - 48);
                        const valLabel = (
                          100 -
                          ratio * (100 - svgChartData.minY)
                        ).toFixed(1);
                        return (
                          <g key={idx}>
                            <line
                              x1={42}
                              y1={yPos}
                              x2={svgChartData.width - 42}
                              y2={yPos}
                              stroke="#e2e8f0"
                              strokeDasharray="4 4"
                            />
                            <text
                              x={34}
                              y={yPos + 4}
                              textAnchor="end"
                              className="fill-slate-400 text-[10px] font-mono"
                            >
                              {valLabel}%
                            </text>
                          </g>
                        );
                      })}

                      {/* Đường gióng dọc khi hover */}
                      {hoveredPoint && (
                        <line
                          x1={hoveredPoint.x}
                          y1={20}
                          x2={hoveredPoint.x}
                          y2={svgChartData.height - 22}
                          stroke="#6366f1"
                          strokeWidth="1.5"
                          strokeDasharray="3 3"
                        />
                      )}

                      {svgChartData.circles.length > 1 && (
                        <polyline
                          fill="none"
                          stroke="#4f46e5"
                          strokeWidth="2.5"
                          strokeDasharray="5 3"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          points={svgChartData.pyPoints}
                        />
                      )}

                      {svgChartData.circles.length > 1 && (
                        <polyline
                          fill="none"
                          stroke="#10b981"
                          strokeWidth="3"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          points={svgChartData.fpyPoints}
                        />
                      )}

                      {svgChartData.circles.map((pt, i) => {
                        const isHovered = hoveredPointIdx === i;
                        return (
                          <g
                            key={pt.date}
                            onMouseEnter={() => setHoveredPointIdx(i)}
                            className="cursor-pointer"
                          >
                            {/* Vùng bắt hover rộng theo chiều dọc để dễ di chuột */}
                            <rect
                              x={pt.x - 18}
                              y={16}
                              width={36}
                              height={svgChartData.height - 32}
                              fill="transparent"
                            />
                            <circle
                              cx={pt.x}
                              cy={pt.yPy}
                              r={isHovered ? "5.5" : "3.5"}
                              fill="#4f46e5"
                            />
                            <circle
                              cx={pt.x}
                              cy={pt.yFpy}
                              r={isHovered ? "6.5" : "4.5"}
                              fill="#ffffff"
                              stroke="#10b981"
                              strokeWidth={isHovered ? "3" : "2.5"}
                            />
                            <text
                              x={pt.x}
                              y={pt.yFpy - 10}
                              textAnchor="middle"
                              className="fill-slate-800 text-[10px] font-bold"
                            >
                              {pt.fpy_rate.toFixed(1)}%
                            </text>
                            {(dailyTrend.length <= 12 || i % 2 === 0) && (
                              <text
                                x={pt.x}
                                y={svgChartData.height - 4}
                                textAnchor="middle"
                                className={`text-[10px] ${
                                  isHovered
                                    ? "fill-indigo-600 font-bold"
                                    : "fill-slate-500"
                                }`}
                              >
                                {pt.date.slice(5)}
                              </text>
                            )}
                          </g>
                        );
                      })}
                    </svg>
                  </div>
                )}
              </div>

              <div className="bg-white rounded-2xl p-6 shadow-xs border border-slate-200/90 overflow-y-auto max-h-[340px]">
                <h3 className="text-base font-bold text-slate-900 mb-1">
                  Hiệu suất theo Line / Máy
                </h3>
                <p className="text-xs text-slate-500 mb-4">
                  So sánh FPY & Final Pass Yield từng máy SPI
                </p>

                <div className="space-y-3.5">
                  {linePerf.length === 0 ? (
                    <div className="text-sm text-slate-400 py-8 text-center">
                      {loadingSummary ? "Đang tải..." : "Chưa có dữ liệu Line"}
                    </div>
                  ) : (
                    linePerf.map((lp) => (
                      <div
                        key={`${lp.line}-${lp.machine}`}
                        className="p-3 rounded-xl bg-slate-50 border border-slate-100"
                      >
                        <div className="flex items-center justify-between text-xs mb-1.5">
                          <span className="font-extrabold text-slate-800">
                            {lp.line}{" "}
                            <span className="text-indigo-600 font-bold">
                              ({lp.machine})
                            </span>
                          </span>
                          <span className="font-bold text-emerald-600">
                            FPY: {lp.fpy_rate.toFixed(2)}%
                          </span>
                        </div>
                        <div className="w-full bg-slate-200 rounded-full h-2 overflow-hidden">
                          <div
                            className={`h-2 rounded-full ${
                              lp.fpy_rate >= 99
                                ? "bg-emerald-500"
                                : lp.fpy_rate >= 97
                                ? "bg-indigo-600"
                                : "bg-amber-500"
                            }`}
                            style={{ width: `${Math.min(100, lp.fpy_rate)}%` }}
                          />
                        </div>
                        <div className="flex justify-between text-[11px] text-slate-500 mt-1.5">
                          <span>
                            Units: {lp.total_units.toLocaleString()} (Fail:{" "}
                            {lp.fail_units})
                          </span>
                          <span>PY: {lp.pass_yield_rate.toFixed(2)}%</span>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <ParetoChart
                title="Top Defect Pareto (Click cột xem Máy & Lot)"
                subtitle="Phân tích 80/20 các loại lỗi SPI theo số lượng Unit lỗi"
                items={defectParetoItems}
                barColor="#f43f5e"
                loading={loadingPareto}
                onBarClick={(item) => handleParetoDrillDown("defect", item)}
              />

              <ParetoChart
                title="Top Component Pareto (Click cột xem Máy & Lot)"
                subtitle="Top linh kiện phát sinh lỗi nhiều nhất trên mạch"
                items={compParetoItems}
                barColor="#4f46e5"
                loading={loadingPareto}
                onBarClick={(item) => handleParetoDrillDown("component", item)}
              />
            </div>
          </div>
        )}

        {/* TAB 2: BẢNG THỐNG KÊ PARETO */}
        {activeTab === "analysis" && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-white rounded-2xl shadow-xs border border-slate-200/90 overflow-hidden">
              <div className="px-6 py-4 border-b border-slate-100">
                <h3 className="text-base font-bold text-slate-900">
                  Bảng Pareto Loại Lỗi (Click dòng xem Máy & Lot)
                </h3>
              </div>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs font-bold uppercase text-slate-500 border-b">
                  <tr>
                    <th className="px-4 py-3">Loại lỗi</th>
                    <th className="px-4 py-3 text-right">Fail Units</th>
                    <th className="px-4 py-3 text-right">Tỷ trọng</th>
                    <th className="px-4 py-3 text-right">Tích lũy</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {unitDefects.map((u) => (
                    <tr
                      key={u.defect_type}
                      onClick={() =>
                        handleParetoDrillDown("defect", {
                          label: u.defect_type,
                          value: u.fail_units,
                          pct: u.pct,
                          cum_pct: u.cum_pct,
                        })
                      }
                      className="hover:bg-indigo-50/50 cursor-pointer"
                    >
                      <td className="px-4 py-3 font-bold text-rose-600">
                        {u.defect_type}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-bold">
                        {u.fail_units.toLocaleString()}
                      </td>
                      <td className="px-4 py-3 text-right font-mono">
                        {u.pct}%
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-bold text-amber-600">
                        {u.cum_pct}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-white rounded-2xl shadow-xs border border-slate-200/90 overflow-hidden">
              <div className="px-6 py-4 border-b border-slate-100">
                <h3 className="text-base font-bold text-slate-900">
                  Bảng Pareto Linh Kiện (Click dòng xem Máy & Lot)
                </h3>
              </div>
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-xs font-bold uppercase text-slate-500 border-b">
                  <tr>
                    <th className="px-4 py-3">Component ID</th>
                    <th className="px-4 py-3 text-right">Fail Comps</th>
                    <th className="px-4 py-3 text-right">Tỷ trọng</th>
                    <th className="px-4 py-3 text-right">Tích lũy</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {compDefects.map((c) => (
                    <tr
                      key={c.comp_id}
                      onClick={() =>
                        handleParetoDrillDown("component", {
                          label: c.comp_id,
                          value: c.fail_comps,
                          pct: c.pct,
                          cum_pct: c.cum_pct,
                        })
                      }
                      className="hover:bg-indigo-50/50 cursor-pointer"
                    >
                      <td className="px-4 py-3 font-bold text-slate-900">
                        {c.comp_id}
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-bold">
                        {c.fail_comps.toLocaleString()}
                      </td>
                      <td className="px-4 py-3 text-right font-mono">
                        {c.pct}%
                      </td>
                      <td className="px-4 py-3 text-right font-mono font-bold text-amber-600">
                        {c.cum_pct}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 3: CHI TIẾT TỌA ĐỘ PAD (X / Y) */}
        {activeTab === "defects" && (
          <div className="bg-white rounded-2xl shadow-xs border border-slate-200/90 overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-100 flex flex-wrap items-center justify-between gap-4">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  Chi tiết Tọa độ Pad & Thông số đo SPI (14 ngày gần nhất)
                </h3>
                <p className="text-xs text-slate-500">
                  Bao gồm MasterBarcode, ComponentId, PadId, Volume, Height,
                  Area và Offset X / Y
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                {selectedCompFilter && (
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
                    Comp: {selectedCompFilter}
                    <button
                      type="button"
                      onClick={() => setSelectedCompFilter("")}
                      className="hover:text-rose-600 cursor-pointer"
                    >
                      ×
                    </button>
                  </span>
                )}

                <select
                  value={selectedDefectType}
                  onChange={(e) => {
                    setSelectedDefectType(e.target.value);
                    setPage(1);
                  }}
                  className="px-3 py-1.5 text-xs border border-slate-200 rounded-xl bg-slate-50"
                >
                  <option value="ALL">Tất cả loại lỗi</option>
                  {unitDefects.map((u) => (
                    <option key={u.defect_type} value={u.defect_type}>
                      {u.defect_type}
                    </option>
                  ))}
                </select>

                <input
                  type="text"
                  placeholder="Tìm Lot, MasterBarcode, ComponentId, Pad..."
                  value={searchKeyword}
                  onChange={(e) => {
                    setSearchKeyword(e.target.value);
                    setPage(1);
                  }}
                  className="px-3 py-1.5 text-xs border border-slate-200 rounded-xl bg-slate-50 min-w-[260px]"
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="bg-slate-50 font-bold uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="px-3 py-3">WorkDate</th>
                    <th className="px-3 py-3">Line / Máy</th>
                    <th className="px-3 py-3">Lot / MasterBarcode</th>
                    <th className="px-3 py-3 text-center">PanelIdx</th>
                    <th className="px-3 py-3">Component / Pad / Pin</th>
                    <th className="px-3 py-3">DefectName</th>
                    <th className="px-3 py-3 text-right">Volume</th>
                    <th className="px-3 py-3 text-right">Height</th>
                    <th className="px-3 py-3 text-right">Area</th>
                    <th className="px-3 py-3 text-right">Offset X / Y</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {loadingDetails ? (
                    <tr>
                      <td
                        colSpan={10}
                        className="py-10 text-center text-slate-400"
                      >
                        Đang tải dữ liệu tọa độ Pad từ cache...
                      </td>
                    </tr>
                  ) : defectRows.length === 0 ? (
                    <tr>
                      <td
                        colSpan={10}
                        className="py-10 text-center text-slate-400"
                      >
                        Không có bản ghi lỗi nào phù hợp bộ lọc.
                      </td>
                    </tr>
                  ) : (
                    defectRows.map((row, idx) => (
                      <tr
                        key={`${row.barcode}-${row.pad_no}-${idx}`}
                        onClick={() => setSelectedPadModal(row)}
                        className="hover:bg-indigo-50/50 transition cursor-pointer"
                      >
                        <td className="px-3 py-2.5 text-slate-600">
                          {row.date}
                        </td>
                        <td className="px-3 py-2.5 font-semibold">
                          {row.line} ({row.machine})
                        </td>
                        <td className="px-3 py-2.5 font-mono">
                          <div className="font-bold text-slate-900">
                            {row.lot}
                          </div>
                          <div className="text-slate-400">{row.barcode}</div>
                        </td>
                        <td className="px-3 py-2.5 text-center font-mono">
                          {row.board_no}
                        </td>
                        <td className="px-3 py-2.5 font-mono">
                          <b>{row.comp_id}</b> | Pad {row.pad_no} (Pin{" "}
                          {row.pin_no})
                        </td>
                        <td className="px-3 py-2.5">
                          <span className="px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-bold">
                            {row.defect_type}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono">
                          {row.vol_pct}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono">
                          {row.height_um}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono">
                          {row.area_pct}
                        </td>
                        <td className="px-3 py-2.5 text-right font-mono">
                          {row.offset_x_um} / {row.offset_y_um}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <div className="px-6 py-3 bg-slate-50 border-t border-slate-200 flex items-center justify-between text-xs">
              <span className="text-slate-500">
                Trang <b>{page}</b> / <b>{totalPages}</b> (Tổng{" "}
                {totalDefects.toLocaleString()} bản ghi)
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-3 py-1 rounded-lg border bg-white disabled:opacity-40 cursor-pointer"
                >
                  Trước
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="px-3 py-1 rounded-lg border bg-white disabled:opacity-40 cursor-pointer"
                >
                  Sau
                </button>
              </div>
            </div>
          </div>
        )}
      </main>

            {/* POPUP NHANH KHI BẤM CỘT PARETO */}
      {drillModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-4xl w-full max-h-[85vh] flex flex-col overflow-hidden">
            <div className="px-6 py-4 bg-indigo-950 text-white flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold">{drillTitle}</h3>
                <p className="text-xs text-indigo-200 mt-0.5">
                  Tổng hợp nhanh số lượng lỗi theo Máy SPI và từng Lot (Bấm
                  &quot;Xem tọa độ Pad&quot; để mở chi tiết X/Y)
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDrillModalOpen(false)}
                className="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center cursor-pointer"
              >
                <i className="fa-solid fa-xmark" />
              </button>
            </div>

            <div className="p-6 overflow-y-auto space-y-6">
              {drillLoading ? (
                <div className="py-12 text-center text-slate-400">
                  Đang tổng hợp số liệu...
                </div>
              ) : (
                <>
                  <div>
                    <h4 className="text-xs font-extrabold uppercase text-slate-500 mb-2">
                      1. Phân bổ số lượng theo Line / Máy / Lane
                    </h4>
                    <div className="border border-slate-200 rounded-xl overflow-hidden">
                      <table className="w-full text-xs text-left">
                        <thead className="bg-slate-50 font-bold text-slate-600 border-b">
                          <tr>
                            <th className="px-3 py-2">Line / Máy</th>
                            <th className="px-3 py-2">Lane</th>
                            <th className="px-3 py-2">Loại lỗi</th>
                            <th className="px-3 py-2 text-right">
                              Số lượng lỗi
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {drillByMachine.length === 0 ? (
                            <tr>
                              <td
                                colSpan={4}
                                className="py-4 text-center text-slate-400"
                              >
                                Không có dữ liệu phân bổ
                              </td>
                            </tr>
                          ) : (
                            drillByMachine.map((m, idx) => (
                              <tr key={idx} className="hover:bg-slate-50">
                                <td className="px-3 py-2 font-bold text-slate-800">
                                  {m.line} ({m.machine})
                                </td>
                                <td className="px-3 py-2 font-mono">
                                  Lane {m.lane}
                                </td>
                                <td className="px-3 py-2 text-rose-600 font-semibold">
                                  {m.detail_label}
                                </td>
                                <td className="px-3 py-2 text-right font-mono font-extrabold text-indigo-600">
                                  {m.fail_count.toLocaleString()}
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>

                  <div>
                    <h4 className="text-xs font-extrabold uppercase text-slate-500 mb-2">
                      2. Danh sách Lot phát sinh lỗi nhiều nhất
                    </h4>
                    <div className="border border-slate-200 rounded-xl overflow-hidden">
                      <table className="w-full text-xs text-left">
                        <thead className="bg-slate-50 font-bold text-slate-600 border-b">
                          <tr>
                            <th className="px-3 py-2">Ngày</th>
                            <th className="px-3 py-2">Máy</th>
                            <th className="px-3 py-2">Device</th>
                            <th className="px-3 py-2">Mã Lot</th>
                            <th className="px-3 py-2">Loại lỗi</th>
                            <th className="px-3 py-2 text-right">Số lượng</th>
                            <th className="px-3 py-2 text-center">Chi tiết</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {drillByLot.length === 0 ? (
                            <tr>
                              <td
                                colSpan={7}
                                className="py-4 text-center text-slate-400"
                              >
                                Không có dữ liệu Lot
                              </td>
                            </tr>
                          ) : (
                            drillByLot.map((l, idx) => (
                              <tr key={idx} className="hover:bg-slate-50">
                                <td className="px-3 py-2">{l.date}</td>
                                <td className="px-3 py-2 font-semibold">
                                  {l.machine}
                                </td>
                                <td className="px-3 py-2 text-slate-600">
                                  {formatDeviceName(l.model)}
                                </td>
                                <td className="px-3 py-2 font-mono font-bold text-slate-900">
                                  {l.lot}
                                </td>
                                <td className="px-3 py-2 text-rose-600 font-semibold">
                                  {l.detail_label}
                                </td>
                                <td className="px-3 py-2 text-right font-mono font-extrabold">
                                  {l.fail_count.toLocaleString()}
                                </td>
                                <td className="px-3 py-2 text-center">
                                  <button
                                    type="button"
                                    onClick={() => handleJumpToPadCoordinates(l)}
                                    className="px-2.5 py-1 rounded-lg bg-indigo-50 hover:bg-indigo-600 text-indigo-600 hover:text-white font-semibold transition cursor-pointer"
                                  >
                                    Xem tọa độ Pad
                                  </button>
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODAL CHI TIẾT 1 PAD */}
      {selectedPadModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-lg w-full overflow-hidden">
            <div className="px-6 py-4 bg-slate-900 text-white flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold">
                  Chi tiết thông số đo SPI — {selectedPadModal.comp_id}
                </h3>
                <p className="text-xs text-slate-300 mt-0.5">
                  Lot: {selectedPadModal.lot} | Barcode:{" "}
                  {selectedPadModal.barcode}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedPadModal(null)}
                className="w-8 h-8 rounded-lg bg-white/10 hover:bg-white/20 flex items-center justify-center cursor-pointer"
              >
                <i className="fa-solid fa-xmark" />
              </button>
            </div>

            <div className="p-6 grid grid-cols-2 gap-4 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">
                  Line / Máy / Lane
                </span>
                <b className="text-slate-800">
                  {selectedPadModal.line} ({selectedPadModal.machine}) — Lane{" "}
                  {selectedPadModal.lane}
                </b>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">Device</span>
                <b className="text-indigo-600">{formatDeviceName(selectedPadModal.model)}</b>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">
                  PadId / Pin / PanelIndex
                </span>
                <b className="font-mono text-slate-800">
                  Pad {selectedPadModal.pad_no} — Pin{" "}
                  {selectedPadModal.pin_no} (Idx {selectedPadModal.board_no})
                </b>
              </div>

              <div className="p-3 rounded-xl bg-rose-50/70 border border-rose-100">
                <span className="text-rose-400 block mb-0.5">
                  DefectName ({selectedPadModal.result_group})
                </span>
                <b className="text-rose-600">{selectedPadModal.defect_type}</b>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">Volume</span>
                <b className="font-mono text-slate-800">
                  {selectedPadModal.vol_pct}
                </b>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">Height</span>
                <b className="font-mono text-slate-800">
                  {selectedPadModal.height_um}
                </b>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">Area</span>
                <b className="font-mono text-slate-800">
                  {selectedPadModal.area_pct}
                </b>
              </div>

              <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                <span className="text-slate-400 block mb-0.5">Offset X / Y</span>
                <b className="font-mono text-slate-800">
                  {selectedPadModal.offset_x_um} /{" "}
                  {selectedPadModal.offset_y_um}
                </b>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

