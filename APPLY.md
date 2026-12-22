# Cara menerapkan patch ke branch target

Patch ini adalah overlay untuk branch `StrategyG/RusaAi`, bukan commit/push GitHub.

1. Checkout branch target dan pastikan working tree bersih:

```bash
git fetch origin
git switch 'StrategyG/RusaAi'
git pull --ff-only origin 'StrategyG/RusaAi'
git status --short
```

2. Ekstrak ZIP patch ke root repository dengan mempertahankan struktur direktori. File `.gitignore`, `README.md`, dan `pyproject.toml` adalah pengganti; file lainnya adalah tambahan.

3. Review lalu test:

```bash
git diff --check
git diff -- .gitignore README.md pyproject.toml
git status --short
python -m pip install -e '.[dev]'
pytest -q
```

4. Jika seluruh review/test lulus, buat commit lokal:

```bash
git add .gitignore README.md pyproject.toml README_CPU8.md APPLY.md config/cpu-8gb.env.example scripts/run_local_cpu.sh rusa_ai/brain.py rusa_ai/local_model.py rusa_ai/finisher.py rusa_ai/local_runner.py tests/test_local_model_cpu.py tests/test_finisher.py
git commit -m "feat: add bounded CPU-only local model finisher"
```

Push memerlukan hak tulis GitHub yang saat audit tidak tersedia. Jangan menjalankan `git push` sampai akses push benar-benar diberikan.
