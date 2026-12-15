import { useEffect, useMemo, useState } from "react";
import { useOutletContext } from "react-router-dom";
import {
  getDashboardSummary,
  getLotDetail,
  getLotList,
  getMachineSummary,
  syncAviFiles,
  type FPYAVIQueryParams,
} from "../api/data_storage/FPY_AVI_api";
import {
  FPYAVIFilters,
  type FPYAVIFilterState,
} from "../components/FPY_AVI/FPYAVIFilters";
import { FPYAVILotDetail } from "../components/FPY_AVI/FPYAVILotDetail";
import { FPYAVILotTable } from "../components/FPY_AVI/FPYAVILotTable";
import { FPYAVIMachineCards } from "../components/FPY_AVI/FPYAVIMachineCards";
import { FPYAVISummaryCards } from "../components/FPY_AVI/FPYAVISummaryCards";
import { FPYAVIYeildChart } from "../components/FPY_AVI/FPYAVIYeildChart";

interface LayoutContext {
  isSidebarOpen: boolean;
  toggleSidebar: () => void;
}

// Hàm lấy ngày/tuần/tháng hiện tại theo giờ địa phương
function getDefaultFilterState(): FPYAVIFilterState {
  const now = new Date();
  const yyyy = now.getFullYear();
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const dd = String(now.getDate()).padStart(2, "0");
  const todayStr = `${yyyy}-${mm}-${dd}`;

  // Tính tuần ISO hiện tại (YYYY-Www)
  const tempDate = new Date(
    Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  );
  const dayNum = tempDate.getUTCDay() || 7;
  tempDate.setUTCDate(tempDate.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(tempDate.getUTCFullYear(), 0, 1));
  const weekNo = Math.ceil(
    ((tempDate.getTime() - yearStart.getTime()) / 86400000 + 1) / 7
  );
  const currentWeek = `${tempDate.getUTCFullYear()}-W${String(weekNo).padStart(
    2,
    "0"
  )}`;

  return {
    period: "daily",
    startDate: todayStr,
    endDate: todayStr,
    week: currentWeek,
    month: `${yyyy}-${mm}`,
    machineId: "all",
  };
}

export default function FPYAVIDashboardPage() {
  // Lấy state đóng/mở Sidebar từ MainLayout
  const { isSidebarOpen, toggleSidebar } = useOutletContext<LayoutContext>();

  const [filters, setFilters] =
    useState<FPYAVIFilterState>(getDefaultFilterState);
  const [selectedLotNumber, setSelectedLotNumber] = useState<string>("");

  // State dữ liệu từ API
  const [summaryData, setSummaryData] = useState<any>(null);
  const [machinesData, setMachinesData] = useState<any[]>([]);
  const [lotsData, setLotsData] = useState<any[]>([]);
  const [lotDetailData, setLotDetailData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(false);

  // Rút trích danh sách mã máy từ dữ liệu trả về để truyền vào dropdown Filter
  const machineOptions = useMemo(() => {
    const ids = machinesData
      .map((m) => m.machine_id || m.id)
      .filter((id): id is string => Boolean(id));
    return Array.from(new Set(ids));
  }, [machinesData]);

  // Chuyển đổi state UI sang params gọi FastAPI
  const buildApiParams = (): FPYAVIQueryParams => {
    const machineParam =
      filters.machineId === "all" ? undefined : filters.machineId;

    const todayStr = getDefaultFilterState().startDate;

    if (filters.period === "daily") {
      if (filters.startDate === todayStr) {
        return {
          period: "daily",
          machine_id: machineParam,
        };
      }
      return {
        period: "custom",
        start_date: filters.startDate,
        end_date: filters.startDate,
        machine_id: machineParam,
      };
    }

    if (filters.period === "custom") {
      return {
        period: "custom",
        start_date: filters.startDate,
        end_date: filters.endDate,
        machine_id: machineParam,
      };
    }

    if (filters.period === "weekly") {
      return {
        period: "weekly",
        week: filters.week,
        machine_id: machineParam,
      };
    }

    return {
      period: "monthly",
      month: filters.month,
      machine_id: machineParam,
    };
  };

  const loadDashboardData = async () => {
    setLoading(true);
    try {
      const apiParams = buildApiParams();
      const machineSummaryParams: FPYAVIQueryParams = {
        ...apiParams,
        machine_id: undefined,
      };

      const [summary, machines, lots] = await Promise.all([
        getDashboardSummary(apiParams),
        getMachineSummary(machineSummaryParams),
        getLotList({ ...apiParams, limit: 100 }),
      ]);

      setSummaryData(summary);
      setMachinesData(
        Array.isArray(machines) ? machines : machines?.items || []
      );

      const normalizedLots = Array.isArray(lots) ? lots : lots?.items || [];
      setLotsData(normalizedLots);

      if (normalizedLots.length > 0) {
        setSelectedLotNumber((prev) =>
          normalizedLots.some((x: any) => x.lot_number === prev)
            ? prev
            : normalizedLots[0].lot_number
        );
      } else {
        setSelectedLotNumber("");
        setLotDetailData(null);
      }
    } catch (error) {
      console.error("Failed to load FPY AVI dashboard:", error);
    } finally {
      setLoading(false);
    }
  };

  const loadLotDetail = async (lotNumber: string) => {
    if (!lotNumber) return;
    try {
      const machineParam =
        filters.machineId === "all" ? undefined : filters.machineId;
      const detail = await getLotDetail(lotNumber, machineParam);
      setLotDetailData(detail);
    } catch (error) {
      console.error("Failed to load lot detail:", error);
    }
  };

  useEffect(() => {
    loadDashboardData();
  }, [
    filters.period,
    filters.startDate,
    filters.endDate,
    filters.week,
    filters.month,
    filters.machineId,
  ]);

  useEffect(() => {
    if (selectedLotNumber) {
      loadLotDetail(selectedLotNumber);
    }
  }, [selectedLotNumber, filters.machineId]);

  const handleFilterChange = (next: Partial<FPYAVIFilterState>) => {
    setFilters((prev) => ({ ...prev, ...next }));
  };

  const handleRefresh = async () => {
    await syncAviFiles(
      filters.machineId === "all" ? undefined : filters.machineId
    );
    await loadDashboardData();
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F6FBF2] text-slate-900">
      <FPYAVIFilters
        filters={filters}
        machines={machineOptions}
        loading={loading}
        isSidebarOpen={isSidebarOpen}
        onToggleSidebar={toggleSidebar}
        onChange={handleFilterChange}
        onRefresh={handleRefresh}
      />

      <main className="flex-1 p-6 max-w-[1440px] w-full mx-auto flex flex-col gap-6">
        <FPYAVISummaryCards
          data={summaryData}
          fallbackMachineCount={machinesData.length}
          fallbackAlertLotsCount={
            lotsData.filter((l) => Number(l.machine_yield ?? 100) < 80.0).length
          }
          loading={loading}
        />

        <FPYAVIMachineCards
          machines={machinesData}
          selectedMachineId={filters.machineId}
          loading={loading}
          onSelectMachine={(machineId) => handleFilterChange({ machineId })}
        />

        <FPYAVIYeildChart
          lots={lotsData}
          selectedLotNumber={selectedLotNumber}
          onSelectLot={setSelectedLotNumber}
        />

        <FPYAVILotTable
          lots={lotsData}
          selectedLotNumber={selectedLotNumber}
          onSelectLot={setSelectedLotNumber}
        >
          <FPYAVILotDetail detail={lotDetailData} />
        </FPYAVILotTable>
      </main>
    </div>
  );
}
