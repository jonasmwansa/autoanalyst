/**
 * App.jsx
 * React Router v6 with auth-guarded routes.
 */

import { BrowserRouter, Routes, Route, Navigate, Outlet } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAuthStore } from "./store/authStore";

// Pages (lazy-loaded in production; kept simple here)
import LoginPage from "./pages/LoginPage";
import PipelineRunPage from "./pages/PipelineRunPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 30 * 1000,
    },
  },
});

function AuthGuard() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return isAuthenticated ? <Outlet /> : <Navigate to="/login" replace />;
}

function AppShell() {
  // Shared layout: sidebar nav + top bar wrapping <Outlet />
  return (
    <div className="flex min-h-screen bg-gray-950 text-gray-100">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  );
}

function Sidebar() {
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const NAV = [
    { to: "/dashboard", icon: "🏠", label: "Dashboard" },
    { to: "/connectors", icon: "🔌", label: "Connectors" },
    { to: "/datasets", icon: "🗂", label: "Datasets" },
    { to: "/pipeline", icon: "⚡", label: "Pipeline Runs" },
    { to: "/settings", icon: "⚙️", label: "Settings" },
  ];
  return (
    <aside className="w-60 bg-gray-900 border-r border-gray-800 flex flex-col py-6 px-4 shrink-0">
      {/* Logo */}
      <div className="flex items-center gap-2.5 mb-8 px-2">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-cyan-400 flex items-center justify-center text-sm">⚡</div>
        <span className="font-bold text-white tracking-tight">AutoAnalyst</span>
      </div>
      {/* Nav */}
      <nav className="flex-1 space-y-1">
        {NAV.map(({ to, icon, label }) => (
          <a
            key={to}
            href={to}
            className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-gray-400 hover:text-white hover:bg-gray-800 transition-colors"
          >
            <span>{icon}</span>
            {label}
          </a>
        ))}
      </nav>
      {/* User */}
      <div className="border-t border-gray-800 pt-4 mt-4">
        <div className="flex items-center gap-3 px-2 mb-3">
          <div className="w-8 h-8 rounded-full bg-gradient-to-br from-violet-500 to-blue-500 flex items-center justify-center text-xs font-bold text-white">
            {user?.first_name?.[0]}{user?.last_name?.[0]}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-white truncate">{user?.full_name}</p>
            <p className="text-xs text-gray-500 truncate">{user?.role}</p>
          </div>
        </div>
        <button
          onClick={logout}
          className="w-full text-left px-3 py-2 text-sm text-gray-500 hover:text-white hover:bg-gray-800 rounded-xl transition-colors"
        >
          Sign out
        </button>
      </div>
    </aside>
  );
}

// Placeholder pages
const DashboardPage = () => (
  <div className="p-8">
    <h1 className="text-2xl font-bold text-white mb-2">Dashboard</h1>
    <p className="text-gray-400">Overview of datasets, recent runs, and findings.</p>
  </div>
);
const ConnectorsPage = () => (
  <div className="p-8"><h1 className="text-2xl font-bold text-white">Connectors</h1></div>
);
const DatasetsPage = () => (
  <div className="p-8"><h1 className="text-2xl font-bold text-white">Datasets</h1></div>
);
const PipelineListPage = () => (
  <div className="p-8"><h1 className="text-2xl font-bold text-white">Pipeline Runs</h1></div>
);
const SettingsPage = () => (
  <div className="p-8"><h1 className="text-2xl font-bold text-white">Settings</h1></div>
);
const RegisterPage = () => (
  <div className="p-8 text-white">Register (tenant signup form)</div>
);

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          {/* Public */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Protected */}
          <Route element={<AuthGuard />}>
            <Route element={<AppShell />}>
              <Route path="/" element={<Navigate to="/dashboard" replace />} />
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/connectors" element={<ConnectorsPage />} />
              <Route path="/datasets" element={<DatasetsPage />} />
              <Route path="/pipeline" element={<PipelineListPage />} />
              <Route path="/pipeline/runs/:runId" element={<PipelineRunPage />} />
              <Route path="/settings" element={<SettingsPage />} />
            </Route>
          </Route>

          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  );
}
