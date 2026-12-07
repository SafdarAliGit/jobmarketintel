import { useState } from "react";
import { useAuth } from "@/auth/AuthContext";
import { PageHeader } from "@/components/layout/common";
import { Tabs } from "@/components/ui/misc";
import { AuditLog, Organizations, Roles, System } from "./System";
import { Candidates, NLP, Taxonomy } from "./Taxonomy";
import { UserManager } from "./Users";

export default function Admin() {
  const { can } = useAuth();
  const tabs = [
    can("manage_users") && { value: "users", label: "Users" },
    can("manage_users") && { value: "roles", label: "Roles & permissions" },
    can("manage_users") && { value: "orgs", label: "Organizations" },
    can("view_audit") && { value: "audit", label: "Audit log" },
    can("manage_taxonomy") && { value: "taxonomy", label: "Skill taxonomy" },
    can("manage_taxonomy") && { value: "candidates", label: "Skill candidates" },
    can("run_nlp") && { value: "nlp", label: "NLP & evaluation" },
    can("manage_settings") && { value: "system", label: "System" },
  ].filter(Boolean);
  const [tab, setTab] = useState(tabs[0]?.value);
  if (!tabs.length) return <div className="p-8 text-center text-text-3">No administrative access.</div>;
  return (
    <div>
      <PageHeader title="Administration" />
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      <div className="mt-4">
        {tab === "users" && <UserManager />}
        {tab === "roles" && <Roles />}
        {tab === "orgs" && <Organizations />}
        {tab === "audit" && <AuditLog />}
        {tab === "taxonomy" && <Taxonomy />}
        {tab === "candidates" && <Candidates />}
        {tab === "nlp" && <NLP />}
        {tab === "system" && <System />}
      </div>
    </div>
  );
}
