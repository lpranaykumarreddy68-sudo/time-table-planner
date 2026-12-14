# Time Table Planner — Automated College Timetable Scheduling System

A full-stack academic timetable scheduling system powered by **React (Vite + Tailwind CSS)**, **FastAPI**, **SQLAlchemy**, and **Google OR-Tools (CP-SAT Solver)**.

## Key Features
- **Zero-Conflict Mathematical Guarantee (CP-SAT):** Eliminates teacher overlaps, class simultaneous bookings, and classroom/lab double-bookings.
- **Contiguous Lab Scheduling:** Automatically schedules multi-hour lab sessions consecutively without crossing breaks or lunch slots.
- **Soft Constraint Optimization:** Minimizes >2 consecutive teaching periods per faculty member and evenly spreads subjects across the week.
- **Human-Readable Feasibility Diagnostics:** Clearly explains why a timetable is impossible (e.g., teacher weekly overload, insufficient room capacity, or lab block mismatch).
- **Multi-Perspective Schedule Viewer & Exports:** View by **Class/Section**, **Teacher**, or **Room/Lab**, and export to **PDF**, **Excel (.xlsx)**, **CSV**, or **Print**.
- **Teacher Substitution Finder:** Mark a teacher absent on a day and automatically view available free teachers per period ranked by subject qualification and workload.

## Quick Start

### 1. Backend (FastAPI + OR-Tools)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Seed sample college data and test-generate a timetable
python -m app.seed --generate

# Start FastAPI server
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite + Tailwind CSS)
In a separate terminal:
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.
