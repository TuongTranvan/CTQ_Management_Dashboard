import React, { useMemo, useState } from "react";
import * as XLSX from "xlsx";
import { PRODUCT_LINE_MACHINES } from "./FPYAVIFilters";

interface FPYAVIYeildChartProps {
  lots: any[];
  selectedLotNumber: string;
  onSelectLot: (lotNumber: string) => void;
}

interface ChartPoint {
  x: number;
  y: number;
  yieldPct: number;
  lotNumber: string;
  machineId: string;
  time: string;
  dateLabel: string;
  fullTime: string;
  color: string;
}

// Bảng màu dịu mắt, hài hòa (Muted Modern Tones)
const MACHINE_COLORS = [
  "#10B981", // Emerald dịu
  "#3B82F6", // Blue dịu
  "#F59E0B", // Amber ấm
  "#8B5CF6", // Violet nhạt
  "#EC4899", // Rose dịu
  "#06B6D4", // Cyan dịu
  "#6366F1", // Indigo nhạt
  "#84CC16", // Lime dịu
];

export const FPYAVIYeildChart: React.FC<FPYAVIYeildChartProps> = ({
  lots,
  selectedLotNumber,
  onSelectLot,
}) => {
  const [selectedMachine, setSelectedMachine] = useState<string | null>(null);
  const [hoveredPoint, setHoveredPoint] = useState<ChartPoint | null>(null);
  const [hoveredMachine, setHoveredMachine] = useState<string | null>(null);

  const width = 1120;
  const height = 285;
  const padLeft = 64;
  const padRight = 84;
  const padTop = 24;
  const padBottom = 56;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  // 1. Sắp xếp Lot theo thời gian tăng dần
  const allSortedLots = useMemo(() => {
    return [...(lots || [])].sort((a, b) =>
      String(a.start_datetime || "").localeCompare(String(b.start_datetime || ""))
    );
  }, [lots]);

  // 2. Gán màu cho từng máy
  const { machines, machineColorMap } = useMemo(() => {
    const uniqueMachines = Array.from(
      new Set(allSortedLots.map((l) => String(l.machine_id || "Unknown")))
    ).sort();

    const colorMap: Record<string, string> = {};
    uniqueMachines.forEach((m, idx) => {
      colorMap[m] = MACHINE_COLORS[idx % MACHINE_COLORS.length];
    });

    return { machines: uniqueMachines, machineColorMap: colorMap };
  }, [allSortedLots]);

  // 3. Lọc theo máy đang chọn
  const visibleLots = useMemo(() => {
    if (!selectedMachine) return allSortedLots;
    return allSortedLots.filter(
      (l) => String(l.machine_id || "Unknown") === selectedMachine
    );
  }, [allSortedLots, selectedMachine]);

  // 4. Tính trục Y gọn gàng (bước chia chẵn đẹp)
  const { minY, maxY, yTicks } = useMemo(() => {
    const maxVal = 100;
    if (visibleLots.length === 0) {
      return { minY: 75, maxY: 100, yTicks: [75, 80, 85, 90, 95, 100] };
    }

    const yields = visibleLots.map((l) =>
      Number(l.machine_yield ?? l.fpy_rate ?? l.yieldPct ?? 0)
    );
    const lowest = Math.min(...yields, 80);
    const step = lowest >= 85 ? 5 : lowest >= 65 ? 5 : 10;
    const computedMin = Math.max(0, Math.floor((lowest - 2) / step) * step);

    const ticks: number[] = [];
    for (let v = computedMin; v <= maxVal; v += step) {
      ticks.push(v);
    }
    if (ticks[ticks.length - 1] < maxVal) ticks.push(maxVal);

    return { minY: computedMin, maxY: maxVal, yTicks: ticks };
  }, [visibleLots]);

  const yPos = (val: number) => {
    const clamped = Math.max(minY, Math.min(maxY, val));
    const span = maxY - minY || 1;
    return padTop + plotH - ((clamped - minY) / span) * plotH;
  };

  const xPos = (idx: number, total: number) => {
    if (total <= 1) return padLeft + plotW / 2;
    return padLeft + (idx / (total - 1)) * plotW;
  };

  // 5. Tạo điểm và tách đường theo từng máy
  const { allPoints, machineLines } = useMemo(() => {
    const total = visibleLots.length;
    const pts: ChartPoint[] = visibleLots.map((l, i) => {
      const yieldPct = Number(l.machine_yield ?? l.fpy_rate ?? l.yieldPct ?? 0);
      const rawTime = String(l.start_datetime || l.updated_at || "");
      const timeStr =
        rawTime.length >= 16 ? rawTime.slice(11, 16) : rawTime.slice(0, 5);
      // Tách DD/MM từ YYYY-MM-DD
      const dateLabel =
        rawTime.length >= 10 ? `${rawTime.slice(8, 10)}/${rawTime.slice(5, 7)}` : "";
      const fullTime = rawTime.replace("T", " ").slice(0, 16);
      const machineId = String(l.machine_id || "Unknown");

      return {
        x: xPos(i, total),
        y: yPos(yieldPct),
        yieldPct,
        lotNumber: String(l.lot_number || ""),
        machineId,
        time: timeStr,
        dateLabel,
        fullTime,
        color: machineColorMap[machineId] || "#10B981",
      };
    });

    const grouped: Record<string, ChartPoint[]> = {};
    pts.forEach((p) => {
      if (!grouped[p.machineId]) grouped[p.machineId] = [];
      grouped[p.machineId].push(p);
    });

    const lines = Object.entries(grouped).map(([machineId, mPoints]) => ({
      machineId,
      color: machineColorMap[machineId] || "#10B981",
      polylinePts: mPoints.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" "),
    }));

    return { allPoints: pts, machineLines: lines };
  }, [visibleLots, minY, maxY, machineColorMap]);

  // 6. Xuất Excel toàn bộ các điểm (dots) đang hiển thị trên biểu đồ
  const handleExportExcel = () => {
    if (!visibleLots || visibleLots.length === 0) return;

    const rows = visibleLots.map((l, idx) => {
      const machineId = String(l.machine_id || "");
      const lineName = PRODUCT_LINE_MACHINES.siplet.includes(machineId)
        ? "Siplet"
        : PRODUCT_LINE_MACHINES.monaco.includes(machineId)
        ? "Monaco"
        : "AVI";

      const total = Number(l.total_units ?? 0);
      const fail = Number(l.total_reject_units ?? 0);
      const pass = Math.max(0, total - fail);
      const yieldPct = Number(l.machine_yield ?? l.fpy_rate ?? l.yieldPct ?? 0);
      const startTime = String(l.start_datetime || "")
        .replace("T", " ")
        .slice(0, 19);
      const endTime = String(l.end_datetime || "")
        .replace("T", " ")
        .slice(0, 19);

      return {
        STT: idx + 1,
        "Mã Lot": l.lot_number || "",
        "Máy AVI": machineId,
        "Dòng sản phẩm": lineName,
        "Nguồn dữ liệu": l.folder_type || "LotRec",
        "Device (Jobspec)": l.jobspec || l.handler_pkg || "",
        "Tổng kiểm tra": total,
        Pass: pass,
        "Fail (NG)": fail,
        "Machine Yield (%)": Number(yieldPct.toFixed(2)),
        "Trạng thái": yieldPct >= 85 ? "Đạt (>=85%)" : "Thấp (<85%)",
        "Thời gian bắt đầu": startTime,
        "Thời gian kết thúc": endTime,
      };
    });

    const worksheet = XLSX.utils.json_to_sheet(rows);
    worksheet["!cols"] = [
      { wch: 6 },
      { wch: 18 },
      { wch: 12 },
      { wch: 14 },
      { wch: 16 },
      { wch: 28 },
      { wch: 14 },
      { wch: 12 },
      { wch: 12 },
      { wch: 18 },
      { wch: 15 },
      { wch: 20 },
      { wch: 20 },
    ];

    const workbook = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(workbook, worksheet, "Yield_Chart_Data");

    const today = new Date().toISOString().slice(0, 10);
    const machineSuffix = selectedMachine ? `_${selectedMachine}` : "";
    XLSX.writeFile(workbook, `FPY_AVI_Yield${machineSuffix}_${today}.xlsx`);
  };

  // Giãn nhãn trục X tối đa ~10 mốc để luôn thoáng
  const labelStep = Math.max(1, Math.ceil(allPoints.length / 10));
  const targetVal = 85;
  const targetY = yPos(targetVal);
  const focusMachine = hoveredMachine || hoveredPoint?.machineId || selectedMachine;

  return (
    <section
      aria-label="Biểu đồ đường Yield theo thời gian Lot lên máy"
      className="bg-white border border-slate-200/80 rounded-lg p-5 flex flex-col gap-4"
    >
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-slate-800">
            Biểu đồ Yield theo thời gian Lot lên máy
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Di chuột vào điểm để xem chi tiết · Bấm vào tên máy để lọc riêng
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Thanh chọn máy gọn nhẹ */}
          {machines.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setSelectedMachine(null)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition-colors cursor-pointer ${
                  selectedMachine === null
                    ? "bg-slate-800 text-white"
                    : "bg-slate-100 text-slate-500 hover:bg-slate-200/70"
                }`}
              >
                Tất cả ({machines.length})
              </button>

              {machines.map((mId) => {
                const isSelected = selectedMachine === mId;
                const isDimmed = selectedMachine !== null && !isSelected;

                return (
                  <button
                    key={mId}
                    type="button"
                    onClick={() => setSelectedMachine(isSelected ? null : mId)}
                    onMouseEnter={() => !selectedMachine && setHoveredMachine(mId)}
                    onMouseLeave={() => setHoveredMachine(null)}
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-medium transition-all cursor-pointer border ${
                      isSelected
                        ? "bg-slate-50 border-slate-300 text-slate-800"
                        : "bg-white border-slate-200/80 text-slate-600 hover:bg-slate-50"
                    } ${isDimmed ? "opacity-40" : "opacity-100"}`}
                  >
                    <span
                      className="w-2 h-2 rounded-full shrink-0"
                      style={{ backgroundColor: machineColorMap[mId] }}
                    />
                    <span>{mId}</span>
                  </button>
                );
              })}
            </div>
          )}

          {/* Nút Xuất Excel dữ liệu từng dot trên biểu đồ */}
          <button
            type="button"
            onClick={handleExportExcel}
            disabled={visibleLots.length === 0}
            title="Xuất dữ liệu biểu đồ ra file Excel"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-emerald-700 text-white text-xs font-semibold hover:bg-emerald-800 disabled:opacity-50 transition-colors cursor-pointer"
          >
            <i className="fas fa-file-excel text-xs" aria-hidden="true" />
            <span>Xuất Excel ({visibleLots.length})</span>
          </button>
        </div>
      </div>

      {/* Khu vực biểu đồ */}
      <div className="relative w-full overflow-x-auto">
        {allPoints.length === 0 ? (
          <p className="py-10 text-center text-sm text-slate-400">
            Không có dữ liệu Lot để vẽ biểu đồ.
          </p>
        ) : (
          <div className="relative min-w-[760px]">
            <svg
              viewBox={`0 0 ${width} ${height}`}
              className="w-full h-auto select-none"
              role="img"
              aria-label="Biểu đồ đường tỷ lệ Yield của từng Lot"
              onMouseLeave={() => {
                setHoveredPoint(null);
                setHoveredMachine(null);
              }}
            >
              {/* Tô nền đỏ cực nhạt cho vùng dưới Target 80% */}
              {targetVal > minY && targetVal <= maxY && (
                <rect
                  x={padLeft}
                  y={targetY}
                  width={plotW}
                  height={padTop + plotH - targetY}
                  fill="#FEF2F2"
                  fillOpacity="0.55"
                />
              )}

              {/* Lưới ngang trục Y */}
              {yTicks.map((tick) => {
                const y = yPos(tick);
                return (
                  <g key={tick}>
                    <line
                      x1={padLeft}
                      y1={y}
                      x2={width - padRight}
                      y2={y}
                      stroke="#F1F5F9"
                      strokeWidth={1}
                    />
                    <text
                      x={padLeft - 10}
                      y={y + 4}
                      textAnchor="end"
                      fill="#94A3B8"
                      fontSize="11"
                      fontFamily="monospace"
                    >
                      {tick}%
                    </text>
                  </g>
                );
              })}

              {/* Đường Target 80% */}
              {targetVal >= minY && targetVal <= maxY && (
                <g>
                  <line
                    x1={padLeft}
                    y1={targetY}
                    x2={width - padRight}
                    y2={targetY}
                    stroke="#F87171"
                    strokeWidth={1.2}
                    strokeDasharray="4 4"
                  />
                  <text
                    x={width - padRight + 8}
                    y={targetY + 4}
                    textAnchor="start"
                    fill="#EF4444"
                    fontSize="10.5"
                    fontWeight="500"
                    fontFamily="monospace"
                  >
                    Target {targetVal}%
                  </text>
                </g>
              )}

              {/* Đường thẳng từng máy */}
              {machineLines.map((line) => {
                const isDimmed =
                  focusMachine !== null && focusMachine !== line.machineId;
                const isFocused = focusMachine === line.machineId;

                return (
                  <g
                    key={line.machineId}
                    className="transition-opacity duration-150"
                    style={{ opacity: isDimmed ? 0.16 : 1 }}
                  >
                    <polyline
                      points={line.polylinePts}
                      fill="none"
                      stroke={line.color}
                      strokeWidth={isFocused ? 2.6 : 2}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </g>
                );
              })}

              {/* Nhãn trục X: Dòng 1 hiện giờ (HH:mm), Dòng 2 hiện ngày/tháng (DD/MM) */}
              {allPoints.map((p, idx) => {
                if (idx % labelStep !== 0 && idx !== allPoints.length - 1) {
                  return null;
                }
                return (
                  <g key={`x-lbl-${idx}`}>
                    <text
                      x={p.x}
                      y={padTop + plotH + 20}
                      textAnchor="middle"
                      fill="#475569"
                      fontSize="10.5"
                      fontWeight="500"
                      fontFamily="monospace"
                    >
                      {p.time}
                    </text>
                    {p.dateLabel && (
                      <text
                        x={p.x}
                        y={padTop + plotH + 34}
                        textAnchor="middle"
                        fill="#94A3B8"
                        fontSize="10"
                        fontFamily="monospace"
                      >
                        {p.dateLabel}
                      </text>
                    )}
                  </g>
                );
              })}

              {/* Luôn hiển thị đầy đủ các chấm tròn lõi trắng viền màu */}
              {allPoints.map((p, idx) => {
                const isSelected = p.lotNumber === selectedLotNumber;
                const isHovered =
                  hoveredPoint?.lotNumber === p.lotNumber &&
                  hoveredPoint?.machineId === p.machineId;
                const isLowYield = p.yieldPct < 85;
                const isDimmed =
                  focusMachine !== null && focusMachine !== p.machineId;

                const dotColor = isLowYield ? "#EF4444" : p.color;

                return (
                  <g
                    key={`${p.lotNumber}-${idx}`}
                    className="cursor-pointer transition-opacity duration-150"
                    style={{ opacity: isDimmed ? 0.16 : 1 }}
                    onClick={() => onSelectLot(p.lotNumber)}
                    onMouseEnter={() => {
                      setHoveredPoint(p);
                      if (!selectedMachine) setHoveredMachine(p.machineId);
                    }}
                  >
                    {(isSelected || isHovered) && (
                      <>
                        <line
                          x1={p.x}
                          y1={padTop}
                          x2={p.x}
                          y2={padTop + plotH}
                          stroke="#CBD5E1"
                          strokeWidth="1"
                          strokeDasharray="3 3"
                        />
                        <circle
                          cx={p.x}
                          cy={p.y}
                          r="9"
                          fill={dotColor}
                          fillOpacity="0.16"
                        />
                      </>
                    )}

                    <circle
                      cx={p.x}
                      cy={p.y}
                      r={isSelected || isHovered ? 4.8 : isLowYield ? 3.8 : 3.2}
                      fill={isLowYield ? "#EF4444" : "#FFFFFF"}
                      stroke={dotColor}
                      strokeWidth="2"
                    />

                    {/* Vùng bắt sự kiện chuột rộng để hover cực nhạy */}
                    <circle
                      cx={p.x}
                      cy={p.y}
                      r="14"
                      fill="transparent"
                    />
                  </g>
                );
              })}
            </svg>

            {/* Tooltip thông minh không bao giờ bị cắt viền */}
            {hoveredPoint && (() => {
              const xRatio = hoveredPoint.x / width;
              const isNearTop = hoveredPoint.y < padTop + 75;
              const translateX =
                xRatio < 0.12 ? "0%" : xRatio > 0.88 ? "-100%" : "-50%";

              return (
                <div
                  className="pointer-events-none absolute z-30 rounded-md bg-slate-800/95 px-3 py-2 text-xs text-white shadow-lg border border-slate-700/80 whitespace-nowrap"
                  style={{
                    left: `${xRatio * 100}%`,
                    top: `${(hoveredPoint.y / height) * 100}%`,
                    transform: `translate(${translateX}, ${
                      isNearTop ? "14px" : "calc(-100% - 14px)"
                    })`,
                  }}
                >
                  <div className="flex items-center gap-1.5 font-semibold border-b border-slate-700 pb-1 mb-1">
                    <span
                      className="w-2 h-2 rounded-full shrink-0"
                      style={{ backgroundColor: hoveredPoint.color }}
                    />
                    <span>{hoveredPoint.lotNumber}</span>
                    <span className="text-slate-400 font-normal">
                      ({hoveredPoint.machineId})
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-4 text-[11px]">
                    <span className="text-slate-300 font-mono">
                      {hoveredPoint.fullTime}
                    </span>
                    <span
                      className={`font-mono font-semibold ${
                        hoveredPoint.yieldPct < 85 ? "text-red-400" : "text-emerald-400"
                      }`}
                    >
                      {hoveredPoint.yieldPct.toFixed(2)}%
                    </span>
                  </div>
                </div>
              );
            })()}
          </div>
        )}
      </div>
    </section>
  );
};
