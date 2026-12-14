import { useEffect, useState } from 'react';
import {
  UserX,
  UserCheck,
  Trash2,
  Loader2,
  CheckCircle2,
  AlertCircle,
  Clock,
  Award,
} from 'lucide-react';
import {
  fetchTeachers,
  fetchTimeConfig,
  fetchAbsences,
  createAbsence,
  deleteAbsence,
  assignSubstitute,
  extractErrorMessage,
} from '../api/client';

export default function SubstitutionsPage({ addToast }) {
  const [teachers, setTeachers] = useState([]);
  const [workingDays, setWorkingDays] = useState(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']);
  const [absences, setAbsences] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [form, setForm] = useState({
    teacher_id: '',
    day: 'Mon',
    date_label: '',
    reason: '',
  });

  const loadAll = async () => {
    setLoading(true);
    try {
      const [tch, cfg, abs] = await Promise.all([
        fetchTeachers(),
        fetchTimeConfig(),
        fetchAbsences(),
      ]);
      setTeachers(tch);
      const days = cfg?.working_days || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri'];
      setWorkingDays(days);
      setAbsences(abs);
      if (tch.length > 0 && !form.teacher_id) {
        setForm((f) => ({ ...f, teacher_id: String(tch[0].id), day: days[0] || 'Mon' }));
      }
    } catch (err) {
      addToast('error', 'Failed to load substitution data', extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleMarkAbsent = async (e) => {
    e.preventDefault();
    if (!form.teacher_id) return;
    setSubmitting(true);
    try {
      const created = await createAbsence({
        teacher_id: Number(form.teacher_id),
        day: form.day,
        date_label: form.date_label || null,
        reason: form.reason || null,
      });
      addToast(
        'success',
        'Teacher Marked Absent',
        `Found ${created.affected_slots.length} affected period(s) on ${created.day}.`
      );
      setForm((f) => ({ ...f, date_label: '', reason: '' }));
      const abs = await fetchAbsences();
      setAbsences(abs);
    } catch (err) {
      addToast('error', 'Could not mark absent', extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleAssignSub = async (absenceId, scheduleEntryId, substituteTeacherId) => {
    try {
      const updated = await assignSubstitute({
        absence_id: absenceId,
        schedule_entry_id: scheduleEntryId,
        substitute_teacher_id: Number(substituteTeacherId),
      });
      setAbsences((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      addToast('success', 'Substitute Assigned', 'Substitution saved for this slot.');
    } catch (err) {
      addToast('error', 'Assignment Failed', extractErrorMessage(err));
    }
  };

  const handleDeleteAbsence = async (id) => {
    try {
      await deleteAbsence(id);
      setAbsences((prev) => prev.filter((a) => a.id !== id));
      addToast('info', 'Absence Removed', 'Absence record deleted.');
    } catch (err) {
      addToast('error', 'Delete Failed', extractErrorMessage(err));
    }
  };

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Teacher Substitution Finder</h1>
        <p className="mt-1 text-sm text-slate-500">
          Mark a faculty member absent for a specific day to immediately discover free teachers available during those exact periods.
        </p>
      </div>

      {/* Mark Absent Form */}
      <form
        onSubmit={handleMarkAbsent}
        className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4"
      >
        <div className="flex items-center gap-2 text-slate-900">
          <UserX className="h-5 w-5 text-rose-500" />
          <h2 className="text-base font-semibold">Mark Teacher Absent</h2>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Teacher</label>
            <select
              required
              value={form.teacher_id}
              onChange={(e) => setForm({ ...form, teacher_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            >
              <option value="">Select Teacher</option>
              {teachers.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name} ({t.employee_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Day of Week</label>
            <select
              value={form.day}
              onChange={(e) => setForm({ ...form, day: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            >
              {workingDays.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Date (Optional)</label>
            <input
              type="date"
              value={form.date_label}
              onChange={(e) => setForm({ ...form, date_label: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Reason (Optional)</label>
            <input
              type="text"
              value={form.reason}
              onChange={(e) => setForm({ ...form, reason: e.target.value })}
              placeholder="e.g., Medical leave / Conference"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting || !form.teacher_id}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50 transition-colors"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <UserCheck className="h-4 w-4" />}
          Find Available Substitutes
        </button>
      </form>

      {/* Absences List & Free Teachers per Slot */}
      {absences.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500">
          No teacher absences recorded. Use the form above to check available substitutes for any day.
        </div>
      ) : (
        <div className="space-y-5">
          {absences.map((absence) => (
            <div key={absence.id} className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-slate-50/80 px-6 py-4">
                <div>
                  <div className="flex items-center gap-2.5">
                    <span className="text-base font-bold text-slate-900">{absence.teacher_name}</span>
                    <span className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
                      Absent on {absence.day}
                      {absence.date_label ? ` (${absence.date_label})` : ''}
                    </span>
                  </div>
                  {absence.reason && <p className="mt-0.5 text-xs text-slate-500">Reason: {absence.reason}</p>}
                </div>

                <button
                  onClick={() => handleDeleteAbsence(absence.id)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-red-50 hover:text-red-700 hover:border-red-200"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear Record
                </button>
              </div>

              {absence.affected_slots.length === 0 ? (
                <div className="p-6 text-sm text-slate-500 flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 text-slate-400" />
                  No classes scheduled for {absence.teacher_name} on {absence.day} in the active timetable.
                </div>
              ) : (
                <div className="divide-y divide-slate-200">
                  {absence.affected_slots.map((slot) => (
                    <div key={slot.schedule_entry_id} className="p-6 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="inline-flex items-center gap-1 rounded-md bg-slate-900 px-2.5 py-1 text-xs font-semibold text-white">
                            <Clock className="h-3 w-3" />
                            {slot.period_label} ({slot.start_time}–{slot.end_time})
                          </span>
                          <span className="text-sm font-semibold text-slate-900">
                            {slot.subject_code}: {slot.subject_name}
                          </span>
                          <span className="text-xs text-slate-500">
                            • {slot.class_name} • Room {slot.room_name}
                          </span>
                        </div>

                        {slot.assigned_substitute_name && (
                          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-800">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Assigned: {slot.assigned_substitute_name}
                          </span>
                        )}
                      </div>

                      <div>
                        <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                          Free Teachers Available ({slot.available_teachers.length})
                        </p>
                        {slot.available_teachers.length === 0 ? (
                          <p className="text-xs text-rose-600">
                            All other teachers are occupied or absent during this period.
                          </p>
                        ) : (
                          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
                            {slot.available_teachers.map((cand) => {
                              const isSelected = slot.assigned_substitute_id === cand.teacher_id;
                              return (
                                <div
                                  key={cand.teacher_id}
                                  className={`flex items-center justify-between rounded-lg border p-3 text-xs transition-colors ${
                                    isSelected
                                      ? 'border-emerald-300 bg-emerald-50/70'
                                      : 'border-slate-200 bg-slate-50/50 hover:bg-slate-50'
                                  }`}
                                >
                                  <div className="min-w-0 pr-2">
                                    <div className="flex items-center gap-1.5">
                                      <span className="font-semibold text-slate-900 truncate">{cand.name}</span>
                                      {cand.qualified_for_subject && (
                                        <span
                                          title="Qualified to teach this subject"
                                          className="inline-flex items-center gap-0.5 rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-800"
                                        >
                                          <Award className="h-2.5 w-2.5" />
                                          Subject Match
                                        </span>
                                      )}
                                    </div>
                                    <p className="mt-0.5 text-[11px] text-slate-500">
                                      Day: {cand.daily_load_on_day}/{cand.max_hours_per_day} hrs • Week:{' '}
                                      {cand.weekly_load}/{cand.max_hours_per_week} hrs
                                    </p>
                                  </div>

                                  <button
                                    onClick={() =>
                                      handleAssignSub(absence.id, slot.schedule_entry_id, cand.teacher_id)
                                    }
                                    className={`shrink-0 rounded-md px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
                                      isSelected
                                        ? 'bg-emerald-600 text-white'
                                        : 'border border-slate-300 bg-white text-slate-700 hover:bg-indigo-50 hover:border-indigo-300 hover:text-indigo-700'
                                    }`}
                                  >
                                    {isSelected ? 'Assigned' : 'Assign'}
                                  </button>
                                </div>
                              );
                            })}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
