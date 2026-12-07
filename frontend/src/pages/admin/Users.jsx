import { Plus } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { PageHeader } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Select, Switch } from "@/components/ui/form";
import { Alert, Badge, Dialog, Pagination, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export function UserManager() {
  const { can } = useAuth();
  const manage = can("manage_users");
  const [q, setQ] = useState("");
  const [role, setRole] = useState("");
  const [page, setPage] = useState(1);
  const { data } = useApi("/users", { q, role, page, page_size: 50 });
  const roles = useApi(manage ? "/roles" : null);
  const orgs = useApi(manage ? "/organizations" : null);
  const counselors = useApi(manage ? "/users" : null, { role: "counselor", page_size: 200 });
  const [edit, setEdit] = useState(null);
  const [err, setErr] = useState(null);
  const save = useApiMutation(() => api(edit.id ? `/users/${edit.id}` : "/users", { method: edit.id ? "PUT" : "POST",
    body: { ...edit, organization_id: edit.organization_id ? Number(edit.organization_id) : null, password: edit.password || null } }),
    { invalidate: ["/users"], onSuccess: () => setEdit(null), onError: (e) => setErr(e.message) });
  const open = async (u) => {
    setErr(null);
    if (!manage) return;
    if (!u) return setEdit({ username: "", email: "", first_name: "", last_name: "", role: "student", organization_id: "", password: "", is_active: true, counselor_ids: [] });
    const full = (await api(`/users?q=${encodeURIComponent(u.username)}`)).items.find((x) => x.id === u.id) || u;
    setEdit({ ...full, password: "", counselor_ids: u.counselor_ids || [] });
  };
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2 p-4">
        <Input className="w-64" placeholder="Search users…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <Select className="w-40" value={role} onChange={setRole} placeholder="All roles" options={["admin", "counselor", "university", "student"]} />
        <div className="flex-1" />
        {manage && <Button onClick={() => open(null)}><Plus className="h-4 w-4" /> Add user</Button>}
      </div>
      <Table onRowClick={manage ? open : undefined} columns={[{ key: "username", label: "Username" },
        { key: "name", label: "Name", render: (u) => `${u.first_name} ${u.last_name}`.trim() || "—" }, { key: "email", label: "Email" },
        { key: "role_name", label: "Role", render: (u) => <Badge>{u.role_name || u.role}</Badge> }, { key: "organization", label: "Organization" },
        { key: "is_active", label: "Status", render: (u) => (u.is_active ? <Badge tone="good">active</Badge> : <Badge tone="danger">inactive</Badge>) },
        { key: "last_login", label: "Last login", render: (u) => fmt.datetime(u.last_login) },
        { key: "gap", label: "", render: (u) => u.role === "student" && <Link onClick={(e) => e.stopPropagation()} className="text-xs text-primary" to={`/skill-gap?student=${u.id}`}>skill gap →</Link> }]}
        rows={data?.items || []} />
      <div className="px-3"><Pagination page={page} pageSize={50} total={data?.total} onChange={setPage} /></div>
      <Dialog open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Edit ${edit.username}` : "New user"} footer={<Button onClick={() => save.mutate()}>Save</Button>}>
        {edit && <div className="grid grid-cols-2 gap-3">
          <Field label="Username"><Input value={edit.username} onChange={(e) => setEdit({ ...edit, username: e.target.value })} /></Field>
          <Field label="Email"><Input type="email" value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} /></Field>
          <Field label="First name"><Input value={edit.first_name} onChange={(e) => setEdit({ ...edit, first_name: e.target.value })} /></Field>
          <Field label="Last name"><Input value={edit.last_name} onChange={(e) => setEdit({ ...edit, last_name: e.target.value })} /></Field>
          <Field label="Role"><Select value={edit.role} onChange={(v) => setEdit({ ...edit, role: v })} options={(roles.data?.roles || []).map((r) => ({ value: r.code, label: r.name }))} /></Field>
          <Field label="Organization"><Select value={String(edit.organization_id || "")} onChange={(v) => setEdit({ ...edit, organization_id: v })} placeholder="None" options={(orgs.data || []).map((o) => ({ value: String(o.id), label: o.name }))} /></Field>
          <Field label={edit.id ? "New password (leave blank to keep)" : "Password"} className="col-span-2"><Input type="password" autoComplete="new-password" value={edit.password} onChange={(e) => setEdit({ ...edit, password: e.target.value })} /></Field>
          {edit.role === "student" && <Field label="Assigned counselors" className="col-span-2"><select multiple className="h-24 rounded border border-border bg-surface p-1 text-sm" value={(edit.counselor_ids || []).map(String)}
            onChange={(e) => setEdit({ ...edit, counselor_ids: [...e.target.selectedOptions].map((o) => Number(o.value)) })}>{(counselors.data?.items || []).map((c) => <option key={c.id} value={c.id}>{c.username}</option>)}</select></Field>}
          <div className="col-span-2"><Switch checked={edit.is_active} onChange={(v) => setEdit({ ...edit, is_active: v })} label="Active" /></div>
          {err && <Alert className="col-span-2" tone="error">{err}</Alert>}
        </div>}
      </Dialog>
    </Card>
  );
}

export default function Users() {
  return (<div><PageHeader title="Students & Users" description="Users you are allowed to see. Open a student's skill gap from the list." /><UserManager /></div>);
}
