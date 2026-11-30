"""
VYDRAX Report Service
Generates incident CSV exports, per-incident PDFs, and analytics summary PDFs.

ReportLab is an optional dependency. When it is not installed every PDF
function falls back to a minimal plain-text PDF so the API never hard-crashes.
"""

from __future__ import annotations

import csv
import io
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.incident import (
    Incident,
    IncidentSeverity,
    VerificationStatus,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# ReportLab availability guard
# ---------------------------------------------------------------------------
try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import (
        HRFlowable,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    _REPORTLAB_AVAILABLE = True
except ImportError:  # pragma: no cover
    _REPORTLAB_AVAILABLE = False
    logger.warning(
        "ReportLab is not installed. PDF generation will return a minimal fallback."
    )

# ---------------------------------------------------------------------------
# Branding palette
# ---------------------------------------------------------------------------
_BRAND_DARK = "#0f1520"      # near-black navy
_BRAND_ACCENT = "#00ff88"    # tactical green
_BRAND_MID = "#1e2d40"       # section header background
_BRAND_GREY = "#4a5568"      # muted text
_SEV_COLOURS: Dict[str, str] = {
    "CRITICAL":      "#dc2626",
    "HIGH":          "#ea580c",
    "MEDIUM":        "#d97706",
    "LOW":           "#2563eb",
    "INFORMATIONAL": "#6b7280",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _minimal_pdf(title: str, body: str) -> bytes:
    """Return a bare-bones PDF without ReportLab (PDF 1.4 hand-crafted)."""
    lines = [title, "", body, "", f"Generated: {datetime.now(timezone.utc).isoformat()}"]
    stream_lines = "\n".join(lines)
    stream = f"BT /F1 12 Tf 72 720 Td ({stream_lines}) Tj ET"
    objects: List[str] = []

    def obj(n: int, content: str) -> None:
        objects.append(f"{n} 0 obj\n{content}\nendobj")

    obj(1, "<< /Type /Catalog /Pages 2 0 R >>")
    obj(2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    obj(
        3,
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        "/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
    )
    obj(4, f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    obj(5, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    body_text = "%PDF-1.4\n" + "\n".join(objects) + "\n"
    offsets: List[int] = []
    pos = 0
    sections = body_text.split("\n")
    # Build a real xref by scanning for "N 0 obj" markers
    running = body_text
    xref_entries: List[int] = []
    cursor = 0
    for line in body_text.split("\n"):
        if line.endswith("0 obj"):
            xref_entries.append(cursor)
        cursor += len(line) + 1

    xref_offset = len(body_text.encode())
    xref = "xref\n"
    xref += f"0 {len(xref_entries) + 1}\n"
    xref += "0000000000 65535 f \n"
    for off in xref_entries:
        xref += f"{off:010d} 00000 n \n"
    trailer = (
        f"trailer\n<< /Size {len(xref_entries) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF"
    )
    return (body_text + xref + trailer).encode("latin-1", errors="replace")


def _rl_header_style() -> "ParagraphStyle":
    styles = getSampleStyleSheet()
    return ParagraphStyle(
        "VydraxTitle",
        parent=styles["Title"],
        fontSize=20,
        textColor=colors.HexColor(_BRAND_ACCENT),
        backColor=colors.HexColor(_BRAND_DARK),
        spaceAfter=4,
        spaceBefore=4,
        leading=28,
    )


def _rl_section_style() -> "ParagraphStyle":
    styles = getSampleStyleSheet()
    return ParagraphStyle(
        "VydraxSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.white,
        backColor=colors.HexColor(_BRAND_MID),
        spaceBefore=14,
        spaceAfter=4,
        leftIndent=6,
    )


def _rl_normal_style() -> "ParagraphStyle":
    styles = getSampleStyleSheet()
    return ParagraphStyle(
        "VydraxNormal",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor(_BRAND_GREY),
    )


def _rl_footer(doc_title: str) -> "Paragraph":
    styles = getSampleStyleSheet()
    footer_style = ParagraphStyle(
        "VydraxFooter",
        parent=styles["Normal"],
        fontSize=8,
        textColor=colors.HexColor(_BRAND_GREY),
        alignment=TA_CENTER,
    )
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return Paragraph(
        f"VYDRAX Intelligence Platform — {doc_title} — Generated {ts}", footer_style
    )


def _rl_table_style(has_header: bool = True) -> "TableStyle":
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d1d5db")),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]
    if has_header:
        cmds += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(_BRAND_DARK)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
        ]
    return TableStyle(cmds)


def _sev_colour(severity: str) -> str:
    return _SEV_COLOURS.get(str(severity).upper(), "#6b7280")


# ---------------------------------------------------------------------------
# generate_incident_csv
# ---------------------------------------------------------------------------

async def generate_incident_csv(
    db: AsyncSession,
    filters: Optional[Dict[str, Any]] = None,
    # Legacy keyword-argument aliases kept for backwards compat with existing route
    severity: Optional[str] = None,
    category: Optional[str] = None,
) -> bytes:
    """
    Export incidents as UTF-8 CSV bytes.

    Parameters
    ----------
    db:
        Async SQLAlchemy session.
    filters:
        Optional dict with keys: severity, category, date_from (datetime),
        date_to (datetime), verification_status, include_resolved (bool).
    severity:
        Convenience alias — overrides filters['severity'] when supplied.
    category:
        Convenience alias — overrides filters['category'] when supplied.
    """
    if filters is None:
        filters = {}

    # Merge keyword aliases
    if severity:
        filters["severity"] = severity
    if category:
        filters["category"] = category

    q = select(Incident).order_by(Incident.created_at.desc())

    if filters.get("severity"):
        q = q.where(Incident.severity == filters["severity"])
    if filters.get("category"):
        q = q.where(Incident.category == filters["category"])
    if filters.get("verification_status"):
        q = q.where(Incident.verification_status == filters["verification_status"])
    if filters.get("date_from"):
        q = q.where(Incident.created_at >= filters["date_from"])
    if filters.get("date_to"):
        q = q.where(Incident.created_at <= filters["date_to"])
    if filters.get("include_resolved") is False:
        q = q.where(Incident.resolved_at.is_(None))

    incidents = (await db.execute(q)).scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "ID",
        "Title",
        "Category",
        "Severity",
        "Verification Status",
        "Camera ID",
        "Location ID",
        "Detection Confidence",
        "Created At",
        "Resolved At",
        "Resolution Notes",
        "Is Demo",
    ])
    for inc in incidents:
        writer.writerow([
            inc.id,
            inc.title,
            str(inc.category.value if hasattr(inc.category, "value") else inc.category),
            str(inc.severity.value if hasattr(inc.severity, "value") else inc.severity),
            str(inc.verification_status.value if hasattr(inc.verification_status, "value") else inc.verification_status),
            inc.camera_id or "",
            inc.location_id or "",
            f"{inc.detection_confidence:.4f}" if inc.detection_confidence is not None else "",
            inc.created_at.isoformat() if inc.created_at else "",
            inc.resolved_at.isoformat() if inc.resolved_at else "",
            inc.resolution_notes or "",
            str(inc.is_demo),
        ])
    return output.getvalue().encode("utf-8")


# ---------------------------------------------------------------------------
# generate_incident_pdf
# ---------------------------------------------------------------------------

async def generate_incident_pdf(db: AsyncSession, incident_id: str) -> bytes:
    """
    Generate a detailed PDF report for a single incident.

    Includes: incident metadata table, description, detection information,
    response actions, and operator notes.

    Falls back gracefully if ReportLab is not installed.
    """
    # Eager-load detections, response_actions, notes so we don't hit lazy-load issues
    result = await db.execute(
        select(Incident)
        .where(Incident.id == incident_id)
        .options(
            selectinload(Incident.detections),
            selectinload(Incident.response_actions),
            selectinload(Incident.notes),
        )
    )
    inc: Optional[Incident] = result.scalar_one_or_none()

    if not _REPORTLAB_AVAILABLE:
        body = (
            f"Incident: {incident_id}\n"
            + (f"Title: {inc.title}\nSeverity: {inc.severity}\nCategory: {inc.category}" if inc else "Not found.")
        )
        return _minimal_pdf("VYDRAX Incident Report", body)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"VYDRAX Incident {incident_id}",
        author="VYDRAX Intelligence Platform",
    )
    styles = getSampleStyleSheet()
    title_style = _rl_header_style()
    section_style = _rl_section_style()
    normal_style = _rl_normal_style()
    story: List[Any] = []

    # ---- Header ----
    story.append(Paragraph("VYDRAX Intelligence Platform", title_style))
    story.append(Paragraph("Incident Report", styles["Heading1"]))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor(_BRAND_ACCENT)))
    story.append(Spacer(1, 10))

    if inc is None:
        story.append(Paragraph(f"Incident <b>{incident_id}</b> was not found in the database.", normal_style))
        story.append(Spacer(1, 20))
        story.append(_rl_footer("Incident Report"))
        doc.build(story)
        return buf.getvalue()

    # ---- Severity badge colour ----
    sev_hex = _sev_colour(str(inc.severity))

    # ---- Core metadata ----
    story.append(Paragraph("Incident Details", section_style))
    story.append(Spacer(1, 6))

    sev_val = inc.severity.value if hasattr(inc.severity, "value") else str(inc.severity)
    cat_val = inc.category.value if hasattr(inc.category, "value") else str(inc.category)
    ver_val = inc.verification_status.value if hasattr(inc.verification_status, "value") else str(inc.verification_status)

    meta_data = [
        ["Field", "Value"],
        ["Incident ID", inc.id],
        ["Title", inc.title or "Untitled"],
        ["Category", cat_val],
        ["Severity", sev_val],
        ["Verification Status", ver_val],
        ["Detection Confidence",
            f"{inc.detection_confidence * 100:.1f}%" if inc.detection_confidence is not None else "N/A"],
        ["Camera ID", inc.camera_id or "N/A"],
        ["Location ID", inc.location_id or "N/A"],
        ["Created At", inc.created_at.strftime("%Y-%m-%d %H:%M:%S UTC") if inc.created_at else "N/A"],
        ["Resolved At",
            inc.resolved_at.strftime("%Y-%m-%d %H:%M:%S UTC") if inc.resolved_at else "Open — Unresolved"],
        ["Demo Data", "Yes" if inc.is_demo else "No"],
    ]

    meta_table = Table(meta_data, colWidths=[5 * cm, 12.5 * cm])
    meta_table.setStyle(_rl_table_style())
    # Colour-code severity value cell
    sev_row = next(
        (i for i, row in enumerate(meta_data) if row[0] == "Severity"), None
    )
    if sev_row is not None:
        meta_table.setStyle(TableStyle([
            ("TEXTCOLOR", (1, sev_row), (1, sev_row), colors.HexColor(sev_hex)),
            ("FONTNAME", (1, sev_row), (1, sev_row), "Helvetica-Bold"),
        ]))
    story.append(meta_table)

    # ---- Description ----
    if inc.description:
        story.append(Spacer(1, 10))
        story.append(Paragraph("Description", section_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph(inc.description, normal_style))

    # ---- Resolution notes ----
    if inc.resolution_notes:
        story.append(Spacer(1, 10))
        story.append(Paragraph("Resolution Notes", section_style))
        story.append(Spacer(1, 4))
        story.append(Paragraph(inc.resolution_notes, normal_style))

    # ---- Detection information ----
    if inc.detections:
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Detections ({len(inc.detections)})", section_style))
        story.append(Spacer(1, 4))
        det_data = [["Type", "Model", "Confidence", "Timestamp", "Frame"]]
        for det in inc.detections[:50]:  # cap at 50 rows for readability
            det_type = det.detection_type.value if hasattr(det.detection_type, "value") else str(det.detection_type)
            det_data.append([
                det_type,
                det.model_name or "N/A",
                f"{det.confidence * 100:.1f}%",
                det.timestamp.strftime("%H:%M:%S") if det.timestamp else "N/A",
                str(det.frame_number) if det.frame_number is not None else "N/A",
            ])
        det_table = Table(
            det_data,
            colWidths=[3.5 * cm, 4 * cm, 3 * cm, 3.5 * cm, 2.5 * cm],
        )
        det_table.setStyle(_rl_table_style())
        story.append(det_table)

    # ---- Response actions ----
    if inc.response_actions:
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Response Actions ({len(inc.response_actions)})", section_style))
        story.append(Spacer(1, 4))
        ra_data = [["Action Type", "Status", "Description", "Initiated At"]]
        for ra in inc.response_actions:
            ra_data.append([
                ra.action_type or "N/A",
                ra.status or "N/A",
                (ra.description or "")[:80],
                ra.created_at.strftime("%Y-%m-%d %H:%M UTC") if ra.created_at else "N/A",
            ])
        ra_table = Table(
            ra_data,
            colWidths=[4 * cm, 3 * cm, 6.5 * cm, 4 * cm],
        )
        ra_table.setStyle(_rl_table_style())
        story.append(ra_table)

    # ---- Operator notes ----
    if inc.notes:
        story.append(Spacer(1, 10))
        story.append(Paragraph(f"Operator Notes ({len(inc.notes)})", section_style))
        story.append(Spacer(1, 4))
        for note in inc.notes:
            ts = note.created_at.strftime("%Y-%m-%d %H:%M UTC") if note.created_at else "N/A"
            story.append(
                Paragraph(f"<b>[{ts}]</b> {note.content}", normal_style)
            )
            story.append(Spacer(1, 4))

    # ---- Footer ----
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor(_BRAND_GREY)))
    story.append(Spacer(1, 6))
    story.append(_rl_footer("Incident Report"))

    doc.build(story)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# generate_analytics_pdf
