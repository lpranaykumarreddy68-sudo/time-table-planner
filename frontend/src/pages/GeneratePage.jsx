import { useEffect, useState } from 'react';
import {
  Sparkles,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  ShieldCheck,
  Sliders,
  Trash2,
  ArrowRight,
  Clock,
} from 'lucide-react';
import {
  generateTimetable,
  fetchTimetableRuns,
  activateTimetableRun,
  deleteTimetableRun,
  extractErrorMessage,
} from '../api/client';

export default function GeneratePage({ onNavigate, addToast }) {
  const [runName, setRunName] = useState('Master Timetable');
  const [timeLimit, setTimeLimit] = useState(15);
  const [generating, setGenerating] = useState(false);
  const [runs, setRuns] = useState([]);
  const [lastResult, setLastResult] = useState(null);
  const [infeasibleDetail, setInfeasibleDetail] = useState(null);

  const loadRuns = async () => {
    try {
      const list = await fetchTimetableRuns();
      setRuns(list);
    } catch (err) {
      addToast('error', 'Failed to load runs', extractErrorMessage(err));
    }
  };

  useEffect(() => {
    loadRuns();
  }, []);

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenerating(true);
    setInfeasibleDetail(null);
    try {
      const res = await generateTimetable({
        name: runName.trim() || 'Master Timetable',
        time_limit_seconds: Number(timeLimit) || 15,
      });
      setLastResult(res);
      addToast(
        'success',
        'Timetable Generated!',
        `Solved (${res.run.status}) with ${res.entries.length} scheduled periods in ${res.run.solve_time_ms} ms.`
      );
      await loadRuns();
    } catch (err) {
      const detail = err?.response?.data?.detail;
      if (detail && (detail.reasons || detail.message)) {
        setInfeasibleDetail({
          message: detail.message || 'Timetable constraints are infeasible.',
          reasons: detail.reasons || [detail.message],
        });
      }
      addToast('error', 'Generation Failed', extractErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const handleActivate = async (id) => {
    try {
      await activateTimetableRun(id);
      addToast('success', 'Active Timetable Updated', `Run #${id} is now active.`);
      await loadRuns();
    } catch (err) {
      addToast('error', 'Activation Failed', extractErrorMessage(err));
    }
  };

  const handleDelete = async (id) => {
    try {
      await deleteTimetableRun(id);
      addToast('info', 'Run Deleted', `Removed timetable run #${id}.`);
      await loadRuns();
    } catch (err) {
      addToast('error', 'Delete Failed', extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Generate Timetable</h1>
        <p className="mt-1 text-sm text-slate-500">
          Run the Google OR-Tools CP-SAT optimization engine to compute a 100% conflict-free schedule.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Solver Control Panel */}
        <form
          onSubmit={handleGenerate}
          className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5"
        >
          <div className="flex items-center gap-2.5 border-b border-slate-100 pb-4">
            <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">CP-SAT Optimization Parameters</h2>
              <p className="text-xs text-slate-500">Enforces all hard constraints and minimizes soft penalties.</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">Schedule Run Name</label>
              <input
                type="text"
                required
                value={runName}
                onChange={(e) => setRunName(e.target.value)}
                placeholder="e.g., Fall 2026 Master Schedule"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1.5">
                Max Solver Time (Seconds)
              </label>
              <input
                type="number"
                min={1}
                max={120}
                value={timeLimit}
                onChange={(e) => setTimeLimit(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
          </div>

          {/* Infeasible Diagnostic Alert */}
          {infeasibleDetail && (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4">
              <div className="flex items-start gap-3">
                <AlertTriangle className="h-5 w-5 shrink-0 text-red-600 mt-0.5" />
                <div className="space-y-1.5">
                  <h3 className="text-sm font-semibold text-red-900">
                    Mathematical Conflict Detected — Schedule Impossible
                  </h3>
                  <p className="text-xs text-red-800">{infeasibleDetail.message}</p>
                  <ul className="list-disc pl-4 space-y-1 text-xs text-red-700">
                    {infeasibleDetail.reasons.map((r, idx) => (
                      <li key={idx}>{r}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {/* Success Diagnostics */}
          {lastResult && !infeasibleDetail && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-emerald-900">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  <span className="text-sm font-semibold">
                    {lastResult.run.name} — {lastResult.run.status.toUpperCase()}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => onNavigate('schedules')}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 transition-colors"
                >
                  View Timetable <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 text-xs">
                <div className="rounded-lg bg-white p-2.5 border border-emerald-100">
                  <p className="text-slate-500">Solve Time</p>
                  <p className="font-bold text-slate-900">{lastResult.run.solve_time_ms} ms</p>
                </div>
                <div className="rounded-lg bg-white p-2.5 border border-emerald-100">
                  <p className="text-slate-500">Scheduled Periods</p>
                  <p className="font-bold text-slate-900">{lastResult.entries.length}</p>
                </div>
                <div className="rounded-lg bg-white p-2.5 border border-emerald-100">
                  <p className="text-slate-500">Teacher 3+ Streaks</p>
                  <p className="font-bold text-slate-900">
                    {lastResult.run.diagnostics?.teacher_3plus_consecutive_occurrences ?? 0}
                  </p>
                </div>
                <div className="rounded-lg bg-white p-2.5 border border-emerald-100">
                  <p className="text-slate-500">Same-Day Repeats</p>
                  <p className="font-bold text-slate-900">
                    {lastResult.run.diagnostics?.same_day_theory_repeats ?? 0}
                  </p>
                </div>
              </div>
            </div>
          )}

          <div className="pt-2">
            <button
              type="submit"
              disabled={generating}
              className="inline-flex w-full sm:w-auto items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-60 transition-colors"
            >
              {generating ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Solving Constraints with OR-Tools...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Generate Timetable
                </>
              )}
            </button>
          </div>
        </form>

        {/* Constraints Reference Card */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex items-center gap-2 text-slate-900">
            <ShieldCheck className="h-5 w-5 text-emerald-600" />
            <h3 className="text-sm font-semibold">Hard Constraints (Guaranteed)</h3>
          </div>
          <ul className="space-y-2 text-xs text-slate-600">
            <li>• Zero teacher overlaps across any time slot</li>
            <li>• Zero class/section simultaneous bookings</li>
            <li>• Zero classroom or lab double-bookings</li>
            <li>• Labs scheduled in contiguous blocks without crossing breaks or lunch</li>
            <li>• Exact weekly hours met for every mapped course</li>
            <li>• Respects teacher daily and weekly hour caps</li>
          </ul>

          <div className="border-t border-slate-100 pt-4 flex items-center gap-2 text-slate-900">
            <Sliders className="h-4 w-4 text-indigo-600" />
            <h3 className="text-sm font-semibold">Soft Quality Objectives</h3>
          </div>
          <ul className="space-y-2 text-xs text-slate-600">
            <li>• Penalize &gt;2 consecutive teaching periods for faculty</li>
            <li>• Spread theory subjects evenly across the week</li>
            <li>• Balance daily class load across working days</li>
          </ul>
        </div>
      </div>

      {/* Previous Runs Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="border-b border-slate-200 px-6 py-4 flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Generation History</h2>
          <span className="text-xs text-slate-500">{runs.length} saved run(s)</span>
        </div>
        {runs.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">
            No timetable runs have been generated yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                <tr>
                  <th className="px-6 py-3 font-semibold">Name</th>
                  <th className="px-6 py-3 font-semibold">Status</th>
                  <th className="px-6 py-3 font-semibold">Entries</th>
                  <th className="px-6 py-3 font-semibold">Solve Time</th>
                  <th className="px-6 py-3 font-semibold">Created</th>
                  <th className="px-6 py-3 font-semibold text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {runs.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/70">
                    <td className="px-6 py-3.5 font-medium text-slate-900">
                      <div className="flex items-center gap-2">
                        <span>{r.name}</span>
                        {r.is_active && (
                          <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                            ACTIVE
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-6 py-3.5">
                      <span className="rounded-md bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700 uppercase">
                        {r.status}
                      </span>
                    </td>
                    <td className="px-6 py-3.5 text-slate-600">{r.entry_count}</td>
                    <td className="px-6 py-3.5 text-slate-600">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-slate-400" />
                        {r.solve_time_ms} ms
                      </span>
                    </td>
                    <td className="px-6 py-3.5 text-xs text-slate-500">
                      {new Date(r.created_at).toLocaleString()}
                    </td>
                    <td className="px-6 py-3.5 text-right space-x-2">
                      {!r.is_active && (
                        <button
                          onClick={() => handleActivate(r.id)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                        >
                          Set Active
                        </button>
                      )}
                      <button
                        onClick={() => handleDelete(r.id)}
                        className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600"
                        title="Delete run"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
