import React, { useState } from "react";
import { api } from "../api.js";
import { Button, Logo, Notice, RangeBar, SourceTag, StatusChip } from "../components/ui.jsx";

const DEMO = { email: "student@demo.com", password: "demo123" };

export default function Login({ onLogin }) {
  const [mode, setMode] = useState("login");
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  async function submit(e, creds) {
    e?.preventDefault();
    setBusy(true);
    setError("");
    try {
      const body = creds || form;
      const r = mode === "login" || creds
        ? await api("/auth/login", { method: "POST", body: { email: body.email, password: body.password } })
        : await api("/auth/register", { method: "POST", body: { name: form.name || "Student", email: form.email, password: form.password } });
      await onLogin(r.token);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[1.15fr_1fr]">
      <section className="flex flex-col justify-between gap-10 bg-white px-6 py-8 sm:px-12 lg:px-16 lg:py-12">
        <Logo />
        <div className="max-w-xl">
          <h1 className="font-display text-4xl leading-[1.12] tracking-tight sm:text-5xl">
            You can't ask about the thing you don't know you're missing.
          </h1>
          <p className="mt-5 max-w-lg text-[17px] leading-relaxed text-muted">
            Most study apps wait for your questions. GapFinder tests you on your own notes first, finds the topics that are
            actually weak, and builds a revision plan around them.
          </p>

          <figure className="mt-9 rounded-xl border border-line bg-paper p-5" aria-label="Example of a diagnosis">
            <div className="flex items-center justify-between gap-3">
              <p className="font-semibold">Photosynthesis</p>
              <StatusChip status="Weak" />
            </div>
            <RangeBar value={33} label="Photosynthesis accuracy" />
            <p className="note mt-1 text-[15px]">
              Missed 2 of 3 questions, mainly in Calvin cycle and factors affecting photosynthesis. It makes up 20% of your
              past-paper questions, so it goes first in your plan.
            </p>
            <figcaption className="mt-3"><SourceTag citation="Biology_Notes_Cell_and_Energy.pdf, Page 3" section="2.3 Calvin Cycle" /></figcaption>
          </figure>
        </div>
        <p className="text-sm text-muted">Every question and answer shows the page of your notes it came from.</p>
      </section>

      <section className="flex items-center justify-center px-6 py-12 sm:px-12">
        <div className="w-full max-w-sm">
          <h2 className="text-xl font-semibold">{mode === "login" ? "Log in to your chart" : "Create your account"}</h2>

          <form onSubmit={submit} className="mt-5 space-y-4">
            {mode === "register" && (
              <div>
                <label htmlFor="name" className="text-sm font-medium">Your name</label>
                <input id="name" value={form.name} onChange={set("name")} autoComplete="name" className="mt-1 w-full rounded-md border border-line bg-white px-3 py-2.5 text-sm" />
              </div>
            )}
            <div>
              <label htmlFor="email" className="text-sm font-medium">Email</label>
              <input id="email" type="email" required value={form.email} onChange={set("email")} autoComplete="email" className="mt-1 w-full rounded-md border border-line bg-white px-3 py-2.5 text-sm" />
            </div>
            <div>
              <label htmlFor="password" className="text-sm font-medium">Password</label>
              <input id="password" type="password" required minLength={mode === "register" ? 6 : 1} value={form.password} onChange={set("password")}
                autoComplete={mode === "login" ? "current-password" : "new-password"} className="mt-1 w-full rounded-md border border-line bg-white px-3 py-2.5 text-sm" />
              {mode === "register" && <p className="mt-1 text-xs text-muted">At least 6 characters.</p>}
            </div>
            {error && <Notice tone="error">{error}</Notice>}
            <Button type="submit" disabled={busy} className="w-full py-2.5">{mode === "login" ? "Log in" : "Create account"}</Button>
          </form>

          <div className="mt-6 rounded-lg border border-line bg-white p-4">
            <p className="text-sm font-semibold">Just looking around?</p>
            <p className="mt-1 text-sm text-muted">
              The demo account comes with a Biology course and two quiz attempts already taken.
            </p>
            <p className="mt-2 text-sm"><span className="text-muted">Email</span> <code className="rounded bg-paper px-1.5 py-0.5">{DEMO.email}</code></p>
            <p className="mt-1 text-sm"><span className="text-muted">Password</span> <code className="rounded bg-paper px-1.5 py-0.5">{DEMO.password}</code></p>
            <Button variant="secondary" disabled={busy} className="mt-3 w-full" onClick={() => { setMode("login"); setForm({ ...form, ...DEMO }); submit(null, DEMO); }}>
              Open the demo account
            </Button>
          </div>

          <p className="mt-6 text-sm text-muted">
            {mode === "login" ? "New here? " : "Already have an account? "}
            <button type="button" className="font-medium text-brand-dark underline underline-offset-2" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
              {mode === "login" ? "Create an account" : "Log in"}
            </button>
          </p>
        </div>
      </section>
    </div>
  );
}
