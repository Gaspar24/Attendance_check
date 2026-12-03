VENV = venv/bin/activate
all: setup

setup:
	python3 -m venv venv
	./venv/bin/pip install -r requirements.txt
run: setup
	source $(VENV) && python3 app.py

clean:
	rm -rf venv
	rm attendance.txt
