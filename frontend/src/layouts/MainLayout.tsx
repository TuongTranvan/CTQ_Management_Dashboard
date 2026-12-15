import { useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "../components/monaco/common/Sidebar";

export default function MainLayout() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false);

  const toggleSidebar = () => setIsSidebarOpen((prev) => !prev);

  return (
    <div className="min-h-screen flex bg-[#f4f7fe] text-[#2b3674]">
      {/* Lớp phủ mờ khi mở Sidebar trên màn hình nhỏ */}
      {isSidebarOpen && (
        <div
          onClick={() => setIsSidebarOpen(false)}
          className="fixed inset-0 bg-slate-900/20 z-20 lg:hidden"
        />
      )}

      <Sidebar isOpen={isSidebarOpen} />

      {/* Truyền isSidebarOpen và toggleSidebar xuống cho các trang con thông qua context */}
      <div className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        <Outlet context={{ isSidebarOpen, toggleSidebar }} />
      </div>
    </div>
  );
}
