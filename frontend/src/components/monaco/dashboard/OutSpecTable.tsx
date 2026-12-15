import { useEffect, useMemo, useState } from "react";

import {
  getOutSpecList,
  type OutSpecItem,
  type OutSpecListResponse,
} from "../../../api/monaco/dashboard/outSpecList";

interface OutSpecTableProps {
  periodType: string;
  periodValue: string;
}

export default function OutSpecTable({
  periodType,
  periodValue,
}: OutSpecTableProps) {
  const [loading, setLoading] = useState(false);

  const [data, setData] =
    useState<OutSpecListResponse | null>(null);

  const [search, setSearch] = useState("");

  const [process, setProcess] = useState<
    "reflow" | "deflux"
  >("reflow");

  const [scope, setScope] = useState("All");

  const [statusFilter, setStatusFilter] = useState<
    "Out Spec" | "Out COV"
  >("Out Spec");

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);

      try {
        const result = await getOutSpecList(
          process,
          periodType,
          periodValue,
          scope
        );

        setData(result);
      } catch (err) {
        console.error(err);
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [
    periodType,
    periodValue,
    scope,
    process,
  ]);

  const rows = useMemo(() => {
    let result: OutSpecItem[] = data?.items ?? [];

    result = result.filter(
      (row) => row.status === statusFilter
    );

    if (search.trim()) {
      const keyword = search.toLowerCase();

      result = result.filter(
        (row) =>
          row.line.toLowerCase().includes(keyword) ||
          row.parameter.toLowerCase().includes(keyword) ||
          row.top3_machine.toLowerCase().includes(keyword)
      );
    }

    result = [...result].sort(
      (a, b) => b.number_of_strip - a.number_of_strip
    );

    return result.slice(0, 5);
  }, [data, search, statusFilter]);

  const total = data?.total ?? 0;

  const scopeOptions =
    process === "reflow"
      ? ["All", "SMT1", "SMT2", "SMT3"]
      : ["All", "Deflux1", "Deflux2", "Deflux3"];

  return (
    <section
      aria-label="Out of spec list"
      className="
        relative
        bg-white
        rounded-2xl
        p-5
        sm:p-7
        shadow-[0_4px_20px_0_rgba(112,144,176,0.08)]
        border
        border-slate-100
      "
    >
      {loading && (
        <div className="absolute inset-0 z-20 bg-white/70 backdrop-blur-sm rounded-2xl flex items-center justify-center">
          <div className="w-10 h-10 border-4 border-slate-200 border-t-[#4318ff] rounded-full animate-spin" />
        </div>
      )}

      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-6">
        <h3 className="text-lg font-black text-[#1b2559]">
          Top 5 {process === "reflow" ? "Reflow" : "Deflux"} Defects
        </h3>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-[220px]">
            <i className="fa-solid fa-magnifying-glass absolute left-3.5 top-1/2 -translate-y-1/2 text-[#a3aed0] text-xs" />

            <input
              type="text"
              value={search}
              onChange={(e) =>
                setSearch(e.target.value)
              }
              placeholder="Search"
              className="
                w-full
                pl-9
                pr-4
                py-1.5
                bg-[#f4f7fe]
                rounded-full
                text-xs
                text-[#2b3674]
                border-none
                focus:ring-1
                focus:ring-[#4318ff]
                placeholder-[#a3aed0]
              "
            />
          </div>

          <select
            value={process}
            onChange={(e) => {
              const newProcess =
                e.target.value as
                  | "reflow"
                  | "deflux";

              setScope("All");
              setProcess(newProcess);
            }}
            className="
              px-3
              py-1.5
              pr-8
              bg-[#f4f7fe]
              text-[#2b3674]
              text-xs
              font-medium
              rounded-full
              border
              border-slate-200
              shadow-sm
            "
          >
            <option value="reflow">
              Reflow
            </option>

            <option value="deflux">
              Deflux
            </option>
          </select>

          <select
            value={scope}
            onChange={(e) =>
              setScope(e.target.value)
            }
            className="
              px-3
              py-1.5
              pr-8
              bg-[#f4f7fe]
              text-[#2b3674]
              text-xs
              font-medium
              rounded-full
              border
              border-slate-200
              shadow-sm
            "
          >
            {scopeOptions.map((opt) => (
              <option
                key={opt}
                value={opt}
              >
                {opt}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(
                e.target.value as
                  | "Out Spec"
                  | "Out COV"
              )
            }
            className="
              px-3
              py-1.5
              pr-8
              bg-[#f4f7fe]
              text-[#2b3674]
              text-xs
              font-medium
              rounded-full
              border
              border-slate-200
              shadow-sm
            "
          >
            <option value="Out Spec">
              Out Spec
            </option>
            <option value="Out COV">
              Out COV
            </option>
          </select>
        </div>
      </div>

      <div className="overflow-x-auto -mx-5 sm:mx-0">
        <table className="w-full text-left text-xs whitespace-nowrap min-w-[760px]">
          <thead>
            <tr className="text-[#a3aed0] border-b border-slate-100 font-semibold uppercase text-[10px] tracking-wider">
              <th className="pb-3 px-4 font-bold">
                SMT Line
              </th>

              <th className="pb-3 px-4 font-bold">
                Parameter
              </th>

              <th className="pb-3 px-4 font-bold">
                Top 3 Machine
              </th>

              <th className="pb-3 px-4 font-bold">
                Value
              </th>

              <th className="pb-3 px-4 font-bold">
                USL
              </th>

              <th className="pb-3 px-4 font-bold">
                LSL
              </th>

              <th className="pb-3 px-4 font-bold">
                Number of Strips
              </th>

              <th className="pb-3 px-4 font-bold text-center">
                Status
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-50 font-medium text-[#2b3674]">
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={8}
                  className="py-10 text-center text-slate-400"
                >
                  No data available
                </td>
              </tr>
            ) : (
              rows.map((row, idx) => (
                <tr
                  key={`${row.parameter}-${idx}`}
                  className="hover:bg-[#f4f7fe]/40 transition"
                >
                  <td className="py-3 px-4">
                    {row.line}
                  </td>

                  <td className="py-3 px-4 font-mono text-[11px] text-[#475569]">
                    {row.parameter}
                  </td>

                  <td className="py-3 px-4 text-[#707eae]">
                    {row.top3_machine}
                  </td>

                  <td className="py-3 px-4 font-bold">
                    {typeof row.value === "number"
                      ? row.value.toFixed(4)
                      : row.value}
                  </td>

                  <td className="py-3 px-4 text-[#707eae]">
                    {row.usl}
                  </td>

                  <td className="py-3 px-4 text-[#707eae]">
                    {row.lsl}
                  </td>

                  <td className="py-3 px-4 font-bold">
                    {row.number_of_strip.toLocaleString()}
                  </td>

                  <td className="py-3 px-4 text-center">
                    <span
                      className={
                        row.status === "Out Spec"
                          ? "inline-block px-3 py-1 rounded border border-[#ff6961] bg-[#fff5f5] text-[#ff6961] text-[10px] font-bold"
                          : "inline-block px-3 py-1 rounded border border-[#4318ff] bg-[#f0f3ff] text-[#4318ff] text-[10px] font-bold"
                      }
                    >
                      {row.status}
                    </span>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-6 pt-4 border-t border-slate-100 flex flex-col sm:flex-row items-center justify-between text-xs text-[#a3aed0] gap-4">
        <p>
          Showing Top {rows.length} defects of{" "}
          {total.toLocaleString()} records
        </p>

        <div className="text-xs font-semibold text-[#1b2559]">
          Sorted by Number of Strips (DESC)
        </div>
      </div>
    </section>
  );
}