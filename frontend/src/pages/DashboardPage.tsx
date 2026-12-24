import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";

import SummaryCards from "../components/monaco/dashboard/summaryCards";
import UploadRate from "../components/monaco/dashboard/UploadRate";
import OutSpecRate from "../components/monaco/dashboard/OutSpecRate";
import Cpk from "../components/monaco/dashboard/Cpk";
import OutSpecTable from "../components/monaco/dashboard/OutSpecTable";

interface LayoutContext {
  isSidebarOpen: boolean;
  toggleSidebar: () => void;
}

// Lấy tháng hiện tại theo giờ local
function getCurrentMonth(): string {
  const now = new Date();

  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");

  return `${year}-${month}`;
}

// Lấy tuần ISO hiện tại (thứ Hai đến Chủ nhật)
function getCurrentWeek(): string {
  const now = new Date();

  // Dùng UTC để tính chính xác ISO week
  const date = new Date(
    Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  );

  // ISO week: thứ Hai là ngày đầu tuần
  const day = date.getUTCDay() || 7;

  // Chuyển về thứ Năm để xác định ISO week-year
  date.setUTCDate(date.getUTCDate() + 4 - day);

  const year = date.getUTCFullYear();

  const yearStart = new Date(Date.UTC(year, 0, 1));

  const week = Math.ceil(
    ((date.getTime() - yearStart.getTime()) / 86400000 + 1) / 7
  );

  return `${year}-W${String(week).padStart(2, "0")}`;
}

export default function DashboardPage() {
  const { isSidebarOpen, toggleSidebar } = useOutletContext<LayoutContext>();

  const [periodType, setPeriodType] = useState<"month" | "week">("month");
  const [periodValue, setPeriodValue] = useState(getCurrentMonth);

  const [loading, setLoading] = useState(true);

  // Chỉ chạy khi mở trang lần đầu
  useEffect(() => {
    const timer = setTimeout(() => {
      setLoading(false);
    }, 2500);

    return () => clearTimeout(timer);
  }, []);

  return (
    <div
      className={`flex-1 flex flex-col min-w-0 overflow-y-auto ${
        loading ? "pointer-events-none" : ""
      }`}
    >
      {loading && (
        <div className="fixed inset-0 z-[99999] bg-[#f4f7fe] flex items-center justify-center">
          <div className="flex flex-col items-center gap-6">
            <div className="w-16 h-16 border-[5px] border-slate-200 border-t-[#4318ff] rounded-full animate-spin" />

            <div className="text-[#1b2559] font-semibold text-lg">
              Loading Dashboard...
            </div>
          </div>
        </div>
      )}

      <header className="pt-6 px-6 lg:px-8 pb-3 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <button
            type="button"
            onClick={toggleSidebar}
            title={isSidebarOpen ? "Ẩn menu" : "Mở menu"}
            className="w-10 h-10 rounded-xl bg-white border border-slate-200/80 shadow-sm flex items-center justify-center text-[#1b2559] hover:text-[#4318ff] hover:border-[#4318ff]/30 transition-all cursor-pointer flex-shrink-0"
          >
            <i
              className={`fa-solid ${
                isSidebarOpen ? "fa-indent" : "fa-bars"
              } text-sm`}
            />
          </button>

          <div>
            <nav
              aria-label="Breadcrumb"
              className="text-xs font-semibold text-[#707eae] mb-1"
            >
              <ol className="inline-flex items-center space-x-1">
                <li className="hover:underline cursor-pointer">
                  CTQ Monitoring
                </li>

                <span>/</span>

                <li className="text-[#2b3674]">Dashboard</li>
              </ol>
            </nav>

            <h1 className="text-2xl lg:text-3xl font-extrabold text-[#1b2559] tracking-tight">
              Main Dashboard
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={periodType}
            onChange={(e) => {
              const type = e.target.value as "month" | "week";

              setPeriodType(type);

              if (type === "month") {
                setPeriodValue(getCurrentMonth());
              } else {
                setPeriodValue(getCurrentWeek());
              }
            }}
            className="min-w-[110px] px-4 pr-8 py-2 rounded-xl border bg-white"
          >
            <option value="month">Month</option>
            <option value="week">Week</option>
          </select>

          {periodType === "month" ? (
            <input
              type="month"
              value={periodValue}
              onChange={(e) => setPeriodValue(e.target.value)}
              className="px-3 py-2 rounded-xl border"
            />
          ) : (
            <input
              type="week"
              value={periodValue}
              onChange={(e) => setPeriodValue(e.target.value)}
              className="px-3 py-2 rounded-xl border"
            />
          )}
        </div>
      </header>

        <main className="flex-1 p-6 lg:p-8 pt-2 space-y-6 max-w-[1600px] w-full mx-auto">
          <SummaryCards
            periodType={periodType}
            periodValue={periodValue}
          />

          <UploadRate
            periodType={periodType}
            periodValue={periodValue}
          />

          <OutSpecRate
            periodType={periodType}
            periodValue={periodValue}
          />

          <OutSpecTable
            periodType={periodType}
            periodValue={periodValue}
          />

          <Cpk 
            periodType={periodType}
            periodValue={periodValue}
          />
        </main>
    </div>
  );
}
