PY ?= .venv/Scripts/python.exe
export PYTHONPATH := src

setup:            ## create venv and install pinned dependencies
	python -m venv .venv && $(PY) -m pip install -r requirements.txt

run:              ## process the package → data/output/
	$(PY) -m isec run

test:             ## all tests
	$(PY) -m pytest -q

app:              ## launch Streamlit
	$(PY) -m streamlit run app/Home.py

.PHONY: setup run test app
