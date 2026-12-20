"""Export services for CSV, Excel (.xlsx), and PDF timetables (dict-based for MongoDB)."""

import csv
import io
from typing import Dict, List, Optional, Tuple


def _filter_entries(
    entries: List[dict],
    view_type: str,
    entity_id: Optional[int],
) -> Tuple[List[dict], str]:
    """Filter schedule entry dicts according to view mode and return (filtered, title_suffix)."""
    if view_type == "class" and entity_id is not None:
        filtered = [e for e in entries if e["class_section_id"] == entity_id]
        label = filtered[0]["class_name"] if filtered else f"Class #{entity_id}"
        return filtered, f"Class Timetable — {label}"
    if view_type == "teacher" and entity_id is not None:
        filtered = [e for e in entries if e["teacher_id"] == entity_id]
        label = filtered[0]["teacher_name"] if filtered else f"Teacher #{entity_id}"
        return filtered, f"Teacher Timetable — {label}"
    if view_type == "room" and entity_id is not None:
        filtered = [e for e in entries if e["room_id"] == entity_id]
        label = filtered[0]["room_name"] if filtered else f"Room #{entity_id}"
        return filtered, f"Room/Lab Timetable — {label}"
    return entries, "Master Timetable (All Schedules)"


def _format_cell_text(slot_entries: List[dict], view_type: str) -> str:
    if not slot_entries:
        return "—"
    lines = []
    for e in slot_entries:
        tag = " [LAB]" if e.get("is_lab_session") else ""
        if view_type == "class":
            lines.append(f"{e['subject_code']}: {e['subject_name']}{tag}\n{e['teacher_name']} | {e['room_name']}")
        elif view_type == "teacher":
            lines.append(f"{e['subject_code']}: {e['subject_name']}{tag}\n{e['class_name']} | {e['room_name']}")
        elif view_type == "room":
            lines.append(f"{e['subject_code']}: {e['subject_name']}{tag}\n{e['class_name']} | {e['teacher_name']}")
        else:
            lines.append(f"[{e['class_name']}] {e['subject_code']} ({e['teacher_name']} @ {e['room_name']})")
    return "\n".join(lines)


