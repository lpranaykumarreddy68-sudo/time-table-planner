import { useEffect, useState } from 'react';
import {
  Users,
  BookOpen,
  UserCheck,
  Building2,
  FlaskConical,
  Sparkles,
  Database,
  CheckCircle2,
  Clock,
  ArrowRight,
  Loader2,
} from 'lucide-react';
import { fetchDashboard, seedSampleData, readCache, extractErrorMessage } from '../api/client';

export default function DashboardPage({ onNavigate, addToast }) {
  const initialCached = readCache('dashboard');
  const [stats, setStats] = useState(initialCached);
  const [loading, setLoading] = useState(!initialCached);
  const [seeding, setSeeding] = useState(false);

  const load = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const data = await fetchDashboard();
      setStats(data);
    } catch (err) {
      addToast('error', 'Failed to load dashboard', extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load(!!initialCached);
  }, []);

  const handleSeed = async () => {
    setSeeding(true);
    try {
      const res = await seedSampleData();
      addToast(
        'success',
        'Sample College Data Loaded',
        `Added ${res.summary.classes} classes, ${res.summary.teachers} teachers, ${res.summary.subjects} subjects, and ${res.summary.course_mappings} mappings.`
      );
      await load();
    } catch (err) {
      addToast('error', 'Seed Failed', extractErrorMessage(err));
    } finally {
      setSeeding(false);
    }
  };

  if (loading && !stats) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">Academic Scheduling Overview</h1>
            <p className="mt-1 text-sm text-slate-500">Connecting to live academic database...</p>
          </div>
          <div className="flex gap-2.5">
            <div className="h-9 w-44 rounded-lg bg-slate-200/80" />
            <div className="h-9 w-40 rounded-lg bg-indigo-200/80" />
          </div>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="h-3 w-28 rounded bg-slate-200" />
              <div className="mt-4 h-7 w-14 rounded bg-slate-200" />
            </div>
          ))}
        </div>
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="lg:col-span-2 h-64 rounded-xl border border-slate-200 bg-white p-6 shadow-sm" />
          <div className="h-64 rounded-xl border border-slate-200 bg-white p-6 shadow-sm" />
        </div>
      </div>
    );
  }
  if (!stats) return null;

  const statCards = [
    { label: 'Classes / Sections', value: stats.classes_count, icon: Users, color: 'bg-sky-50 text-sky-600' },
    { label: 'Subjects (Theory & Lab)', value: stats.subjects_count, icon: BookOpen, color: 'bg-violet-50 text-violet-600' },
    { label: 'Faculty Members', value: stats.teachers_count, icon: UserCheck, color: 'bg-emerald-50 text-emerald-600' },
    {
      label: 'Classrooms & Labs',
      value: `${stats.rooms_count} / ${stats.labs_count}`,
      icon: Building2,
      color: 'bg-amber-50 text-amber-600',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Academic Scheduling Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage institutional setup, validate teacher workloads, and generate conflict-free timetables.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={handleSeed}
            disabled={seeding}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-50 transition-colors"
          >
            {seeding ? <Loader2 className="h-4 w-4 animate-spin" /> : <Database className="h-4 w-4 text-slate-500" />}
            Load Sample College Data
          </button>
          <button
            onClick={() => onNavigate('generate')}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 transition-colors"
          >
            <Sparkles className="h-4 w-4" />
            Generate Timetable
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{c.label}</p>
                <div className={`rounded-lg p-2 ${c.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <p className="mt-3 text-2xl font-bold text-slate-900">{c.value}</p>
            </div>
          );
        })}
      </div>

      {/* Active Schedule Banner + Quick Links */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-base font-semibold text-slate-900">Faculty Weekly Workload Allocation</h2>
            <span className="text-xs font-medium text-slate-500">
              {stats.total_mapped_hours} total mapped hrs/wk
            </span>
          </div>
          {stats.teacher_workloads.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-200 p-8 text-center text-sm text-slate-500">
              No teachers configured yet. Load sample data or visit <strong>Setup &amp; Data</strong>.
            </div>
          ) : (
            <div className="space-y-3.5 max-h-80 overflow-y-auto pr-1">
              {stats.teacher_workloads.map((t) => {
                const pct = t.max_hours_per_week > 0 ? Math.min(100, Math.round((t.assigned_hours / t.max_hours_per_week) * 100)) : 0;
                const overloaded = t.assigned_hours > t.max_hours_per_week;
                return (
                  <div key={t.id}>
                    <div className="flex items-center justify-between text-xs mb-1">
                      <span className="font-medium text-slate-800">{t.name}</span>
                      <span className={overloaded ? 'font-semibold text-red-600' : 'text-slate-500'}>
                        {t.assigned_hours} / {t.max_hours_per_week} hrs
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full transition-all ${
                          overloaded ? 'bg-red-500' : pct > 85 ? 'bg-amber-500' : 'bg-indigo-500'
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="space-y-4">
          {/* Active Timetable Card */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900">Active Timetable</h2>
            {stats.active_run ? (
              <div className="mt-4 space-y-3">
                <div className="flex items-center gap-2 text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-lg px-3 py-2 text-xs font-medium">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>
                    {stats.active_run.name} ({stats.active_run.status.toUpperCase()})
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-lg bg-slate-50 p-3 border border-slate-100">
                    <p className="text-slate-500">Scheduled Slots</p>
                    <p className="mt-0.5 text-base font-bold text-slate-900">{stats.active_run.entry_count}</p>
                  </div>
                  <div className="rounded-lg bg-slate-50 p-3 border border-slate-100">
                    <p className="text-slate-500">Solve Time</p>
                    <p className="mt-0.5 text-base font-bold text-slate-900">{stats.active_run.solve_time_ms} ms</p>
                  </div>
                </div>
                <button
                  onClick={() => onNavigate('schedules')}
                  className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 transition-colors"
                >
                  Open Schedule Viewer <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            ) : (
              <div className="mt-4 rounded-lg border border-dashed border-slate-200 p-5 text-center">
                <Clock className="mx-auto h-7 w-7 text-slate-300" />
                <p className="mt-2 text-xs text-slate-500">No timetable generated yet.</p>
                <button
                  onClick={() => onNavigate('generate')}
                  className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  Run Solver Now <ArrowRight className="h-3.5 w-3.5" />
                </button>
              </div>
            )}
          </div>

          {/* Class Loads Card */}
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-base font-semibold text-slate-900">Class Weekly Hours</h2>
              <FlaskConical className="h-4 w-4 text-slate-400" />
            </div>
            {stats.class_loads.length === 0 ? (
              <p className="text-xs text-slate-500">No classes configured.</p>
            ) : (
              <div className="space-y-2">
                {stats.class_loads.map((c) => (
                  <div
                    key={c.id}
                    className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-xs border border-slate-100"
                  >
                    <span className="font-medium text-slate-700 truncate pr-2">{c.name}</span>
                    <span className="shrink-0 font-semibold text-slate-900">{c.assigned_hours} hrs</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
