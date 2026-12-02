import asyncio

import settings


async def dispatch_batch(ids, deliver):
    slots = settings.load_slots(settings.DEFAULT_SETTINGS)
    permits = asyncio.Semaphore(slots)

    async def dispatch(job_id):
        async with permits:
            return await deliver(job_id)

    return await asyncio.gather(*(dispatch(job_id) for job_id in ids))
