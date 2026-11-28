import React, { useState } from "react";
import { api, uploadDocument } from "../api.js";
import { useAsync } from "../hooks.js";
import { Button, EmptyState, Notice, PageHeader, Spinner, fmtDate } from "../components/ui.jsx";
import { go } from "../nav.js";

const SLOTS = [
  { type: "Syllabus", title: "Syllabus", help: "The list of topics. It becomes your topic map." },
  { type: "Study Material", title: "Notes and chapters", help: "Textbook chapters and class notes. Quiz questions come only from these." },
  { type: "Past Papers", title: "Past exam papers", help: "Used to see which topics the exam asks about most." },
];

function Slot({ slot, onDone, setMsg }) {
  const [busy, setBusy] = useState(false);
  async function pick(e) {
    const files = [...e.target.files];
    e.target.value = "";
    if (!files.length) return;
    setBusy(true);
    setMsg(null);
    try {
      const done = [];
      for (const f of files) {
        const r = await uploadDocument(f, slot.type);
        done.push(`${r.document.filename} (${r.document.pages} page${r.document.pages === 1 ? "" : "s"}, ${r.document.chunks} searchable chunks)`);
      }
      setMsg({ tone: "good", text: `Added ${done.join("; ")}.` });
      await onDone();
    } catch (err) {
      setMsg({ tone: "error", text: err.message });
    } finally { setBusy(false); }
  }
  return (
    <label className="flex cursor-pointer flex-col rounded-lg border border-dashed border-line bg-white p-4 transition-colors hover:border-brand focus-within:border-brand">
      <span className="font-semibold">{slot.title}</span>
      <span className="mt-1 flex-1 text-sm text-muted">{slot.help}</span>
      <span className="mt-3 text-sm font-medium text-brand-dark">{busy ? "Reading your file..." : "Choose PDF or text files"}</span>
      <input type="file" multiple accept=".pdf,.txt,.md" className="sr-only" onChange={pick} disabled={busy} />
    </label>
  );
}

