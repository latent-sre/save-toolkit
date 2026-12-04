from dispatch_service import dispatch_batch
from settings import configured_slots


def readiness():
    return {"max_in_flight": configured_slots()}


async def record_receipts(jobs, deliver):
    receipts = await dispatch_batch([job["id"] for job in jobs], deliver)
    return [{"job": job["id"], "receipt": receipt} for job, receipt in zip(jobs, receipts, strict=True)]
