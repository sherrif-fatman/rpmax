import logging

from celery import shared_task

from nhs_odp.services.discovery import sync_dataset_metadata


logger = logging.getLogger(__name__)


@shared_task
def sync_odp_dataset_metadata_task():
    processed = sync_dataset_metadata()
    logger.info("Synced %s NHS ODP datasets", processed)
    return processed