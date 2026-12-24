const API_BASE_URL = "http://127.0.0.1:8000";

export type PeriodType = "daily" | "weekly" | "monthly" | "custom";

export interface FPYAVIQueryParams {
  period?: PeriodType;
  machine_id?: string;
  start_date?: string;
  end_date?: string;
  week?: string;
  month?: string;
}

// Hàm phụ gom query string gọn gàng
function buildQueryString(params: Record<string, string | number | undefined>): string {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      query.append(key, String(value));
    }
  });
  const queryString = query.toString();
  return queryString ? `?${queryString}` : "";
}

// ======================
// 1. DASHBOARD SUMMARY
// ======================

export async function getDashboardSummary(
  params: FPYAVIQueryParams = {}
) {
  const query = buildQueryString({
    period: params.period || "daily",
    machine_id: params.machine_id,
    start_date: params.start_date,
    end_date: params.end_date,
    week: params.week,
    month: params.month,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/dashboard-summary${query}`;
  console.log("DASHBOARD SUMMARY URL:", url);

  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch dashboard summary: ${response.status}`);
  }
  return await response.json();
}

// ======================
// 2. MACHINE SUMMARY
// ======================

export async function getMachineSummary(
  params: FPYAVIQueryParams = {}
) {
  const query = buildQueryString({
    period: params.period || "daily",
    machine_id: params.machine_id,
    start_date: params.start_date,
    end_date: params.end_date,
    week: params.week,
    month: params.month,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/machine-summary${query}`;
  console.log("MACHINE SUMMARY URL:", url);

  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch machine summary: ${response.status}`);
  }
  return await response.json();
}

// ======================
// 3. LOT LIST
// ======================

export async function getLotList(
  params: FPYAVIQueryParams & { limit?: number; offset?: number } = {}
) {
  const query = buildQueryString({
    period: params.period || "daily",
    machine_id: params.machine_id,
    start_date: params.start_date,
    end_date: params.end_date,
    week: params.week,
    month: params.month,
    limit: params.limit ?? 100,
    offset: params.offset ?? 0,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/lots${query}`;
  console.log("LOT LIST URL:", url);

  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch lot list: ${response.status}`);
  }
  return await response.json();
}

// ======================
// 4. LOT DETAIL
// ======================

export async function getLotDetail(
  lotNumber: string,
  machineId?: string
) {
  const query = buildQueryString({
    machine_id: machineId,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/lot/${encodeURIComponent(lotNumber)}${query}`;
  console.log("LOT DETAIL URL:", url);

  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch lot detail: ${response.status}`);
  }
  return await response.json();
}

// ======================
// 5. LATEST LOTS
// ======================

export async function getLatestLots(
  params: FPYAVIQueryParams & { limit?: number } = {}
) {
  const query = buildQueryString({
    limit: params.limit ?? 100,
    period: params.period || "daily",
    machine_id: params.machine_id,
    start_date: params.start_date,
    end_date: params.end_date,
    week: params.week,
    month: params.month,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/latest-lots${query}`;
  console.log("LATEST LOTS URL:", url);

  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch latest lots: ${response.status}`);
  }
  return await response.json();
}

// ======================
// 6. TOTAL RECORDS
// ======================

export async function getTotalRecords(
  params: FPYAVIQueryParams = {}
) {
  const query = buildQueryString({
    period: params.period || "daily",
    machine_id: params.machine_id,
    start_date: params.start_date,
    end_date: params.end_date,
    week: params.week,
    month: params.month,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/total-records${query}`;
  console.log("TOTAL RECORDS URL:", url);

  const response = await fetch(url);
  if (!response.ok) {
    throw new Error(`Failed to fetch total records: ${response.status}`);
  }
  return await response.json();
}

// ======================
// 7. MANUAL SYNC (POST)
// ======================

export async function syncAviFiles(machineId?: string) {
  const query = buildQueryString({
    machine_id: machineId,
  });

  const url = `${API_BASE_URL}/api/data-storage/fpy-avi/sync${query}`;
  console.log("SYNC AVI URL:", url);

  const response = await fetch(url, {
    method: "POST",
  });

  if (!response.ok) {
    throw new Error(`Failed to sync AVI files: ${response.status}`);
  }
  return await response.json();
}
