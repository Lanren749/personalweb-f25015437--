.PHONY: install test harness check run

install:
	python3 -m pip install -r requirements.txt

test:
	python3 -m pytest -q

harness:
	python3 -m app.harness

check: test harness

run:
	python3 -m uvicorn app.main:app --reload --port 8000
