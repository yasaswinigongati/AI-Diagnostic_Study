import React, { useCallback, useEffect, useState } from "react";
import { api, tokenStore } from "./api.js";
import { go } from "./nav.js";
import { Logo, Spinner } from "./components/ui.jsx";
import TopicChat from "./components/TopicChat.jsx";
import Login from "./pages/Login.jsx";
import Upload from "./pages/Upload.jsx";
import Quiz from "./pages/Quiz.jsx";
import GapReport from "./pages/GapReport.jsx";
import RevisionPlan from "./pages/RevisionPlan.jsx";
import Dashboard from "./pages/Dashboard.jsx";

const NAV = [
  { id: "upload", label: "Materials", hint: "Syllabus, notes, past papers" },
  { id: "quiz", label: "Diagnostic quiz", hint: "Find out what you don't know" },
  { id: "gap", label: "Gap report", hint: "Weak, medium, strong" },
  { id: "plan", label: "Revision plan", hint: "Your daily schedule" },
  { id: "progress", label: "Progress", hint: "Score across attempts" },
];

function useHash() {
  const read = () => window.location.hash.replace(/^#\/?/, "") || "";
  const [hash, setHash] = useState(read);
  useEffect(() => {
    const on = () => setHash(read());
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);
  return hash;
}

export default function App() {
  const [session, setSession] = useState(null); // {user, state}
  const [topics, setTopics] = useState([]);
  const [booting, setBooting] = useState(!!tokenStore.get());
  const [chat, setChat] = useState({ open: false, topicId: null });
  const hash = useHash();
  const [route, arg] = hash.split("/");

  const refresh = useCallback(async () => {
    const me = await api("/auth/me");
    const tm = await api("/topics");
    setSession(me);
    setTopics(tm.topics || []);
    return me;
  }, []);

  useEffect(() => {
    if (!tokenStore.get()) return;
    refresh().catch(() => tokenStore.set(null)).finally(() => setBooting(false));
  }, [refresh]);

  const logout = () => { tokenStore.set(null); setSession(null); setTopics([]); setChat({ open: false, topicId: null }); go(""); };
  const onLogin = async (token) => {
    tokenStore.set(token);
    const me = await refresh();
    const s = me.state;
    go(s.attempts > 0 ? "gap" : "upload");
  };

  if (booting) return <div className="mx-auto max-w-md pt-24"><Spinner label="Opening your chart" /></div>;
  if (!session) return <Login onLogin={onLogin} />;

  const page = NAV.some((n) => n.id === route) ? route : session.state.attempts > 0 ? "gap" : "upload";
  const openChat = (topicId = null) => setChat({ open: true, topicId });
  const common = { refresh, topics, session, openChat };

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[250px_1fr]">
      <aside className="border-b border-line bg-white lg:sticky lg:top-0 lg:h-screen lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between px-5 py-4 lg:block">
          <Logo />
          <button onClick={logout} className="text-sm text-muted underline-offset-2 hover:text-ink hover:underline lg:hidden">Log out</button>
        </div>
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-col lg:overflow-visible lg:pb-0">
          {NAV.map((n) => {
            const active = page === n.id;
            return (
              <a
                key={n.id}
                href={`#/${n.id}`}
                aria-current={active ? "page" : undefined}
                className={`shrink-0 rounded-md px-3 py-2 transition-colors lg:py-2.5 ${active ? "bg-brand-tint text-brand-dark" : "text-ink hover:bg-paper"}`}
              >
                <span className="block text-sm font-semibold">{n.label}</span>
                <span className="hidden text-xs text-muted lg:block">{n.hint}</span>
              </a>
            );
          })}
        </nav>
        <div className="mt-6 hidden border-t border-line px-5 py-4 lg:block">
          <p className="truncate text-sm font-medium">{session.user.name}</p>
          <p className="truncate text-xs text-muted">{session.user.email}</p>
          <button onClick={logout} className="mt-2 text-sm text-muted underline-offset-2 hover:text-ink hover:underline">Log out</button>
        </div>
      </aside>

      <main className="min-w-0 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
        <div className="mx-auto max-w-4xl">
          {page === "upload" && <Upload {...common} />}
          {page === "quiz" && <Quiz {...common} mode={arg} />}
          {page === "gap" && <GapReport {...common} />}
          {page === "plan" && <RevisionPlan {...common} />}
          {page === "progress" && <Dashboard {...common} />}
        </div>
      </main>

      {!chat.open && (
        <button
          onClick={() => openChat(null)}
          className="fixed bottom-5 right-5 z-30 rounded-full bg-ink px-5 py-3 text-sm font-medium text-white shadow-lg transition-colors hover:bg-brand-dark"
        >
          Explain a topic
        </button>
      )}
      <TopicChat open={chat.open} topicId={chat.topicId} topics={topics} onClose={() => setChat({ ...chat, open: false })} />
    </div>
  );
}
