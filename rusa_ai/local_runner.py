"""CLI for the conservative 8GB CPU-only profile."""
import argparse, asyncio, json, os
from .config import PROJECT_ROOT, VERITY_SSE_URL
from .local_model import LocalGGUFModel
from .verity_client import VerityClient
from .brain import RusaBrain

def main():
    p=argparse.ArgumentParser(description='RusaAi CPU-only local task finisher')
    p.add_argument('task',nargs='+'); p.add_argument('--context',type=int,default=None)
    a=p.parse_args()
    model=LocalGGUFModel(context=a.context or int(os.getenv('RUSA_CONTEXT','2048')),
      threads=int(os.getenv('RUSA_THREADS','2')),batch=int(os.getenv('RUSA_BATCH','64')),
      reserve_mb=int(os.getenv('RUSA_RAM_RESERVE_MB','2304')),
      kv_cache_mb=int(os.getenv('RUSA_KV_CACHE_MB','384')),
      runtime_overhead_mb=int(os.getenv('RUSA_RUNTIME_OVERHEAD_MB','512')),
      max_model_mb=int(os.getenv('RUSA_MAX_MODEL_MB','2300')),
      load_timeout_sec=int(os.getenv('RUSA_LOAD_TIMEOUT_SEC','180')),
      inference_timeout_sec=int(os.getenv('RUSA_INFERENCE_TIMEOUT_SEC','120')))
    client=VerityClient(os.getenv('VERITY_SSE_URL',VERITY_SSE_URL)); brain=RusaBrain(client=client)
    async def execute(): return await brain.finish(' '.join(a.task),model)
    try:
      result=asyncio.run(execute()); print(json.dumps(result,ensure_ascii=False,indent=2,default=str))
      return 0 if result.get('status')=='completed' else 3
    except Exception as exc:
      model.close(); print(json.dumps({'status':'blocked','error':f'{type(exc).__name__}: {exc}','project':PROJECT_ROOT},ensure_ascii=False)); return 2
if __name__=='__main__': raise SystemExit(main())
