import { useState } from "react";
import { api } from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { PageHeader } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/form";
import { Alert, Badge } from "@/components/ui/misc";

export default function Account() {
  const { user } = useAuth();
  const [cur, setCur] = useState("");
  const [nw, setNw] = useState("");
  const [nw2, setNw2] = useState("");
  const [msg, setMsg] = useState(null);
  const submit = async (e) => {
    e.preventDefault();
    if (nw !== nw2) return setMsg({ tone: "error", text: "New passwords do not match." });
    try {
      await api("/auth/password", { method: "POST", body: { current_password: cur, new_password: nw } });
      setMsg({ tone: "success", text: "Password changed." });
      setCur(""); setNw(""); setNw2("");
    } catch (ex) { setMsg({ tone: "error", text: ex.message }); }
  };
  return (
    <div className="max-w-2xl space-y-4">
      <PageHeader title="My account" />
      <Card><CardHeader><CardTitle>Profile</CardTitle></CardHeader>
        <CardContent className="space-y-1 text-sm">
          <div><span className="text-text-3">Username:</span> {user.username}</div>
          <div><span className="text-text-3">Role:</span> {user.role_name || user.role}</div>
          {user.organization && <div><span className="text-text-3">Organization:</span> {user.organization}</div>}
          <div className="flex flex-wrap gap-1 pt-2">{user.permissions.map((p) => <Badge key={p}>{p}</Badge>)}</div>
        </CardContent></Card>
      <Card><CardHeader><CardTitle>Change password</CardTitle></CardHeader>
        <CardContent><form onSubmit={submit} className="space-y-3">
          <Field label="Current password"><Input type="password" autoComplete="current-password" value={cur} onChange={(e) => setCur(e.target.value)} required /></Field>
          <Field label="New password" hint="At least 8 characters; not entirely numeric or too common."><Input type="password" autoComplete="new-password" value={nw} onChange={(e) => setNw(e.target.value)} required /></Field>
          <Field label="Repeat new password"><Input type="password" autoComplete="new-password" value={nw2} onChange={(e) => setNw2(e.target.value)} required /></Field>
          {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
          <Button type="submit">Change password</Button>
        </form></CardContent></Card>
    </div>
  );
}
