import { useEffect, useState } from 'react';
import {
  FileDown,
  FileSpreadsheet,
  Printer,
  CalendarDays,
  Loader2,
  Sparkles,
} from 'lucide-react';
import TimetableGrid from '../components/TimetableGrid';
import {
  fetchActiveTimetable,
  fetchClasses,
  fetchTeachers,
  fetchRooms,
  buildExportUrl,
  extractErrorMessage,
} from '../api/client';

export default function ViewSchedulesPage({ onNavigate, addToast }) {
  const [viewType, setViewType] = useState('class'); // 'class' | 'teacher' | 'room'
  const [classes, setClasses] = useState([]);
  const [teachers, setTeachers] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [selectedEntityId, setSelectedEntityId] = useState('');
  const [timetable, setTimetable] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const init = async () => {
      setLoading(true);
      try {
        const [cls, tch, rms] = await Promise.all([fetchClasses(), fetchTeachers(), fetchRooms()]);
        setClasses(cls);
        setTeachers(tch);
        setRooms(rms);
        if (cls.length > 0) {
          setSelectedEntityId(String(cls[0].id));
        }
      } catch (err) {
        addToast('error', 'Failed to load selectors', extractErrorMessage(err));
      } finally {
        setLoading(false);
      }
    };
    init();
  }, []);

  // Update default selected entity when viewType changes
  useEffect(() => {
    const list = viewType === 'class' ? classes : viewType === 'teacher' ? teachers : rooms;
    if (list.length > 0) {
      setSelectedEntityId(String(list[0].id));
    } else {
      setSelectedEntityId('');
    }
  }, [viewType, classes, teachers, rooms]);

  // Fetch filtered timetable entries whenever viewType or selectedEntityId changes
  useEffect(() => {
    if (loading) return;
    let cancelled = false;

    const loadGrid = async () => {
      const list = viewType === 'class' ? classes : viewType === 'teacher' ? teachers : rooms;
      if (list.length > 0 && !selectedEntityId) {
        return;
      }
      try {
        const params = {};
        if (selectedEntityId) {
          if (viewType === 'class') params.class_section_id = selectedEntityId;
          if (viewType === 'teacher') params.teacher_id = selectedEntityId;
          if (viewType === 'room') params.room_id = selectedEntityId;
        }
        const data = await fetchActiveTimetable(params);
        if (!cancelled) {
          setTimetable(data);
        }
      } catch (err) {
        if (!cancelled) {
          addToast('error', 'Failed to load timetable', extractErrorMessage(err));
        }
      }
    };
    loadGrid();
    return () => {
      cancelled = true;
    };
  }, [loading, viewType, selectedEntityId, classes, teachers, rooms]);

  const entityOptions =
    viewType === 'class' ? classes : viewType === 'teacher' ? teachers : rooms;

  const selectedLabel =
    entityOptions.find((o) => String(o.id) === String(selectedEntityId))?.name || '';

  const runId = timetable?.run?.id;

  return (
    <div className="space-y-6">
      {/* Header + Export Actions */}
      <div className="no-print flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">View Schedules</h1>
          <p className="mt-1 text-sm text-slate-500">
            Inspect conflict-free weekly grids by Class, Teacher, or Room/Lab and export to PDF or CSV/Excel.
          </p>
        </div>

        {timetable?.run && (
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={buildExportUrl('pdf', viewType, selectedEntityId, runId)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-slate-800 transition-colors"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export PDF
            </a>
            <button
              onClick={() => window.print()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
            >
              <Printer className="h-3.5 w-3.5" />
              Print View
            </button>
            <a
              href={buildExportUrl('excel', viewType, selectedEntityId, runId)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100 transition-colors"
            >
              <FileSpreadsheet className="h-3.5 w-3.5" />
              Export Excel
            </a>
            <a
              href={buildExportUrl('csv', viewType, selectedEntityId, runId)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 transition-colors"
            >
              <FileDown className="h-3.5 w-3.5" />
              Export CSV
            </a>
          </div>
        )}
      </div>

      {/* Filter Bar */}
      <div className="no-print rounded-xl border border-slate-200 bg-white p-4 shadow-sm flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-3">
          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
              View Perspective
            </label>
            <select
              value={viewType}
              onChange={(e) => setViewType(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:outline-none"
            >
              <option value="class">Class-wise View</option>
              <option value="teacher">Teacher-wise View</option>
              <option value="room">Room / Lab-wise View</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-1">
              Select {viewType === 'class' ? 'Class / Section' : viewType === 'teacher' ? 'Faculty Member' : 'Room / Lab'}
            </label>
            <select
              value={selectedEntityId}
              onChange={(e) => setSelectedEntityId(e.target.value)}
              className="min-w-[240px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-800 focus:border-indigo-500 focus:outline-none"
            >
              {entityOptions.length === 0 ? (
                <option value="">No items available</option>
              ) : (
                entityOptions.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                    {item.room_type ? ` (${item.room_type})` : ''}
                  </option>
                ))
              )}
            </select>
          </div>
        </div>

        {timetable?.run && (
          <div className="text-xs text-slate-500 sm:text-right">
            <p className="font-semibold text-slate-800">{timetable.run.name}</p>
            <p>
              Status: <span className="uppercase font-medium text-emerald-700">{timetable.run.status}</span> •{' '}
              {timetable.entries.length} scheduled slot(s) in current view
            </p>
          </div>
        )}
      </div>

      {/* Print Header */}
      {timetable?.run && (
        <div className="hidden print:block mb-4">
          <h2 className="text-lg font-bold text-slate-900">
            {timetable.time_config?.institution_name} — {selectedLabel}
          </h2>
          <p className="text-xs text-slate-600">
            {viewType.toUpperCase()} SCHEDULE • {timetable.run.name}
          </p>
        </div>
      )}

      {/* Grid or Empty State */}
      {loading ? (
        <div className="flex h-64 items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
        </div>
      ) : !timetable?.run ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <CalendarDays className="mx-auto h-10 w-10 text-slate-300" />
          <h3 className="mt-3 text-base font-semibold text-slate-900">No Active Timetable Found</h3>
          <p className="mt-1 text-sm text-slate-500">
            Generate a schedule first to inspect Class, Teacher, and Room views.
          </p>
          <button
            onClick={() => onNavigate('generate')}
            className="mt-4 inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Sparkles className="h-4 w-4" />
            Go to Generate Timetable
          </button>
        </div>
      ) : (
        <TimetableGrid
          timeConfig={timetable.time_config}
          entries={timetable.entries}
          viewType={viewType}
        />
      )}
    </div>
  );
}
