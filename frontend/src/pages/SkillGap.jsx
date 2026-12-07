import { Download } from "lucide-react";
import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { ChartCard } from "@/components/charts/charts";
import { EmptyState, FilterBar, PageHeader, SkillPicker } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/form";
import { Alert, Badge, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

const GAP_TONE = { HIGH: "danger", MEDIUM: "warning", LOW: "neutral", IMPROVE: "primary" };

export default function SkillGap() {
  const { user, can } = useAuth();
  const canOthers = can("skill_gap_all") || can("skill_gap_org") || can("skill_gap_assigned");
  const [sp] = useSearchParams();
  const [studentId, setStudentId] = useState(sp.get("student") || "");
  const [f, setF] = useState({});
  const [msg, setMsg] = useState(null);
  const students = useApi(canOthers ? "/users" : null, { role: "student", page_size: 200 });
  const target = studentId || user.id;
  const ss = useApi("/student-skills", { user_id: studentId || "" });
  const [skills, setSkills] = useState([]);
  useEffect(() => { if (ss.data) setSkills(ss.data.skills); }, [ss.data]);
  const save = useApiMutation((list) => api(`/student-skills${studentId ? `?user_id=${studentId}` : ""}`, { method: "PUT", body: list.map((s) => ({ skill_id: s.skill_id, proficiency: s.proficiency })) }),
    { invalidate: ["/student-skills", "/analytics/skill-gap"], onError: (e) => setMsg(e.message) });
  const [gap, setGap] = useState(null);
  const run = useApiMutation(() => api("/analytics/skill-gap", { method: "POST", body: { user_id: studentId ? Number(studentId) : null, ...f } }),
    { onSuccess: setGap, onError: (e) => setMsg(e.message) });
  useEffect(() => { if (ss.data) run.mutate(); }, [ss.data, f]); // eslint-disable-line react-hooks/exhaustive-deps
  const report = useApiMutation(() => api("/reports", { method: "POST", body: { report_type: "skill_gap", kind: "pdf", filters: f, params: { user_id: Number(target) } } }),
    { onSuccess: () => setMsg("PDF report queued — find it under Reports."), onError: (e) => setMsg(e.message) });

  const update = (list) => { setSkills(list); save.mutate(list); };
  return (
    <div>
      <PageHeader title="Skill Gap Analysis" description="Compare a student's skills with current market demand."
        actions={can("generate_reports") && <Button variant="outline" onClick={() => report.mutate()}><Download className="h-4 w-4" /> PDF report</Button>} />
      {canOthers && (
        <Card className="mb-3 flex items-center gap-3 p-3">
          <span className="text-sm text-text-3">Student</span>
          <Select className="w-72" value={studentId} onChange={setStudentId} placeholder={`Myself (${user.username})`}
            options={(students.data?.items || []).filter((u) => u.id !== user.id).map((u) => ({ value: String(u.id), label: `${u.username}${u.first_name ? ` — ${u.first_name} ${u.last_name}` : ""}` }))} />
        </Card>
      )}
      <FilterBar value={f} onChange={setF} show={["category", "country", "seniority"]} />
      {msg && <Alert className="mb-3" tone={msg.includes("queued") ? "success" : "error"}>{msg}</Alert>}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card><CardHeader><CardTitle>Skills {studentId ? "of selected student" : "you have"}</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {skills.length === 0 && <p className="text-sm text-text-3">No skills added yet.</p>}
            {skills.map((s) => (
              <div key={s.skill_id} className="flex items-center justify-between gap-2 text-sm">
                <span>{s.name}</span>
                <div className="flex items-center gap-2">
                  <Select className="h-8 w-32 text-xs" value={String(s.proficiency)} aria-label={`Proficiency in ${s.name}`}
                    onChange={(v) => update(skills.map((x) => (x.skill_id === s.skill_id ? { ...x, proficiency: Number(v) } : x)))}
                    options={[["1", "1 · Beginner"], ["2", "2 · Basic"], ["3", "3 · Intermediate"], ["4", "4 · Advanced"], ["5", "5 · Expert"]].map(([value, label]) => ({ value, label }))} />
                  <button className="text-text-3 hover:text-danger" onClick={() => update(skills.filter((x) => x.skill_id !== s.skill_id))} aria-label={`Remove ${s.name}`}>✕</button>
                </div>
              </div>
            ))}
            <SkillPicker exclude={skills.map((s) => s.skill_id)} onPick={(s) => update([...skills, { skill_id: s.id, name: s.name, proficiency: 3 }])} />
          </CardContent></Card>
        <div className="space-y-4 lg:col-span-2">
          {gap && gap.total_jobs === 0 ? <Card><EmptyState /></Card> : gap && (
            <>
              <div className="grid grid-cols-3 gap-3">
                <Card className="p-4"><div className="text-xs text-text-3">Top-10 coverage</div><div className="text-2xl font-semibold tabular">{gap.top10_covered}/{gap.top10_size}</div></Card>
                <Card className="p-4"><div className="text-xs text-text-3">Weighted coverage</div><div className="text-2xl font-semibold tabular">{fmt.pct(gap.weighted_coverage)}</div></Card>
                <Card className="p-4"><div className="text-xs text-text-3">Market sample</div><div className="text-2xl font-semibold tabular">{fmt.int(gap.total_jobs)}</div><div className="text-xs text-text-3">jobs</div></Card>
              </div>
              <ChartCard title="Market demand vs. your skills" n={gap.total_jobs}>
                <Table dense rowKey={(r) => r.skill} columns={[{ key: "rank", label: "#" }, { key: "skill", label: "Skill" },
                  { key: "share", label: "Demand", align: "right", render: (r) => fmt.pct(r.share) },
                  { key: "has", label: "You", render: (r) => r.has ? <span className="text-good">✔ {r.proficiency}/5</span> : <span className="text-text-3">✘</span> },
                  { key: "gap", label: "Gap", render: (r) => r.gap ? <Badge tone={GAP_TONE[r.gap]}>{r.gap}</Badge> : "—" }]} rows={gap.items} />
              </ChartCard>
              <ChartCard title="Frequently co-required with your skills" description="Lift > 1 means the skill appears more often alongside yours than on average">
                <Table dense rowKey={(r) => r.skill} empty="Add skills to see related skills."
                  columns={[{ key: "skill", label: "Skill" }, { key: "co_jobs", label: "Jobs together", align: "right" }, { key: "lift", label: "Lift", align: "right" }]} rows={gap.related} />
              </ChartCard>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
