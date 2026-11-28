import React, { useEffect, useState } from "react";
import { api } from "../api.js";
import { useAsync, hm } from "../hooks.js";
import { Button, EmptyState, Notice, PageHeader, SourceTag, Spinner, StatusChip, fmtDate } from "../components/ui.jsx";
import { go } from "../nav.js";

const KIND = {
  study: { label: "Study", cls: "bg-brand-tint text-brand-dark" },
  practice: { label: "Practice", cls: "bg-mid-tint text-mid" },
  recap: { label: "Recap", cls: "bg-strong-tint text-strong" },
  checkpoint: { label: "Checkpoint", cls: "bg-ink text-white" },
};

function Session({ s, openChat }) {
  const k = KIND[s.kind] || KIND.study;
  return (
    <li className="rounded-md border border-line bg-white p-3.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${k.cls}`}>{k.label}{s.part ? ` ${s.part}` : ""}</span>
        <span className="text-sm font-semibold">{s.minutes} min</span>
        {s.status && s.kind !== "recap" && <StatusChip status={s.status} />}
      </div>
      <p className="mt-2 font-medium leading-snug">{s.name}</p>
      {s.focus?.length > 0 && s.kind !== "checkpoint" && <p className="mt-1 text-sm text-muted">Focus on: {s.focus.join(", ")}</p>}
      {s.kind === "checkpoint" && s.focus?.length > 0 && <p className="mt-1 text-sm text-muted">Re-test: {s.focus.join(", ")}</p>}
      {s.tip && <p className="note mt-2 text-sm">{s.tip}</p>}
      {s.practice_questions?.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
          {s.practice_questions.map((q, i) => <li key={i}>{q}</li>)}
        </ul>
      )}
      {s.sources?.length > 0 && (
        <p className="mt-2 flex flex-wrap gap-1.5">{s.sources.map((x) => <SourceTag key={x} citation={x} />)}</p>
      )}
      <div className="mt-2 flex gap-1">
        {s.topic_id && s.kind !== "checkpoint" && <Button variant="ghost" className="px-2 py-1" onClick={() => openChat(s.topic_id)}>Explain this</Button>}
        {s.kind === "checkpoint" && <Button variant="ghost" className="px-2 py-1" onClick={() => go("quiz")}>Open the quiz</Button>}
      </div>
    </li>
  );
}

export default function RevisionPlan({ topics, openChat, refresh }) {
  const { loading, data: plan, error, reload } = useAsync(() => api("/plan"));
  const [days, setDays] = useState(5);
  const [hours, setHours] = useState(2);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (plan?.inputs) { setDays(plan.inputs.days); setHours(plan.inputs.hours_per_day); }
  }, [plan]);

  async function make(e) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try { await api("/plan", { method: "POST", body: { days: Number(days), hours_per_day: Number(hours) } }); await refresh(); reload(); } catch (x) { setErr(x.message); } finally { setBusy(false); }
  }

  if (loading) return <Spinner label="Opening your plan" />;
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!topics.length) {
    return (
      <div>
        <PageHeader title="Revision plan">A day-by-day schedule built from your gap report.</PageHeader>
        <EmptyState title="No topics yet" action={<Button onClick={() => go("upload")}>Go to materials</Button>}>Upload a syllabus first so the plan has something to schedule.</EmptyState>
      </div>
    );
  }

  return (
    <div>
      <PageHeader title="Revision plan">
        Weakest and most exam-heavy topics come first, and the schedule fits the time you have. Retake a quiz and it rebuilds itself.
      </PageHeader>

      <form onSubmit={make} className="mb-8 flex flex-wrap items-end gap-4 rounded-lg border border-line bg-white p-4">
        <div>
          <label htmlFor="days" className="text-sm font-semibold">Days until the exam</label>
          <input id="days" type="number" min="1" max="60" value={days} onChange={(e) => setDays(e.target.value)} className="mt-1 block w-28 rounded-md border border-line px-3 py-2 text-sm" />
        </div>
        <div>
          <label htmlFor="hours" className="text-sm font-semibold">Hours you can study each day</label>
          <input id="hours" type="number" min="0.5" max="16" step="0.5" value={hours} onChange={(e) => setHours(e.target.value)} className="mt-1 block w-28 rounded-md border border-line px-3 py-2 text-sm" />
        </div>
        <Button type="submit" disabled={busy}>{busy ? "Planning..." : plan ? "Rebuild my plan" : "Make my plan"}</Button>
        {err && <div className="basis-full"><Notice tone="error">{err}</Notice></div>}
      </form>

      {!plan && (
        <EmptyState title="No plan yet">
          Enter your days and daily hours above. For best results, take the diagnostic quiz first so the plan knows what's weak.
        </EmptyState>
      )}

      {plan && (
        <div className="space-y-8">
          <section className="rounded-lg border border-line bg-white p-5" aria-label="Plan summary">
            <p className="text-sm text-muted">Plan version {plan.version} · {plan.trigger} · {fmtDate(plan.created_at)}</p>
            <p className="mt-2 text-lg font-semibold">
              {hm(plan.totals.planned_minutes)} of study planned, out of the {hm(plan.totals.budget_minutes)} you have.
            </p>
            {plan.totals.spare_minutes > 0 && (
              <p className="mt-1 text-[15px] text-muted">
                You have about {hm(plan.totals.spare_minutes)} to spare. That's slack, so use it for full past papers or extra rest.
              </p>
            )}
            {plan.focus_topics?.length > 0 && <p className="mt-2 text-[15px]">Start with: <strong>{plan.focus_topics.join(", ")}</strong>.</p>}
            {plan.mastered?.length > 0 && <p className="mt-1 text-[15px] text-muted">Left out because you've mastered them: {plan.mastered.join(", ")}.</p>}
            {plan.deferred?.length > 0 && <Notice tone="warn" className="mt-3">Not enough time for: {plan.deferred.join(", ")}. Add days or hours and rebuild.</Notice>}
          </section>

          {plan.changes?.length > 0 && (
            <Notice tone="info">
              <p className="font-semibold">What changed since the last version</p>
              <ul className="mt-1 list-disc pl-5">{plan.changes.slice(0, 10).map((c, i) => <li key={i}>{c}</li>)}</ul>
            </Notice>
          )}

          <ol className="grid gap-4 md:grid-cols-2">
            {plan.days.map((d) => (
              <li key={d.day} className="rounded-lg bg-paper">
                <div className="flex items-baseline justify-between px-1 pb-2">
                  <h2 className="text-base font-semibold">Day {d.day}</h2>
                  <span className="text-sm text-muted">{d.total_minutes ? hm(d.total_minutes) : "Rest day"}</span>
                </div>
                {d.sessions.length > 0 ? (
                  <ul className="space-y-2">{d.sessions.map((s, i) => <Session key={i} s={s} openChat={openChat} />)}</ul>
                ) : (
                  <p className="rounded-md border border-dashed border-line px-3 py-4 text-sm text-muted">Nothing scheduled. Rest or revisit anything you like.</p>
                )}
              </li>
            ))}
          </ol>

          {plan.history?.length > 1 && (
            <section aria-labelledby="hist-h">
              <h2 id="hist-h" className="text-base font-semibold">Plan history</h2>
              <ul className="mt-2 space-y-1 text-sm text-muted">
                {[...plan.history].reverse().map((h) => <li key={h.version}>Version {h.version}: {h.trigger} ({hm(h.planned_minutes)} planned, {fmtDate(h.created_at)})</li>)}
              </ul>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
