PYTHON ?= python
LAB = $(PYTHON) -m analytics_lab
.PHONY: install demo fetch real report test app
install:
	$(PYTHON) -m pip install -r requirements.txt
demo:
	$(LAB) build
	$(LAB) report
fetch:
	$(LAB) fetch
real: fetch
	$(LAB) build --marts data/downloads --hillstrom data/downloads/hillstrom.csv
	$(LAB) report
report:
	$(LAB) report
test:
	$(PYTHON) -m pytest -q
app:
	$(PYTHON) -m streamlit run dashboard/app.py
.PHONY: simulate validate
simulate:
	$(LAB) simulate checkout
	$(LAB) simulate shipping
validate:
	$(LAB) validate
