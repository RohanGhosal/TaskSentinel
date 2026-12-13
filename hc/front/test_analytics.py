from datetime import timedelta
from django.urls import reverse
from django.utils.timezone import now
from hc.api.models import Check, Ping
from hc.front.analytics import slow, summarize
from hc.test import BaseTestCase


class AnalyticsTests(BaseTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("hc-analytics", args=[self.project.code])
        self.client.force_login(self.alice)

    def test_empty(self):
        self.assertContains(self.client.get(self.url), "No completion pings")

    def test_access(self):
        other = reverse("hc-analytics", args=[self.bobs_project.code])
        for suffix in ("", "?format=pdf"):
            self.assertEqual(self.client.get(other + suffix).status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(self.url).status_code, 302)

    def test_period(self):
        c = Check.objects.create(project=self.project)
        for kind in ("log", "ign", "start", None, "fail"):
            Ping.objects.create(owner=c, kind=kind)
        Ping.objects.create(owner=c, created=now()-timedelta(days=10))
        self.assertEqual(summarize(self.project, 7)["rate"], "50.0%")
        self.assertEqual(summarize(self.project, 30)["rate"], "66.7%")

    def test_baseline(self):
        self.assertFalse(slow(500, [2]*4))
        self.assertFalse(slow(11, [10]*5))
        c = Check.objects.create(project=self.project)
        at = now()-timedelta(hours=1)
        for seconds in (10, 9, 10, 11, 10, 35):
            Ping.objects.create(owner=c, created=at, kind="start")
            Ping.objects.create(owner=c, created=at+timedelta(seconds=seconds))
            at += timedelta(minutes=1)
        self.assertEqual(summarize(self.project,7)["slow"], 1)
        self.assertContains(self.client.get(self.url), "35.00s vs 10.00s")

    def test_pdf(self):
        response = self.client.get(self.url+"?format=pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))

    def test_sample(self):
        before = Ping.objects.count()
        self.assertContains(self.client.get(self.url+"?sample=1"), "46.00s vs")
        self.assertEqual(before, Ping.objects.count())

    def test_public_demo_is_opt_in_and_isolated(self):
        self.client.logout()
        Check.objects.create(project=self.project, name="Private backup")
        self.assertEqual(self.client.get("/demo/").status_code, 404)
        with self.settings(PUBLIC_DEMO=True):
            self.assertRedirects(self.client.get("/"), "/demo/")
            response = self.client.get("/demo/?sample=0&days=30")
            self.assertContains(response, "46.00s vs")
            self.assertNotContains(response, "Private backup")
            self.assertEqual(self.client.get(self.url).status_code, 302)
            self.assertTrue(self.client.get("/demo/?format=pdf").content.startswith(b"%PDF"))

    def test_portfolio_never_reads_project_data(self):
        from hc.demo_urls import dashboard
        from django.test import RequestFactory

        for days in (7, 30):
            with self.assertNumQueries(0):
                request = RequestFactory().get("/demo/", {"days": days})
                result = dashboard(request)
                self.assertContains(result, "46.00s vs")
                self.assertContains(result, "Simulated runs")
                request = RequestFactory().get("/demo/", {"days": days, "format": "pdf"})
                self.assertTrue(dashboard(request).content.startswith(b"%PDF"))
