import React, { useMemo } from "react";

interface FPYAVIYeildChartProps {
  lots: any[];
  selectedLotNumber: string;
  onSelectLot: (lotNumber: string) => void;
}

export const FPYAVIYeildChart: React.FC<FPYAVIYeildChartProps> = ({
  lots,
  selectedLotNumber,
  onSelectLot,
}) => {
  const width = 1120;
  const height = 280;
  const padLeft = 96;
  const padRight = 96;
  const padTop = 28;
  const padBottom = 56;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  // Sắp xếp các Lot theo thời gian start_datetime tăng dần từ trái sang phải
  const sortedLots = useMemo(() => {
    return [...(lots || [])].sort((a, b) =>
      String(a.start_datetime || "").localeCompare(String(b.start_datetime || ""))
    );
  }, [lots]);

  // Tính khoảng trục Y động dựa trên giá trị machine_yield thực tế
  const { minY, maxY, yTicks } = useMemo(() => {
    const maxVal = 100;
    if (sortedLots.length === 0) {
      return {
        minY: 80,
        maxY: 100,
        yTicks: Array.from({ length: 5 }, (_, i) => 80 + i * 5),
      };
    }

    const yields = sortedLots.map((l) =>
      Number(l.machine_yield ?? l.fpy_rate ?? l.yieldPct ?? 0)
    );
    const lowest = Math.min(...yields, 80); // Bao gồm mốc mục tiêu 80%

    const range = maxVal - lowest;
    const stepRaw = range <= 5 ? 1 : range <= 15 ? 2 : range <= 40 ? 5 : 10;
    const computedMin = Math.max(
      0,
      Math.floor((lowest - stepRaw * 0.5) / stepRaw) * stepRaw
    );

    const tickCount = 6;
    const tickStep = (maxVal - computedMin) / (tickCount - 1);
    const ticks = Array.from({ length: tickCount }, (_, i) =>
      Number((computedMin + i * tickStep).toFixed(1))
    );

    return {
      minY: computedMin,
      maxY: maxVal,
      yTicks: ticks,
    };
  }, [sortedLots]);

  const yPos = (val: number) => {
    const clamped = Math.max(minY, Math.min(maxY, val));
    const span = maxY - minY || 1;
    return padTop + plotH - ((clamped - minY) / span) * plotH;
  };

  const xPos = (idx: number) => {
    if (sortedLots.length <= 1) return padLeft + plotW / 2;
    return padLeft + (idx / (sortedLots.length - 1)) * plotW;
  };

  const points = sortedLots.map((l, i) => {
    const yieldPct = Number(l.machine_yield ?? l.fpy_rate ?? l.yieldPct ?? 0);
    const rawTime = String(l.start_datetime || l.updated_at || "");
    // Cắt lấy giờ:phút (HH:mm) từ chuỗi ISO datetime (VD: 2026-12-15T08:30:00 -> 08:30)
    const timeStr = rawTime.length >= 16 ? rawTime.slice(11, 16) : rawTime.slice(0, 5);

    return {
      x: xPos(i),
      y: yPos(yieldPct),
      yieldPct,
      lotNumber: l.lot_number || "",
      machineId: l.machine_id || "",
      time: timeStr,
    };
  });

  const polylinePts = points
    .map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`)
    .join(" ");
  const areaPts =
    points.length > 0
      ? `${points[0].x.toFixed(1)},${(padTop + plotH).toFixed(1)} ${polylinePts} ${points[
          points.length - 1
        ].x.toFixed(1)},${(padTop + plotH).toFixed(1)}`
      : "";

  const targetVal = 80;
  const targetY = yPos(targetVal);

  return (
    <section
      aria-label="Biểu đồ đường Yield theo thời gian Lot lên máy"
      className="bg-white border border-slate-200 rounded-md p-6 flex flex-col gap-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h2 className="text-lg font-bold text-slate-900">
            Biểu đồ đường Yield theo thời gian Lot lên máy
          </h2>
          <p className="text-xs text-slate-500">
            Theo dõi tỷ lệ Machine Yield (%) của từng Lot so với ngưỡng mục tiêu {targetVal.toFixed(1)}%
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <div className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-700" />
            <span className="text-xs font-semibold text-slate-600">Đạt (≥80%)</span>
          </div>
          {/* <div className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-amber-600" />
            <span className="text-xs font-semibold text-slate-600">Cảnh báo (96.5–98%)</span>
          </div> */}
          <div className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-red-700" />
            <span className="text-xs font-semibold text-slate-600">Thấp (&lt;80%)</span>
          </div>
        </div>
      </div>

      <div className="w-full overflow-x-auto">
        {points.length === 0 ? (
          <p className="py-8 text-center text-sm text-slate-500">
            Không có dữ liệu Lot để vẽ biểu đồ.
          </p>
        ) : (
          <svg
            viewBox={`0 0 ${width} ${height}`}
            className="w-full h-auto min-w-[760px]"
            role="img"
            aria-label="Biểu đồ đường tỷ lệ Yield của từng Lot"
          >
            <defs>
              <linearGradient id="yieldAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="#047857" stopOpacity="0.14" />
                <stop offset="100%" stopColor="#047857" stopOpacity="0.01" />
              </linearGradient>
            </defs>

            {yTicks.map((tick) => {
              const y = yPos(tick);
              return (
                <g key={tick}>
                  <line
                    x1={padLeft}
                    y1={y}
                    x2={width - padRight}
                    y2={y}
                    stroke="#E2E8F0"
                    strokeWidth={1}
                    strokeDasharray="3 3"
                  />
                  <text
                    x={padLeft - 10}
                    y={y + 4}
                    textAnchor="end"
                    fill="#475569"
                    fontSize="12"
                    fontWeight="400"
                    fontFamily="monospace"
                  >
                    {Number.isInteger(tick) ? `${tick}%` : `${tick.toFixed(1)}%`}
                  </text>
                </g>
              );
            })}

            {targetVal >= minY && targetVal <= maxY && (
              <g>
                <line
                  x1={padLeft}
                  y1={targetY}
                  x2={width - padRight}
                  y2={targetY}
                  stroke="#4F46E5"
                  strokeWidth={1.5}
                  strokeDasharray="6 4"
                />
                <text
                  x={width - padRight + 8}
                  y={targetY + 4}
                  textAnchor="start"
                  fill="#4F46E5"
                  fontSize="11"
                  fontWeight="600"
                  fontFamily="monospace"
                >
                  Target {targetVal}%
                </text>
              </g>
            )}

            <polygon points={areaPts} fill="url(#yieldAreaGrad)" />
            <polyline
              points={polylinePts}
              fill="none"
              stroke="#047857"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />

            {points.map((p, idx) => {
              const isSelected = p.lotNumber === selectedLotNumber;
              let dotFill = "#047857";
              if (p.yieldPct < 96.5) dotFill = "#B91C1C";
              else if (p.yieldPct < 98.0) dotFill = "#B45309";

              const shortLot = p.lotNumber.replace("LOT-", "");

              return (
                <g
                  key={`${p.lotNumber}-${idx}`}
                  className="cursor-pointer"
                  onClick={() => onSelectLot(p.lotNumber)}
                >
                  <line
                    x1={p.x}
                    y1={p.y}
                    x2={p.x}
                    y2={padTop + plotH}
                    stroke="#CBD5E1"
                    strokeWidth="1"
                    strokeDasharray="2 3"
                  />
                  {isSelected && (
                    <circle
                      cx={p.x}
                      cy={p.y}
                      r="10"
                      fill={dotFill}
                      fillOpacity="0.18"
                    />
                  )}
                  <circle
                    cx={p.x}
                    cy={p.y}
                    r={isSelected ? 6 : 5}
                    fill={dotFill}
                    stroke="#FFFFFF"
                    strokeWidth="2"
                  />
                  <text
                    x={p.x}
                    y={p.y - 12}
                    textAnchor="middle"
                    fill={dotFill}
                    fontSize="12"
                    fontWeight="700"
                    fontFamily="monospace"
                  >
                    {p.yieldPct.toFixed(2)}%
                  </text>
                  <text
                    x={p.x}
                    y={padTop + plotH + 18}
                    textAnchor="middle"
                    fill="#0F172A"
                    fontSize="11"
                    fontWeight="600"
                    fontFamily="monospace"
                  >
                    {p.time}
                  </text>
                  <text
                    x={p.x}
                    y={padTop + plotH + 34}
                    textAnchor="middle"
                    fill="#475569"
                    fontSize="11"
                  >
                    {shortLot} ({p.machineId})
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>
    </section>
  );
};
