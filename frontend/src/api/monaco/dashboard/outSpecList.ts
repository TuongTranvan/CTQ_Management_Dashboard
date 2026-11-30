const API_BASE_URL = "http://10.201.205.128:8000";

// ======================
// OUT OF SPEC LIST
// ======================

export interface OutSpecItem {
  line: string;
  parameter: string;
  top3_machine: string;
  value: number;
  usl: number;
  lsl: number;
  number_of_strip: number;
  status: string;
}

export interface OutSpecListResponse {
  process: string;
  period_type: string;
  period_value: string;
  scope: string;
  total: number;
  items: OutSpecItem[];
}

export async function getOutSpecList(
  process: string,
  periodType: string,
  periodValue: string,
  scope: string = "All"
): Promise<OutSpecListResponse> {
  const url =
    `${API_BASE_URL}/api/out-spec/table/list` +
    `?process=${process}` +
    `&period_type=${periodType}` +
    `&period_value=${periodValue}` +
    `&scope=${scope}`;

  console.log("OUT SPEC LIST URL:", url);

  const response = await fetch(url);

  console.log("status =", response.status);
  console.log("url =", response.url);

  const text = await response.text();

  console.log(text);

  if (!response.ok) {
    throw new Error(
      `Failed to fetch out spec list: ${response.status}`
    );
  }

  return JSON.parse(text);
}