.PHONY: install run test clean

install:
	pip install -r requirements.txt

run:
	streamlit run app/streamlit_app.py

test:
	pytest tests/ -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache
	rm -rf data/bronze_layer/* data/silver_layer/* data/gold_layer/* \
	       data/landing/* data/profiles/* data/sttm/* data/traces/* \
	       reports/* audit_logs/*
	find data reports audit_logs -type d -empty -exec touch {}/.gitkeep \;
