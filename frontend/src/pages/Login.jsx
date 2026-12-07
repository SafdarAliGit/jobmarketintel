import { BarChart3 } from "lucide-react";
import { useState } from "react";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/form";
import { Alert, Spinner } from "@/components/ui/misc";

export default function Login() {
  const { login } = useAuth();
  const [u, setU] = useState("");
  const [p, setP] = useState("");
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await login(u, p);
      const next = new URLSearchParams(window.location.search).get("next");
      if (next && /^\/api\/v1\/[\w/.-]*$/.test(next)) window.location.assign(next); // only same-origin API pages
    } catch (ex) { setErr(ex.message); } finally { setBusy(false); }
  };
  return (
    <div className="relative flex min-h-full items-center justify-center overflow-hidden p-4">
      <div className="pointer-events-none absolute inset-0" aria-hidden>
        <div className="absolute -left-32 -top-32 h-96 w-96 rounded-full bg-accent-indigo/15 blur-3xl" />
        <div className="absolute -right-24 top-1/3 h-80 w-80 rounded-full bg-accent-violet/12 blur-3xl" />
        <div className="absolute -bottom-32 left-1/3 h-96 w-96 rounded-full bg-accent-teal/12 blur-3xl" />
      </div>
      <Card className="relative w-full max-w-sm overflow-hidden p-6 shadow-xl">
        <div className="brand-rule absolute inset-x-0 top-0" aria-hidden />
        <div className="mb-6 flex items-center gap-3">
          <span className="bg-brand flex h-10 w-10 items-center justify-center rounded-xl shadow-md shadow-accent-violet/30">
            <BarChart3 className="h-5 w-5 text-white" aria-hidden />
          </span>
          <div>
            <h1 className="font-semibold">AI Job Market Intelligence</h1>
            <p className="text-xs text-text-3">Sign in to continue</p>
          </div>
        </div>
        <form onSubmit={submit} className="space-y-4">
          <Field label="Username"><Input autoFocus autoComplete="username" value={u} onChange={(e) => setU(e.target.value)} required /></Field>
          <Field label="Password"><Input type="password" autoComplete="current-password" value={p} onChange={(e) => setP(e.target.value)} required /></Field>
          {err && <Alert tone="error">{err}</Alert>}
          <Button type="submit" className="w-full" disabled={busy}>{busy && <Spinner />} Sign in</Button>
        </form>
      </Card>
    </div>
  );
}
