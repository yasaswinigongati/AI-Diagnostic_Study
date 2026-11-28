import React from "react";
import { api } from "../api.js";
import { useAsync, pct } from "../hooks.js";
import { Button, EmptyState, Notice, PageHeader, RangeBar, SourceTag, Spinner, StatusChip } from "../components/ui.jsx";
import { go } from "../nav.js";

const GROUPS = [
  { status: "Weak", title: "Needs serious work" },
  { status: "Medium", title: "Partly understood" },
  { status: "Unassessed", title: "Not tested yet" },
  { status: "Strong", title: "Already solid" },
];

function Tile({ label, value, sub }) {
  return (
    <div className="rounded-lg border border-line bg-white px-4 py-3">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-0.5 text-2xl font-semibold tracking-tight">{value}</p>
      {sub && <p className="text-xs text-muted">{sub}</p>}
    </div>
  );
}

function TopicRow({ t, openChat }) {
  const trend = t.trend_pct;
  return (
    <li className="rounded-lg border border-line bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-[17px] font-semibold">{t.name}</h3>
        <StatusChip status={t.status} />
      </div>

      <RangeBar value={t.accuracy_pct} previous={t.previous_accuracy_pct} label={`${t.name} accuracy`} />
      <p className="-mt-1 text-sm text-muted">
        {t.assessed ? <>{t.correct} of {t.total} correct ({pct(t.accuracy_pct)})</> : "No quiz taken on this topic yet"}
        {trend !== null && trend !== undefined && trend !== 0 && (
          <span className={`ml-2 font-medium ${trend > 0 ? "text-strong" : "text-weak"}`}>{trend > 0 ? "up" : "down"} {Math.abs(Math.round(trend))} points since last attempt</span>
        )}
        <span className="ml-2">· Past papers: {t.past_paper_frequency} question{t.past_paper_frequency === 1 ? "" : "s"} ({Math.round(t.weightage_pct)}% of the exam)</span>
      </p>

      <p className="note mt-3 text-[15px]">{t.reason}</p>

      {t.missed_subtopics?.length > 0 && (
        <p className="mt-3 flex flex-wrap items-center gap-1.5 text-sm">
          <span className="text-muted">Weak spots:</span>
          {t.missed_subtopics.map((s) => <span key={s} className="rounded-full bg-weak-tint px-2.5 py-0.5 text-xs font-medium text-weak">{s}</span>)}
        </p>
      )}
      {t.review_sources?.length > 0 && (
        <p className="mt-3 flex flex-wrap items-center gap-1.5 text-sm">
          <span className="text-muted">Re-read:</span>
          {t.review_sources.map((s) => <SourceTag key={s} citation={s} />)}
        </p>
      )}

      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => openChat(t.id)}>Explain this topic</Button>
        <Button variant="ghost" onClick={() => go(`quiz/${t.id}`)}>Quiz me on this</Button>
      </div>
    </li>
  );
}

export default function GapReport({ openChat }) {
  const { loading, data, error } = useAsync(() => api("/gap-report"));
  if (loading) return <Spinner label="Reading your results" />;
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data.topics.length) {
    return (
      <div>
        <PageHeader title="Gap report">Your weak, medium and strong topics, with the reason for each.</PageHeader>
        <EmptyState title="Nothing to diagnose yet" action={<Button onClick={() => go("upload")}>Go to materials</Button>}>
          Upload a syllabus and notes, then take the diagnostic quiz. The report appears here.
        </EmptyState>
      </div>
    );
  }
  const c = data.counts;
  return (
    <div>
      <PageHeader
        title="Gap report"
        actions={<Button onClick={() => go("plan")}>Build my revision plan</Button>}
      >
        {data.attempts_taken
          ? "This is what your quiz answers say about each topic, weakest and most exam-heavy first."
          : "You haven't taken a quiz yet. Topics that carry a lot of marks are flagged as weak until you do."}
      </PageHeader>

      <div className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Tile label="Exam readiness" value={data.readiness_pct === null ? "-" : pct(data.readiness_pct)} sub="weighted by exam marks" />
        <Tile label="Weak topics" value={c.Weak} sub={`${c.Medium} medium, ${c.Strong} strong`} />
        <Tile label="Topics tested" value={pct(data.coverage_pct)} sub={`${data.attempts_taken} attempt${data.attempts_taken === 1 ? "" : "s"} so far`} />
        <Tile label="Latest score" value={data.latest_attempt ? pct(data.latest_attempt.score_pct) : "-"} sub={data.latest_attempt ? `${data.latest_attempt.correct} of ${data.latest_attempt.total}` : "take a quiz"} />
      </div>

      {data.attempts_taken === 0 && (
        <Notice tone="info" className="mb-6">
          <span className="font-semibold">Start with the quiz.</span> The sorting below is only a guess from past-paper weight until you answer some questions.{" "}
          <button className="font-medium underline underline-offset-2" onClick={() => go("quiz")}>Take the quiz</button>
        </Notice>
      )}

      {GROUPS.map((g) => {
        const rows = data.topics.filter((t) => t.status === g.status);
        if (!rows.length) return null;
        return (
          <section key={g.status} className="mb-8" aria-labelledby={`g-${g.status}`}>
            <h2 id={`g-${g.status}`} className="mb-3 flex items-center gap-2 text-lg font-semibold">
              {g.title} <span className="text-sm font-normal text-muted">{rows.length} topic{rows.length === 1 ? "" : "s"}</span>
            </h2>
            <ul className="space-y-3">{rows.map((t) => <TopicRow key={t.id} t={t} openChat={openChat} />)}</ul>
          </section>
        );
      })}
    </div>
  );
}
