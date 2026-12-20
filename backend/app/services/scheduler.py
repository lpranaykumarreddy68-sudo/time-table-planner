"""Automated Timetable Scheduling Engine powered by Google OR-Tools CP-SAT (MongoDB backend)."""

from dataclasses import dataclass, field
import math
import os
import time
from typing import Any, Dict, List, Optional, Tuple
import uuid

from pymongo.database import Database

from app.database import get_next_sequence, get_next_sequence_batch
from app.models import clean_doc, utcnow


class SchedulingInfeasibleError(Exception):
    """Raised when the timetable constraints cannot be satisfied."""

    def __init__(self, message: str, reasons: Optional[List[str]] = None):
        super().__init__(message)
        self.message = message
        self.reasons = reasons or [message]


@dataclass
class SegmentInfo:
    """Contiguous block of teaching periods unbroken by break/lunch."""
    segment_index: int
    period_indices: List[int]


@dataclass
class HydratedMapping:
    id: int
    class_section_id: int
    subject_id: int
    teacher_id: int
    preferred_room_id: Optional[int]
    class_section: dict
    subject: dict
    teacher: dict
    preferred_room: Optional[dict]


@dataclass
class SolverResult:
    run: dict
    entries_count: int
    quality_metrics: dict = field(default_factory=dict)


def _build_contiguous_segments(period_slots: List[dict]) -> Tuple[List[int], List[SegmentInfo]]:
    """Return ordered teaching period indices and contiguous non-break segments."""
    ordered = sorted(period_slots, key=lambda s: s["index"])
    teaching_periods: List[int] = []
    segments: List[SegmentInfo] = []
    current_seg: List[int] = []

    for slot in ordered:
        if slot.get("is_break", False):
            if current_seg:
                segments.append(SegmentInfo(segment_index=len(segments), period_indices=current_seg))
                current_seg = []
        else:
            idx = int(slot["index"])
            teaching_periods.append(idx)
            current_seg.append(idx)

    if current_seg:
        segments.append(SegmentInfo(segment_index=len(segments), period_indices=current_seg))

    return teaching_periods, segments


def _valid_lab_starts(segments: List[SegmentInfo], block_size: int) -> List[Tuple[int, ...]]:
    """Return every contiguous tuple of `block_size` period indices that does not cross a break/lunch."""
    starts: List[Tuple[int, ...]] = []
    for seg in segments:
        if len(seg.period_indices) >= block_size:
            for i in range(len(seg.period_indices) - block_size + 1):
                starts.append(tuple(seg.period_indices[i : i + block_size]))
    return starts


