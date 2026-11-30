// frontend/src/api/monaco/dashboard/cpkApi.ts

const API_BASE_URL = "http://10.201.205.128:8000";

export interface CpkPoint {
  period: string;
  cpk: number;
}

export interface CpkSeriesItem {
  parameter: string;
  avg_cpk: number;
  points: CpkPoint[];
}

export interface CpkDailyTop5Item {
  date: string;
  top5: {
    parameter: string;
    cpk: number;
  }[];
}

export interface CpkChartResponse {
  process: string;
  view_type: string;
  start_date: string;
  end_date: string;
  line: string;
  baseline: number;
  summary_cpk: number | null;
  chart: CpkSeriesItem[];
  daily_top5: CpkDailyTop5Item[];
}

export interface GetCpkChartParams {
  process: "reflow" | "deflux";
  viewType: "daily" | "weekly";
  startDate?: string;
  endDate?: string;
  week?: string;
  line?: string;
}

export async function getCpkChart({
  process,
  viewType,
  startDate,
  endDate,
  week,
  line = "All",
}: GetCpkChartParams): Promise<CpkChartResponse> {
  const params = new URLSearchParams({
    process,
    view_type: viewType,
    line,
  });

  if (viewType === "weekly" && week) {
    params.append("week", week);
  } else {
    if (startDate) params.append("start_date", startDate);
    if (endDate) params.append("end_date", endDate);
  }

  const url = `${API_BASE_URL}/api/cpk/chart?${params.toString()}`;
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(`Failed to fetch CPK chart: ${response.status}`);
  }

  return await response.json();
}
