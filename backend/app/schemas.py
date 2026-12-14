"""Pydantic schemas for request validation and API responses."""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


# ── Time Configuration ──────────────────────────────────────────────────────────

class PeriodSlot(BaseModel):
    index: int = Field(..., ge=1, description="1-based slot order within the day")
    label: str = Field(..., min_length=1, max_length=30)
    start_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    end_time: str = Field(..., pattern=r"^\d{2}:\d{2}$")
    is_break: bool = False
    break_name: Optional[str] = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def check_times(self):
        if self.start_time >= self.end_time:
            raise ValueError(f"Slot {self.label}: start_time must be earlier than end_time.")
        if self.is_break and not self.break_name:
            self.break_name = "Break"
        return self


class TimeConfigBase(BaseModel):
    institution_name: str = Field(default="Apex Institute of Technology", min_length=2, max_length=150)
    working_days: List[str] = Field(..., min_length=1, max_length=7)
    periods_per_day: int = Field(..., ge=1, le=12)
    period_slots: List[PeriodSlot] = Field(..., min_length=1)

    @model_validator(mode="after")
    def validate_slots(self):
        teaching_slots = [s for s in self.period_slots if not s.is_break]
        if len(teaching_slots) != self.periods_per_day:
            raise ValueError(
                f"periods_per_day ({self.periods_per_day}) must match the number of non-break teaching slots ({len(teaching_slots)})."
            )
        indices = [s.index for s in self.period_slots]
        if len(indices) != len(set(indices)):
            raise ValueError("Period slot indices must be unique.")
        return self


