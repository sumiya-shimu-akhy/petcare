from datetime import datetime
from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

from providers.models import ProviderProfile
from .reports import build_report, make_pdf


def _date(value):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return None


def _options(request):
    has_profile = ProviderProfile.objects.filter(user=request.user).exists()
    mode = request.GET.get('as') or ('provider' if has_profile else 'owner')
    if mode not in ('provider', 'owner', 'all'):
        mode = 'owner'
    if mode == 'all' and not request.user.is_staff:
        mode = 'owner'
    if mode == 'provider' and not has_profile:
        mode = 'owner'
    return mode, _date(request.GET.get('from')), _date(request.GET.get('to')), has_profile


@login_required
def report_page(request):
    mode, d_from, d_to, has_profile = _options(request)
    report = build_report(request.user, mode, d_from, d_to)
    query = urlencode({'as': mode, 'from': d_from or '', 'to': d_to or ''})
    return render(request, 'bookings/report.html', {
        'report': report, 'mode': mode, 'has_profile': has_profile,
        'date_from': d_from, 'date_to': d_to, 'query': query,
    })


@login_required
def report_pdf(request):
    mode, d_from, d_to, _ = _options(request)
    report = build_report(request.user, mode, d_from, d_to)
    pdf = make_pdf(report, request.user.username)
    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="petcare_booking_report.pdf"'
    return response