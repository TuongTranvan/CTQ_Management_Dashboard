// frontend/src/components/monaco/dashboard/Cpk.tsx

import { useEffect, useMemo, useRef, useState } from "react";
import {
  getCpkChart,
  type CpkChartResponse,
  type CpkSeriesItem,
} from "../../../api/monaco/dashboard/cpkApi";

interface CpkSectionProps {
  periodType: "month" | "week";
  periodValue: string;
}

const LINE_COLORS = [
  "#4318ff", // Indigo
  "#f59e0b", // Amber
  "#10b981", // Emerald
  "#ec4899", // Pink
  "#06b6d4", // Cyan
];

function getDefaultDateRange(periodType: "month" | "week", periodValue: string) {
  if (periodType === "month" && periodValue.includes("-")) {
    const [yStr, mStr] = periodValue.split("-");
    const year = Number(yStr);
    const month = Number(mStr);
    const lastDay = new Date(year, month, 0).getDate();
    return {
      startDate: `${yStr}-${mStr}-01`,
      endDate: `${yStr}-${mStr}-${String(lastDay).padStart(2, "0")}`,
      week: `${yStr}-W45`,
    };
  }
  return {
    startDate: "2026-11-01",
    endDate: "2026-11-08",
    week: periodValue.includes("W") ? periodValue : "2026-W45",
  };
}

// Phân loại màu chữ theo 3 ngưỡng CPK: < 1.33 (Đỏ), 1.33 - 1.35 (Vàng), > 1.35 (Xanh)
function getCpkStatusColor(val: number, isDarkBg = false): string {
  if (val < 1.33) {
    return isDarkBg ? "text-rose-400" : "text-rose-600";
  }
  if (val <= 1.35) {
    return isDarkBg ? "text-amber-300" : "text-amber-500";
  }
  return isDarkBg ? "text-emerald-400" : "text-emerald-600";
}

// Tạo đường cong mượt nhẹ nhàng kiểu Out Spec Rate nhưng kẹp chặt trong biên Y để không vượt trục
function buildClampedSmoothPath(
  points: { x: number; y: number }[],
  minY: number,
  maxY: number
): string {
  if (points.length === 0) return "";
  if (points.length === 1) return `M ${points[0].x},${points[0].y}`;

  const clampY = (y: number) => Math.max(minY, Math.min(maxY, y));
  let d = `M ${points[0].x},${points[0].y}`;

  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[i];
    const p1 = points[i + 1];
    const dx = p1.x - p0.x;
    const cp1x = p0.x + dx * 0.35;
    const cp2x = p1.x - dx * 0.35;
    const cp1y = clampY(p0.y);
    const cp2y = clampY(p1.y);
    d += ` C ${cp1x},${cp1y} ${cp2x},${cp2y} ${p1.x},${p1.y}`;
  }

  return d;
}

interface CpkCardProps {
  title: string;
  process: "reflow" | "deflux";
  lineOptions: string[];
  defaultRange: { startDate: string; endDate: string; week: string };
}