class TimeConfigOut(TimeConfigBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    updated_at: Optional[datetime] = None


# ── Department ──────────────────────────────────────────────────────────────────

class DepartmentBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    code: str = Field(..., min_length=1, max_length=20)


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentOut(DepartmentBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ── Room / Lab ──────────────────────────────────────────────────────────────────

class RoomBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    room_type: Literal["Classroom", "Lab"] = "Classroom"
    capacity: int = Field(..., ge=5, le=500)
    department_id: Optional[int] = None


class RoomCreate(RoomBase):
    pass


class RoomOut(RoomBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ── Class / Section ─────────────────────────────────────────────────────────────

class ClassSectionBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    department_id: int
    year_or_semester: str = Field(default="2nd Year", min_length=1, max_length=40)
    section: str = Field(default="A", min_length=1, max_length=20)
    student_count: int = Field(default=60, ge=1, le=500)


class ClassSectionCreate(ClassSectionBase):
    pass


class ClassSectionOut(ClassSectionBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ── Subject ─────────────────────────────────────────────────────────────────────

class SubjectBase(BaseModel):
    code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=150)
    subject_type: Literal["Theory", "Lab"] = "Theory"
    weekly_hours: int = Field(..., ge=1, le=20)
    lab_block_size: int = Field(default=1, ge=1, le=4)
    department_id: Optional[int] = None
    color_index: int = Field(default=0, ge=0, le=20)

    @model_validator(mode="after")
    def validate_lab_hours(self):
        if self.subject_type == "Theory":
            self.lab_block_size = 1
        else:
            if self.lab_block_size < 2 and self.weekly_hours >= 2:
                self.lab_block_size = 2
            if self.weekly_hours % self.lab_block_size != 0:
                raise ValueError(
                    f"Lab weekly_hours ({self.weekly_hours}) must be divisible by lab_block_size ({self.lab_block_size})."
                )
        return self


class SubjectCreate(SubjectBase):
    pass


class SubjectOut(SubjectBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


# ── Teacher ─────────────────────────────────────────────────────────────────────

class TeacherBase(BaseModel):
    employee_code: str = Field(..., min_length=2, max_length=30)
    name: str = Field(..., min_length=2, max_length=120)
    email: Optional[str] = Field(default=None, max_length=150)
    department_id: Optional[int] = None
    max_hours_per_day: int = Field(default=4, ge=1, le=12)
    max_hours_per_week: int = Field(default=18, ge=1, le=60)
    subject_ids: List[int] = Field(default_factory=list)


class TeacherCreate(TeacherBase):
    pass


class TeacherOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    employee_code: str
    name: str
    email: Optional[str] = None
    department_id: Optional[int] = None
    max_hours_per_day: int
    max_hours_per_week: int
    subject_ids: List[int] = Field(default_factory=list)


# ── Course Mapping ──────────────────────────────────────────────────────────────

class CourseMappingBase(BaseModel):
    class_section_id: int
    subject_id: int
    teacher_id: int
    preferred_room_id: Optional[int] = None


class CourseMappingCreate(CourseMappingBase):
    pass


class CourseMappingOut(CourseMappingBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    class_name: Optional[str] = None
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    subject_type: Optional[str] = None
    weekly_hours: Optional[int] = None
    teacher_name: Optional[str] = None
    preferred_room_name: Optional[str] = None


# ── Timetable Generation & Schedule Output ──────────────────────────────────────

class GenerateRequest(BaseModel):
    name: str = Field(default="Master Timetable", min_length=2, max_length=120)
    time_limit_seconds: float = Field(default=15.0, ge=1.0, le=120.0)


class ScheduleEntryOut(BaseModel):
    id: int
    timetable_run_id: int
    class_section_id: int
    class_name: str
    subject_id: int
    subject_code: str
    subject_name: str
    subject_type: str
    color_index: int
    teacher_id: int
    teacher_name: str
    room_id: int
    room_name: str
    room_type: str
    day: str
    day_index: int
    period_index: int
    is_lab_session: bool
    lab_block_id: Optional[str] = None


class TimetableRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    status: str
    solve_time_ms: float
    objective_score: Optional[float] = None
    diagnostics: Optional[dict] = None
    is_active: bool
    created_at: datetime
    entry_count: int = 0


class TimetableResponse(BaseModel):
    run: Optional[TimetableRunSummary] = None
    time_config: Optional[TimeConfigOut] = None
    entries: List[ScheduleEntryOut] = Field(default_factory=list)


# ── Substitutions ───────────────────────────────────────────────────────────────

class TeacherAbsenceCreate(BaseModel):
    teacher_id: int
    day: str = Field(..., min_length=2, max_length=20)
    date_label: Optional[str] = Field(default=None, max_length=30)
    reason: Optional[str] = Field(default=None, max_length=300)


class FreeTeacherCandidate(BaseModel):
    teacher_id: int
    name: str
    employee_code: str
    qualified_for_subject: bool
    daily_load_on_day: int
    max_hours_per_day: int
    weekly_load: int
    max_hours_per_week: int
    within_daily_limit: bool


class AffectedSlotOut(BaseModel):
    schedule_entry_id: int
    day: str
    period_index: int
    period_label: str
    start_time: str
    end_time: str
    class_section_id: int
    class_name: str
    subject_id: int
    subject_code: str
    subject_name: str
    subject_type: str
    room_name: str
    assigned_substitute_id: Optional[int] = None
    assigned_substitute_name: Optional[str] = None
    available_teachers: List[FreeTeacherCandidate] = Field(default_factory=list)


class AssignSubstituteRequest(BaseModel):
    absence_id: int
    schedule_entry_id: int
    substitute_teacher_id: int


class TeacherAbsenceOut(BaseModel):
    id: int
    teacher_id: int
    teacher_name: str
    day: str
    date_label: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime
    affected_slots: List[AffectedSlotOut] = Field(default_factory=list)


# ── Dashboard Summary ───────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    departments_count: int
    classes_count: int
    subjects_count: int
    teachers_count: int
    rooms_count: int
    labs_count: int
    mappings_count: int
    total_mapped_hours: int
    active_run: Optional[TimetableRunSummary] = None
    teacher_workloads: List[dict] = Field(default_factory=list)
    class_loads: List[dict] = Field(default_factory=list)
