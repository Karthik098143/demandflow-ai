import React, { useState } from "react";
import { Lock, Mail, Sparkles, TrendingUp, UserPlus, User as UserIcon } from "lucide-react";
import { apiClient, setStoredToken } from "../services/api";
import type { AuthResponse, User } from "../types/business";

interface LoginPageProps {
  onSuccess: (user: User) => void;
}

export const LoginPage: React.FC<LoginPageProps> = ({ onSuccess }) => {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [username, setUsername] = useState("");
  const [usernameEdited, setUsernameEdited] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("admin@demandflow.ai");
  const [password, setPassword] = useState("Admin@123");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const suggestUsername = (nameVal: string, emailVal: string): string => {
    const base = (emailVal.includes("@") ? emailVal.split("@")[0] : nameVal)
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9_]+/g, "_")
      .replace(/^_+|_+$/g, "");
    return base.slice(0, 32);
  };

  const switchMode = (nextMode: "login" | "register") => {
    setMode(nextMode);
    setError(null);
    if (nextMode === "register" && email === "admin@demandflow.ai") {
      setEmail("");
      setPassword("");
      setUsername("");
      setUsernameEdited(false);
    } else if (nextMode === "login" && !email) {
      setEmail("admin@demandflow.ai");
      setPassword("Admin@123");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "register") {
        const cleanEmail = email.trim();
        const finalUsername = (username.trim() || suggestUsername(fullName, cleanEmail) || "user_" + Date.now().toString().slice(-4));
        const res = await apiClient.post<AuthResponse>("/auth/register", {
          username: finalUsername,
          full_name: fullName.trim(),
          email: cleanEmail,
          password,
        });
        setStoredToken(res.data.access_token);
        onSuccess(res.data.user);
      } else {
        const res = await apiClient.post<AuthResponse>("/auth/login", { email, password });
        setStoredToken(res.data.access_token);
        onSuccess(res.data.user);
      }
    } catch (err: any) {
      if (mode === "register") {
        setError(err?.response?.data?.detail || "Unable to create account. Check details and try again.");
      } else {
        setError("Invalid email or password. Try the demo credentials below.");
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-950 px-4">
      <div className="w-full max-w-md rounded-3xl border border-slate-800/90 bg-navy-900/90 p-8 shadow-2xl shadow-blue-950/50">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-violet-600 shadow-lg shadow-blue-500/25">
            <TrendingUp className="h-6 w-6 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">DemandFlow AI</h1>
            <p className="text-xs text-slate-400">
              Wholesale Sales Forecasting &amp; Inventory Intelligence
            </p>
          </div>
        </div>

        <div className="mb-5 grid grid-cols-2 gap-1 rounded-xl border border-slate-800 bg-navy-950/80 p-1 text-xs font-semibold">
          <button
            type="button"
            onClick={() => switchMode("login")}
            className={`rounded-lg py-2 transition ${
              mode === "login"
                ? "bg-gradient-to-r from-blue-600 to-violet-600 text-white shadow"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => switchMode("register")}
            className={`rounded-lg py-2 transition ${
              mode === "register"
                ? "bg-gradient-to-r from-blue-600 to-violet-600 text-white shadow"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Create Account
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === "register" && (
            <>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Full Name</label>
                <div className="relative">
                  <UserIcon className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type="text"
                    required
                    minLength={2}
                    placeholder="e.g., Priya Sharma"
                    value={fullName}
                    onChange={(e) => {
                      const v = e.target.value;
                      setFullName(v);
                      if (!usernameEdited) {
                        setUsername(suggestUsername(v, email));
                      }
                    }}
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 py-2.5 pl-10 pr-3 text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-slate-300">Username</label>
                <div className="relative">
                  <UserPlus className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-500" />
                  <input
                    type="text"
                    required
                    minLength={2}
                    placeholder="e.g., priya_sharma"
                    value={username}
                    onChange={(e) => {
                      setUsernameEdited(true);
                      setUsername(e.target.value);
                    }}
                    className="w-full rounded-xl border border-slate-800 bg-navy-950 py-2.5 pl-10 pr-3 text-sm text-white focus:border-blue-500 focus:outline-none"
                  />
                </div>
              </div>
            </>
          )}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Work Email</label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-500" />
              <input
                type="email"
                required
                placeholder="name@company.com"
                value={email}
                onChange={(e) => {
                  const v = e.target.value;
                  setEmail(v);
                  if (mode === "register" && !usernameEdited) {
                    setUsername(suggestUsername(fullName, v));
                  }
                }}
                className="w-full rounded-xl border border-slate-800 bg-navy-950 py-2.5 pl-10 pr-3 text-sm text-white focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">Password</label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-500" />
              <input
                type="password"
                required
                minLength={mode === "register" ? 6 : 4}
                placeholder={mode === "register" ? "At least 6 characters" : "Enter password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-slate-800 bg-navy-950 py-2.5 pl-10 pr-3 text-sm text-white focus:border-blue-500 focus:outline-none"
              />
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 py-2.5 text-sm font-semibold text-white shadow-lg shadow-blue-600/25 transition hover:brightness-110 disabled:opacity-50"
          >
            {mode === "register" ? <UserPlus className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
            {loading
              ? mode === "register"
                ? "Creating Account..."
                : "Signing in..."
              : mode === "register"
              ? "Create DemandFlow Account"
              : "Sign In to DemandFlow"}
          </button>
        </form>

        {mode === "login" ? (
          <div className="mt-6 space-y-3">
            <button
              type="button"
              onClick={() => switchMode("register")}
              className="flex w-full items-center justify-center gap-1.5 rounded-xl border border-blue-500/35 bg-blue-500/10 py-2 text-xs font-semibold text-blue-200 transition hover:bg-blue-500/20"
            >
              <UserPlus className="h-3.5 w-3.5" />
              New to DemandFlow AI? Create a New Account
            </button>
            <div className="rounded-2xl border border-slate-800 bg-navy-950/70 p-3.5 text-xs text-slate-400">
              <div className="mb-2 font-semibold text-slate-300">Demo Accounts</div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEmail("admin@demandflow.ai");
                    setPassword("Admin@123");
                  }}
                  className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1 text-slate-200 hover:border-blue-500"
                >
                  Admin: admin@demandflow.ai
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setEmail("analyst@demandflow.ai");
                    setPassword("Analyst@123");
                  }}
                  className="rounded-lg border border-slate-700 bg-navy-900 px-2.5 py-1 text-slate-200 hover:border-violet-500"
                >
                  Analyst: analyst@demandflow.ai
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="mt-4 text-center text-xs text-slate-400">
            Already have an account?{" "}
            <button
              type="button"
              onClick={() => switchMode("login")}
              className="font-semibold text-blue-300 hover:underline"
            >
              Sign In
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
