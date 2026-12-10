.PHONY: install data db train test test-fast bench app api demo docker clean
install:      ; pip install -r requirements-dev.txt && pip install -e .
data:         ; python scripts/generate_synthetic_data.py
db:           ; python scripts/initialize_database.py
train:        ; python scripts/train_models.py
test:         ; pytest
test-fast:    ; pytest -m "not slow"
bench:        ; python scripts/run_benchmarks.py
bench-quick:  ; python scripts/run_benchmarks.py --quick
app:          ; streamlit run dashboard/app.py --server.address 127.0.0.1
api:          ; uvicorn api.main:app --reload --port 8009
demo:         ; python scripts/run_demo.py
docker:       ; docker compose up --build
clean:        ; rm -rf artifacts .pytest_cache
