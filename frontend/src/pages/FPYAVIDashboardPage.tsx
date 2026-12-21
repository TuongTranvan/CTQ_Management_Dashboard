import { useEffect, useMemo, useRef, useState } from "react";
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
  PRODUCT_LINE_MACHINES,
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

function getDefaultFilterState(): FPYAVIFilterState {
  const now = new Date();
  const yyyy = now.getFullYear();
  const mm = String(now.getMonth() + 1).padStart(2, "0");
  const dd = String(now.getDate()).padStart(2, "0");
  const todayStr = `${yyyy}-${mm}-${dd}`;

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
    productLine: "all",
    device: "all",
    folderType: "all",
    machineId: "all",
  };
}

export default function FPYAVIDashboardPage() {
  const { isSidebarOpen, toggleSidebar } = useOutletContext<LayoutContext>();

  const [filters, setFilters] =
    useState<FPYAVIFilterState>(getDefaultFilterState);
  const [selectedLotNumber, setSelectedLotNumber] = useState<string>("");

  const [rawSummaryData, setRawSummaryData] = useState<any>(null);
  const [rawMachinesData, setRawMachinesData] = useState<any[]>([]);
  const [rawLotsData, setRawLotsData] = useState<any[]>([]);
  const [lotDetailData, setLotDetailData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(false);

  const matchesProductLine = (machineId: string) => {
    if (filters.productLine === "all") return true;
    const allowedMachines = PRODUCT_LINE_MACHINES[filters.productLine] || [];
    return allowedMachines.includes(machineId);
  };

  // 1. Danh sách máy theo Siplet / Monaco
  const filteredMachinesData = useMemo(() => {
    return rawMachinesData.filter((m) =>
      matchesProductLine(String(m.machine_id || ""))
    );
  }, [rawMachinesData, filters.productLine]);

  const machineOptions = useMemo(() => {
    const fromData = filteredMachinesData
      .map((m) => String(m.machine_id || ""))
      .filter(Boolean);

    const preset =
      filters.productLine === "all"
        ? [
            ...PRODUCT_LINE_MACHINES.siplet,
            ...PRODUCT_LINE_MACHINES.monaco,
          ]
        : PRODUCT_LINE_MACHINES[filters.productLine];

    return Array.from(new Set([...preset, ...fromData])).sort();
  }, [filteredMachinesData, filters.productLine]);

  // 2. Danh sách Device (jobspec / handler_pkg) bên trong Siplet hoặc Monaco
  const deviceOptions = useMemo(() => {
    const set = new Set<string>();
    rawLotsData.forEach((l) => {
      if (!matchesProductLine(String(l.machine_id || ""))) return;
      if (
        filters.machineId !== "all" &&
        String(l.machine_id || "") !== filters.machineId
      ) {
        return;
      }
      const dev = String(l.jobspec || l.handler_pkg || "").trim();
      if (dev) set.add(dev);
    });
    return Array.from(set).sort();
  }, [rawLotsData, filters.productLine, filters.machineId]);

  // 3. Danh sách Lot sau khi lọc theo Siplet/Monaco + Machine + Device
  const filteredLotsData = useMemo(() => {
    return rawLotsData.filter((l) => {
      const mId = String(l.machine_id || "");
      if (!matchesProductLine(mId)) return false;
      if (filters.machineId !== "all" && mId !== filters.machineId) return false;

      if (filters.device !== "all") {
        const dev = String(l.jobspec || l.handler_pkg || "").trim();
        if (dev !== filters.device) return false;
      }

      return true;
    });
  }, [rawLotsData, filters.productLine, filters.machineId, filters.device]);

  // 4. Summary Cards tự động tính lại theo dữ liệu đã lọc
  const computedSummaryData = useMemo(() => {
    if (
      filters.productLine === "all" &&
      filters.device === "all" &&
      rawSummaryData
    ) {
      return rawSummaryData;
    }

    const uniqueLots = new Set<string>();
    const uniqueMachines = new Set<string>();
    let totalUnits = 0;
    let totalRejectUnits = 0;
    let yieldSum = 0;

    filteredLotsData.forEach((l) => {
      if (l.lot_number) uniqueLots.add(String(l.lot_number));
      if (l.machine_id) uniqueMachines.add(String(l.machine_id));
      totalUnits += Number(l.total_units ?? 0);
      totalRejectUnits += Number(l.total_reject_units ?? 0);
      yieldSum += Number(l.machine_yield ?? 0);
    });

    const avgYield =
      filteredLotsData.length > 0 ? yieldSum / filteredLotsData.length : 0;

    return {
      total_lots: uniqueLots.size,
      total_machines: uniqueMachines.size,
      total_units: totalUnits,
      total_reject_units: totalRejectUnits,
      avg_yield: Number(avgYield.toFixed(2)),
    };
  }, [
    filters.productLine,
    filters.device,
    rawSummaryData,
    filteredLotsData,
  ]);

  const buildApiParams = (): FPYAVIQueryParams => {
    const machineParam =
      filters.machineId === "all" ? undefined : filters.machineId;
    const folderParam =
      filters.folderType === "all" ? undefined : filters.folderType;
    const todayStr = getDefaultFilterState().startDate;

    if (filters.period === "daily") {
      if (filters.startDate === todayStr) {
        return {
          period: "daily",
          machine_id: machineParam,
          folder_type: folderParam,
        };
      }
      return {
        period: "custom",
        start_date: filters.startDate,
        end_date: filters.startDate,
        machine_id: machineParam,
        folder_type: folderParam,
      };
    }

    if (filters.period === "custom") {
      return {
        period: "custom",
        start_date: filters.startDate,
        end_date: filters.endDate,
        machine_id: machineParam,
        folder_type: folderParam,
      };
    }

    if (filters.period === "weekly") {
      return {
        period: "weekly",
        week: filters.week,
        machine_id: machineParam,
        folder_type: folderParam,
      };
    }

    return {
      period: "monthly",
      month: filters.month,
      machine_id: machineParam,
      folder_type: folderParam,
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
        getLotList({ ...apiParams, limit: 500 }),
      ]);

      setRawSummaryData(summary);
      setRawMachinesData(
        Array.isArray(machines) ? machines : machines?.items || []
      );

      const normalizedLots = Array.isArray(lots) ? lots : lots?.items || [];
      setRawLotsData(normalizedLots);
    } catch (error) {
      console.error("Failed to load FPY AVI dashboard:", error);
    } finally {
      setLoading(false);
    }
  };

    // 2. Đặt đoạn này ngay bên dưới hàm loadDashboardData trong FPYAVIDashboardPage.tsx:
  const isInitialSyncedRef = useRef(false);

  // Tự động sync dữ liệu mới ngay khi mở trang lần đầu
  useEffect(() => {
    if (isInitialSyncedRef.current) return;
    isInitialSyncedRef.current = true;

    const autoInitialSync = async () => {
      setLoading(true);
      try {
        await syncAviFiles();
      } catch (error) {
        // Bỏ qua nếu server đang chạy sync (409) để vẫn load dữ liệu hiện có
        console.warn("Initial auto-sync notice:", error);
      } finally {
        await loadDashboardData();
      }
    };

    autoInitialSync();
  }, []);

  // Tự động đồng bộ ngầm mỗi 60 giây để luôn cập nhật Lot mới nhất
  useEffect(() => {
    const intervalId = window.setInterval(async () => {
      try {
        const res = await syncAviFiles(
          filters.machineId === "all" ? undefined : filters.machineId,
          filters.folderType === "all" ? undefined : filters.folderType
        );
        // Chỉ reload lại giao diện khi thực sự có file mới được import
        if (res?.imported_files > 0) {
          await loadDashboardData();
        }
      } catch {
        // Chạy ngầm nên bỏ qua lỗi tạm thời nếu đang bận sync
      }
    }, 60_000);

    return () => window.clearInterval(intervalId);
  }, [
    filters.period,
    filters.startDate,
    filters.endDate,
    filters.week,
    filters.month,
    filters.machineId,
    filters.folderType,
  ]);


  useEffect(() => {
    if (filteredLotsData.length > 0) {
      setSelectedLotNumber((prev) =>
        filteredLotsData.some((x: any) => x.lot_number === prev)
          ? prev
          : filteredLotsData[0].lot_number
      );
    } else {
      setSelectedLotNumber("");
      setLotDetailData(null);
    }
  }, [filteredLotsData]);

  const loadLotDetail = async (lotNumber: string) => {
    if (!lotNumber) return;
    try {
      const machineParam =
        filters.machineId === "all" ? undefined : filters.machineId;
      const folderParam =
        filters.folderType === "all" ? undefined : filters.folderType;
      const detail = await getLotDetail(lotNumber, machineParam, folderParam);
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
    filters.folderType,
  ]);

  useEffect(() => {
    if (selectedLotNumber) {
      loadLotDetail(selectedLotNumber);
    }
  }, [selectedLotNumber, filters.machineId, filters.folderType]);

  const handleFilterChange = (next: Partial<FPYAVIFilterState>) => {
    setFilters((prev) => ({ ...prev, ...next }));
  };

  const handleRefresh = async () => {
    setLoading(true);
    try {
      await syncAviFiles(
        filters.machineId === "all" ? undefined : filters.machineId,
        filters.folderType === "all" ? undefined : filters.folderType
      );
      await loadDashboardData();
    } finally {
      setLoading(false);
    }
  };

   return (
    <div className="min-h-screen flex flex-col bg-[#F6FBF2] text-slate-900">
      <FPYAVIFilters
        filters={filters}
        machines={machineOptions}
        devices={deviceOptions}
        loading={loading}
        isSidebarOpen={isSidebarOpen}
        onToggleSidebar={toggleSidebar}
        onChange={handleFilterChange}
        onRefresh={handleRefresh}
      />

      <main className="flex-1 p-6 max-w-[1440px] w-full mx-auto flex flex-col gap-6">
        <FPYAVISummaryCards
          data={computedSummaryData}
          fallbackMachineCount={filteredMachinesData.length}
          fallbackAlertLotsCount={
            filteredLotsData.filter((l) => Number(l.machine_yield ?? 100) < 80.0)
              .length
          }
          loading={loading}
        />

        <FPYAVIMachineCards
          machines={filteredMachinesData}
          selectedMachineId={filters.machineId}
          loading={loading}
          onSelectMachine={(machineId) => handleFilterChange({ machineId })}
        />

        <FPYAVIYeildChart
          lots={filteredLotsData}
          selectedLotNumber={selectedLotNumber}
          onSelectLot={setSelectedLotNumber}
        />

        <FPYAVILotTable
          lots={filteredLotsData}
          selectedLotNumber={selectedLotNumber}
          onSelectLot={setSelectedLotNumber}
        >
          <FPYAVILotDetail detail={lotDetailData} />
        </FPYAVILotTable>
      </main>
    </div>
  );
}