def _validate_and_prepare(
    time_config: Optional[dict],
    mappings: List[HydratedMapping],
    rooms: List[dict],
) -> Tuple[List[str], List[int], List[SegmentInfo], Dict[int, List[dict]]]:
    """
    Validate all inputs and pre-compute eligible rooms and contiguous segments.
    Raises SchedulingInfeasibleError with clear human-readable diagnostics on failure.
    """
    reasons: List[str] = []

    if not time_config:
        raise SchedulingInfeasibleError(
            "Time configuration is missing. Please configure working days, periods, and break slots first.",
            ["No active TimeConfig record found."],
        )

    working_days: List[str] = list(time_config.get("working_days") or [])
    if not working_days:
        reasons.append("At least one working day must be configured.")

    teaching_periods, segments = _build_contiguous_segments(time_config.get("period_slots") or [])
    if not teaching_periods:
        reasons.append("No teaching periods found (all configured slots are marked as breaks).")

    if not mappings:
        reasons.append("No course mappings found. Please map classes, subjects, and teachers before generating.")

    if reasons:
        raise SchedulingInfeasibleError(reasons[0], reasons)

    num_days = len(working_days)
    slots_per_week = num_days * len(teaching_periods)

    # 1. Check per-class total weekly hours
    class_hours: Dict[int, int] = {}
    class_names: Dict[int, str] = {}
    for m in mappings:
        class_hours[m.class_section_id] = class_hours.get(m.class_section_id, 0) + int(m.subject["weekly_hours"])
        class_names[m.class_section_id] = m.class_section["name"]

    for cid, total_h in class_hours.items():
        if total_h > slots_per_week:
            reasons.append(
                f"Class '{class_names[cid]}' requires {total_h} weekly hours, but only {slots_per_week} "
                f"teaching slots are available per week ({num_days} days × {len(teaching_periods)} periods)."
            )

    # 2. Check per-teacher workload limits
    teacher_hours: Dict[int, int] = {}
    teacher_objs: Dict[int, dict] = {}
    for m in mappings:
        teacher_hours[m.teacher_id] = teacher_hours.get(m.teacher_id, 0) + int(m.subject["weekly_hours"])
        teacher_objs[m.teacher_id] = m.teacher

    for tid, total_h in teacher_hours.items():
        t = teacher_objs[tid]
        max_week = int(t["max_hours_per_week"])
        max_day = int(t["max_hours_per_day"])
        if total_h > max_week:
            reasons.append(
                f"Teacher '{t['name']}' is assigned {total_h} weekly hours across course mappings, "
                f"exceeding their maximum weekly limit of {max_week} hours."
            )
        max_by_daily = num_days * max_day
        if total_h > max_by_daily:
            reasons.append(
                f"Teacher '{t['name']}' is assigned {total_h} weekly hours, which exceeds {num_days} working days × "
                f"{max_day} max hours/day = {max_by_daily} hours."
            )
        if total_h > slots_per_week:
            reasons.append(
                f"Teacher '{t['name']}' is assigned {total_h} weekly hours, exceeding the {slots_per_week} total slots in a week."
            )

    # 3. Check room eligibility and lab block feasibility
    eligible_rooms: Dict[int, List[dict]] = {}
    pinned_room_hours: Dict[int, int] = {}
    pinned_room_names: Dict[int, str] = {}
    total_theory_hours = 0
    total_lab_hours = 0

    classrooms = [r for r in rooms if r["room_type"] == "Classroom"]
    labs = [r for r in rooms if r["room_type"] == "Lab"]

    for m in mappings:
        subj = m.subject
        cls = m.class_section
        expected_room_type = "Lab" if subj["subject_type"] == "Lab" else "Classroom"

        if subj["subject_type"] == "Lab":
            total_lab_hours += int(subj["weekly_hours"])
            block = int(subj["lab_block_size"])
            if block < 1 or int(subj["weekly_hours"]) % block != 0:
                reasons.append(
                    f"Lab subject '{subj['code']} - {subj['name']}' has weekly_hours={subj['weekly_hours']} "
                    f"which is not divisible by lab_block_size={block}."
                )
            else:
                starts = _valid_lab_starts(segments, block)
                if not starts:
                    seg_sizes = [len(s.period_indices) for s in segments]
                    reasons.append(
                        f"Lab subject '{subj['code']} - {subj['name']}' requires {block} consecutive periods without crossing a break/lunch, "
                        f"but the largest uninterrupted teaching segment has length {max(seg_sizes, default=0)}."
                    )
        else:
            total_theory_hours += int(subj["weekly_hours"])

        if m.preferred_room_id is not None:
            pref = next((r for r in rooms if r["id"] == m.preferred_room_id), None)
            if not pref:
                reasons.append(f"Preferred room ID {m.preferred_room_id} for '{cls['name']}' / '{subj['name']}' does not exist.")
                eligible_rooms[m.id] = []
                continue
            if pref["room_type"] != expected_room_type:
                reasons.append(
                    f"Course '{cls['name']} - {subj['name']}' ({subj['subject_type']}) is pinned to '{pref['name']}' "
                    f"which is a {pref['room_type']}, not a {expected_room_type}."
                )
            if int(pref["capacity"]) < int(cls["student_count"]):
                reasons.append(
                    f"Pinned room '{pref['name']}' (capacity {pref['capacity']}) cannot fit '{cls['name']}' ({cls['student_count']} students)."
                )
            eligible_rooms[m.id] = [pref]
            pinned_room_hours[pref["id"]] = pinned_room_hours.get(pref["id"], 0) + int(subj["weekly_hours"])
            pinned_room_names[pref["id"]] = pref["name"]
        else:
            candidates = [
                r for r in rooms if r["room_type"] == expected_room_type and int(r["capacity"]) >= int(cls["student_count"])
            ]
            if not candidates:
                type_rooms = labs if expected_room_type == "Lab" else classrooms
                if not type_rooms:
                    reasons.append(
                        f"No '{expected_room_type}' rooms are configured for '{cls['name']} - {subj['name']}'."
                    )
                else:
                    max_cap = max(int(r["capacity"]) for r in type_rooms)
                    reasons.append(
                        f"No '{expected_room_type}' has sufficient capacity (>= {cls['student_count']}) for '{cls['name']}' "
                        f"in '{subj['name']}'. Largest available {expected_room_type} holds {max_cap} students."
                    )
            eligible_rooms[m.id] = candidates

    for rid, hrs in pinned_room_hours.items():
        if hrs > slots_per_week:
            reasons.append(
                f"Room '{pinned_room_names[rid]}' is pinned for {hrs} weekly hours across mappings, exceeding {slots_per_week} weekly slots."
            )

    if classrooms and total_theory_hours > len(classrooms) * slots_per_week:
        reasons.append(
            f"Total Theory hours ({total_theory_hours}) exceed total Classroom capacity across the week "
            f"({len(classrooms)} classrooms × {slots_per_week} slots = {len(classrooms) * slots_per_week})."
        )

    if labs and total_lab_hours > len(labs) * slots_per_week:
        reasons.append(
            f"Total Lab hours ({total_lab_hours}) exceed total Lab room capacity across the week "
            f"({len(labs)} labs × {slots_per_week} slots = {len(labs) * slots_per_week})."
        )

    if reasons:
        raise SchedulingInfeasibleError(reasons[0], reasons)

    return working_days, teaching_periods, segments, eligible_rooms