function TopicMap({ tm }) {
  const [open, setOpen] = useState(null);
  const max = Math.max(1, ...tm.topics.map((t) => t.past_paper_frequency));
  return (
    <section aria-labelledby="map-h" className="mt-10">
      <h2 id="map-h" className="text-lg font-semibold">Your topic map</h2>
      <p className="mt-1 text-sm text-muted">
        Read from your syllabus. {tm.mapped_questions} of {tm.total_past_questions} past-paper questions were matched to a topic, so you can see where the marks are.
      </p>
      <ul className="mt-4 divide-y divide-line overflow-hidden rounded-lg border border-line bg-white">
        {tm.topics.map((t) => (
          <li key={t.id} className="px-4 py-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <p className="min-w-0 flex-1 font-medium">{t.name}</p>
              <div className="flex items-center gap-2 text-sm text-muted" title="Past-paper questions on this topic">
                <span className="h-2 w-24 overflow-hidden rounded-full bg-paper" aria-hidden="true">
                  <span className="block h-full rounded-full bg-brand" style={{ width: `${(t.past_paper_frequency / max) * 100}%` }} />
                </span>
                <span>{t.past_paper_frequency} past question{t.past_paper_frequency === 1 ? "" : "s"} ({Math.round(t.weightage_pct)}%)</span>
              </div>
              {t.past_questions.length > 0 && (
                <button className="text-sm text-brand-dark underline underline-offset-2" aria-expanded={open === t.id} onClick={() => setOpen(open === t.id ? null : t.id)}>
                  {open === t.id ? "Hide questions" : "Show questions"}
                </button>
              )}
            </div>
            <p className="mt-1 text-sm text-muted">{t.subtopics.join(" · ")}</p>
            {open === t.id && (
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                {t.past_questions.map((q, i) => <li key={i}>{q.text}</li>)}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

export default function Upload({ refresh }) {
  const docs = useAsync(() => api("/documents"));
  const topics = useAsync(() => api("/topics"));
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState(false);

  async function reloadAll() {
    docs.reload();
    topics.reload();
    await refresh();
  }
  async function remove(id) {
    try { await api(`/documents/${id}`, { method: "DELETE" }); await reloadAll(); } catch (e) { setMsg({ tone: "error", text: e.message }); }
  }
  async function loadSample(withHistory) {
    setBusy(true);
    setMsg(null);
    try {
      await api(`/demo/load?with_history=${withHistory}`, { method: "POST" });
      setMsg({ tone: "good", text: withHistory ? "Sample Biology course loaded with two earlier attempts." : "Sample Biology course loaded. You're ready for your first quiz." });
      await reloadAll();
    } catch (e) { setMsg({ tone: "error", text: e.message }); } finally { setBusy(false); }
  }

  const hasStudy = (docs.data || []).some((d) => d.doc_type === "Study Material");
  const hasTopics = (topics.data?.topics || []).length > 0;

  return (
    <div>
      <PageHeader title="Your materials" actions={hasStudy && hasTopics ? <Button onClick={() => go("quiz")}>Take the diagnostic quiz</Button> : null}>
        Upload your syllabus, notes and past papers. Everything the app asks you or explains to you comes from these files.
      </PageHeader>

      {msg && <Notice tone={msg.tone} className="mb-4">{msg.text}</Notice>}

      <div className="grid gap-3 sm:grid-cols-3">
        {SLOTS.map((s) => <Slot key={s.type} slot={s} onDone={reloadAll} setMsg={setMsg} />)}
      </div>

      {docs.loading && <Spinner label="Loading your files" />}
      {docs.data && docs.data.length === 0 && (
        <div className="mt-6">
          <EmptyState
            title="Nothing uploaded yet"
            action={<Button variant="secondary" disabled={busy} onClick={() => loadSample(false)}>{busy ? "Loading..." : "Try the sample Biology course"}</Button>}
          >
            Add a syllabus and some notes to begin. Or load the sample Biology course to see the whole loop in a minute.
          </EmptyState>
        </div>
      )}

      {docs.data && docs.data.length > 0 && (
        <section aria-labelledby="files-h" className="mt-8">
          <h2 id="files-h" className="text-lg font-semibold">Uploaded files</h2>
          <ul className="mt-3 divide-y divide-line overflow-hidden rounded-lg border border-line bg-white">
            {docs.data.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3">
                <span className="min-w-0 flex-1 truncate font-medium">{d.filename}</span>
                <span className="rounded-full bg-brand-tint px-2.5 py-0.5 text-xs font-medium text-brand-dark">{d.doc_type}</span>
                <span className="text-sm text-muted">{d.pages} page{d.pages === 1 ? "" : "s"} · {d.chunks} chunks · {fmtDate(d.uploaded_at)}</span>
                <Button variant="danger" className="px-2 py-1" onClick={() => remove(d.id)} aria-label={`Remove ${d.filename}`}>Remove</Button>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-sm text-muted">
            Want a clean start? <button className="text-brand-dark underline underline-offset-2" disabled={busy} onClick={() => loadSample(false)}>Reset to the sample course</button>
            {" "}or <button className="text-brand-dark underline underline-offset-2" disabled={busy} onClick={() => loadSample(true)}>reset it with two quiz attempts already taken</button>.
          </p>
        </section>
      )}

      {topics.data && hasTopics && <TopicMap tm={topics.data} />}

      <details className="mt-10 rounded-lg border border-line bg-white px-4 py-3">
        <summary className="cursor-pointer font-medium">How the app keeps your notes and the AI separate</summary>
        <div className="mt-3 grid gap-4 text-sm leading-relaxed text-muted sm:grid-cols-2">
          <div>
            <p className="font-semibold text-ink">Step A: retrieval (no AI writing)</p>
            <p className="mt-1">Your files are split into small chunks tagged with file, page and section, then stored in a search index that only you can query. For any topic, the app looks up the 3 to 5 closest chunks of your notes. This is plain search, and nothing is invented here.</p>
          </div>
          <div>
            <p className="font-semibold text-ink">Step B: generation (only what step A found)</p>
            <p className="mt-1">Questions, grading, explanations, diagnoses and plan tips are written from those chunks alone. The citation shown on screen comes from the chunk's own label, not from the AI, and if your notes don't cover something the tutor says so instead of guessing.</p>
          </div>
        </div>
      </details>
    </div>
  );
}
