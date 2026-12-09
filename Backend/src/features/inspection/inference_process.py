import asyncio
from collections.abc import Coroutine
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, Request

from .yolo_worker import YoloResult, load_model, predict


class InferenceProcess:
    def __init__(self, weights: Path):
        self._pool = ProcessPoolExecutor(
            max_workers=1,
            mp_context=get_context('spawn'),
            initializer=load_model,
            initargs=(weights,),
        )
        self._tasks: set[asyncio.Task[None]] = set()

    def submit(self, job: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(job)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def predict(self, preprocessed: bytes) -> YoloResult:
        return await asyncio.get_running_loop().run_in_executor(self._pool, predict, preprocessed)

    async def close(self) -> None:
        try:
            await asyncio.gather(*self._tasks)
        finally:
            await asyncio.to_thread(self._pool.shutdown)


def get_inference_process(request: Request) -> InferenceProcess:
    return request.app.state.inference_process


InferenceProcessDependency = Annotated[InferenceProcess, Depends(get_inference_process)]
