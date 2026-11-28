import React, { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";
import { Button, EmptyState, Notice, PageHeader, SourceTag, Spinner } from "../components/ui.jsx";
import { go } from "../nav.js";

function Setup({ topics, preselect, onStart, busy, error, attempts }) {
  const [chosen, setChosen] = useState(() => new Set(preselect ? [preselect] : topics.map((t) => t.id)));
  const [per, setPer] = useState(3);
  const [weakOnly, setWeakOnly] = useState(false);
  const toggle = (id) => setChosen((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const all = chosen.size === topics.length;
  return (
    <div className="space-y-6">
      <fieldset>
        <legend className="text-sm font-semibold">Topics to test</legend>
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          {topics.map((t) => (
            <label key={t.id} className="flex cursor-pointer items-center gap-3 rounded-md border border-line bg-white px-3 py-2.5 text-sm hover:border-brand">
              <input type="checkbox" checked={chosen.has(t.id)} onChange={() => toggle(t.id)} />
              <span>{t.name}</span>
            </label>
          ))}
        </div>
        <button type="button" className="mt-2 text-sm text-brand-dark underline underline-offset-2" onClick={() => setChosen(new Set(all ? [] : topics.map((t) => t.id)))}>
          {all ? "Clear all" : "Select all"}
        </button>
      </fieldset>

      <div className="flex flex-wrap items-end gap-6">
        <div>
          <label htmlFor="per" className="text-sm font-semibold">Questions per topic</label>
          <select id="per" value={per} onChange={(e) => setPer(Number(e.target.value))} className="mt-1 block rounded-md border border-line bg-white px-3 py-2 text-sm">
            {[2, 3, 4].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
        {attempts > 0 && (
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={weakOnly} onChange={(e) => setWeakOnly(e.target.checked)} />
            Skip topics I've already mastered
          </label>
        )}
      </div>

      {error && <Notice tone="error">{error}</Notice>}
      <Button disabled={busy || chosen.size === 0} onClick={() => onStart({ topic_ids: all ? null : [...chosen], per_topic: per, weak_only: weakOnly })}>
        {busy ? "Searching your notes and writing questions..." : "Start the quiz"}
      </Button>
    </div>
  );
}

function Question({ q, n, value, onChange }) {
  return (
    <fieldset className="rounded-lg border border-line bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted">Question {n} · {q.topic}</p>
        <SourceTag citation={q.citation} section={q.section} />
      </div>
      <legend className="sr-only">Question {n}</legend>
      <p className="mt-3 text-[16px] font-medium leading-snug">{q.question}</p>
      {q.qtype === "mcq" ? (
        <div className="mt-3 grid gap-2">
          {q.options.map((o) => (
            <label key={o} className={`flex cursor-pointer items-center gap-3 rounded-md border px-3 py-2.5 text-sm transition-colors ${value === o ? "border-brand bg-brand-tint" : "border-line hover:border-brand"}`}>
              <input type="radio" name={`q${q.id}`} checked={value === o} onChange={() => onChange(o)} />
              {o}
            </label>
          ))}
        </div>
      ) : (
        <div className="mt-3">
          <label htmlFor={`q${q.id}`} className="sr-only">Your answer</label>
          <input id={`q${q.id}`} value={value || ""} onChange={(e) => onChange(e.target.value)} placeholder="Type the missing term" autoComplete="off"
            className="w-full max-w-sm rounded-md border border-line bg-white px-3 py-2.5 text-sm" />
        </div>
      )}
    </fieldset>
  );
}

function Review({ r, onAgain }) {
  const delta = (t) => (t.previous_accuracy_pct === null || t.previous_accuracy_pct === undefined ? null : Math.round(t.accuracy_pct - t.previous_accuracy_pct));
  return (
    <div className="space-y-8">
      <section className="rounded-lg border border-line bg-white p-5">
        <p className="text-sm text-muted">Attempt {r.number}</p>
        <p className="mt-1 text-3xl font-semibold tracking-tight">{r.correct} of {r.total} correct <span className="text-muted">({Math.round(r.score_pct)}%)</span></p>
        <ul className="mt-4 grid gap-2 sm:grid-cols-2">
          {r.topic_results.map((t) => {
            const d = delta(t);
            return (
              <li key={t.topic_id} className="flex items-center justify-between gap-3 rounded-md bg-paper px-3 py-2 text-sm">
                <span className="truncate">{t.topic}</span>
                <span className="shrink-0 font-medium">
                  {t.correct}/{t.total}
                  {d !== null && d !== 0 && <span className={`ml-2 ${d > 0 ? "text-strong" : "text-weak"}`}>{d > 0 ? "+" : ""}{d} pts</span>}
                </span>
              </li>
            );
          })}
        </ul>
        {r.plan_changes?.length > 0 && (
          <Notice tone="good" className="mt-4">
            <p className="font-semibold">Your revision plan updated itself</p>
            <ul className="mt-1 list-disc pl-5">{r.plan_changes.slice(0, 6).map((c, i) => <li key={i}>{c}</li>)}</ul>
          </Notice>
        )}
        <div className="mt-5 flex flex-wrap gap-2">
          <Button onClick={() => go("gap")}>See your gap report</Button>
          <Button variant="secondary" onClick={() => go("plan")}>Open your revision plan</Button>
          <Button variant="ghost" onClick={onAgain}>Take another quiz</Button>
        </div>
      </section>

      <section aria-labelledby="rev-h">
        <h2 id="rev-h" className="text-lg font-semibold">Question by question</h2>
        <ol className="mt-3 space-y-3">
          {r.questions.map((q, i) => (
            <li key={q.id} className={`rounded-lg border bg-white p-4 ${q.is_correct ? "border-strong/30" : "border-weak/30"}`}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${q.is_correct ? "bg-strong-tint text-strong" : "bg-weak-tint text-weak"}`}>
                  {q.is_correct ? "Correct" : "Not quite"}
                </span>
                <SourceTag citation={q.citation} section={q.section} />
              </div>
              <p className="mt-2 font-medium">{i + 1}. {q.question}</p>
              <p className="mt-2 text-sm"><span className="text-muted">Your answer:</span> {q.your_answer || <em className="text-muted">left blank</em>}</p>
              {!q.is_correct && <p className="text-sm"><span className="text-muted">Correct answer:</span> <strong>{q.correct_answer}</strong></p>}
              <p className="note mt-2 text-[15px]">{q.feedback}</p>
              <details className="mt-2 text-sm">
                <summary className="cursor-pointer text-brand-dark">Show the passage from your notes</summary>
                <p className="mt-2 rounded-md bg-paper p-3 leading-relaxed text-muted">{q.source_text}</p>
              </details>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

export default function Quiz({ topics, refresh, mode }) {
  const [phase, setPhase] = useState("setup");
  const [quiz, setQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [review, setReview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [attempts, setAttempts] = useState(0);
  const preselect = mode && /^\d+$/.test(mode) ? Number(mode) : null;

  useEffect(() => { api("/quiz").then((a) => setAttempts(a.length)).catch(() => {}); }, [review]);

  const answered = useMemo(() => Object.values(answers).filter((v) => v && v.trim()).length, [answers]);

  async function start(opts) {
    setBusy(true);
    setError("");
    try {
      const q = await api("/quiz/generate", { method: "POST", body: opts });
      setQuiz(q);
      setAnswers({});
      setPhase("taking");
      window.scrollTo({ top: 0 });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  async function submit() {
    const blank = quiz.total - answered;
    if (blank > 0 && !window.confirm(`${blank} question${blank === 1 ? " is" : "s are"} still blank and will count as wrong. Submit anyway?`)) return;
    setBusy(true);
    setError("");
    try {
      const r = await api(`/quiz/${quiz.id}/submit`, { method: "POST", body: { answers } });
      setReview(r);
      setPhase("review");
      window.scrollTo({ top: 0 });
      await refresh();
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }

  if (!topics.length) {
    return (
      <div>
        <PageHeader title="Diagnostic quiz">A short test written from your own notes.</PageHeader>
        <EmptyState title="Upload a syllabus and notes first" action={<Button onClick={() => go("upload")}>Go to materials</Button>}>
          The quiz needs a topic list to test against and notes to draw questions from.
        </EmptyState>
      </div>
    );
  }

  return (
    <div>
      <PageHeader title="Diagnostic quiz">
        {phase === "setup" && "Questions are written from your own notes, and each one tells you which page it came from. Don't look anything up. The point is to find out what you don't know yet."}
        {phase === "taking" && `${answered} of ${quiz.total} answered`}
        {phase === "review" && "Here's what you got and why."}
      </PageHeader>

      {phase === "setup" && <Setup topics={topics} preselect={preselect} onStart={start} busy={busy} error={error} attempts={attempts} />}

      {phase === "taking" && quiz && (
        <div className="space-y-4">
          {quiz.skipped_topics?.length > 0 && <Notice tone="warn">No matching notes found for: {quiz.skipped_topics.join(", ")}. Those topics were left out.</Notice>}
          {quiz.questions.map((q, i) => (
            <Question key={q.id} q={q} n={i + 1} value={answers[q.id]} onChange={(v) => setAnswers({ ...answers, [q.id]: v })} />
          ))}
          {error && <Notice tone="error">{error}</Notice>}
          {/* Submit sits on the left: the floating "Explain a topic" button lives at the bottom right. */}
          <div className="sticky bottom-0 -mx-4 flex items-center gap-4 border-t border-line bg-paper/95 px-4 py-3 backdrop-blur sm:-mx-8 sm:px-8">
            <Button onClick={submit} disabled={busy}>{busy ? "Checking your answers..." : "Submit answers"}</Button>
            <span className="text-sm text-muted">{answered} of {quiz.total} answered</span>
          </div>
        </div>
      )}

      {phase === "review" && review && <Review r={review} onAgain={() => { setPhase("setup"); setReview(null); }} />}
      {busy && phase === "setup" && <Spinner label="Finding the right passages in your notes" />}
    </div>
  );
}
