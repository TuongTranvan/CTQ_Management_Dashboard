import { NavLink } from "react-router-dom";

interface SidebarProps {
  isOpen: boolean;
}

export default function Sidebar({ isOpen }: SidebarProps) {
  const navItems = [
    {
      to: "/ctq-dashboard",
      label: "CTQ Dashboard",
      icon: "fa-solid fa-house",
    },
    {
      to: "/analysis",
      label: "Analysis",
      icon: "fa-solid fa-chart-simple",
    },
    {
      to: "/fpy-avi",
      label: "First Pass Yields",
      icon: "fa-solid fa-chart-line",
    },
        {
      to: "/spi",
      label: "SPI Dashboard",
      icon: "fa-solid fa-microchip",
    },

  ];

  return (
    <aside
      className={`bg-white border-r border-slate-100 flex-shrink-0 flex flex-col min-h-screen fixed lg:static z-30 transition-all duration-300 select-none overflow-hidden ${
        isOpen
          ? "w-64 translate-x-0"
          : "w-0 -translate-x-full lg:translate-x-0 border-none"
      }`}
    >
      {/* Header / Brand */}
      <div className="h-20 flex items-center px-7 space-x-3.5 border-b border-transparent">
        <div className="w-10 h-10 rounded-full bg-[#1b59f8] flex items-center justify-center text-white shadow-md shadow-blue-500/30 shrink-0">
          <span className="font-extrabold text-lg tracking-tighter">PE 1</span>
        </div>
        <div className="flex flex-col">
          <span className="font-extrabold text-base tracking-tight text-[#1b2559] leading-tight">
            Sip Engineering 1
          </span>
          <span className="text-[11px] font-bold tracking-widest text-[#a3aed0] uppercase">
            Dashboard
          </span>
        </div>
      </div>

      {/* Menu */}
      <nav aria-label="Sidebar Menu" className="mt-4 px-4 flex-1 space-y-1.5">
        {navItems.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            className={({ isActive }) =>
              `relative flex items-center px-4 py-3.5 text-sm font-semibold rounded-xl group transition-colors ${
                isActive
                  ? "text-[#4318ff] bg-[#f4f7fe]/70"
                  : "text-[#a3aed0] hover:text-[#4318ff] hover:bg-[#f4f7fe]/50"
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className={`w-5 text-center mr-3 text-base transition-colors ${
                    isActive
                      ? "text-[#4318ff]"
                      : "text-[#a3aed0] group-hover:text-[#4318ff]"
                  }`}
                >
                  <i className={item.icon}></i>
                </span>
                <span className="truncate">{item.label}</span>

                {isActive && (
                  <span className="absolute right-0 top-2 bottom-2 w-1.5 bg-[#4318ff] rounded-l-full"></span>
                )}
              </>
            )}
          </NavLink>
        ))}
      </nav>
    </aside>
  );
}
