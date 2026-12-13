import React, { useEffect, useState } from "react";
import {
  BarChart3,
  Boxes,
  LayoutDashboard,
  LogOut,
  PackageCheck,
  ShoppingBag,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { CopilotPage } from "./pages/CopilotPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ForecastingPage } from "./pages/ForecastingPage";
import { InventoryPage } from "./pages/InventoryPage";
import { LoginPage } from "./pages/LoginPage";
import { ProductsPage } from "./pages/ProductsPage";
import { SalesPage } from "./pages/SalesPage";
import { apiClient, clearStoredToken, getStoredToken } from "./services/api";
import type { User } from "./types/business";

type ActiveTab = "dashboard" | "products" | "sales" | "inventory" | "forecasting" | "copilot";

const TAB_TO_PATH: Record<ActiveTab, string> = {
  dashboard: "/dashboard",
  products: "/products",
  sales: "/sales",
  inventory: "/inventory",
  forecasting: "/forecasting",
  copilot: "/copilot",
};

function tabFromPath(pathname: string): ActiveTab {
  const clean = pathname.toLowerCase().replace(/\/+$/, "") || "/dashboard";
  if (clean === "/products" || clean === "/tracking") return "products";
  if (clean === "/sales") return "sales";
  if (clean === "/inventory" || clean === "/restocking") return "inventory";
  if (clean === "/forecasting" || clean === "/forecasts") return "forecasting";
  if (clean === "/copilot" || clean === "/assistant") return "copilot";
  return "dashboard";
}

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [activeTab, setActiveTab] = useState<ActiveTab>(() =>
    typeof window !== "undefined" ? tabFromPath(window.location.pathname) : "dashboard"
  );

  const navigateToTab = (tab: ActiveTab) => {
    setActiveTab(tab);
    if (typeof window !== "undefined") {
      const targetPath = TAB_TO_PATH[tab] || "/dashboard";
      if (window.location.pathname !== targetPath) {
        window.history.pushState(null, "", targetPath);
      }
    }
  };

  const navigateToPath = (path: string) => {
    const trimmed = path.trim();
    if (/^https?:\/\//i.test(trimmed)) {
      window.open(trimmed, "_blank", "noopener,noreferrer");
      return;
    }
    navigateToTab(tabFromPath(trimmed));
  };

  useEffect(() => {
    const onPopState = () => setActiveTab(tabFromPath(window.location.pathname));
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setCheckingAuth(false);
      return;
    }
    apiClient
      .get<User>("/auth/me")
      .then((res) => setUser(res.data))
      .catch(() => clearStoredToken())
      .finally(() => setCheckingAuth(false));
  }, []);

  if (checkingAuth) {
    return (
      <div className="flex h-screen items-center justify-center bg-navy-950 text-sm text-slate-400">
        Initializing DemandFlow AI...
      </div>
    );
  }

  if (!user) {
    return <LoginPage onSuccess={(u) => setUser(u)} />;
  }

  if (activeTab === "copilot") {
    return (
      <CopilotPage
        user={user}
        onReturnToDashboard={() => navigateToTab("dashboard")}
        onNavigatePath={navigateToPath}
      />
    );
  }

  const navItems: Array<{ id: ActiveTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "dashboard", label: "Overview", icon: LayoutDashboard },
    { id: "products", label: "Products & Tracking", icon: PackageCheck },
    { id: "sales", label: "Sales", icon: ShoppingBag },
    { id: "inventory", label: "Inventory", icon: Boxes },
    { id: "forecasting", label: "ML Forecasting", icon: BarChart3 },
    { id: "copilot", label: "DemandFlow Copilot", icon: Sparkles },
  ];

  return (
    <div className="min-h-screen overflow-x-hidden bg-navy-950 text-slate-100">
      <nav className="sticky top-0 z-30 border-b border-slate-800/90 bg-navy-900/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-blue-500/20">
              <TrendingUp className="h-5 w-5 text-white" />
            </div>
            <div>
              <span className="text-sm font-bold text-white">DemandFlow AI</span>
              <span className="ml-2 hidden rounded-full border border-blue-500/30 bg-blue-500/10 px-2 py-0.5 text-[10px] font-semibold text-blue-300 sm:inline">
                Wholesale Suite
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isCopilot = item.id === "copilot";
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => navigateToTab(item.id)}
                  className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                    isCopilot
                      ? "bg-gradient-to-r from-blue-600 to-violet-600 text-white shadow-md shadow-blue-600/20 hover:brightness-110"
                      : active
                      ? "bg-slate-800 text-white"
                      : "text-slate-400 hover:bg-slate-800/60 hover:text-white"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">{item.label}</span>
                </button>
              );
            })}

            <button
              type="button"
              onClick={() => {
                clearStoredToken();
                setUser(null);
              }}
              className="ml-2 inline-flex items-center gap-1 rounded-xl border border-slate-800 px-2.5 py-1.5 text-xs text-slate-400 hover:bg-slate-800 hover:text-white"
              title="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </nav>

      <main className="mx-auto max-w-7xl px-4 py-6">
        {activeTab === "dashboard" && <DashboardPage onOpenCopilot={() => navigateToTab("copilot")} />}
        {activeTab === "products" && <ProductsPage />}
        {activeTab === "sales" && <SalesPage />}
        {activeTab === "inventory" && <InventoryPage />}
        {activeTab === "forecasting" && <ForecastingPage />}
      </main>
    </div>
  );
}

export default App;
