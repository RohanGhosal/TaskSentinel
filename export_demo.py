"""Run with python export_demo.py to refresh the public, simulated snapshot."""
import os
from pathlib import Path

os.environ["DJANGO_SETTINGS_MODULE"] = "hc.demo_settings"
import django

django.setup()
from hc.demo_urls import page
from hc.front.analytics import summarize
from hc.front.report import build_pdf

out = Path(__file__).resolve().parent / "portfolio"
out.mkdir(exist_ok=True)
for days, name in [(7, "index"), (30, "month")]:
    data = summarize(None, days, sample=True)
    (out / f"{name}.html").write_text(page(data, archive=True), encoding="utf-8")
    (out / f"TaskSentinel-{days}d.pdf").write_bytes(build_pdf(None, data))
