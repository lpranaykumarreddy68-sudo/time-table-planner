// Soft pastel color palette with high-contrast text and subtle borders for timetable cards
export const PASTEL_PALETTE = [
  { bg: 'bg-sky-50', border: 'border-sky-200', text: 'text-sky-900', sub: 'text-sky-700', badge: 'bg-sky-100 text-sky-800', dot: 'bg-sky-400' },
  { bg: 'bg-emerald-50', border: 'border-emerald-200', text: 'text-emerald-900', sub: 'text-emerald-700', badge: 'bg-emerald-100 text-emerald-800', dot: 'bg-emerald-400' },
  { bg: 'bg-violet-50', border: 'border-violet-200', text: 'text-violet-900', sub: 'text-violet-700', badge: 'bg-violet-100 text-violet-800', dot: 'bg-violet-400' },
  { bg: 'bg-amber-50', border: 'border-amber-200', text: 'text-amber-900', sub: 'text-amber-700', badge: 'bg-amber-100 text-amber-800', dot: 'bg-amber-400' },
  { bg: 'bg-rose-50', border: 'border-rose-200', text: 'text-rose-900', sub: 'text-rose-700', badge: 'bg-rose-100 text-rose-800', dot: 'bg-rose-400' },
  { bg: 'bg-indigo-50', border: 'border-indigo-200', text: 'text-indigo-900', sub: 'text-indigo-700', badge: 'bg-indigo-100 text-indigo-800', dot: 'bg-indigo-400' },
  { bg: 'bg-teal-50', border: 'border-teal-200', text: 'text-teal-900', sub: 'text-teal-700', badge: 'bg-teal-100 text-teal-800', dot: 'bg-teal-400' },
  { bg: 'bg-orange-50', border: 'border-orange-200', text: 'text-orange-900', sub: 'text-orange-700', badge: 'bg-orange-100 text-orange-800', dot: 'bg-orange-400' },
  { bg: 'bg-cyan-50', border: 'border-cyan-200', text: 'text-cyan-900', sub: 'text-cyan-700', badge: 'bg-cyan-100 text-cyan-800', dot: 'bg-cyan-400' },
  { bg: 'bg-fuchsia-50', border: 'border-fuchsia-200', text: 'text-fuchsia-900', sub: 'text-fuchsia-700', badge: 'bg-fuchsia-100 text-fuchsia-800', dot: 'bg-fuchsia-400' },
  { bg: 'bg-lime-50', border: 'border-lime-200', text: 'text-lime-900', sub: 'text-lime-700', badge: 'bg-lime-100 text-lime-800', dot: 'bg-lime-400' },
  { bg: 'bg-pink-50', border: 'border-pink-200', text: 'text-pink-900', sub: 'text-pink-700', badge: 'bg-pink-100 text-pink-800', dot: 'bg-pink-400' },
  { bg: 'bg-blue-50', border: 'border-blue-200', text: 'text-blue-900', sub: 'text-blue-700', badge: 'bg-blue-100 text-blue-800', dot: 'bg-blue-400' },
];

export function getSubjectColors(colorIndex = 0, subjectId = 0) {
  const idx = (colorIndex || subjectId || 0) % PASTEL_PALETTE.length;
  return PASTEL_PALETTE[Math.abs(idx)];
}
