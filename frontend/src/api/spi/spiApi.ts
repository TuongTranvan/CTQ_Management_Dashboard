export interface SPISummary {
  total_units: number;
  fpy_pass_units: number;
  fpy_fail_units: number;
  fpy_rate: number;
  py_pass_units: number;
  py_fail_units: number;
  pass_yield_rate: number;
  total_lots: number;
}

export interface SPIDailyTrend {
  date: string;
  total_units: number;
  fail_units?: number;
  fpy_rate: number;
  pass_yield_rate: number;
}


export interface SPILinePerf {
  line: string;
  machine: string;
  total_units: number;
  fail_units: number;
  fpy_rate: number;
  pass_yield_rate: number;
}

export interface SPIUnitDefect {
  defect_type: string;
  fail_units: number;
  pct: number;
  cum_pct: number;
}

export interface SPICompDefect {
  comp_id: string;
  main_defect: string;
  fail_comps: number;
  pct: number;
  cum_pct: number;
}

export interface SPISummaryTrendResponse {
  summary: SPISummary;
  daily_trend: SPIDailyTrend[];
  line_performance: SPILinePerf[];
}

export interface SPIParetoResponse {
  unit_defects: SPIUnitDefect[];
  comp_defects: SPICompDefect[];
}

export interface SPIParetoMachineItem {
  line: string;
  machine: string;
  lane: string;
  detail_label: string;
  fail_count: number;
}

export interface SPIParetoLotItem {
  date: string;
  line: string;
  machine: string;
  model: string;
  lot: string;
  detail_label: string;
  fail_count: number;
}

export interface SPIDefectDetailItem {
  date: string;
  line: string;
  machine: string;
  model: string;
  lot: string;
  lane: string;
  barcode: string;
  board_no: number;
  comp_id: string;
  pad_no: string;
  pin_no: string;
  defect_type: string;
  result_group: string;
  vol_pct: number;
  height_um: number;
  area_pct: number;
  offset_x_um: number;
  offset_y_um: number;
}

export interface SPIFilterParams {
  start_date?: string;
  end_date?: string;
  line?: string;
  machine?: string;
  model?: string;
  lane?: string;
  lot?: string;
  defect_type?: string;
  comp_id?: string;
  search?: string;
  page?: number;
  page_size?: number;
}

// Tự động bắt IP server (10.201.10.71 hoặc localhost) khi triển khai thực tế
const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  `http://${window.location.hostname}:8000`;

function toQuery(params: SPIFilterParams): string {
  const q = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") {
      q.append(k, String(v));
    }
  });
  return q.toString();
}

export async function fetchSPIFilters(): Promise<{
  lines: string[];
  machines: string[];
  models: string[];
  lanes: string[];
  min_date: string | null;
  max_date: string | null;
}> {
  const res = await fetch(`${API_BASE}/api/spi/filters`);
  if (!res.ok) throw new Error("Failed to fetch SPI filters");
  return res.json();
}

export async function fetchSPISummaryTrend(
  params: SPIFilterParams
): Promise<SPISummaryTrendResponse> {
  const res = await fetch(`${API_BASE}/api/spi/summary-trend?${toQuery(params)}`);
  if (!res.ok) throw new Error("Failed to fetch SPI summary & trend");
  return res.json();
}

export async function fetchSPIPareto(
  params: SPIFilterParams
): Promise<SPIParetoResponse> {
  const res = await fetch(`${API_BASE}/api/spi/pareto?${toQuery(params)}`);
  if (!res.ok) throw new Error("Failed to fetch SPI pareto");
  return res.json();
}

export async function fetchSPIParetoDrilldown(
  kind: "defect" | "component",
  target: string,
  params: SPIFilterParams
): Promise<{
  by_machine: SPIParetoMachineItem[];
  by_lot: SPIParetoLotItem[];
}> {
  const res = await fetch(
    `${API_BASE}/api/spi/pareto/drilldown?kind=${kind}&target=${encodeURIComponent(
      target
    )}&${toQuery(params)}`
  );
  if (!res.ok) throw new Error("Failed to fetch Pareto drilldown");
  return res.json();
}

export async function fetchSPIDefectDetails(
  params: SPIFilterParams
): Promise<{
  items: SPIDefectDetailItem[];
  total: number;
  page: number;
  page_size: number;
}> {
  const res = await fetch(`${API_BASE}/api/spi/defects?${toQuery(params)}`);
  if (!res.ok) throw new Error("Failed to fetch SPI defect details");
  return res.json();
}