def _diagnose_infeasibility(
    mappings: List[HydratedMapping],
    rooms: List[dict],
    working_days: List[str],
    teaching_periods: List[int],
    segments: List[SegmentInfo],
) -> List[str]:
    """Provide helpful bottleneck hints if CP-SAT returns INFEASIBLE after passing basic checks."""
    hints: List[str] = []
    num_days = len(working_days)
    slots_per_week = num_days * len(teaching_periods)

    lab_mappings = [m for m in mappings if m.subject["subject_type"] == "Lab"]
    labs = [r for r in rooms if r["room_type"] == "Lab"]
    if lab_mappings and labs:
        total_blocks_needed = sum(int(m.subject["weekly_hours"]) // int(m.subject["lab_block_size"]) for m in lab_mappings)
        min_block = min(int(m.subject["lab_block_size"]) for m in lab_mappings)
        blocks_per_day_per_lab = sum(len(seg.period_indices) // min_block for seg in segments)
        max_lab_blocks = len(labs) * num_days * blocks_per_day_per_lab
        if total_blocks_needed > max_lab_blocks:
            hints.append(
                f"Lab block packing bottleneck: {total_blocks_needed} lab sessions are needed, "
                f"but at most {max_lab_blocks} non-overlapping lab blocks fit into {len(labs)} lab(s) without crossing breaks."
            )

    teacher_loads: Dict[str, Tuple[int, int]] = {}
    for m in mappings:
        t_name = m.teacher["name"]
        cur, lim = teacher_loads.get(t_name, (0, int(m.teacher["max_hours_per_week"])))
        teacher_loads[t_name] = (cur + int(m.subject["weekly_hours"]), lim)

    tight_teachers = [
        f"{name} ({hrs}/{lim} hrs)"
        for name, (hrs, lim) in teacher_loads.items()
        if hrs >= 0.85 * min(lim, slots_per_week)
    ]
    if tight_teachers:
        hints.append(
            "Tightly constrained teachers causing overlapping slot contention: " + ", ".join(tight_teachers) + "."
        )

    class_hours: Dict[str, int] = {}
    for m in mappings:
        c_name = m.class_section["name"]
        class_hours[c_name] = class_hours.get(c_name, 0) + int(m.subject["weekly_hours"])
    full_classes = [f"{name} ({hrs}/{slots_per_week} slots)" for name, hrs in class_hours.items() if hrs >= 0.9 * slots_per_week]
    if full_classes:
        hints.append(
            "Near-capacity class schedules leaving little room to maneuver labs/shared teachers: " + ", ".join(full_classes) + "."
        )

    if not hints:
        hints.append(
            "No valid assignment exists under simultaneous teacher, class, room, and consecutive-lab constraints. "
            "Try increasing teacher daily/weekly limits, adding a classroom/lab, or freeing a shared teacher's mappings."
        )
    return hints


def generate_timetable(
    db: Database,
    run_name: str = "Master Timetable",
    time_limit_seconds: float = 15.0,
) -> SolverResult:
    """
    Build and solve the CP-SAT timetable model, persist the resulting run and schedule entries
    in MongoDB Atlas, and return summary diagnostics.
    """
    t0 = time.perf_counter()

    time_config = clean_doc(db["time_configs"].find_one(sort=[("id", -1)]))
    raw_mappings = list(db["course_mappings"].find())
    classes_map = {c["id"]: clean_doc(c) for c in db["class_sections"].find()}
    subjects_map = {s["id"]: clean_doc(s) for s in db["subjects"].find()}
    teachers_map = {t["id"]: clean_doc(t) for t in db["teachers"].find()}
    rooms = [clean_doc(r) for r in db["rooms"].find()]
    rooms_map = {r["id"]: r for r in rooms}

    mappings: List[HydratedMapping] = []
    for raw in raw_mappings:
        cls = classes_map.get(raw["class_section_id"])
        subj = subjects_map.get(raw["subject_id"])
        tch = teachers_map.get(raw["teacher_id"])
        if not cls or not subj or not tch:
            continue
        pref_id = raw.get("preferred_room_id")
        mappings.append(
            HydratedMapping(
                id=raw["id"],
                class_section_id=raw["class_section_id"],
                subject_id=raw["subject_id"],
                teacher_id=raw["teacher_id"],
                preferred_room_id=pref_id,
                class_section=cls,
                subject=subj,
                teacher=tch,
                preferred_room=rooms_map.get(pref_id) if pref_id is not None else None,
            )
        )

    working_days, teaching_periods, segments, eligible_rooms = _validate_and_prepare(
        time_config, mappings, rooms
    )

    from ortools.sat.python import cp_model

    num_days = len(working_days)
    model = cp_model.CpModel()

    occ_map_room: Dict[Tuple[int, int, int, int], cp_model.IntVar] = {}
    active_map_day_period: Dict[Tuple[int, int, int], cp_model.LinearExpr] = {}
    lab_block_vars: Dict[Tuple[int, int, Tuple[int, ...], int], cp_model.IntVar] = {}
    theory_vars: Dict[Tuple[int, int, int, int], cp_model.IntVar] = {}
    lab_blocks_per_day: Dict[Tuple[int, int], List[cp_model.IntVar]] = {}

    for m in mappings:
        m_id = m.id
        r_list = eligible_rooms[m_id]
        subj = m.subject

        if subj["subject_type"] == "Theory":
            all_y_vars: List[cp_model.IntVar] = []
            for d in range(num_days):
                for p in teaching_periods:
                    slot_room_vars: List[cp_model.IntVar] = []
                    for r in r_list:
                        var = model.NewBoolVar(f"th_m{m_id}_d{d}_p{p}_r{r['id']}")
                        theory_vars[(m_id, d, p, r["id"])] = var
                        occ_map_room[(m_id, d, p, r["id"])] = var
                        slot_room_vars.append(var)
                        all_y_vars.append(var)
                    model.Add(sum(slot_room_vars) <= 1)
                    active_map_day_period[(m_id, d, p)] = sum(slot_room_vars)

            model.Add(sum(all_y_vars) == int(subj["weekly_hours"]))

        else:
            block_size = int(subj["lab_block_size"])
            valid_starts = _valid_lab_starts(segments, block_size)
            all_block_vars: List[cp_model.IntVar] = []

            covering_starts: Dict[int, List[Tuple[int, ...]]] = {p: [] for p in teaching_periods}
            for st in valid_starts:
                for p in st:
                    covering_starts[p].append(st)

            for d in range(num_days):
                day_blocks: List[cp_model.IntVar] = []
                for st in valid_starts:
                    for r in r_list:
                        bvar = model.NewBoolVar(f"lab_m{m_id}_d{d}_s{st[0]}_r{r['id']}")
                        lab_block_vars[(m_id, d, st, r["id"])] = bvar
                        all_block_vars.append(bvar)
                        day_blocks.append(bvar)
                lab_blocks_per_day[(m_id, d)] = day_blocks

                for p in teaching_periods:
                    active_terms: List[cp_model.IntVar] = []
                    for r in r_list:
                        cov = [lab_block_vars[(m_id, d, st, r["id"])] for st in covering_starts[p]]
                        if cov:
                            occ_var = model.NewBoolVar(f"occ_m{m_id}_d{d}_p{p}_r{r['id']}")
                            model.Add(occ_var == sum(cov))
                            occ_map_room[(m_id, d, p, r["id"])] = occ_var
                            active_terms.append(occ_var)
                    if active_terms:
                        model.Add(sum(active_terms) <= 1)
                        active_map_day_period[(m_id, d, p)] = sum(active_terms)
                    else:
                        active_map_day_period[(m_id, d, p)] = 0

            required_blocks = int(subj["weekly_hours"]) // block_size
            model.Add(sum(all_block_vars) == required_blocks)

    mappings_by_class: Dict[int, List[HydratedMapping]] = {}
    mappings_by_teacher: Dict[int, List[HydratedMapping]] = {}
    mappings_by_room: Dict[int, List[HydratedMapping]] = {r["id"]: [] for r in rooms}

    for m in mappings:
        mappings_by_class.setdefault(m.class_section_id, []).append(m)
        mappings_by_teacher.setdefault(m.teacher_id, []).append(m)
        for r in eligible_rooms[m.id]:
            mappings_by_room[r["id"]].append(m)

    # Hard 1: Class No-Overlap
    for cid, c_maps in mappings_by_class.items():
        for d in range(num_days):
            for p in teaching_periods:
                model.Add(sum(active_map_day_period[(m.id, d, p)] for m in c_maps) <= 1)

    # Hard 2: Teacher No-Overlap + Daily & Weekly Limits
    teacher_active: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
    for tid, t_maps in mappings_by_teacher.items():
        teacher_obj = t_maps[0].teacher
        week_terms: List[cp_model.IntVar] = []
        for d in range(num_days):
            day_terms: List[cp_model.IntVar] = []
            for p in teaching_periods:
                t_act = model.NewBoolVar(f"tact_t{tid}_d{d}_p{p}")
                model.Add(t_act == sum(active_map_day_period[(m.id, d, p)] for m in t_maps))
                teacher_active[(tid, d, p)] = t_act
                day_terms.append(t_act)
                week_terms.append(t_act)
            model.Add(sum(day_terms) <= int(teacher_obj["max_hours_per_day"]))
        model.Add(sum(week_terms) <= int(teacher_obj["max_hours_per_week"]))

    # Hard 3: Room/Lab No-Overlap
    for rid, r_maps in mappings_by_room.items():
        if not r_maps:
            continue
        for d in range(num_days):
            for p in teaching_periods:
                terms = [
                    occ_map_room[(m.id, d, p, rid)]
                    for m in r_maps
                    if (m.id, d, p, rid) in occ_map_room
                ]
                if len(terms) > 1:
                    model.Add(sum(terms) <= 1)

    # Soft Constraints
    penalty_terms = []
    consecutive_penalty_vars: List[cp_model.IntVar] = []
    for tid in mappings_by_teacher.keys():
        for d in range(num_days):
            for seg in segments:
                p_list = seg.period_indices
                for i in range(len(p_list) - 2):
                    p1, p2, p3 = p_list[i], p_list[i + 1], p_list[i + 2]
                    streak = model.NewBoolVar(f"streak3_t{tid}_d{d}_p{p1}")
                    model.Add(
                        streak >= teacher_active[(tid, d, p1)] + teacher_active[(tid, d, p2)] + teacher_active[(tid, d, p3)] - 2
                    )
                    consecutive_penalty_vars.append(streak)
                    penalty_terms.append(15 * streak)

    theory_repeat_vars: List[cp_model.IntVar] = []
    lab_repeat_vars: List[cp_model.IntVar] = []
    for m in mappings:
        subj = m.subject
        if subj["subject_type"] == "Theory":
            target_max_per_day = max(1, math.ceil(int(subj["weekly_hours"]) / num_days))
            for d in range(num_days):
                day_sum = sum(active_map_day_period[(m.id, d, p)] for p in teaching_periods)
                rep1 = model.NewIntVar(0, len(teaching_periods), f"rep1_m{m.id}_d{d}")
                model.Add(rep1 >= day_sum - 1)
                theory_repeat_vars.append(rep1)
                penalty_terms.append(30 * rep1)
                if target_max_per_day > 1:
                    rep_over = model.NewIntVar(0, len(teaching_periods), f"rep_over_m{m.id}_d{d}")
                    model.Add(rep_over >= day_sum - target_max_per_day)
                    penalty_terms.append(50 * rep_over)
        else:
            for d in range(num_days):
                day_blocks = lab_blocks_per_day[(m.id, d)]
                if day_blocks:
                    rep_lab = model.NewIntVar(0, len(day_blocks), f"replab_m{m.id}_d{d}")
                    model.Add(rep_lab >= sum(day_blocks) - 1)
                    lab_repeat_vars.append(rep_lab)
                    penalty_terms.append(40 * rep_lab)

    for cid, c_maps in mappings_by_class.items():
        total_c_hours = sum(int(m.subject["weekly_hours"]) for m in c_maps)
        ideal_max = math.ceil(total_c_hours / num_days)
        for d in range(num_days):
            c_day_load = sum(active_map_day_period[(m.id, d, p)] for m in c_maps for p in teaching_periods)
            excess = model.NewIntVar(0, len(teaching_periods), f"c_imb_c{cid}_d{d}")
            model.Add(excess >= c_day_load - ideal_max)
            penalty_terms.append(3 * excess)

    if penalty_terms:
        model.Minimize(sum(penalty_terms))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = time_limit_seconds
    solver.parameters.num_search_workers = min(4, max(1, os.cpu_count() or 1))

    status = solver.Solve(model)
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        hints = _diagnose_infeasibility(mappings, rooms, working_days, teaching_periods, segments)
        raise SchedulingInfeasibleError(
            "Unable to generate a conflict-free timetable with the current constraints.",
            hints,
        )

    status_label = "optimal" if status == cp_model.OPTIMAL else "feasible"
    streak_count = sum(int(solver.Value(v)) for v in consecutive_penalty_vars)
    theory_repeat_count = sum(int(solver.Value(v)) for v in theory_repeat_vars)
    lab_repeat_count = sum(int(solver.Value(v)) for v in lab_repeat_vars)
    obj_val = float(solver.ObjectiveValue()) if penalty_terms else 0.0

    # Build entry documents first before updating active run state
    mapping_by_id = {m.id: m for m in mappings}
    pending_entries: List[dict] = []

    for (m_id, d, p, r_id), var in theory_vars.items():
        if solver.Value(var) == 1:
            m = mapping_by_id[m_id]
            pending_entries.append({
                "class_section_id": m.class_section_id,
                "subject_id": m.subject_id,
                "teacher_id": m.teacher_id,
                "room_id": r_id,
                "course_mapping_id": m.id,
                "day": working_days[d],
                "day_index": d,
                "period_index": p,
                "is_lab_session": False,
                "lab_block_id": None,
            })

    for (m_id, d, st, r_id), bvar in lab_block_vars.items():
        if solver.Value(bvar) == 1:
            m = mapping_by_id[m_id]
            block_uid = uuid.uuid4().hex[:12]
            for p in st:
                pending_entries.append({
                    "class_section_id": m.class_section_id,
                    "subject_id": m.subject_id,
                    "teacher_id": m.teacher_id,
                    "room_id": r_id,
                    "course_mapping_id": m.id,
                    "day": working_days[d],
                    "day_index": d,
                    "period_index": p,
                    "is_lab_session": True,
                    "lab_block_id": block_uid,
                })

    run_id = get_next_sequence(db, "timetable_runs")
    if pending_entries:
        first_entry_id = get_next_sequence_batch(db, "schedule_entries", len(pending_entries))
        for offset, doc in enumerate(pending_entries):
            doc["id"] = first_entry_id + offset
            doc["timetable_run_id"] = run_id
        db["schedule_entries"].insert_many(pending_entries)

    # Deactivate previous runs and insert the completed run metadata
    db["timetable_runs"].update_many({"is_active": True}, {"$set": {"is_active": False}})
    run_doc = {
        "id": run_id,
        "name": run_name,
        "status": status_label,
        "solve_time_ms": elapsed_ms,
        "objective_score": obj_val,
        "is_active": True,
        "created_at": utcnow(),
        "diagnostics": {
            "teacher_3plus_consecutive_occurrences": streak_count,
            "same_day_theory_repeats": theory_repeat_count,
            "same_day_lab_repeats": lab_repeat_count,
            "total_mappings": len(mappings),
            "working_days": working_days,
            "teaching_periods_per_day": len(teaching_periods),
        },
    }
    db["timetable_runs"].insert_one(run_doc)

    return SolverResult(
        run=clean_doc(run_doc),
        entries_count=len(pending_entries),
        quality_metrics=run_doc["diagnostics"],
    )
