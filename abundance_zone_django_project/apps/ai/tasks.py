from celery import shared_task

from apps.analytics.services import dashboard_metrics


@shared_task
def generate_analytics_snapshot():
    return dashboard_metrics()
