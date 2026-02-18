# docker compose exec backend python manage.py smoke_top5 --vppid 34862611000001104



from django.core.management.base import BaseCommand, CommandError
from rest_framework.test import APIClient
from dmd.models import Vmpp


class Command(BaseCommand):
    help = "Smoke test: call Top5 endpoint against real DB data."

    def add_arguments(self, parser):
        parser.add_argument("--vppid", type=str, help="Optional VPPID to test")

    def handle(self, *args, **opts):
        vppid = opts.get("vppid")

        if not vppid:
            vmpp = Vmpp.objects.filter(dtinfo__isnull=False).first()
            if not vmpp:
                raise CommandError("No VMPP with DtInfo found in the database.")
            vppid = vmpp.vppid

        client = APIClient()
        url = f"/api/rp/vmpp/{vppid}/top5/"
        resp = client.get(url)

        self.stdout.write(f"GET {url} -> {resp.status_code}")
        if resp.status_code != 200:
            self.stdout.write(str(resp.content))
            raise CommandError("Smoke test failed")

        data = resp.json()
        self.stdout.write("✅ listing:")
        self.stdout.write(str(data["listing"]))
        self.stdout.write("✅ top5 count: " + str(len(data["top5"])))
