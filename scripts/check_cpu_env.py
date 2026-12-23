def main():
    import os,sys
    from rusa_ai.local_model import LocalGGUFModel
    try:
        m=LocalGGUFModel(context=int(os.getenv('RUSA_CONTEXT','2048')),
          threads=int(os.getenv('RUSA_THREADS','2')),batch=int(os.getenv('RUSA_BATCH','64')),
          reserve_mb=int(os.getenv('RUSA_RAM_RESERVE_MB','2304')),
          kv_cache_mb=int(os.getenv('RUSA_KV_CACHE_MB','384')),
          runtime_overhead_mb=int(os.getenv('RUSA_RUNTIME_OVERHEAD_MB','512')),
          max_model_mb=int(os.getenv('RUSA_MAX_MODEL_MB','2300')),
          load_timeout_sec=int(os.getenv('RUSA_LOAD_TIMEOUT_SEC','180')),
          inference_timeout_sec=int(os.getenv('RUSA_INFERENCE_TIMEOUT_SEC','120')))
        print('CPU profile config: PASS')
    except Exception as e:
        print(f'CPU profile config: FAIL: {e}',file=sys.stderr); raise SystemExit(2)


if __name__ == '__main__':
    main()
