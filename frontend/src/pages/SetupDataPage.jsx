import { useEffect, useState } from 'react';
import {
  Clock,
  Building2,
  BookOpen,
  Users,
  DoorOpen,
  Link2,
  Plus,
  Pencil,
  Trash2,
  Save,
  Loader2,
  Check,
  X,
} from 'lucide-react';
import {
  fetchTimeConfig,
  saveTimeConfig,
  fetchDepartments,
  createDepartment,
  updateDepartment,
  deleteDepartment,
  fetchClasses,
  createClass,
  updateClass,
  deleteClass,
  fetchSubjects,
  createSubject,
  updateSubject,
  deleteSubject,
  fetchTeachers,
  createTeacher,
  updateTeacher,
  deleteTeacher,
  fetchRooms,
  createRoom,
  updateRoom,
  deleteRoom,
  fetchMappings,
  createMapping,
  updateMapping,
  deleteMapping,
  readCache,
  extractErrorMessage,
} from '../api/client';
import { PASTEL_PALETTE } from '../utils/colors';

const TABS = [
  { id: 'time', label: 'Time Structure', icon: Clock },
  { id: 'classes', label: 'Depts & Classes', icon: Building2 },
  { id: 'subjects', label: 'Subjects', icon: BookOpen },
  { id: 'teachers', label: 'Teachers', icon: Users },
  { id: 'rooms', label: 'Rooms & Labs', icon: DoorOpen },
  { id: 'mappings', label: 'Course Mapping', icon: Link2 },
];

const ALL_DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export default function SetupDataPage({ addToast }) {
  const cachedCfg = readCache('time_config');
  const [activeTab, setActiveTab] = useState('time');
  const [loading, setLoading] = useState(!cachedCfg);

  const [timeConfig, setTimeConfig] = useState(cachedCfg);
  const [departments, setDepartments] = useState(readCache('departments') || []);
  const [classes, setClasses] = useState(readCache('classes') || []);
  const [subjects, setSubjects] = useState(readCache('subjects') || []);
  const [teachers, setTeachers] = useState(readCache('teachers') || []);
  const [rooms, setRooms] = useState(readCache('rooms') || []);
  const [mappings, setMappings] = useState(readCache('mappings') || []);

  const loadAll = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const [cfg, depts, cls, subjs, tchs, rms, maps] = await Promise.all([
        fetchTimeConfig(),
        fetchDepartments(),
        fetchClasses(),
        fetchSubjects(),
        fetchTeachers(),
        fetchRooms(),
        fetchMappings(),
      ]);
      setTimeConfig(cfg);
      setDepartments(depts);
      setClasses(cls);
      setSubjects(subjs);
      setTeachers(tchs);
      setRooms(rms);
      setMappings(maps);
    } catch (err) {
      addToast('error', 'Failed to load setup data', extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll(!!cachedCfg);
  }, []);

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
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Setup &amp; Academic Data</h1>
        <p className="mt-1 text-sm text-slate-500">
          Configure college timings, departments, classes, subjects, faculty workloads, rooms, and course mappings.
        </p>
      </div>

      {/* Tab Navigation */}
      <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-200 bg-white p-1.5 shadow-sm">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors ${
                active
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      {activeTab === 'time' && (
        <TimeStructureTab timeConfig={timeConfig} onSaved={setTimeConfig} addToast={addToast} />
      )}
      {activeTab === 'classes' && (
        <DeptsAndClassesTab
          departments={departments}
          classes={classes}
          onRefresh={loadAll}
          addToast={addToast}
        />
      )}
      {activeTab === 'subjects' && (
        <SubjectsTab
          subjects={subjects}
          departments={departments}
          onRefresh={loadAll}
          addToast={addToast}
        />
      )}
      {activeTab === 'teachers' && (
        <TeachersTab
          teachers={teachers}
          subjects={subjects}
          departments={departments}
          onRefresh={loadAll}
          addToast={addToast}
        />
      )}
      {activeTab === 'rooms' && (
        <RoomsTab rooms={rooms} departments={departments} onRefresh={loadAll} addToast={addToast} />
      )}
      {activeTab === 'mappings' && (
        <CourseMappingsTab
          mappings={mappings}
          classes={classes}
          subjects={subjects}
          teachers={teachers}
          rooms={rooms}
          onRefresh={loadAll}
          addToast={addToast}
        />
      )}
    </div>
  );
}