function CpkProcessCard({
  title,
  process,
  lineOptions,
  defaultRange,
}: CpkCardProps) {
  const [viewType, setViewType] = useState<"daily" | "weekly">("daily");
  const [startDate, setStartDate] = useState<string>(defaultRange.startDate);
  const [endDate, setEndDate] = useState<string>(defaultRange.endDate);
  const [week, setWeek] = useState<string>(defaultRange.week);
  const [line, setLine] = useState<string>("All");

  const [data, setData] = useState<CpkChartResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const [selectedParam, setSelectedParam] = useState<string | null>(null);
  const [hoveredParam, setHoveredParam] = useState<string | null>(null);
  const [hoverDayIdx, setHoverDayIdx] = useState<number | null>(null);

  const chartWrapperRef = useRef<HTMLDivElement | null>(null);
  const [svgWidth, setSvgWidth] = useState<number>(640);

  useEffect(() => {
    const el = chartWrapperRef.current;
    if (!el) return;

    const updateSize = () => {
      const w = Math.floor(el.getBoundingClientRect().width);
      if (w > 100) setSvgWidth(w);
    };

    updateSize();
    const observer = new ResizeObserver(updateSize);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    setStartDate(defaultRange.startDate);
    setEndDate(defaultRange.endDate);
    setWeek(defaultRange.week);
  }, [defaultRange.startDate, defaultRange.endDate, defaultRange.week]);

  useEffect(() => {
    let active = true;
    const fetchData = async () => {
      setLoading(true);
      try {
        const res = await getCpkChart({
          process,
          viewType,
          startDate,
          endDate,
          week,
          line,
        });
        if (active) {
          setData(res);
          setSelectedParam(null);
          setHoverDayIdx(null);
        }
      } catch (err) {
        console.error(`Error loading ${process} CPK:`, err);
        if (active) setData(null);
      } finally {
        if (active) setLoading(false);
      }
    };

    fetchData();
    return () => {
      active = false;
    };
  }, [process, viewType, startDate, endDate, week, line]);

  const svgHeight = 232;

  const chartGeometry = useMemo(() => {
    const seriesList: CpkSeriesItem[] = data?.chart ?? [];
    const baseline = data?.baseline ?? 1.33;

    const periodSet = new Set<string>();
    let minVal = baseline;
    let maxVal = baseline;

    seriesList.forEach((s) => {
      s.points.forEach((pt) => {
        periodSet.add(pt.period);
        if (pt.cpk < minVal) minVal = pt.cpk;
        if (pt.cpk > maxVal) maxVal = pt.cpk;
      });
    });

    const periods = Array.from(periodSet).sort();

    // Hỗ trợ đầy đủ cả giá trị âm lẫn giá trị dương trên trục Y
    const yMin =
      minVal < 0
        ? Math.floor((minVal - 0.15) * 10) / 10
        : minVal <= 0.15
        ? 0
        : Math.max(0, Math.floor((minVal - 0.1) * 10) / 10);

    const yMax = Math.max(baseline + 0.4, Math.ceil((maxVal + 0.15) * 10) / 10);
    const step = (yMax - yMin) / 4;

    const rawTicks = Array.from({ length: 5 }, (_, i) =>
      Number((yMin + i * step).toFixed(2))
    );

    let yTicks = rawTicks;
    if (yMin < 0 && !rawTicks.some((t) => Math.abs(t) < 0.05)) {
      const filtered = rawTicks.filter((t) => Math.abs(t) >= step * 0.45);
      yTicks = [...filtered, 0].sort((a, b) => a - b);
    }

    const svgLeft = 42;
    const svgRight = Math.max(200, svgWidth - 14);
    const svgTop = 16;
    const svgBottom = 204;
    const usableW = svgRight - svgLeft;
    const usableH = svgBottom - svgTop;

    const getX = (idx: number) => {
      if (periods.length <= 1) return (svgLeft + svgRight) / 2;
      return svgLeft + (idx * usableW) / (periods.length - 1);
    };

    const getY = (val: number) => {
      const clamped = Math.max(yMin, Math.min(yMax, val));
      if (yMax === yMin) return (svgTop + svgBottom) / 2;
      const ratio = (clamped - yMin) / (yMax - yMin);
      return svgBottom - ratio * usableH;
    };

    const baselineY = getY(baseline);

    const mappedSeries = seriesList.map((s, sIdx) => {
      const pointMap = new Map(s.points.map((p) => [p.period, p.cpk]));
      const coords: {
        x: number;
        y: number;
        cpk: number;
        period: string;
        idx: number;
      }[] = [];

      periods.forEach((p, idx) => {
        const val = pointMap.get(p);
        if (val !== undefined) {
          coords.push({
            x: getX(idx),
            y: getY(val),
            cpk: val,
            period: p,
            idx,
          });
        }
      });

      const smoothPath = buildClampedSmoothPath(coords, svgTop, svgBottom);

      return {
        parameter: s.parameter,
        avgCpk: s.avg_cpk,
        color: LINE_COLORS[sIdx % LINE_COLORS.length],
        coords,
        smoothPath,
        pointMap,
      };
    });

    return {
      periods,
      yTicks,
      baseline,
      baselineY,
      svgLeft,
      svgRight,
      svgTop,
      svgBottom,
      getX,
      getY,
      mappedSeries,
    };
  }, [data, svgWidth]);

  const formatShortDate = (isoDate: string) => {
    const parts = isoDate.split("-");
    if (parts.length === 3) {
      return `${Number(parts[1])}/${Number(parts[2])}`;
    }
    return isoDate;
  };

  const hoveredDaySummary = useMemo(() => {
    if (hoverDayIdx === null || !chartGeometry.periods[hoverDayIdx]) return null;
    const period = chartGeometry.periods[hoverDayIdx];
    const items = chartGeometry.mappedSeries
      .map((s) => ({
        parameter: s.parameter,
        color: s.color,
        cpk: s.pointMap.get(period),
      }))
      .filter(
        (item): item is { parameter: string; color: string; cpk: number } =>
          item.cpk !== undefined
      )
      .sort((a, b) => a.cpk - b.cpk);

    return {
      period,
      x: chartGeometry.getX(hoverDayIdx),
      items,
    };
  }, [hoverDayIdx, chartGeometry]);

  const activeHighlight = hoveredParam || selectedParam;

  return (
    <article className="relative bg-white rounded-2xl p-5 sm:p-6 shadow-[0_4px_20px_0_rgba(112,144,176,0.08)] border border-slate-100 flex flex-col justify-between">
      {loading && (
        <div className="absolute inset-0 z-20 bg-white/70 backdrop-blur-sm rounded-2xl flex items-center justify-center">
          <div className="w-9 h-9 border-4 border-slate-200 border-t-[#4318ff] rounded-full animate-spin" />
        </div>
      )}

      {/* Header + Filter Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <h3 className="text-sm font-bold text-[#2b3674] tracking-wide">
          {title}
        </h3>

        {/* Filter Bar */}
        <div className="flex flex-wrap items-center justify-end gap-2">
          <div className="inline-flex items-center p-0.5 bg-[#f4f7fe] rounded-full border border-slate-200 text-[11px] font-semibold">
            <button
              type="button"
              onClick={() => setViewType("daily")}
              className={`px-2.5 py-1 rounded-full transition-all cursor-pointer ${
                viewType === "daily"
                  ? "bg-[#4318ff] text-white shadow-sm"
                  : "text-[#707eae] hover:text-[#2b3674]"
              }`}
            >
              Daily
            </button>
            <button
              type="button"
              onClick={() => setViewType("weekly")}
              className={`px-2.5 py-1 rounded-full transition-all cursor-pointer ${
                viewType === "weekly"
                  ? "bg-[#4318ff] text-white shadow-sm"
                  : "text-[#707eae] hover:text-[#2b3674]"
              }`}
            >
              Weekly
            </button>
          </div>

          {viewType === "daily" ? (
            <div className="inline-flex items-center gap-1 px-2.5 py-1 bg-[#f4f7fe] text-[#2b3674] text-[11px] font-medium rounded-full border border-slate-200 shadow-sm">
              <input
                type="date"
                value={startDate}
                max={endDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="bg-transparent border-none p-0 text-[11px] font-semibold text-[#2b3674] focus:ring-0 w-[92px]"
              />
              <span className="text-[#a3aed0]">-</span>
              <input
                type="date"
                value={endDate}
                min={startDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="bg-transparent border-none p-0 text-[11px] font-semibold text-[#2b3674] focus:ring-0 w-[92px]"
              />
            </div>
          ) : (
            <input
              type="week"
              value={week}
              onChange={(e) => setWeek(e.target.value)}
              className="px-2.5 py-1 bg-[#f4f7fe] text-[#2b3674] text-[11px] font-semibold rounded-full border border-slate-200 shadow-sm focus:ring-1 focus:ring-[#4318ff]"
            />
          )}

          <select
            value={line}
            onChange={(e) => setLine(e.target.value)}
            className="px-3 py-1 pr-7 bg-[#f4f7fe] hover:bg-slate-200 text-[#2b3674] font-medium text-xs rounded-full border border-slate-200 shadow-sm transition-all cursor-pointer"
          >
            {lineOptions.map((opt) => (
              <option key={opt} value={opt}>
                {opt === "All" ? "All Line" : opt}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Full-Width Responsive Chart Area */}
      <div className="relative pt-1 pb-1 w-full" ref={chartWrapperRef}>
        <div className="relative h-60 w-full">
          {/* Unified Multi-Parameter Tooltip on Day Hover */}
          {hoveredDaySummary && hoveredDaySummary.items.length > 0 && (
            <div
              className="absolute z-40 px-3 py-2 rounded-xl bg-slate-900/95 text-white text-[11px] shadow-xl pointer-events-none backdrop-blur-sm border border-slate-700/80 min-w-[215px]"
              style={{
                left:
                  hoveredDaySummary.x > svgWidth * 0.58
                    ? "auto"
                    : `${hoveredDaySummary.x + 12}px`,
                right:
                  hoveredDaySummary.x > svgWidth * 0.58
                    ? `${svgWidth - hoveredDaySummary.x + 12}px`
                    : "auto",
                top: "8px",
              }}
            >
              <div className="font-bold text-slate-200 border-b border-slate-700 pb-1 mb-1.5 flex justify-between gap-2">
                <span>Date: {formatShortDate(hoveredDaySummary.period)}</span>
                <span className="text-[10px] text-slate-400">Target ≥ 1.33</span>
              </div>
              <div className="space-y-1">
                {hoveredDaySummary.items.map((item) => (
                  <div
                    key={item.parameter}
                    className="flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-1.5 truncate max-w-[155px]">
                      <span
                        className="w-2 h-2 rounded-full flex-shrink-0"
                        style={{ backgroundColor: item.color }}
                      />
                      <span className="font-mono text-[10px] truncate text-slate-200">
                        {item.parameter}
                      </span>
                    </div>
                    <span
                      className={`font-bold font-mono ${getCpkStatusColor(
                        item.cpk,
                        true
                      )}`}
                    >
                      {item.cpk.toFixed(2)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {!loading && chartGeometry.mappedSeries.length === 0 ? (
            <div className="w-full h-full flex items-center justify-center text-xs text-slate-400">
              No CPK data available for selected range
            </div>
          ) : (
            <svg
              className="w-full h-full overflow-visible"
              viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            >
              {/* Horizontal Grid Lines & Y-Axis Ticks */}
              {chartGeometry.yTicks.map((tick) => {
                const yPos = chartGeometry.getY(tick);
                const isZero = Math.abs(tick) < 0.01;
                return (
                  <g key={tick}>
                    <line
                      x1={chartGeometry.svgLeft}
                      y1={yPos}
                      x2={chartGeometry.svgRight}
                      y2={yPos}
                      stroke={isZero ? "#94a3b8" : "#6c6c6c"}
                      strokeWidth={isZero ? "1.1" : "0.8"}
                      strokeDasharray={isZero ? undefined : "8"}
                    />
                    <text
                      x={chartGeometry.svgLeft - 8}
                      y={yPos + 3.5}
                      fill={isZero ? "#334155" : "#64748b"}
                      fontWeight={isZero ? "700" : "400"}
                      fontSize="10.5"
                      textAnchor="end"
                      fontFamily="sans-serif"
                    >
                      {tick.toFixed(1)}
                    </text>
                  </g>
                );
              })}

              {/* X-Axis Bottom Frame Line */}
              <line
                x1={chartGeometry.svgLeft}
                y1={chartGeometry.svgBottom}
                x2={chartGeometry.svgRight}
                y2={chartGeometry.svgBottom}
                stroke="#cbd5e1"
                strokeWidth="1.2"
              />

              {/* Red Baseline 1.33 Line + Badge */}
              <line
                x1={chartGeometry.svgLeft}
                y1={chartGeometry.baselineY}
                x2={chartGeometry.svgRight}
                y2={chartGeometry.baselineY}
                stroke="#ef4444"
                strokeWidth="1.4"
                strokeDasharray="4,3"
              />
              <g
                transform={`translate(${chartGeometry.svgRight - 82}, ${
                  chartGeometry.baselineY - 16
                })`}
              >
                <rect width="82" height="14" rx="4" fill="#fee2e2" />
                <text
                  x="41"
                  y="10"
                  fill="#dc2626"
                  fontSize="8.5"
                  fontWeight="700"
                  textAnchor="middle"
                  fontFamily="sans-serif"
                >
                  Target : {chartGeometry.baseline}
                </text>
              </g>

              {/* Vertical Crosshair when hovering a day */}
              {hoveredDaySummary && (
                <line
                  x1={hoveredDaySummary.x}
                  y1={chartGeometry.svgTop}
                  x2={hoveredDaySummary.x}
                  y2={chartGeometry.svgBottom}
                  stroke="#94a3b8"
                  strokeWidth="1"
                  strokeDasharray="3,3"
                />
              )}

              {/* Parameter Smooth Curves + Out Spec Rate Style Dots */}
              {chartGeometry.mappedSeries.map((series) => {
                const isDimmed =
                  activeHighlight !== null &&
                  activeHighlight !== series.parameter;
                const isFocused = activeHighlight === series.parameter;

                return (
                  <g
                    key={series.parameter}
                    style={{
                      opacity: isDimmed ? 0.14 : 1,
                      transition: "opacity 150ms ease",
                    }}
                  >
                    <path
                      d={series.smoothPath}
                      fill="none"
                      stroke={series.color}
                      strokeWidth={isFocused ? "3" : "2.4"}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                    {series.coords.map((pt) => {
                      const isHoveredDay = hoverDayIdx === pt.idx;
                      return (
                        <circle
                          key={`${series.parameter}-${pt.period}`}
                          cx={pt.x}
                          cy={pt.y}
                          r={isHoveredDay ? "4.5" : isFocused ? "3.6" : "3.2"}
                          fill="#ffffff"
                          stroke={series.color}
                          strokeWidth={isHoveredDay || isFocused ? "2.4" : "2.1"}
                        />
                      );
                    })}
                  </g>
                );
              })}

              {/* X-Axis Date Labels */}
              {chartGeometry.periods.map((period, idx) => {
                const total = chartGeometry.periods.length;
                const maxLabels = Math.max(4, Math.floor(svgWidth / 68));
                const step = Math.max(1, Math.ceil(total / maxLabels));
                const isLast = idx === total - 1;
                const tooCloseToLast =
                  !isLast &&
                  total - 1 - idx < Math.max(1, Math.floor(step * 0.6));

                if ((idx % step !== 0 || tooCloseToLast) && !isLast) {
                  return null;
                }

                return (
                  <text
                    key={period}
                    x={chartGeometry.getX(idx)}
                    y="222"
                    fill={hoverDayIdx === idx ? "#1e293b" : "#64748b"}
                    fontWeight={hoverDayIdx === idx ? "700" : "400"}
                    fontSize="10.5"
                    textAnchor="middle"
                    fontFamily="sans-serif"
                  >
                    {formatShortDate(period)}
                  </text>
                );
              })}

              {/* Invisible Hover Columns for Smooth Day-by-Day Tracking */}
              {chartGeometry.periods.map((period, idx) => {
                const total = chartGeometry.periods.length;
                const colWidth =
                  total <= 1
                    ? chartGeometry.svgRight - chartGeometry.svgLeft
                    : (chartGeometry.svgRight - chartGeometry.svgLeft) /
                      (total - 1);
                const centerX = chartGeometry.getX(idx);
                const rectX = Math.max(
                  chartGeometry.svgLeft,
                  centerX - colWidth / 2
                );
                const rectW = Math.min(
                  chartGeometry.svgRight - rectX,
                  colWidth
                );

                return (
                  <rect
                    key={`hover-col-${period}`}
                    x={rectX}
                    y={chartGeometry.svgTop}
                    width={Math.max(4, rectW)}
                    height={chartGeometry.svgBottom - chartGeometry.svgTop}
                    fill="transparent"
                    className="cursor-crosshair"
                    onMouseEnter={() => setHoverDayIdx(idx)}
                    onMouseLeave={() => setHoverDayIdx(null)}
                  />
                );
              })}
            </svg>
          )}
        </div>
      </div>

      {/* Interactive Legend Pills */}
      <div className="pt-3 mt-1 border-t border-slate-100 flex flex-wrap items-center justify-start gap-2 text-xs min-h-[36px]">
        {chartGeometry.mappedSeries.map((series) => {
          const isSelected = selectedParam === series.parameter;
          const isDimmed =
            selectedParam !== null && selectedParam !== series.parameter;

          return (
            <button
              key={series.parameter}
              type="button"
              onClick={() =>
                setSelectedParam((prev) =>
                  prev === series.parameter ? null : series.parameter
                )
              }
              onMouseEnter={() => setHoveredParam(series.parameter)}
              onMouseLeave={() => setHoveredParam(null)}
              title="Click để xem riêng thông số này"
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-[11px] transition-all cursor-pointer ${
                isSelected
                  ? "bg-slate-800 text-white border-slate-800 shadow-sm"
                  : isDimmed
                  ? "bg-slate-50 text-slate-400 border-slate-200 opacity-60"
                  : "bg-[#f8fafc] hover:bg-slate-100 text-[#2b3674] border-slate-200"
              }`}
            >
              <span
                className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                style={{ backgroundColor: series.color }}
              />
              <span className="font-mono font-medium">{series.parameter}</span>
              <span
                className={`font-bold text-[10px] ${getCpkStatusColor(
                  series.avgCpk,
                  isSelected
                )}`}
              >
                ({series.avgCpk.toFixed(2)})
              </span>
            </button>
          );
        })}
      </div>
    </article>
  );
}

export default function CpkSection({
  periodType,
  periodValue,
}: CpkSectionProps) {
  const defaultRange = useMemo(
    () => getDefaultDateRange(periodType, periodValue),
    [periodType, periodValue]
  );

  return (
    <section
      aria-label="CPK Trend Charts"
      className="grid grid-cols-1 lg:grid-cols-2 gap-6"
    >
      <CpkProcessCard
        title="Reflow CPK"
        process="reflow"
        lineOptions={["All", "SMT1", "SMT2", "SMT3"]}
        defaultRange={defaultRange}
      />

      <CpkProcessCard
        title="Deflux CPK"
        process="deflux"
        lineOptions={["All", "Deflux1", "Deflux2", "Deflux3"]}
        defaultRange={defaultRange}
      />
    </section>
  );
}
