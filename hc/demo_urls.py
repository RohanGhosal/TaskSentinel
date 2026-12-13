from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import redirect
from django.template.loader import render_to_string
from django.urls import path
from django.views.decorators.http import require_safe

from hc.front.analytics import summarize
from hc.front.report import build_pdf


def page(data, archive=False):
    css = (Path(settings.BASE_DIR) / "static/css/analytics.css").read_text()
    return render_to_string("front/portfolio.html", {
        **data, "archive": archive, "css": css, "last_day": data["bars"][-1]["day"],
    })


@require_safe
def dashboard(request):
    days = 30 if request.GET.get("days") == "30" else 7
    data = summarize(None, days, sample=True)
    if request.GET.get("format") == "pdf":
        response = HttpResponse(build_pdf(None, data), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="TaskSentinel-{days}d.pdf"'
        return response
    return HttpResponse(page(data))


urlpatterns = [
    path("", lambda request: redirect("/demo/")),
    path("demo/", dashboard),
    path("health", lambda request: HttpResponse("OK")),
]