def generate_csv_bytes(
    run: dict,
    time_config: dict,
    entries: List[dict],
    view_type: str = "all",
    entity_id: Optional[int] = None,
) -> bytes:
    """Export schedule entries as a clean UTF-8 CSV (with BOM for Excel compatibility)."""
    filtered, _ = _filter_entries(entries, view_type, entity_id)
    slot_map = {s["index"]: s for s in sorted(time_config["period_slots"], key=lambda x: x["index"])}

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Timetable Run",
        "Day",
        "Period",
        "Time",
        "Class/Section",
        "Subject Code",
        "Subject Name",
        "Type",
        "Teacher",
        "Room/Lab",
    ])

    ordered = sorted(filtered, key=lambda e: (e["day_index"], e["period_index"], e["class_name"]))
    for e in ordered:
        slot = slot_map.get(e["period_index"], {})
        time_str = f"{slot.get('start_time', '')} - {slot.get('end_time', '')}"
        writer.writerow([
            run["name"],
            e["day"],
            slot.get("label", f"P{e['period_index']}"),
            time_str,
            e["class_name"],
            e["subject_code"],
            e["subject_name"],
            e["subject_type"],
            e["teacher_name"],
            e["room_name"],
        ])

    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def generate_excel_bytes(
    run: dict,
    time_config: dict,
    entries: List[dict],
    view_type: str = "class",
    entity_id: Optional[int] = None,
) -> bytes:
    """Export a formatted grid timetable as an Excel (.xlsx) workbook."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    filtered, title = _filter_entries(entries, view_type, entity_id)
    ordered_slots = sorted(time_config["period_slots"], key=lambda x: x["index"])
    working_days = list(time_config["working_days"])

    wb = Workbook()
    ws = wb.active
    ws.title = "Timetable"

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(ordered_slots) + 1)
    title_cell = ws.cell(row=1, column=1, value=f"{time_config['institution_name']} — {title}")
    title_cell.font = Font(name="Calibri", size=14, bold=True, color="1E293B")
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    break_fill = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    day_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    thin_border = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    day_header = ws.cell(row=3, column=1, value="Day / Time")
    day_header.font = Font(bold=True, color="FFFFFF")
    day_header.fill = header_fill
    day_header.alignment = Alignment(horizontal="center", vertical="center")
    day_header.border = thin_border
    ws.column_dimensions["A"].width = 16

    for col_idx, slot in enumerate(ordered_slots, start=2):
        col_letter = ws.cell(row=3, column=col_idx).column_letter
        ws.column_dimensions[col_letter].width = 24 if not slot.get("is_break") else 14
        label = slot.get("break_name") or slot["label"] if slot.get("is_break") else slot["label"]
        header_text = f"{label}\n{slot['start_time']} - {slot['end_time']}"
        cell = ws.cell(row=3, column=col_idx, value=header_text)
        cell.font = Font(bold=True, color="92400E" if slot.get("is_break") else "FFFFFF", size=10)
        cell.fill = break_fill if slot.get("is_break") else header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = thin_border
    ws.row_dimensions[3].height = 34

    lookup: Dict[Tuple[str, int], List[dict]] = {}
    for e in filtered:
        lookup.setdefault((e["day"], e["period_index"]), []).append(e)

    for row_offset, day in enumerate(working_days):
        r_idx = 4 + row_offset
        ws.row_dimensions[r_idx].height = 48
        d_cell = ws.cell(row=r_idx, column=1, value=day)
        d_cell.font = Font(bold=True, color="0F172A", size=11)
        d_cell.fill = day_fill
        d_cell.alignment = Alignment(horizontal="center", vertical="center")
        d_cell.border = thin_border

        for col_idx, slot in enumerate(ordered_slots, start=2):
            cell = ws.cell(row=r_idx, column=col_idx)
            cell.border = thin_border
            if slot.get("is_break"):
                cell.value = slot.get("break_name") or "Break"
                cell.fill = break_fill
                cell.font = Font(italic=True, color="92400E", size=9)
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                slot_entries = lookup.get((day, slot["index"]), [])
                cell.value = _format_cell_text(slot_entries, view_type)
                cell.font = Font(size=9, color="1E293B")
                cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def generate_pdf_bytes(
    run: dict,
    time_config: dict,
    entries: List[dict],
    view_type: str = "class",
    entity_id: Optional[int] = None,
) -> bytes:
    """Export a clean landscape A4 PDF timetable grid using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    filtered, title = _filter_entries(entries, view_type, entity_id)
    ordered_slots = sorted(time_config["period_slots"], key=lambda x: x["index"])
    working_days = list(time_config["working_days"])

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TTTitle",
        parent=styles["Heading1"],
        fontSize=14,
        leading=18,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "TTSubtitle",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    header_cell_style = ParagraphStyle(
        "TTHeaderCell",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        alignment=1,
        textColor=colors.white,
    )
    break_header_style = ParagraphStyle(
        "TTBreakHeader",
        parent=styles["Normal"],
        fontSize=8,
        leading=10,
        alignment=1,
        textColor=colors.HexColor("#92400E"),
    )
    cell_style = ParagraphStyle(
        "TTCell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
        alignment=1,
        textColor=colors.HexColor("#1E293B"),
    )

    elements = [
        Paragraph(f"{time_config['institution_name']}", title_style),
        Paragraph(f"{title}  •  Run: {run['name']} ({run['status'].upper()})", subtitle_style),
    ]

    lookup: Dict[Tuple[str, int], List[dict]] = {}
    for e in filtered:
        lookup.setdefault((e["day"], e["period_index"]), []).append(e)

    table_data: List[List[Paragraph]] = []
    header_row = [Paragraph("<b>Day</b>", header_cell_style)]
    for slot in ordered_slots:
        if slot.get("is_break"):
            lbl = slot.get("break_name") or "Break"
            header_row.append(
                Paragraph(f"<b>{lbl}</b><br/>{slot['start_time']}-{slot['end_time']}", break_header_style)
            )
        else:
            header_row.append(
                Paragraph(f"<b>{slot['label']}</b><br/>{slot['start_time']}-{slot['end_time']}", header_cell_style)
            )
    table_data.append(header_row)

    for day in working_days:
        row = [Paragraph(f"<b>{day}</b>", cell_style)]
        for slot in ordered_slots:
            if slot.get("is_break"):
                lbl = slot.get("break_name") or "Break"
                row.append(Paragraph(f"<i>{lbl}</i>", break_header_style))
            else:
                slot_entries = lookup.get((day, slot["index"]), [])
                raw_text = _format_cell_text(slot_entries, view_type)
                html_text = raw_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
                row.append(Paragraph(html_text, cell_style))
        table_data.append(row)

    avail_width = landscape(A4)[0] - 24 * mm
    day_col_w = 22 * mm
    break_cols = sum(1 for s in ordered_slots if s.get("is_break"))
    teach_cols = max(1, len(ordered_slots) - break_cols)
    break_col_w = 18 * mm
    teach_col_w = (avail_width - day_col_w - break_cols * break_col_w) / teach_cols

    col_widths = [day_col_w] + [break_col_w if s.get("is_break") else teach_col_w for s in ordered_slots]

    table = Table(table_data, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#F1F5F9")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]
    for col_idx, slot in enumerate(ordered_slots, start=1):
        if slot.get("is_break"):
            style_cmds.append(("BACKGROUND", (col_idx, 0), (col_idx, -1), colors.HexColor("#FEF3C7")))

    table.setStyle(TableStyle(style_cmds))
    elements.append(table)
    elements.append(Spacer(1, 6 * mm))

    doc.build(elements)
    return buf.getvalue()
