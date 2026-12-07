from io import BytesIO
from xml.sax.saxutils import escape

from .models import Booking

STATUS_ORDER = ['accepted', 'pending', 'rejected']


def build_report(user, mode, date_from=None, date_to=None):
    """Collect the bookings for one report: grouped rows, subtotals and totals."""
    qs = Booking.objects.select_related('provider__user', 'owner', 'pet')
    if mode == 'provider':
        qs = qs.filter(provider__user=user)
        title = 'Booking report: requests received'
        party_label = 'Pet owner'
        income_label = 'Expected income (accepted)'
    elif mode == 'all':
        title = 'Booking report: whole site'
        party_label = 'Pet owner'
        income_label = 'Total fees (accepted)'
    else:
        qs = qs.filter(owner=user)
        title = 'Booking report: my appointments'
        party_label = 'Provider'
        income_label = 'Total fees (accepted)'
    if date_from:
        qs = qs.filter(date__gte=date_from)
    if date_to:
        qs = qs.filter(date__lte=date_to)

    rows = []
    for b in qs.order_by('date', 'id'):
        rows.append({
            'date': b.date,
            'party': b.provider.user.username if mode == 'owner' else b.owner.username,
            'provider': b.provider.user.username,
            'pet': b.pet.name,
            'status': b.status,
            'status_label': b.get_status_display(),
            'fee': b.provider.fee,
        })

    grouped = {}
    for r in rows:
        key = r['provider'] if mode == 'all' else r['status']
        grouped.setdefault(key, []).append(r)
    keys = sorted(grouped) if mode == 'all' else [k for k in STATUS_ORDER if k in grouped]

    labels = dict(Booking.STATUS_CHOICES)
    groups = []
    for key in keys:
        items = grouped[key]
        groups.append({
            'name': key if mode == 'all' else labels[key],
            'rows': items,
            'count': len(items),
            'income': sum(r['fee'] for r in items if r['status'] == 'accepted'),
        })

    summary = {
        'total': len(rows),
        'accepted': sum(1 for r in rows if r['status'] == 'accepted'),
        'pending': sum(1 for r in rows if r['status'] == 'pending'),
        'rejected': sum(1 for r in rows if r['status'] == 'rejected'),
        'income': sum(r['fee'] for r in rows if r['status'] == 'accepted'),
    }
    return {
        'title': title, 'party_label': party_label, 'income_label': income_label,
        'groups': groups, 'summary': summary,
        'date_from': date_from, 'date_to': date_to, 'mode': mode,
    }


def make_pdf(report, username):
    """Turn a report into PDF bytes."""
    from datetime import datetime
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    indigo = colors.HexColor('#4f46e5')
    light = colors.HexColor('#eef2ff')
    ink = colors.HexColor('#1f2937')
    muted = colors.HexColor('#6b7280')
    line = colors.HexColor('#c7d2fe')

    h1 = ParagraphStyle('h1', fontName='Helvetica-Bold', fontSize=18, leading=22, textColor=indigo)
    sub = ParagraphStyle('sub', fontName='Helvetica', fontSize=9, leading=12, textColor=muted)
    h2 = ParagraphStyle('h2', fontName='Helvetica-Bold', fontSize=11.5, leading=15,
                        textColor=ink, spaceBefore=10, spaceAfter=4)
    cell = ParagraphStyle('cell', fontName='Helvetica', fontSize=9, leading=11, textColor=ink)

    d_from, d_to = report['date_from'], report['date_to']
    if d_from or d_to:
        shown = 'from %s to %s' % (d_from.strftime('%d %b %Y') if d_from else 'the start',
                                   d_to.strftime('%d %b %Y') if d_to else 'today onward')
    else:
        shown = 'all dates'

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=18 * mm,
                            title=report['title'], author='Pet Care Finder')
    story = [
        Paragraph('Pet Care Finder', sub),
        Paragraph(escape(report['title']), h1),
        Paragraph('Prepared for %s on %s. Dates shown: %s.' % (
            escape(username), datetime.now().strftime('%d %b %Y, %H:%M'), shown), sub),
        Spacer(1, 8),
    ]

    s = report['summary']
    data = [
        ['Total bookings', str(s['total'])],
        ['Accepted', str(s['accepted'])],
        ['Pending', str(s['pending'])],
        ['Rejected', str(s['rejected'])],
        [report['income_label'], '%s BDT' % s['income']],
    ]
    summary = Table(data, colWidths=[70 * mm, 40 * mm])
    summary.setStyle(TableStyle([
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'), ('FONTSIZE', (0, 0), (-1, -1), 9.5),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('BACKGROUND', (0, 0), (-1, -1), light), ('BACKGROUND', (0, -1), (-1, -1), colors.HexColor('#e0e7ff')),
        ('GRID', (0, 0), (-1, -1), 0.4, line), ('ALIGN', (1, 0), (1, -1), 'RIGHT'),
        ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(summary)

    if not report['groups']:
        story.append(Spacer(1, 12))
        story.append(Paragraph('No bookings match these filters.', cell))

    for g in report['groups']:
        story.append(Paragraph('%s (%d)' % (escape(g['name']), g['count']), h2))
        table_data = [['Date', report['party_label'], 'Pet', 'Status', 'Fee (BDT)']]
        for r in g['rows']:
            table_data.append([
                r['date'].strftime('%d %b %Y'),
                Paragraph(escape(r['party']), cell),
                Paragraph(escape(r['pet']), cell),
                r['status_label'],
                str(r['fee']),
            ])
        table_data.append(['Subtotal', '', '', '%d booking(s)' % g['count'], str(g['income'])])
        t = Table(table_data, colWidths=[28 * mm, 44 * mm, 40 * mm, 28 * mm, 25 * mm], repeatRows=1)
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), indigo), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'), ('FONTSIZE', (0, 0), (-1, -1), 9),
            ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'), ('BACKGROUND', (0, -1), (-1, -1), light),
            ('GRID', (0, 0), (-1, -1), 0.4, line), ('ALIGN', (4, 0), (4, -1), 'RIGHT'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(t)

    story.append(Spacer(1, 10))
    story.append(Paragraph('Fee totals add up accepted bookings only.', sub))

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(muted)
        canvas.drawString(18 * mm, 10 * mm, 'Pet Care Finder - generated report')
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, 'Page %d' % d.page)
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()