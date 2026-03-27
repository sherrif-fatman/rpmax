#commands to query data sets
#docker compose exec backend python manage.py rank_odp_datasets --limit 25
#docker compose exec backend python manage.py rank_odp_datasets --only-with-resources
#docker compose exec backend python manage.py rank_odp_datasets --only-datastore
#docker compose exec backend python manage.py rank_odp_datasets --limit 30 --show-notes
#docker compose exec backend python manage.py rank_odp_datasets --min-score 5 --only-with-resources
#docker compose exec backend python manage.py rank_odp_datasets --exclude-foi --exclude-retired --only-with-resources --limit 40




from django.core.management.base import BaseCommand
from django.db.models import Count

from nhs_odp.models import OdpDataset


class Command(BaseCommand):
    help = "Rank NHS ODP datasets by pharmacy/community-dispensing relevance"

    DEFAULT_TERMS = {
        "pharmacy": 5,
        "contractor": 5,
        "dispensing": 5,
        "drug tariff": 5,
        "bnf": 4,
        "prescription cost analysis": 4,
        "epd": 4,
        "english prescribing dataset": 4,
        "pharmaceutical list": 4,
        "opening": 3,
        "closure": 3,
        "flu": 2,
        "vaccination": 2,
        "pqs": 2,
        "quality scheme": 2,
        "fp57": 2,
        "community": 2,
        "appliance": 2,
    }

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)
        parser.add_argument("--min-score", type=int, default=1)
        parser.add_argument("--show-notes", action="store_true")
        parser.add_argument("--only-with-resources", action="store_true")
        parser.add_argument("--only-datastore", action="store_true")
        parser.add_argument("--exclude-foi", action="store_true")
        parser.add_argument("--exclude-retired", action="store_true")

    def handle(self, *args, **options):
        limit = options["limit"]
        min_score = options["min_score"]
        show_notes = options["show_notes"]
        only_with_resources = options["only_with_resources"]
        only_datastore = options["only_datastore"]
        exclude_foi = options["exclude_foi"]
        exclude_retired = options["exclude_retired"]

        qs = (
            OdpDataset.objects
            .annotate(resource_count=Count("resources", distinct=True))
            .prefetch_related("resources")
        )

        ranked = []

        for ds in qs:
            title = ds.title or ""
            name = ds.name or ""
            notes = ds.notes or ""

            combined = f"{title} {name} {notes}".lower()

            if exclude_foi and ("foi" in title.lower() or "foi" in name.lower()):
                continue

            if exclude_retired and "retired" in title.lower():
                continue

            resources = list(ds.resources.all())

            if only_with_resources and not resources:
                continue

            datastore_resources = [r for r in resources if r.datastore_active]

            if only_datastore and not datastore_resources:
                continue

            matched_terms = []
            score = 0

            for term, weight in self.DEFAULT_TERMS.items():
                if term in combined:
                    score += weight
                    matched_terms.append(term)

            # modest bonus for real usable structure
            if resources:
                score += min(len(resources), 5)

            if datastore_resources:
                score += min(len(datastore_resources), 8)

            if score < min_score:
                continue

            ranked.append({
                "score": score,
                "title": title,
                "name": name,
                "resource_count": len(resources),
                "datastore_count": len(datastore_resources),
                "matched_terms": matched_terms,
                "notes": notes.strip(),
            })

        ranked.sort(
            key=lambda x: (
                -x["score"],
                -x["datastore_count"],
                -x["resource_count"],
                x["title"],
            )
        )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS(f"Found {len(ranked)} ranked datasets"))
        self.stdout.write("")

        for row in ranked[:limit]:
            self.stdout.write(
                f"[score={row['score']:>2}] "
                f"[resources={row['resource_count']:>2}] "
                f"[datastore={row['datastore_count']:>2}] "
                f"{row['title']} ({row['name']})"
            )
            self.stdout.write(f"  matched: {', '.join(row['matched_terms']) or 'none'}")

            if show_notes and row["notes"]:
                preview = row["notes"].replace("\n", " ")
                if len(preview) > 220:
                    preview = preview[:220] + "..."
                self.stdout.write(f"  notes: {preview}")

            self.stdout.write("")