/* ── 1. Time Structure Tab ─────────────────────────────────────────────────── */
function TimeStructureTab({ timeConfig, onSaved, addToast }) {
  const [institution, setInstitution] = useState(timeConfig?.institution_name || 'Apex Institute of Technology');
  const [days, setDays] = useState(timeConfig?.working_days || ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']);
  const [slots, setSlots] = useState(timeConfig?.period_slots || []);
  const [saving, setSaving] = useState(false);

  const toggleDay = (d) => {
    setDays((prev) =>
      prev.includes(d)
        ? prev.filter((x) => x !== d)
        : ALL_DAYS.filter((day) => day === d || prev.includes(day))
    );
  };

  const addSlot = (isBreak) => {
    const nextIdx = slots.length ? Math.max(...slots.map((s) => s.index)) + 1 : 1;
    const teachCount = slots.filter((s) => !s.is_break).length + 1;
    setSlots([
      ...slots,
      {
        index: nextIdx,
        label: isBreak ? 'Break' : `P${teachCount}`,
        start_time: '15:00',
        end_time: '15:50',
        is_break: isBreak,
        break_name: isBreak ? 'Short Break' : null,
      },
    ]);
  };

  const updateSlot = (idx, field, val) => {
    setSlots((prev) =>
      prev.map((s, i) => {
        if (i !== idx) return s;
        const updated = { ...s, [field]: val };
        if (field === 'is_break' && val && !updated.break_name) {
          updated.break_name = 'Lunch Break';
        }
        return updated;
      })
    );
  };

  const removeSlot = (idx) => {
    const filtered = slots.filter((_, i) => i !== idx).map((s, i) => ({ ...s, index: i + 1 }));
    setSlots(filtered);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    if (days.length === 0) {
      addToast('error', 'Validation Error', 'Select at least one working day.');
      return;
    }
    const teachingCount = slots.filter((s) => !s.is_break).length;
    setSaving(true);
    try {
      const saved = await saveTimeConfig({
        institution_name: institution,
        working_days: days,
        periods_per_day: teachingCount,
        period_slots: slots.map((s, i) => ({ ...s, index: i + 1 })),
      });
      onSaved(saved);
      addToast('success', 'Time Structure Saved', `${days.length} working days, ${teachingCount} teaching periods/day.`);
    } catch (err) {
      addToast('error', 'Save Failed', extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-6">
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1.5">Institution Name</label>
          <input
            type="text"
            required
            value={institution}
            onChange={(e) => setInstitution(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1.5">Working Days</label>
          <div className="flex flex-wrap gap-2">
            {ALL_DAYS.map((d) => {
              const active = days.includes(d);
              return (
                <button
                  key={d}
                  type="button"
                  onClick={() => toggleDay(d)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors ${
                    active
                      ? 'border-indigo-600 bg-indigo-50 text-indigo-700'
                      : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                  }`}
                >
                  {d}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <div>
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Daily Period &amp; Break Slots</h3>
            <p className="text-xs text-slate-500">
              Labs will never cross any slot marked as Break/Lunch.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => addSlot(false)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" /> Add Period
            </button>
            <button
              type="button"
              onClick={() => addSlot(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
            >
              <Plus className="h-3.5 w-3.5" /> Add Break / Lunch
            </button>
          </div>
        </div>

        <div className="space-y-2">
          {slots.map((slot, i) => (
            <div
              key={i}
              className={`grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-center rounded-lg border p-3 ${
                slot.is_break ? 'border-amber-200 bg-amber-50/40' : 'border-slate-200 bg-slate-50/40'
              }`}
            >
              <div className="sm:col-span-1 text-xs font-bold text-slate-500">#{i + 1}</div>
              <div className="sm:col-span-3">
                <input
                  type="text"
                  required
                  value={slot.is_break ? slot.break_name || '' : slot.label}
                  onChange={(e) => updateSlot(i, slot.is_break ? 'break_name' : 'label', e.target.value)}
                  placeholder={slot.is_break ? 'Break Name' : 'Period Label'}
                  className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div className="sm:col-span-2">
                <input
                  type="time"
                  required
                  value={slot.start_time}
                  onChange={(e) => updateSlot(i, 'start_time', e.target.value)}
                  className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div className="sm:col-span-2">
                <input
                  type="time"
                  required
                  value={slot.end_time}
                  onChange={(e) => updateSlot(i, 'end_time', e.target.value)}
                  className="w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                />
              </div>
              <div className="sm:col-span-3">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={!!slot.is_break}
                    onChange={(e) => updateSlot(i, 'is_break', e.target.checked)}
                    className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                  />
                  Break / Lunch Slot
                </label>
              </div>
              <div className="sm:col-span-1 text-right">
                <button
                  type="button"
                  onClick={() => removeSlot(i)}
                  className="rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600"
                  title="Remove slot"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <button
        type="submit"
        disabled={saving}
        className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
      >
        {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
        Save Time Structure
      </button>
    </form>
  );
}

/* ── 2. Departments & Classes Tab ──────────────────────────────────────────── */
function DeptsAndClassesTab({ departments, classes, onRefresh, addToast }) {
  const [deptForm, setDeptForm] = useState({ name: '', code: '' });
  const [editingDeptId, setEditingDeptId] = useState(null);

  const [classForm, setClassForm] = useState({
    name: '',
    department_id: departments[0]?.id ? String(departments[0].id) : '',
    year_or_semester: '2nd Year',
    section: 'A',
    student_count: 60,
  });
  const [editingClassId, setEditingClassId] = useState(null);

  useEffect(() => {
    if (departments.length > 0 && !classForm.department_id) {
      setClassForm((f) => ({ ...f, department_id: String(departments[0].id) }));
    }
  }, [departments]);

  const submitDept = async (e) => {
    e.preventDefault();
    try {
      if (editingDeptId) {
        await updateDepartment(editingDeptId, deptForm);
        addToast('success', 'Department Updated', deptForm.name);
      } else {
        await createDepartment(deptForm);
        addToast('success', 'Department Added', deptForm.name);
      }
      setDeptForm({ name: '', code: '' });
      setEditingDeptId(null);
      await onRefresh();
    } catch (err) {
      addToast('error', 'Department Error', extractErrorMessage(err));
    }
  };

  const submitClass = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...classForm,
        department_id: Number(classForm.department_id),
        student_count: Number(classForm.student_count),
      };
      if (editingClassId) {
        await updateClass(editingClassId, payload);
        addToast('success', 'Class Updated', payload.name);
      } else {
        await createClass(payload);
        addToast('success', 'Class Added', payload.name);
      }
      setClassForm({
        name: '',
        department_id: departments[0]?.id ? String(departments[0].id) : '',
        year_or_semester: '2nd Year',
        section: 'A',
        student_count: 60,
      });
      setEditingClassId(null);
      await onRefresh();
    } catch (err) {
      addToast('error', 'Class Error', extractErrorMessage(err));
    }
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      {/* Departments */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
        <h2 className="text-base font-semibold text-slate-900">Departments</h2>
        <form onSubmit={submitDept} className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            type="text"
            required
            placeholder="Department Name"
            value={deptForm.name}
            onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })}
            className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Code (CSE)"
            value={deptForm.code}
            onChange={(e) => setDeptForm({ ...deptForm, code: e.target.value.toUpperCase() })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="sm:col-span-3 flex gap-2">
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              {editingDeptId ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
              {editingDeptId ? 'Update Department' : 'Add Department'}
            </button>
            {editingDeptId && (
              <button
                type="button"
                onClick={() => {
                  setEditingDeptId(null);
                  setDeptForm({ name: '', code: '' });
                }}
                className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600"
              >
                Cancel
              </button>
            )}
          </div>
        </form>

        <div className="divide-y divide-slate-100 border-t border-slate-100">
          {departments.map((d) => (
            <div key={d.id} className="flex items-center justify-between py-2.5 text-sm">
              <div>
                <span className="font-semibold text-slate-900">{d.name}</span>
                <span className="ml-2 rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
                  {d.code}
                </span>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => {
                    setEditingDeptId(d.id);
                    setDeptForm({ name: d.name, code: d.code });
                  }}
                  className="p-1.5 text-slate-400 hover:text-indigo-600"
                >
                  <Pencil className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={async () => {
                    await deleteDepartment(d.id);
                    addToast('info', 'Deleted', d.name);
                    onRefresh();
                  }}
                  className="p-1.5 text-slate-400 hover:text-red-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Classes / Sections */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-5">
        <h2 className="text-base font-semibold text-slate-900">Classes &amp; Sections</h2>
        <form onSubmit={submitClass} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <input
            type="text"
            required
            placeholder="Display Name (e.g. CSE 2nd Year - Section A)"
            value={classForm.name}
            onChange={(e) => setClassForm({ ...classForm, name: e.target.value })}
            className="sm:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            required
            value={classForm.department_id}
            onChange={(e) => setClassForm({ ...classForm, department_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Select Department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.code} — {d.name}
              </option>
            ))}
          </select>
          <input
            type="number"
            required
            min={1}
            max={500}
            placeholder="Student Count"
            value={classForm.student_count}
            onChange={(e) => setClassForm({ ...classForm, student_count: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Year / Semester"
            value={classForm.year_or_semester}
            onChange={(e) => setClassForm({ ...classForm, year_or_semester: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Section (A, B...)"
            value={classForm.section}
            onChange={(e) => setClassForm({ ...classForm, section: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="sm:col-span-2 flex gap-2">
            <button
              type="submit"
              disabled={!departments.length}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {editingClassId ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
              {editingClassId ? 'Update Class' : 'Add Class'}
            </button>
            {editingClassId && (
              <button
                type="button"
                onClick={() => {
                  setEditingClassId(null);
                  setClassForm({
                    name: '',
                    department_id: departments[0]?.id ? String(departments[0].id) : '',
                    year_or_semester: '2nd Year',
                    section: 'A',
                    student_count: 60,
                  });
                }}
                className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600"
              >
                Cancel
              </button>
            )}
          </div>
        </form>

        <div className="divide-y divide-slate-100 border-t border-slate-100">
          {classes.map((c) => (
            <div key={c.id} className="flex items-center justify-between py-2.5 text-sm">
              <div>
                <p className="font-semibold text-slate-900">{c.name}</p>
                <p className="text-xs text-slate-500">
                  {c.year_or_semester} • Section {c.section} • {c.student_count} students
                </p>
              </div>
              <div className="flex items-center gap-1">
                <button
                  onClick={() => {
                    setEditingClassId(c.id);
                    setClassForm({
                      name: c.name,
                      department_id: String(c.department_id),
                      year_or_semester: c.year_or_semester,
                      section: c.section,
                      student_count: c.student_count,
                    });
                  }}
                  className="p-1.5 text-slate-400 hover:text-indigo-600"
                >
                  <Pencil className="h-3.5 w-3.5" />
                </button>
                <button
                  onClick={async () => {
                    await deleteClass(c.id);
                    addToast('info', 'Deleted', c.name);
                    onRefresh();
                  }}
                  className="p-1.5 text-slate-400 hover:text-red-600"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/* ── 3. Subjects Tab ───────────────────────────────────────────────────────── */
function SubjectsTab({ subjects, departments, onRefresh, addToast }) {
  const emptyForm = {
    code: '',
    name: '',
    subject_type: 'Theory',
    weekly_hours: 4,
    lab_block_size: 1,
    department_id: '',
    color_index: subjects.length % PASTEL_PALETTE.length,
  };
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        weekly_hours: Number(form.weekly_hours),
        lab_block_size: form.subject_type === 'Lab' ? Number(form.lab_block_size) : 1,
        department_id: form.department_id ? Number(form.department_id) : null,
        color_index: Number(form.color_index),
      };
      if (editingId) {
        await updateSubject(editingId, payload);
        addToast('success', 'Subject Updated', `${payload.code} - ${payload.name}`);
      } else {
        await createSubject(payload);
        addToast('success', 'Subject Added', `${payload.code} - ${payload.name}`);
      }
      setForm({ ...emptyForm, color_index: (subjects.length + 1) % PASTEL_PALETTE.length });
      setEditingId(null);
      await onRefresh();
    } catch (err) {
      addToast('error', 'Subject Error', extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-900">
          {editingId ? 'Edit Subject' : 'Add Subject'}
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <input
            type="text"
            required
            placeholder="Code (CS201)"
            value={form.code}
            onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Subject Name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="lg:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={form.subject_type}
            onChange={(e) => {
              const stype = e.target.value;
              setForm({
                ...form,
                subject_type: stype,
                weekly_hours: stype === 'Lab' ? 2 : 4,
                lab_block_size: stype === 'Lab' ? 2 : 1,
              });
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="Theory">Theory</option>
            <option value="Lab">Lab</option>
          </select>
          <div>
            <input
              type="number"
              required
              min={1}
              max={20}
              value={form.weekly_hours}
              onChange={(e) => setForm({ ...form, weekly_hours: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              title="Required weekly hours"
            />
            <span className="text-[10px] text-slate-500">Weekly Hours</span>
          </div>
          {form.subject_type === 'Lab' ? (
            <div>
              <select
                value={form.lab_block_size}
                onChange={(e) => setForm({ ...form, lab_block_size: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value={2}>2 Consecutive Hrs</option>
                <option value={3}>3 Consecutive Hrs</option>
              </select>
              <span className="text-[10px] text-slate-500">Lab Session Block</span>
            </div>
          ) : (
            <select
              value={form.department_id}
              onChange={(e) => setForm({ ...form, department_id: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.code}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-slate-600">Card Color:</span>
            {PASTEL_PALETTE.map((c, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setForm({ ...form, color_index: idx })}
                className={`h-5 w-5 rounded-full border ${c.bg} ${
                  Number(form.color_index) === idx ? 'ring-2 ring-indigo-600 ring-offset-1' : 'border-slate-300'
                }`}
              />
            ))}
          </div>
          <div className="flex gap-2">
            {editingId && (
              <button
                type="button"
                onClick={() => {
                  setEditingId(null);
                  setForm(emptyForm);
                }}
                className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600"
              >
                Cancel
              </button>
            )}
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              {editingId ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
              {editingId ? 'Update Subject' : 'Add Subject'}
            </button>
          </div>
        </div>
      </form>

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-5 py-3 font-semibold">Code</th>
              <th className="px-5 py-3 font-semibold">Subject Name</th>
              <th className="px-5 py-3 font-semibold">Type</th>
              <th className="px-5 py-3 font-semibold">Weekly Hours</th>
              <th className="px-5 py-3 font-semibold">Block Size</th>
              <th className="px-5 py-3 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {subjects.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50/70">
                <td className="px-5 py-3 font-semibold text-slate-900">{s.code}</td>
                <td className="px-5 py-3 text-slate-800">{s.name}</td>
                <td className="px-5 py-3">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      s.subject_type === 'Lab' ? 'bg-violet-100 text-violet-800' : 'bg-sky-100 text-sky-800'
                    }`}
                  >
                    {s.subject_type}
                  </span>
                </td>
                <td className="px-5 py-3 text-slate-600">{s.weekly_hours} hrs/wk</td>
                <td className="px-5 py-3 text-slate-600">
                  {s.subject_type === 'Lab' ? `${s.lab_block_size} consecutive` : '1 period'}
                </td>
                <td className="px-5 py-3 text-right space-x-1">
                  <button
                    onClick={() => {
                      setEditingId(s.id);
                      setForm({
                        code: s.code,
                        name: s.name,
                        subject_type: s.subject_type,
                        weekly_hours: s.weekly_hours,
                        lab_block_size: s.lab_block_size,
                        department_id: s.department_id ? String(s.department_id) : '',
                        color_index: s.color_index,
                      });
                    }}
                    className="p-1.5 text-slate-400 hover:text-indigo-600"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await deleteSubject(s.id);
                      addToast('info', 'Deleted', s.name);
                      onRefresh();
                    }}
                    className="p-1.5 text-slate-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* ── 4. Teachers Tab ───────────────────────────────────────────────────────── */
function TeachersTab({ teachers, subjects, departments, onRefresh, addToast }) {
  const emptyForm = {
    employee_code: '',
    name: '',
    email: '',
    department_id: '',
    max_hours_per_day: 4,
    max_hours_per_week: 18,
    subject_ids: [],
  };
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);

  const toggleSubj = (id) => {
    setForm((prev) => ({
      ...prev,
      subject_ids: prev.subject_ids.includes(id)
        ? prev.subject_ids.filter((x) => x !== id)
        : [...prev.subject_ids, id],
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        email: form.email || null,
        department_id: form.department_id ? Number(form.department_id) : null,
        max_hours_per_day: Number(form.max_hours_per_day),
        max_hours_per_week: Number(form.max_hours_per_week),
      };
      if (editingId) {
        await updateTeacher(editingId, payload);
        addToast('success', 'Teacher Updated', payload.name);
      } else {
        await createTeacher(payload);
        addToast('success', 'Teacher Added', payload.name);
      }
      setForm(emptyForm);
      setEditingId(null);
      await onRefresh();
    } catch (err) {
      addToast('error', 'Teacher Error', extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-900">
          {editingId ? 'Edit Teacher' : 'Add Teacher'}
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-6">
          <input
            type="text"
            required
            placeholder="Code (FAC101)"
            value={form.employee_code}
            onChange={(e) => setForm({ ...form, employee_code: e.target.value.toUpperCase() })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="text"
            required
            placeholder="Full Name"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="lg:col-span-2 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={form.department_id}
            onChange={(e) => setForm({ ...form, department_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Department</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.code}
              </option>
            ))}
          </select>
          <div>
            <input
              type="number"
              required
              min={1}
              max={12}
              value={form.max_hours_per_day}
              onChange={(e) => setForm({ ...form, max_hours_per_day: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <span className="text-[10px] text-slate-500">Max Hrs / Day</span>
          </div>
          <div>
            <input
              type="number"
              required
              min={1}
              max={60}
              value={form.max_hours_per_week}
              onChange={(e) => setForm({ ...form, max_hours_per_week: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <span className="text-[10px] text-slate-500">Max Hrs / Week</span>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-2">
            Qualified Subjects (used for Course Mapping &amp; Substitution Matching)
          </label>
          <div className="flex flex-wrap gap-1.5">
            {subjects.map((s) => {
              const selected = form.subject_ids.includes(s.id);
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => toggleSubj(s.id)}
                  className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition-colors ${
                    selected
                      ? 'border-indigo-600 bg-indigo-50 text-indigo-700'
                      : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                  }`}
                >
                  {s.code}: {s.name}
                </button>
              );
            })}
          </div>
        </div>

        <div className="flex gap-2">
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            {editingId ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {editingId ? 'Update Teacher' : 'Add Teacher'}
          </button>
          {editingId && (
            <button
              type="button"
              onClick={() => {
                setEditingId(null);
                setForm(emptyForm);
              }}
              className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600"
            >
              Cancel
            </button>
          )}
        </div>
      </form>

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-5 py-3 font-semibold">Code</th>
              <th className="px-5 py-3 font-semibold">Faculty Name</th>
              <th className="px-5 py-3 font-semibold">Limits (Day / Week)</th>
              <th className="px-5 py-3 font-semibold">Qualified Subjects</th>
              <th className="px-5 py-3 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {teachers.map((t) => (
              <tr key={t.id} className="hover:bg-slate-50/70">
                <td className="px-5 py-3 font-semibold text-slate-900">{t.employee_code}</td>
                <td className="px-5 py-3 text-slate-800">{t.name}</td>
                <td className="px-5 py-3 text-slate-600">
                  {t.max_hours_per_day}/day • {t.max_hours_per_week}/wk
                </td>
                <td className="px-5 py-3">
                  <div className="flex flex-wrap gap-1">
                    {t.subject_ids.map((sid) => {
                      const sub = subjects.find((x) => x.id === sid);
                      return sub ? (
                        <span
                          key={sid}
                          className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700"
                        >
                          {sub.code}
                        </span>
                      ) : null;
                    })}
                  </div>
                </td>
                <td className="px-5 py-3 text-right space-x-1">
                  <button
                    onClick={() => {
                      setEditingId(t.id);
                      setForm({
                        employee_code: t.employee_code,
                        name: t.name,
                        email: t.email || '',
                        department_id: t.department_id ? String(t.department_id) : '',
                        max_hours_per_day: t.max_hours_per_day,
                        max_hours_per_week: t.max_hours_per_week,
                        subject_ids: t.subject_ids || [],
                      });
                    }}
                    className="p-1.5 text-slate-400 hover:text-indigo-600"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await deleteTeacher(t.id);
                      addToast('info', 'Deleted', t.name);
                      onRefresh();
                    }}
                    className="p-1.5 text-slate-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* ── 5. Rooms & Labs Tab ───────────────────────────────────────────────────── */
function RoomsTab({ rooms, departments, onRefresh, addToast }) {
  const emptyForm = { name: '', room_type: 'Classroom', capacity: 65, department_id: '' };
  const [form, setForm] = useState(emptyForm);
  const [editingId, setEditingId] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        ...form,
        capacity: Number(form.capacity),
        department_id: form.department_id ? Number(form.department_id) : null,
      };
      if (editingId) {
        await updateRoom(editingId, payload);
        addToast('success', 'Room Updated', payload.name);
      } else {
        await createRoom(payload);
        addToast('success', 'Room Added', payload.name);
      }
      setForm(emptyForm);
      setEditingId(null);
      await onRefresh();
    } catch (err) {
      addToast('error', 'Room Error', extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-900">
          {editingId ? 'Edit Room / Lab' : 'Add Classroom or Specialized Lab'}
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
          <input
            type="text"
            required
            placeholder="Room Name (LH-101 / CS-Lab-1)"
            value={form.name}
            onChange={(e) => setForm({ ...form, name: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={form.room_type}
            onChange={(e) => setForm({ ...form, room_type: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="Classroom">Classroom</option>
            <option value="Lab">Lab</option>
          </select>
          <input
            type="number"
            required
            min={5}
            max={500}
            placeholder="Capacity"
            value={form.capacity}
            onChange={(e) => setForm({ ...form, capacity: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={form.department_id}
            onChange={(e) => setForm({ ...form, department_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Shared / Any Dept</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.code}
              </option>
            ))}
          </select>
        </div>
        <div className="flex gap-2">
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            {editingId ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {editingId ? 'Update Room' : 'Add Room'}
          </button>
          {editingId && (
            <button
              type="button"
              onClick={() => {
                setEditingId(null);
                setForm(emptyForm);
              }}
              className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600"
            >
              Cancel
            </button>
          )}
        </div>
      </form>

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-5 py-3 font-semibold">Name</th>
              <th className="px-5 py-3 font-semibold">Type</th>
              <th className="px-5 py-3 font-semibold">Capacity</th>
              <th className="px-5 py-3 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rooms.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50/70">
                <td className="px-5 py-3 font-semibold text-slate-900">{r.name}</td>
                <td className="px-5 py-3">
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      r.room_type === 'Lab' ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-700'
                    }`}
                  >
                    {r.room_type}
                  </span>
                </td>
                <td className="px-5 py-3 text-slate-600">{r.capacity} seats</td>
                <td className="px-5 py-3 text-right space-x-1">
                  <button
                    onClick={() => {
                      setEditingId(r.id);
                      setForm({
                        name: r.name,
                        room_type: r.room_type,
                        capacity: r.capacity,
                        department_id: r.department_id ? String(r.department_id) : '',
                      });
                    }}
                    className="p-1.5 text-slate-400 hover:text-indigo-600"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await deleteRoom(r.id);
                      addToast('info', 'Deleted', r.name);
                      onRefresh();
                    }}
                    className="p-1.5 text-slate-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

/* ── 6. Course Mapping Tab ─────────────────────────────────────────────────── */
function CourseMappingsTab({ mappings, classes, subjects, teachers, rooms, onRefresh, addToast }) {
  const [form, setForm] = useState({
    class_section_id: classes[0]?.id ? String(classes[0].id) : '',
    subject_id: subjects[0]?.id ? String(subjects[0].id) : '',
    teacher_id: teachers[0]?.id ? String(teachers[0].id) : '',
    preferred_room_id: '',
  });
  const [editingId, setEditingId] = useState(null);

  const selectedSubject = subjects.find((s) => String(s.id) === String(form.subject_id));
  const filteredRooms = rooms.filter((r) =>
    selectedSubject ? (selectedSubject.subject_type === 'Lab' ? r.room_type === 'Lab' : r.room_type === 'Classroom') : true
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      const payload = {
        class_section_id: Number(form.class_section_id),
        subject_id: Number(form.subject_id),
        teacher_id: Number(form.teacher_id),
        preferred_room_id: form.preferred_room_id ? Number(form.preferred_room_id) : null,
      };
      if (editingId) {
        await updateMapping(editingId, payload);
        addToast('success', 'Mapping Updated', 'Course mapping updated.');
      } else {
        await createMapping(payload);
        addToast('success', 'Mapping Added', 'Course mapped successfully.');
      }
      setEditingId(null);
      await onRefresh();
    } catch (err) {
      addToast('error', 'Mapping Error', extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleSubmit} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h2 className="text-base font-semibold text-slate-900">
          {editingId ? 'Edit Course Mapping' : 'Map Class + Subject + Teacher'}
        </h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Class / Section</label>
            <select
              required
              value={form.class_section_id}
              onChange={(e) => setForm({ ...form, class_section_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Select Class</option>
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Subject</label>
            <select
              required
              value={form.subject_id}
              onChange={(e) => setForm({ ...form, subject_id: e.target.value, preferred_room_id: '' })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Select Subject</option>
              {subjects.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.code}: {s.name} ({s.subject_type}, {s.weekly_hours}h)
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Teacher</label>
            <select
              required
              value={form.teacher_id}
              onChange={(e) => setForm({ ...form, teacher_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Select Teacher</option>
              {teachers.map((t) => {
                const qualified = selectedSubject && t.subject_ids?.includes(selectedSubject.id);
                return (
                  <option key={t.id} value={t.id}>
                    {t.name} {qualified ? '★' : ''}
                  </option>
                );
              })}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Room / Lab (Optional Pin)</label>
            <select
              value={form.preferred_room_id}
              onChange={(e) => setForm({ ...form, preferred_room_id: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">Auto-assign by Solver</option>
              {filteredRooms.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} ({r.capacity} seats)
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex gap-2">
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            {editingId ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />}
            {editingId ? 'Update Mapping' : 'Add Course Mapping'}
          </button>
          {editingId && (
            <button
              type="button"
              onClick={() => setEditingId(null)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600"
            >
              <X className="h-3.5 w-3.5" /> Cancel
            </button>
          )}
        </div>
      </form>

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
            <tr>
              <th className="px-5 py-3 font-semibold">Class / Section</th>
              <th className="px-5 py-3 font-semibold">Subject</th>
              <th className="px-5 py-3 font-semibold">Hours/Wk</th>
              <th className="px-5 py-3 font-semibold">Teacher</th>
              <th className="px-5 py-3 font-semibold">Room Pin</th>
              <th className="px-5 py-3 font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {mappings.map((m) => (
              <tr key={m.id} className="hover:bg-slate-50/70">
                <td className="px-5 py-3 font-medium text-slate-900">{m.class_name}</td>
                <td className="px-5 py-3">
                  <span className="font-semibold text-slate-800">{m.subject_code}</span>{' '}
                  <span className="text-slate-600">{m.subject_name}</span>
                  <span
                    className={`ml-2 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                      m.subject_type === 'Lab' ? 'bg-violet-100 text-violet-800' : 'bg-sky-100 text-sky-800'
                    }`}
                  >
                    {m.subject_type}
                  </span>
                </td>
                <td className="px-5 py-3 text-slate-600">{m.weekly_hours}h</td>
                <td className="px-5 py-3 text-slate-800">{m.teacher_name}</td>
                <td className="px-5 py-3 text-slate-500 text-xs">{m.preferred_room_name || 'Auto-assigned'}</td>
                <td className="px-5 py-3 text-right space-x-1">
                  <button
                    onClick={() => {
                      setEditingId(m.id);
                      setForm({
                        class_section_id: String(m.class_section_id),
                        subject_id: String(m.subject_id),
                        teacher_id: String(m.teacher_id),
                        preferred_room_id: m.preferred_room_id ? String(m.preferred_room_id) : '',
                      });
                    }}
                    className="p-1.5 text-slate-400 hover:text-indigo-600"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                  </button>
                  <button
                    onClick={async () => {
                      await deleteMapping(m.id);
                      addToast('info', 'Mapping Deleted', `${m.class_name} - ${m.subject_code}`);
                      onRefresh();
                    }}
                    className="p-1.5 text-slate-400 hover:text-red-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
