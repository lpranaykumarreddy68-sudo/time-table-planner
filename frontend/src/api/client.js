import axios from 'axios';

const rawApiUrl = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
export const API_ORIGIN = rawApiUrl.trim().replace(/\/+$/, '').replace(/\/api$/, '');

const api = axios.create({
  baseURL: `${API_ORIGIN}/api`,
  headers: { 'Content-Type': 'application/json' },
});

export function extractErrorMessage(err) {
  const detail = err?.response?.data?.detail;
  if (!detail) return err?.message || 'An unexpected error occurred.';
  if (typeof detail === 'string') return detail;
  if (detail.reasons && Array.isArray(detail.reasons)) {
    return detail.reasons.join(' ');
  }
  if (detail.message) return detail.message;
  if (Array.isArray(detail)) {
    return detail.map((d) => `${d.loc?.slice(-1)[0] || 'Field'}: ${d.msg}`).join('; ');
  }
  return 'Request failed.';
}

// Dashboard & Seed
export const fetchDashboard = () => api.get('/dashboard').then((r) => r.data);
export const seedSampleData = () => api.post('/seed').then((r) => r.data);

// Time Config
export const fetchTimeConfig = () => api.get('/config/time').then((r) => r.data);
export const saveTimeConfig = (payload) => api.put('/config/time', payload).then((r) => r.data);

// Departments
export const fetchDepartments = () => api.get('/departments').then((r) => r.data);
export const createDepartment = (data) => api.post('/departments', data).then((r) => r.data);
export const updateDepartment = (id, data) => api.put(`/departments/${id}`, data).then((r) => r.data);
export const deleteDepartment = (id) => api.delete(`/departments/${id}`);

// Classes
export const fetchClasses = () => api.get('/classes').then((r) => r.data);
export const createClass = (data) => api.post('/classes', data).then((r) => r.data);
export const updateClass = (id, data) => api.put(`/classes/${id}`, data).then((r) => r.data);
export const deleteClass = (id) => api.delete(`/classes/${id}`);

// Subjects
export const fetchSubjects = () => api.get('/subjects').then((r) => r.data);
export const createSubject = (data) => api.post('/subjects', data).then((r) => r.data);
export const updateSubject = (id, data) => api.put(`/subjects/${id}`, data).then((r) => r.data);
export const deleteSubject = (id) => api.delete(`/subjects/${id}`);

// Teachers
export const fetchTeachers = () => api.get('/teachers').then((r) => r.data);
export const createTeacher = (data) => api.post('/teachers', data).then((r) => r.data);
export const updateTeacher = (id, data) => api.put(`/teachers/${id}`, data).then((r) => r.data);
export const deleteTeacher = (id) => api.delete(`/teachers/${id}`);

// Rooms & Labs
export const fetchRooms = () => api.get('/rooms').then((r) => r.data);
export const createRoom = (data) => api.post('/rooms', data).then((r) => r.data);
export const updateRoom = (id, data) => api.put(`/rooms/${id}`, data).then((r) => r.data);
export const deleteRoom = (id) => api.delete(`/rooms/${id}`);

// Course Mappings
export const fetchMappings = () => api.get('/mappings').then((r) => r.data);
export const createMapping = (data) => api.post('/mappings', data).then((r) => r.data);
export const updateMapping = (id, data) => api.put(`/mappings/${id}`, data).then((r) => r.data);
export const deleteMapping = (id) => api.delete(`/mappings/${id}`);

// Timetable Generation & Viewing
export const generateTimetable = (payload) => api.post('/timetable/generate', payload).then((r) => r.data);
export const fetchActiveTimetable = (params = {}) =>
  api.get('/timetable/active', { params }).then((r) => r.data);
export const fetchTimetableRuns = () => api.get('/timetable/runs').then((r) => r.data);
export const activateTimetableRun = (id) => api.put(`/timetable/runs/${id}/activate`).then((r) => r.data);
export const deleteTimetableRun = (id) => api.delete(`/timetable/runs/${id}`);

// Substitutions
export const fetchAbsences = () => api.get('/substitutions').then((r) => r.data);
export const createAbsence = (data) => api.post('/substitutions/absences', data).then((r) => r.data);
export const deleteAbsence = (id) => api.delete(`/substitutions/absences/${id}`);
export const assignSubstitute = (data) => api.post('/substitutions/assign', data).then((r) => r.data);

// Exports
export function buildExportUrl(format, viewType, entityId, runId) {
  const params = new URLSearchParams({ view_type: viewType || 'all' });
  if (entityId) params.set('entity_id', String(entityId));
  if (runId) params.set('run_id', String(runId));
  return `${API_ORIGIN}/api/exports/${format}?${params.toString()}`;
}

export default api;
