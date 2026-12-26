import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import DashboardPage from "./pages/DashboardPage";
import FPYAVIDashboardPage from "./pages/FPYAVIDashboardPage";
import SPIDashboardPage from "./pages/SPIDashboardPage";


export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>
          <Route path="/" element={<Navigate to="/ctq-dashboard" replace />} />
          <Route path="/ctq-dashboard" element={<DashboardPage />} />
          <Route path="/fpy-avi" element={<FPYAVIDashboardPage />} />
          <Route path="/spi" element={<SPIDashboardPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
