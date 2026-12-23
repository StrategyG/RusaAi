def main():
    """Real GGUF smoke test. Exit 4 (NOT VERIFIED) when model/runtime unavailable."""
    import os,sys
    from pathlib import Path
    from rusa_ai.local_model import LocalGGUFModel, LocalModelError
    path=Path(os.getenv('RUSA_MODEL_PATH','models/qwen2.5-1.5b-instruct-q4_k_m.gguf'))
    if not path.is_file():
        print(f'NOT VERIFIED: GGUF tidak tersedia: {path}'); raise SystemExit(4)
    try:
        m=LocalGGUFModel()
        print('LOAD:',m.preflight())
        answer=m.generate('Jawab singkat: 2 + 2 = ?',max_tokens=32,temperature=0.0)
        print('OUTPUT:',answer); print('METRICS:',m.last_metrics)
        if '4' not in answer: print('FAIL: jawaban smoke test tidak memuat 4'); raise SystemExit(3)
        print('PASS: real GGUF load + inference'); m.close()
    except Exception as e:
        print(f'FAIL: {type(e).__name__}: {e}',file=sys.stderr); raise SystemExit(3)


if __name__ == '__main__':
    main()
