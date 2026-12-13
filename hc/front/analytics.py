"""Project analytics over retained completion pings, grouped by UTC day."""
from collections import deque
from datetime import timedelta, timezone
from statistics import median

from django.conf import settings
from django.http import Http404
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.timezone import now

from hc.api.models import MAX_DURATION, Check, Ping
from hc.front.views import _get_project_for_user


def rate(ok, failed):
    return f"{100 * ok / (ok + failed):.1f}%" if ok + failed else "N/A"


def slow(seconds, history):
    if len(history) < 5:
        return False
    typical = median(history)
    mad = median(abs(x - typical) for x in history)
    return seconds > typical + max(1, typical * .5, 4.5 * mad)


def sample_events(checks, start, days):
    """Generate ordered example signals in memory, leaving monitoring history intact."""
    for check in checks:
        for day in range(days - 1):
            for n in range(3 + (day + check.pk) % 5):
                at = start + timedelta(days=day, hours=2*n+1)
                duration = 8 * check.pk + n % 3
                if day == days - 2 and n == 1 and check.pk == 1:
                    duration = 46
                failed = (day + check.pk) % 3 == 0 and n == 2
                yield check.pk, "start", at, None
                yield check.pk, "fail" if failed else None, at + timedelta(seconds=duration), None


def summarize(project, days, sample=False):
    end = now().astimezone(timezone.utc)
    start = end.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days-1)
    daily = {(start + timedelta(days=i)).date(): [0, 0] for i in range(days)}
    rows = []
    if sample:
        checks = [Check(pk=i, name=name) for i, name in enumerate(
            ["Backup verification", "Sales report", "Inventory sync"], 1)]
        stream = sample_events(checks, start, days)
    else:
        checks = Check.objects.filter(project=project).order_by("name", "id")
        stream = Ping.objects.filter(
            owner__project=project, created__range=(start-MAX_DURATION, end)
        ).order_by("owner_id", "created", "id").values_list(
            "owner_id", "kind", "created", "rid"
        ).iterator()
    by_id = {}
    for check in checks:
        row = dict(name=check.name or "Unnamed check", ok=0, failed=0, slow=0, times=[])
        rows.append(row)
        by_id[check.pk] = row

    previous = None
    for owner, kind, at, rid in stream:
        if owner != previous:
            starts = {}
            history = deque(maxlen=20)
            previous = owner
        if kind == "start":
            starts[rid] = at
            continue
        if kind not in (None, "fail"):
            continue
        began = starts.pop(rid, None)
        if at < start or owner not in by_id:
            continue
        row = by_id[owner]
        daily[at.astimezone(timezone.utc).date()][int(kind == "fail")] += 1
        row["failed" if kind else "ok"] += 1
        if began is not None and at - began <= MAX_DURATION:
            seconds = (at - began).total_seconds()
            row["times"].append(seconds)
            if not kind:
                if slow(seconds, history):
                    row["slow"] += 1
                    row["latest"] = f"{seconds:.2f}s vs {median(history):.2f}s typical, {at:%d %b %H:%M} UTC"
                history.append(seconds)

    for row in rows:
        times = row.pop("times")
        row["duration"] = f"{median(times):.2f}s" if times else "N/A"
        row["rate"] = rate(row["ok"], row["failed"])
    ok, failed = map(sum, zip(*daily.values()))
    peak = max(1, max(map(sum, daily.values())))
    bars = []
    for i, (day, (good, bad)) in enumerate(daily.items()):
        h, f = round(120*good/peak), round(120*bad/peak)
        bars.append(dict(day=day.isoformat(), ok=good, failed=bad, h=h, f=f,
                         x=600*i//days, width=600//days-4, y=124-h, top=124-h-f))
    return dict(sample=sample, rows=rows, days=days, bars=bars, ok=ok, failed=failed, peak=peak,
                rate=rate(ok, failed), slow=sum(r["slow"] for r in rows),
                period=f"{start:%d %b %Y} - {end:%d %b %Y, %H:%M} UTC")


@login_required
def analytics(request, code):
    project, rw = _get_project_for_user(request, code)
    return dashboard(request, project, rw, request.GET.get("sample") == "1")


def demo(request):
    if not settings.PUBLIC_DEMO:
        raise Http404
    return dashboard(request, None, False, True)


def dashboard(request, project, rw, sample):
    days = 30 if request.GET.get("days") == "30" else 7
    data = summarize(project, days, sample)
    if request.GET.get("format") == "pdf":
        from .report import build_pdf
        response = HttpResponse(build_pdf(project, data), content_type="application/pdf")
        prefix = "sample" if sample else "monitoring"
        response["Content-Disposition"] = f'attachment; filename="{prefix}-{days}d.pdf"'
        return response
    return render(request, "front/analytics.html", dict(
        project=project, rw=rw, page="analytics", **data))
