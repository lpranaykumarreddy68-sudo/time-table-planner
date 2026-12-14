import { FlaskConical, Coffee, User, MapPin, Users } from 'lucide-react';
import { getSubjectColors } from '../utils/colors';

export default function TimetableGrid({ timeConfig, entries, viewType = 'class' }) {
  if (!timeConfig) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
        No time configuration available.
      </div>
    );
  }

  const orderedSlots = [...(timeConfig.period_slots || [])].sort((a, b) => a.index - b.index);
  const workingDays = timeConfig.working_days || [];

  // Index entries by `${day}-${period_index}`
  const cellMap = new Map();
  for (const e of entries) {
    const key = `${e.day}__${e.period_index}`;
    if (!cellMap.has(key)) cellMap.set(key, []);
    cellMap.get(key).push(e);
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
      <table className="w-full border-collapse text-left">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50/80">
            <th className="sticky left-0 z-10 w-24 border-r border-slate-200 bg-slate-50 px-4 py-3 text-xs font-semibold uppercase tracking-wider text-slate-600">
              Day
            </th>
            {orderedSlots.map((slot) => (
              <th
                key={slot.index}
                className={`border-r border-slate-200 last:border-r-0 px-2.5 py-3 text-center ${
                  slot.is_break ? 'w-20 bg-amber-50/70' : 'min-w-[140px]'
                }`}
              >
                <div className="flex items-center justify-center gap-1.5">
                  {slot.is_break && <Coffee className="h-3.5 w-3.5 text-amber-600" />}
                  <span
                    className={`text-xs font-bold uppercase tracking-wide ${
                      slot.is_break ? 'text-amber-800' : 'text-slate-800'
                    }`}
                  >
                    {slot.is_break ? slot.break_name || 'Break' : slot.label}
                  </span>
                </div>
                <p className={`mt-0.5 text-[11px] font-medium ${slot.is_break ? 'text-amber-700' : 'text-slate-500'}`}>
                  {slot.start_time} – {slot.end_time}
                </p>
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-200">
          {workingDays.map((day) => (
            <tr key={day} className="hover:bg-slate-50/40">
              <td className="sticky left-0 z-10 border-r border-slate-200 bg-white px-4 py-4 font-semibold text-sm text-slate-800">
                {day}
              </td>
              {orderedSlots.map((slot) => {
                if (slot.is_break) {
                  return (
                    <td
                      key={slot.index}
                      className="border-r border-slate-200 last:border-r-0 bg-amber-50/40 px-2 py-3 text-center align-middle"
                    >
                      <span className="inline-block rounded-md bg-amber-100/80 px-2 py-1 text-[11px] font-medium text-amber-800">
                        {slot.break_name || 'Break'}
                      </span>
                    </td>
                  );
                }

                const slotEntries = cellMap.get(`${day}__${slot.index}`) || [];
                return (
                  <td
                    key={slot.index}
                    className="border-r border-slate-200 last:border-r-0 p-2 align-top"
                  >
                    {slotEntries.length === 0 ? (
                      <div className="flex h-20 items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50/40 text-xs text-slate-400">
                        Free
                      </div>
                    ) : (
                      <div className="space-y-1.5">
                        {slotEntries.map((entry) => {
                          const c = getSubjectColors(entry.color_index, entry.subject_id);
                          return (
                            <div
                              key={entry.id}
                              className={`rounded-lg border p-2.5 transition-shadow hover:shadow-sm ${c.bg} ${c.border}`}
                            >
                              <div className="flex items-start justify-between gap-1">
                                <span className={`text-[11px] font-bold uppercase tracking-wide ${c.sub}`}>
                                  {entry.subject_code}
                                </span>
                                {entry.is_lab_session && (
                                  <span
                                    className={`inline-flex items-center gap-0.5 rounded px-1.5 py-0.5 text-[10px] font-semibold ${c.badge}`}
                                  >
                                    <FlaskConical className="h-2.5 w-2.5" />
                                    LAB
                                  </span>
                                )}
                              </div>

                              <p className={`mt-0.5 text-xs font-semibold leading-snug line-clamp-2 ${c.text}`}>
                                {entry.subject_name}
                              </p>

                              <div className={`mt-2 space-y-0.5 text-[11px] ${c.sub}`}>
                                {viewType !== 'teacher' && (
                                  <div className="flex items-center gap-1 truncate">
                                    <User className="h-3 w-3 shrink-0 opacity-75" />
                                    <span className="truncate">{entry.teacher_name}</span>
                                  </div>
                                )}
                                {viewType !== 'class' && (
                                  <div className="flex items-center gap-1 truncate">
                                    <Users className="h-3 w-3 shrink-0 opacity-75" />
                                    <span className="truncate">{entry.class_name}</span>
                                  </div>
                                )}
                                {viewType !== 'room' && (
                                  <div className="flex items-center gap-1 truncate">
                                    <MapPin className="h-3 w-3 shrink-0 opacity-75" />
                                    <span className="truncate">{entry.room_name}</span>
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
