import { useState } from "react";
import { PageHeader } from "@/components/layout/common";
import { Tabs } from "@/components/ui/misc";
import { AIProviders, Profiles, SearchProviders } from "./Providers";
import { Categories, Currency, General, OnlinePrivacy } from "./General";

const TABS = [
  { value: "general", label: "General" }, { value: "online", label: "Online & Privacy" },
  { value: "ai", label: "AI providers" }, { value: "search", label: "Search providers" },
  { value: "profiles", label: "Search profiles" }, { value: "categories", label: "Categories" }, { value: "currency", label: "Currency" },
];

export default function Settings() {
  const [tab, setTab] = useState("general");
  return (
    <div>
      <PageHeader title="Settings" description="Offline-first: no external request is ever made unless Online mode is validated and enabled." />
      <Tabs tabs={TABS} value={tab} onChange={setTab} />
      <div className="mt-4">
        {tab === "general" && <General />}
        {tab === "online" && <OnlinePrivacy />}
        {tab === "ai" && <AIProviders />}
        {tab === "search" && <SearchProviders />}
        {tab === "profiles" && <Profiles />}
        {tab === "categories" && <Categories />}
        {tab === "currency" && <Currency />}
      </div>
    </div>
  );
}
