
all: setup

setup:
	python3 -m venv venv
	./venv/bin/pip install -r requirements.txt

clean:
	rm attendance.txt