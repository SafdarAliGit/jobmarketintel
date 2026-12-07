import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import AppShell from "./components/layout/AppShell";
import { LoadingBlock } from "./components/layout/common";
import Login from "./pages/Login";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Jobs = lazy(() => import("./pages/Jobs"));
const JobDetail = lazy(() => import("./pages/JobDetail"));
const SkillsTrends = lazy(() => import("./pages/SkillsTrends"));
const SkillGap = lazy(() => import("./pages/SkillGap"));
const Salary = lazy(() => import("./pages/Salary"));
const Locations = lazy(() => import("./pages/Locations"));
const ImportWizard = lazy(() => import("./pages/ImportWizard"));
const ImportDetail = lazy(() => import("./pages/ImportDetail"));
const Reports = lazy(() => import("./pages/Reports"));
const Settings = lazy(() => import("./pages/settings/Settings"));
const Admin = lazy(() => import("./pages/admin/Admin"));
const Account = lazy(() => import("./pages/Account"));
const Users = lazy(() => import("./pages/admin/Users"));

function Guard({ perm, children }) {
  const { can, user } = useAuth();
  if (perm && !can(perm)) {
    return <div className="p-8 text-center text-text-3">You do not have access to this page ({user?.role_name}).</div>;
  }
  return children;
}

function Home() {
  const { can } = useAuth();
  return can("view_analytics") ? <Dashboard /> : <Navigate to="/skill-gap" replace />;
}

export default function App() {
  const { user } = useAuth();
  if (user === undefined) return <div className="p-8"><LoadingBlock /></div>;
  if (!user) return <Login />;
  return (
    <Suspense fallback={<div className="p-6"><LoadingBlock /></div>}>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Home />} />
          <Route path="jobs" element={<Guard perm="view_jobs"><Jobs /></Guard>} />
          <Route path="jobs/:id" element={<Guard perm="view_jobs"><JobDetail /></Guard>} />
          <Route path="skills" element={<Guard perm="view_analytics"><SkillsTrends /></Guard>} />
          <Route path="skill-gap" element={<Guard perm="skill_gap_self"><SkillGap /></Guard>} />
          <Route path="salary" element={<Guard perm="view_analytics"><Salary /></Guard>} />
          <Route path="locations" element={<Guard perm="view_analytics"><Locations /></Guard>} />
          <Route path="import" element={<Guard perm="import_data"><ImportWizard /></Guard>} />
          <Route path="import/:id" element={<Guard perm="import_data"><ImportDetail /></Guard>} />
          <Route path="reports" element={<Guard perm="generate_reports"><Reports /></Guard>} />
          <Route path="settings/*" element={<Guard perm="manage_settings"><Settings /></Guard>} />
          <Route path="admin/*" element={<Admin />} />
          <Route path="users" element={<Users />} />
          <Route path="account" element={<Account />} />
          <Route path="*" element={<div className="p-8 text-center text-text-3">Page not found.</div>} />
        </Route>
      </Routes>
    </Suspense>
  );
}
