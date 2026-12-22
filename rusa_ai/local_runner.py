"""CLI entry point for the 8 GB CPU-only local model profile."""
from __future__ import annotations
import argparse
import asyncio
import json
import os

from .config import PROJECT_ROOT, VERITY_SSE_URL
from .local_model import LocalGGUFModel
from .verity_client import VerityClient
from .brain import RusaBrain


def main() -> int:
    parser = argparse.ArgumentParser(description='RusaAi local CPU-only task finisher')
    parser.add_argument('task', nargs='+', help='Tugas yang akan dipecah dan dikerjakan')
    args = parser.parse_args()
    model = LocalGGUFModel(
        context=int(os.getenv('RUSA_CONTEXT', '2048')),
        threads=int(os.getenv('RUSA_THREADS', '4')),
        batch=int(os.getenv('RUSA_BATCH', '128')),
        reserve_mb=int(os.getenv('RUSA_RAM_RESERVE_MB', '2048')),
        max_model_mb=int(os.getenv('RUSA_MAX_MODEL_MB', '2300')),
        min_available_mb=int(os.getenv('RUSA_MIN_AVAILABLE_MB', '0')),
    )
    client = VerityClient(os.getenv('VERITY_SSE_URL', VERITY_SSE_URL))
    brain = RusaBrain(client=client)

    async def execute():
        return await brain.finish(' '.join(args.task), model)

    try:
        print(json.dumps(asyncio.run(execute()), ensure_ascii=False, indent=2, default=str))
        return 0
    except Exception as exc:
        print(json.dumps({'status': 'blocked', 'error': str(exc), 'project': PROJECT_ROOT}, ensure_ascii=False), flush=True)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