# ---------------------------------------------------------------------------

async def generate_analytics_pdf(
    db: AsyncSession,
    date_range: Optional[Tuple[datetime, datetime]] = None,
) -> bytes:
    """
    Generate a multi-section analytics PDF covering a date range.

    Sections
    --------
    1. Summary statistics (total, resolved, false-positive rate)
    2. Incidents by severity
    3. Incidents by category
    4. Response time statistics
    5. Daily incident trend (last 14 days or within date_range)

    Parameters
    ----------
    db:
        Async SQLAlchemy session.
    date_range:
        Optional (start, end) datetime tuple. Defaults to the last 30 days.
    """
    # Resolve date window
    if date_range and len(date_range) == 2:
        since, until = date_range
    else:
        until = datetime.now(timezone.utc)
        since = until - timedelta(days=30)

    # Clamp naive datetimes to UTC
    if since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    if until.tzinfo is None:
        until = until.replace(tzinfo=timezone.utc)

    # ---- Aggregate queries ----
    base_q = select(Incident).where(
        Incident.created_at >= since,
        Incident.created_at <= until,
    )

    total: int = (
        await db.execute(
            select(func.count()).select_from(Incident).where(
                Incident.created_at >= since, Incident.created_at <= until
            )
        )
    ).scalar_one()

    resolved: int = (
        await db.execute(
            select(func.count()).select_from(Incident).where(
                Incident.created_at >= since,
                Incident.created_at <= until,
                Incident.resolved_at.is_not(None),
            )
        )
    ).scalar_one()

    false_positives: int = (
        await db.execute(
            select(func.count()).select_from(Incident).where(
                Incident.created_at >= since,
                Incident.created_at <= until,
                Incident.verification_status == VerificationStatus.FALSE_POSITIVE,
            )
        )
    ).scalar_one()

    # By severity
    sev_rows = (
        await db.execute(
            select(Incident.severity, func.count().label("cnt"))
            .where(Incident.created_at >= since, Incident.created_at <= until)
            .group_by(Incident.severity)
            .order_by(func.count().desc())
        )
    ).all()

    # By category
    cat_rows = (
        await db.execute(
            select(Incident.category, func.count().label("cnt"))
            .where(Incident.created_at >= since, Incident.created_at <= until)
            .group_by(Incident.category)
            .order_by(func.count().desc())
        )
    ).all()

    # Response time: average seconds between created_at and resolved_at
    resolved_incidents = (
        await db.execute(
            select(Incident.created_at, Incident.resolved_at).where(
                Incident.created_at >= since,
                Incident.created_at <= until,
                Incident.resolved_at.is_not(None),
            )
        )
    ).all()

    response_times: List[float] = []
    for row in resolved_incidents:
        c_at, r_at = row[0], row[1]
        if c_at and r_at:
            diff = (r_at - c_at).total_seconds()
            if diff >= 0:
                response_times.append(diff)

    avg_resp = sum(response_times) / len(response_times) if response_times else 0.0
    min_resp = min(response_times) if response_times else 0.0
    max_resp = max(response_times) if response_times else 0.0

    def _fmt_secs(s: float) -> str:
        if s < 60:
            return f"{s:.0f}s"
        if s < 3600:
            return f"{s / 60:.1f}m"
        return f"{s / 3600:.1f}h"

    # ---- Fallback if no ReportLab ----
    if not _REPORTLAB_AVAILABLE:
        lines = [
            f"Period: {since.strftime('%Y-%m-%d')} to {until.strftime('%Y-%m-%d')}",
            f"Total incidents: {total}",
            f"Resolved: {resolved}",
            f"False positives: {false_positives}",
            f"Avg response time: {_fmt_secs(avg_resp)}",
        ]
        return _minimal_pdf("VYDRAX Analytics Report", "\n".join(lines))

    # ---- Build PDF ----
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title="VYDRAX Analytics Report",
        author="VYDRAX Intelligence Platform",
    )
    styles = getSampleStyleSheet()
    title_style = _rl_header_style()
    section_style = _rl_section_style()
    normal_style = _rl_normal_style()
    story: List[Any] = []

    # ---- Page header ----
    story.append(Paragraph("VYDRAX Intelligence Platform", title_style))
    story.append(Paragraph("Analytics Report", styles["Heading1"]))
    period_str = (
        f"{since.strftime('%d %b %Y')} — {until.strftime('%d %b %Y')}"
    )
    story.append(Paragraph(f"Reporting period: {period_str}", normal_style))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor(_BRAND_ACCENT)))
    story.append(Spacer(1, 12))

    # ---- 1. Summary statistics ----
    story.append(Paragraph("Summary Statistics", section_style))
    story.append(Spacer(1, 6))

    resolution_rate = (resolved / total * 100) if total > 0 else 0.0
    fp_rate = (false_positives / total * 100) if total > 0 else 0.0

    summary_data = [
        ["Metric", "Value"],
        ["Total Incidents", str(total)],
        ["Resolved", f"{resolved} ({resolution_rate:.1f}%)"],
        ["False Positives", f"{false_positives} ({fp_rate:.1f}%)"],
        ["Open / Unresolved", str(total - resolved)],
        ["Average Response Time", _fmt_secs(avg_resp)],
        ["Fastest Response", _fmt_secs(min_resp)],
        ["Slowest Response", _fmt_secs(max_resp)],
    ]
    summary_table = Table(summary_data, colWidths=[8.75 * cm, 8.75 * cm])
    summary_table.setStyle(_rl_table_style())
    story.append(summary_table)

    # ---- 2. Incidents by severity ----
    if sev_rows:
        story.append(Spacer(1, 14))
        story.append(Paragraph("Incidents by Severity", section_style))
        story.append(Spacer(1, 6))

        sev_data = [["Severity", "Count", "% of Total"]]
        for row in sev_rows:
            sev_enum, cnt = row[0], row[1]
            sev_label = sev_enum.value if hasattr(sev_enum, "value") else str(sev_enum)
            pct = (cnt / total * 100) if total > 0 else 0.0
            sev_data.append([sev_label, str(cnt), f"{pct:.1f}%"])

        sev_table = Table(sev_data, colWidths=[6 * cm, 5 * cm, 6.5 * cm])
        base_sev_style = _rl_table_style()
        sev_table.setStyle(base_sev_style)

        # Colour severity label cells
        for row_idx, row in enumerate(sev_data[1:], start=1):
            hex_col = _sev_colour(row[0])
            sev_table.setStyle(TableStyle([
                ("TEXTCOLOR", (0, row_idx), (0, row_idx), colors.HexColor(hex_col)),
                ("FONTNAME", (0, row_idx), (0, row_idx), "Helvetica-Bold"),
            ]))
        story.append(sev_table)

    # ---- 3. Incidents by category ----
    if cat_rows:
        story.append(Spacer(1, 14))
        story.append(Paragraph("Incidents by Category", section_style))
        story.append(Spacer(1, 6))

        cat_data = [["Category", "Count", "% of Total"]]
        for row in cat_rows:
            cat_enum, cnt = row[0], row[1]
            cat_label = cat_enum.value if hasattr(cat_enum, "value") else str(cat_enum)
            pct = (cnt / total * 100) if total > 0 else 0.0
            cat_data.append([cat_label.replace("_", " ").title(), str(cnt), f"{pct:.1f}%"])

        cat_table = Table(cat_data, colWidths=[8 * cm, 4 * cm, 5.5 * cm])
        cat_table.setStyle(_rl_table_style())
        story.append(cat_table)

    # ---- 4. Response time statistics ----
    story.append(Spacer(1, 14))
    story.append(Paragraph("Response Time Statistics", section_style))
    story.append(Spacer(1, 6))

    rt_data = [
        ["Metric", "Value"],
        ["Incidents with Response Data", str(len(response_times))],
        ["Average Response Time", _fmt_secs(avg_resp)],
        ["Fastest Response", _fmt_secs(min_resp)],
        ["Slowest Response", _fmt_secs(max_resp)],
    ]
    if response_times:
        sorted_rt = sorted(response_times)
        p50 = sorted_rt[int(len(sorted_rt) * 0.5)]
        p90 = sorted_rt[int(len(sorted_rt) * 0.9)]
        rt_data.append(["Median (p50)", _fmt_secs(p50)])
        rt_data.append(["90th Percentile (p90)", _fmt_secs(p90)])

    rt_table = Table(rt_data, colWidths=[8.75 * cm, 8.75 * cm])
    rt_table.setStyle(_rl_table_style())
    story.append(rt_table)

    # ---- 5. Daily trend (bar chart via ASCII-style table) ----
    days_in_range = max(1, (until - since).days)
    if days_in_range <= 31:
        story.append(Spacer(1, 14))
        story.append(Paragraph("Daily Incident Trend", section_style))
        story.append(Spacer(1, 6))

        # Build day buckets
        all_incidents_ts = (
            await db.execute(
                select(Incident.created_at).where(
                    Incident.created_at >= since, Incident.created_at <= until
                )
            )
        ).scalars().all()

        day_counts: Dict[str, int] = {}
        for ts in all_incidents_ts:
            if ts:
                day_key = ts.strftime("%Y-%m-%d")
                day_counts[day_key] = day_counts.get(day_key, 0) + 1

        # Enumerate every day in range
        trend_data = [["Date", "Incidents", "Bar"]]
        max_count = max(day_counts.values(), default=1)
        bar_width = 20
        d = since
        while d <= until:
            dk = d.strftime("%Y-%m-%d")
            cnt = day_counts.get(dk, 0)
            bar_len = int(cnt / max_count * bar_width) if max_count > 0 else 0
            trend_data.append([dk, str(cnt), "█" * bar_len or "·"])
            d += timedelta(days=1)

        # Limit to avoid a 31-row table blowing the page
        trend_table = Table(
            trend_data[:32],  # header + max 31 days
            colWidths=[4 * cm, 3 * cm, 10.5 * cm],
        )
        trend_table.setStyle(_rl_table_style())
        story.append(trend_table)

    # ---- Footer ----
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor(_BRAND_GREY)))
    story.append(Spacer(1, 6))
    story.append(_rl_footer("Analytics Report"))

    doc.build(story)
    return buf.getvalue()
