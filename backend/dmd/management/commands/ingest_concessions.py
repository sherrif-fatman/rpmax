# manual launch of concession scraper and matcher
# docker compose exec backend python manage.py ingest_concessions
# runs unmatched report
# docker compose exec backend python manage.py ingest_concessions --skip-scrape --export-unmatched

import csv
from pathlib import Path
from datetime import date

from django.core.management.base import BaseCommand
from django.db.models import Count
from django.utils import timezone

from dmd.models.staging import StgDtConcession
from dmd.models.maindb import DtConcession
from dmd.services.concessions import (
    scrape_and_stage_nhsbsa_concessions,
    match_staged_concessions,
    promote_staged_concessions,
    deactivate_missing_concessions_for_month,
)

#this scrape if the current month of published DT concessions
class Command(BaseCommand):
    help = "Scrape, match, promote, and deactivate NHSBSA concession data for the current tariff month"

    def add_arguments(self, parser):
        parser.add_argument(
            "--match-batch-size",
            type=int,
            default=1000,
            help="Number of staged rows to match per batch",
        )
        parser.add_argument(
            "--promote-batch-size",
            type=int,
            default=1000,
            help="Number of matched rows to promote per batch",
        )
        parser.add_argument(
            "--skip-scrape",
            action="store_true",
            help="Skip scraping and use existing staged rows",
        )
        parser.add_argument(
            "--export-unmatched",
            action="store_true",
            help="Export unmatched staged concession rows to CSV",
        )

    def handle(self, *args, **options):
        match_batch_size = options["match_batch_size"]
        promote_batch_size = options["promote_batch_size"]
        skip_scrape = options["skip_scrape"]
        export_unmatched = options["export_unmatched"]

        target_month = date.today().replace(day=1)
        current_scrape_run_id = None

        self.stdout.write(f"Target month: {target_month}")

        if not skip_scrape:
            scrape_result = scrape_and_stage_nhsbsa_concessions(target_month=target_month)
            current_scrape_run_id = scrape_result.get("scrape_run_id")
            self.stdout.write(self.style.SUCCESS(f"Scrape: {scrape_result}"))
        else:
            self.stdout.write(self.style.WARNING("Skipping scrape step"))

        total_matched = 0
        total_unmatched = 0
        total_multiple = 0

        while True:
            result = match_staged_concessions(
                limit=match_batch_size,
                target_month=target_month,
            )
            if result["total"] == 0:
                break

            total_matched += result.get("matched", 0)
            total_unmatched += result.get("unmatched", 0)
            total_multiple += result.get("multiple", 0)

            self.stdout.write(
                f"Match batch -> matched={result.get('matched', 0)}, "
                f"unmatched={result.get('unmatched', 0)}, "
                f"multiple={result.get('multiple', 0)}, "
                f"total={result['total']}"
            )

        total_created = 0
        total_updated = 0
        total_promoted = 0

        while True:
            result = promote_staged_concessions(
                limit=promote_batch_size,
                target_month=target_month,
            )
            if result["total"] == 0:
                break

            total_created += result.get("created", 0)
            total_updated += result.get("updated", 0)
            total_promoted += result.get("promoted", 0)

            self.stdout.write(
                f"Promote batch -> created={result.get('created', 0)}, "
                f"updated={result.get('updated', 0)}, "
                f"promoted={result.get('promoted', 0)}, "
                f"total={result['total']}"
            )

        deactivate_result = deactivate_missing_concessions_for_month(target_month)
        total_deactivated = deactivate_result["deactivated"]
        self.stdout.write(
            f"Deactivate month {target_month} -> deactivated={deactivate_result['deactivated']}, "
            f"staged_matched_count={deactivate_result['staged_matched_count']}"
        )

        status_counts = list(
            StgDtConcession.objects
            .filter(month=target_month)
            .values("match_status")
            .annotate(count=Count("*"))
        )

        remaining_to_promote = StgDtConcession.objects.filter(
            month=target_month,
            match_status="matched",
            promoted_at__isnull=True,
        ).count()

        dtconcession_month_count = DtConcession.objects.filter(month=target_month).count()
        dtconcession_month_active_count = DtConcession.objects.filter(
            month=target_month,
            is_active=True,
        ).count()

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Concession ingestion complete"))
        self.stdout.write(f"Target month: {target_month}")
        self.stdout.write(f"Matched this run: {total_matched}")
        self.stdout.write(f"Unmatched this run: {total_unmatched}")
        self.stdout.write(f"Multiple matches this run: {total_multiple}")
        self.stdout.write(f"Created in DtConcession: {total_created}")
        self.stdout.write(f"Updated in DtConcession: {total_updated}")
        self.stdout.write(f"Promoted this run: {total_promoted}")
        self.stdout.write(f"Deactivated this run: {total_deactivated}")
        self.stdout.write(f"Remaining matched but unpromoted: {remaining_to_promote}")
        self.stdout.write(f"Staging status counts for {target_month}: {status_counts}")
        self.stdout.write(f"DtConcession total rows for {target_month}: {dtconcession_month_count}")
        self.stdout.write(f"DtConcession active rows for {target_month}: {dtconcession_month_active_count}")

        if export_unmatched:
            unmatched_rows = StgDtConcession.objects.filter(
                month=target_month,
                match_status="unmatched",
            )

            if current_scrape_run_id:
                unmatched_rows = unmatched_rows.filter(scrape_run_id=current_scrape_run_id)

            unmatched_rows = unmatched_rows.order_by("raw_description")

            if unmatched_rows.exists():
                ts = timezone.now().strftime("%Y-%m-%d_%H%M%S")
                out_dir = Path("concession_data")
                out_dir.mkdir(parents=True, exist_ok=True)
                out_path = out_dir / f"unmatched_concessions_{target_month}_{ts}.csv"

                with out_path.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow([
                        "raw_description",
                        "month",
                        "published_date",
                        "raw_month_heading",
                        "raw_block_heading",
                        "source",
                        "source_url",
                        "scrape_run_id",
                        "match_note",
                    ])

                    for row in unmatched_rows.iterator():
                        writer.writerow([
                            row.raw_description,
                            row.month,
                            row.published_date,
                            row.raw_month_heading,
                            row.raw_block_heading,
                            row.source,
                            row.source_url,
                            row.scrape_run_id,
                            row.match_note,
                        ])

                if current_scrape_run_id:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Exported unmatched rows for {target_month} "
                            f"and scrape_run_id={current_scrape_run_id} to: {out_path}"
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.WARNING(
                            f"Exported all current unmatched rows for {target_month} to: {out_path}"
                        )
                    )
            else:
                if current_scrape_run_id:
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"No unmatched rows to export for {target_month} "
                            f"and scrape_run_id={current_scrape_run_id}"
                        )
                    )
                else:
                    self.stdout.write(
                        self.style.SUCCESS(f"No unmatched rows to export for {target_month}")
                    )