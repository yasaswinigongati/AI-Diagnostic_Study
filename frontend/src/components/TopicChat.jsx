import React, { useEffect, useRef, useState } from "react";
import { api } from "../api.js";
import { Button, SourceTag } from "./ui.jsx";

/** Side panel. Every answer goes through the same retrieve-then-generate pipeline as the quiz,
 *  and when the notes don't cover a question it says so instead of guessing. */
export default function TopicChat({ open, topicId, topics, onClose }) {
  const [topic, setTopic] = useState("");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState([]);
  const endRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => { if (open) setTopic(topicId ? String(topicId) : ""); }, [open, topicId]);
  useEffect(() => { if (open) inputRef.current?.focus(); }, [open]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, busy]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const current = topics.find((t) => String(t.id) === topic);

  async function ask(text) {
    const message = text.trim();
    if (message.length < 2 || busy) return;
    setMessages((m) => [...m, { role: "user", text: message }]);
    setInput("");
    setBusy(true);
    try {
      const r = await api("/chat", { method: "POST", body: { message, topic_id: topic ? Number(topic) : null } });
      setMessages((m) => [...m, { role: "tutor", ...r }]);
    } catch (e) {
      setMessages((m) => [...m, { role: "tutor", covered: false, answer: e.message, sources: [] }]);
    } finally { setBusy(false); }
  }

  return (
    <>
      {open && <div className="fixed inset-0 z-40 bg-ink/20 lg:hidden" onClick={onClose} aria-hidden="true" />}
      <aside
        aria-label="Explain this topic"
        aria-hidden={!open}
        className={`fixed right-0 top-0 z-50 flex h-full w-full max-w-md flex-col border-l border-line bg-white shadow-2xl transition-transform duration-200 ${open ? "translate-x-0" : "pointer-events-none translate-x-full"}`}
      >
        <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
          <div>
            <h2 className="text-base font-semibold">Explain this topic</h2>
            <p className="mt-0.5 text-xs text-muted">Answers come only from your uploaded notes, with the page they came from.</p>
          </div>
          <button onClick={onClose} className="rounded p-1 text-muted hover:bg-paper hover:text-ink" aria-label="Close panel" tabIndex={open ? 0 : -1}>
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><path d="M6 6l12 12M18 6 6 18" /></svg>
          </button>
        </div>

        <div className="border-b border-line px-5 py-3">
          <label className="text-xs font-medium text-muted" htmlFor="chat-topic">Focus on</label>
          <select id="chat-topic" value={topic} onChange={(e) => setTopic(e.target.value)} tabIndex={open ? 0 : -1}
            className="mt-1 w-full rounded-md border border-line bg-white px-3 py-2 text-sm">
            <option value="">All my material</option>
            {topics.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4" aria-live="polite">
          {messages.length === 0 && (
            <div className="text-sm text-muted">
              <p>Ask about anything in your notes.</p>
              <div className="mt-3 flex flex-col items-start gap-2">
                {(current ? [`Explain ${current.name} simply`, `What are the key points of ${current.name}?`] : ["What does the mitochondria do?", "How does the Calvin cycle fix carbon dioxide?"]).map((q) => (
                  <button key={q} onClick={() => ask(q)} tabIndex={open ? 0 : -1} className="rounded-md border border-line px-3 py-1.5 text-left text-sm text-ink hover:border-brand hover:text-brand-dark">{q}</button>
                ))}
              </div>
            </div>
          )}
          {messages.map((m, i) =>
            m.role === "user" ? (
              <div key={i} className="ml-8 rounded-lg bg-ink px-3.5 py-2.5 text-sm text-white">{m.text}</div>
            ) : (
              <div key={i} className={`mr-4 rounded-lg border px-3.5 py-3 ${m.covered ? "border-line bg-paper" : "border-mid/30 bg-mid-tint"}`}>
                {!m.covered && <p className="mb-1 text-xs font-semibold text-mid">Not in your material</p>}
                <p className="note text-[15px]">{m.answer}</p>
                {m.sources?.length > 0 && (
                  <ul className="mt-3 space-y-2 border-t border-line pt-2.5">
                    {m.sources.map((s, j) => (
                      <li key={j}>
                        <SourceTag citation={s.citation} section={s.section} />
                        <p className="mt-1 line-clamp-2 text-xs text-muted">“{s.excerpt}”</p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )
          )}
          {busy && <p className="text-sm text-muted">Searching your notes…</p>}
          <div ref={endRef} />
        </div>

        <form onSubmit={(e) => { e.preventDefault(); ask(input); }} className="flex gap-2 border-t border-line px-5 py-3">
          <input ref={inputRef} value={input} onChange={(e) => setInput(e.target.value)} placeholder="Ask about your notes" tabIndex={open ? 0 : -1}
            className="min-w-0 flex-1 rounded-md border border-line px-3 py-2 text-sm" maxLength={1000} aria-label="Your question" />
          <Button type="submit" disabled={busy || input.trim().length < 2} tabIndex={open ? 0 : -1}>Ask</Button>
        </form>
      </aside>
    </>
  );
}
