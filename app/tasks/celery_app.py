from celery import Celery
from app.core.config import settings

celery_app = Celery("agentaffiliate", broker=settings.CELERY_BROKER_URL,
                    backend=settings.CELERY_RESULT_BACKEND)
celery_app.autodiscover_tasks(['app.tasks.payout_tasks'])
celery_app.conf.beat_schedule = {
    'process-payouts-daily': {
        'task': 'app.tasks.payout_tasks.process_pending_payouts',
        'schedule': 86400.0,  # daily
    },
}
