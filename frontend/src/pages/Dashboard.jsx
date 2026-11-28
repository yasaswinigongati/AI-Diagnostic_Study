import React, { useMemo, useState } from "react";
import { api } from "../api.js";
import { useAsync, pct } from "../hooks.js";
import { Button, EmptyState, Notice, PageHeader, Spinner, fmtDate } from "../components/ui.jsx";
import { go } from "../nav.js";

/** Plain SVG line chart: score (0-100) per attempt, with the 50 and 80 thresholds drawn as reference lines. */
function Chart({ points, label }) {
  const W = 640, H = 260, L = 40, R = 20, T = 16, B = 34;
  const x = (i) => (points.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (points.length - 1));
  const y = (v) => T + ((100 - v) * (H - T - B)) / 100;
  const pts = points.filter((p) => p.value !== null && p.value !== undefined);
  const path = pts.map((p, i) => `${i ? "L" : "M"}${x(p.i)},${y(p.value)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={label}>
      <rect x={L} y={y(100)} width={W - L - R} height={y(80) - y(100)} fill="var(--color-strong-tint)" />
      <rect x={L} y={y(80)} width={W - L - R} height={y(50) - y(80)} fill="var(--color-mid-tint)" />
      <rect x={L} y={y(50)} width={W - L - R} height={y(0) - y(50)} fill="var(--color-weak-tint)" opacity=".6" />
      {[0, 50, 80, 100].map((g) => (
        <g key={g}>
          <line x1={L} x2={W - R} y1={y(g)} y2={y(g)} stroke="var(--color-line)" />
          <text x={L - 8} y={y(g) + 4} textAnchor="end" fontSize="11" fill="var(--color-muted)">{g}%</text>
        </g>
      ))}
      {points.map((p) => (
        <text key={p.i} x={x(p.i)} y={H - 10} textAnchor="middle" fontSize="12" fill="var(--color-muted)">Attempt {p.attempt}</text>
      ))}
      {pts.length > 1 && <path d={path} fill="none" stroke="var(--color-brand)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />}
      {pts.map((p) => (
        <g key={p.i}>
          <circle cx={x(p.i)} cy={y(p.value)} r="5" fill="var(--color-brand)" stroke="#fff" strokeWidth="2" />
          <text x={x(p.i)} y={y(p.value) - 11} textAnchor="middle" fontSize="12" fontWeight="600" fill="var(--color-ink)">{Math.round(p.value)}%</text>
        </g>
      ))}
    </svg>
  );
}

export default function Dashboard() {
  const { loading, data, error } = useAsync(() => api("/progress"));
  const [pick, setPick] = useState("overall");

  const points = useMemo(() => {
    if (!data) return [];
    return data.series.map((row, i) => ({ i, attempt: row.attempt, value: pick === "overall" ? row.overall : row[pick] ?? null }));
  }, [data, pick]);

  if (loading) return <Spinner label="Loading your progress" />;
  if (error) return <Notice tone="error">{error}</Notice>;

  if (!data.attempts.length) {
    return (
      <div>
        <PageHeader title="Progress">Your score across quiz attempts.</PageHeader>
        <EmptyState title="No attempts yet" action={<Button onClick={() => go("quiz")}>Take the diagnostic quiz</Button>}>
          After your first quiz this page shows how your score changes with every retake.
        </EmptyState>
      </div>
    );
  }

  const first = data.attempts[0], last = data.attempts[data.attempts.length - 1];
  const delta = data.overall_delta;
  return (
    <div>
      <PageHeader title="Progress" actions={<Button onClick={() => go("quiz")}>Take another quiz</Button>}>
        {data.attempts.length === 1
          ? `You scored ${pct(first.score_pct)} on your first attempt. Retake the quiz after revising to see the climb.`
          : `Attempt ${first.number}: ${pct(first.score_pct)}. Attempt ${last.number}: ${pct(last.score_pct)}. ${delta >= 0 ? `That's up ${Math.round(delta)} points.` : `That's down ${Math.abs(Math.round(delta))} points.`}`}
      </PageHeader>

      <section className="rounded-lg border border-line bg-white p-4 sm:p-5" aria-label="Score chart">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">{pick === "overall" ? "Overall score" : pick}</h2>
          <div>
            <label htmlFor="pick" className="sr-only">Chart</label>
            <select id="pick" value={pick} onChange={(e) => setPick(e.target.value)} className="rounded-md border border-line bg-white px-3 py-1.5 text-sm">
              <option value="overall">Overall</option>
              {data.topics.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
        </div>
        <Chart points={points} label={`${pick === "overall" ? "Overall" : pick} score by attempt`} />
        <p className="mt-2 text-xs text-muted">Red zone: below 50%. Yellow: 50 to 79%. Green: 80% and up.</p>
      </section>

      <section className="mt-8" aria-labelledby="t-h">
        <h2 id="t-h" className="text-lg font-semibold">Topic by topic</h2>
        <div className="mt-3 overflow-x-auto rounded-lg border border-line bg-white">
          <table className="w-full min-w-[480px] text-left text-sm">
            <thead className="border-b border-line text-muted">
              <tr><th className="px-4 py-2.5 font-medium">Topic</th><th className="px-4 py-2.5 font-medium">First</th><th className="px-4 py-2.5 font-medium">Latest</th><th className="px-4 py-2.5 font-medium">Change</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {data.per_topic.map((t) => (
                <tr key={t.id}>
                  <td className="px-4 py-2.5 font-medium">{t.name}</td>
                  <td className="px-4 py-2.5">{pct(t.first)}</td>
                  <td className="px-4 py-2.5">{pct(t.latest)}</td>
                  <td className={`px-4 py-2.5 font-medium ${t.change > 0 ? "text-strong" : t.change < 0 ? "text-weak" : "text-muted"}`}>
                    {t.attempts < 2 ? "one attempt" : `${t.change > 0 ? "+" : ""}${Math.round(t.change)} pts`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-8" aria-labelledby="a-h">
        <h2 id="a-h" className="text-lg font-semibold">All attempts</h2>
        <ul className="mt-3 divide-y divide-line overflow-hidden rounded-lg border border-line bg-white">
          {[...data.attempts].reverse().map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
              <span className="font-medium">Attempt {a.number}</span>
              <span className="text-muted">{fmtDate(a.submitted_at)}</span>
              <span>{a.correct} of {a.total} · <strong>{pct(a.score_pct)}</strong></span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
