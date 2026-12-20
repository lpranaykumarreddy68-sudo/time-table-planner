import axios from 'axios';

const rawApiUrl = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';
export const API_ORIGIN = rawApiUrl.trim().replace(/\/+$/, '').replace(/\/api$/, '');

const api = axios.create({
  baseURL: `${API_ORIGIN}/api`,
  headers: { 'Content-Type': 'application/json' },
});

const CACHE_PREFIX = 'ttp_cache_v1:';
const memCache = new Map();

export function readCache(key) {
  if (memCache.has(key)) return memCache.get(key);
  try {
    const raw = sessionStorage.getItem(CACHE_PREFIX + key);
    if (raw) {
      const parsed = JSON.parse(raw);
      memCache.set(key, parsed);
      return parsed;
    }
  } catch {
    // ignore storage errors
  }
  return null;
}

function writeCache(key, value) {
  memCache.set(key, value);
  try {
    sessionStorage.setItem(CACHE_PREFIX + key, JSON.stringify(value));
  } catch {
    // ignore quota errors
  }
}

export function invalidateCache() {
  memCache.clear();
  try {
    const keys = [];
    for (let i = 0; i < sessionStorage.length; i += 1) {
      const k = sessionStorage.key(i);
      if (k && k.startsWith(CACHE_PREFIX)) keys.push(k);
    }
    keys.forEach((k) => sessionStorage.removeItem(k));
  } catch {
    // ignore
  }
}

function cachedGet(url, cacheKey = url) {
  return api.get(url).then((r) => {
    writeCache(cacheKey, r.data);
    return r.data;
  });
}

function mutate(promise) {
  return promise.then((r) => {
    invalidateCache();
    return r.data;
  });
}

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
export const fetchDashboard = () => cachedGet('/dashboard', 'dashboard');
export const seedSampleData = () => mutate(api.post('/seed'));

// Time Config
export const fetchTimeConfig = () => cachedGet('/config/time', 'time_config');
export const saveTimeConfig = (payload) => mutate(api.put('/config/time', payload));

// Departments
export const fetchDepartments = () => cachedGet('/departments', 'departments');
export const createDepartment = (data) => mutate(api.post('/departments', data));
export const updateDepartment = (id, data) => mutate(api.put(`/departments/${id}`, data));
export const deleteDepartment = (id) => mutate(api.delete(`/departments/${id}`));

// Classes
export const fetchClasses = () => cachedGet('/classes', 'classes');
export const createClass = (data) => mutate(api.post('/classes', data));
export const updateClass = (id, data) => mutate(api.put(`/classes/${id}`, data));
export const deleteClass = (id) => mutate(api.delete(`/classes/${id}`));

// Subjects
export const fetchSubjects = () => cachedGet('/subjects', 'subjects');
export const createSubject = (data) => mutate(api.post('/subjects', data));
export const updateSubject = (id, data) => mutate(api.put(`/subjects/${id}`, data));
export const deleteSubject = (id) => mutate(api.delete(`/subjects/${id}`));

// Teachers
export const fetchTeachers = () => cachedGet('/teachers', 'teachers');
export const createTeacher = (data) => mutate(api.post('/teachers', data));
export const updateTeacher = (id, data) => mutate(api.put(`/teachers/${id}`, data));
export const deleteTeacher = (id) => mutate(api.delete(`/teachers/${id}`));

// Rooms & Labs
export const fetchRooms = () => cachedGet('/rooms', 'rooms');
export const createRoom = (data) => mutate(api.post('/rooms', data));
export const updateRoom = (id, data) => mutate(api.put(`/rooms/${id}`, data));
export const deleteRoom = (id) => mutate(api.delete(`/rooms/${id}`));

// Course Mappings
export const fetchMappings = () => cachedGet('/mappings', 'mappings');
export const createMapping = (data) => mutate(api.post('/mappings', data));
export const updateMapping = (id, data) => mutate(api.put(`/mappings/${id}`, data));
export const deleteMapping = (id) => mutate(api.delete(`/mappings/${id}`));

// Timetable Generation & Viewing
export const generateTimetable = (payload) => mutate(api.post('/timetable/generate', payload));
export const fetchActiveTimetable = (params = {}) =>
  api.get('/timetable/active', { params }).then((r) => r.data);
export const fetchTimetableRuns = () => api.get('/timetable/runs').then((r) => r.data);
export const activateTimetableRun = (id) => mutate(api.put(`/timetable/runs/${id}/activate`));
export const deleteTimetableRun = (id) => mutate(api.delete(`/timetable/runs/${id}`));

// Substitutions
export const fetchAbsences = () => api.get('/substitutions').then((r) => r.data);
export const createAbsence = (data) => mutate(api.post('/substitutions/absences', data));
export const deleteAbsence = (id) => mutate(api.delete(`/substitutions/absences/${id}`));
export const assignSubstitute = (data) => mutate(api.post('/substitutions/assign', data));

// Exports
export function buildExportUrl(format, viewType, entityId, runId) {
  const params = new URLSearchParams({ view_type: viewType || 'all' });
  if (entityId) params.set('entity_id', String(entityId));
  if (runId) params.set('run_id', String(runId));
  return `${API_ORIGIN}/api/exports/${format}?${params.toString()}`;
}

export default api;
