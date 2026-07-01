.PHONY: run ws test install

install:
	.venv\Scripts\pip install -r requirements.txt

run:
	.venv\Scripts\python run.py

ws:
	.venv\Scripts\python websocket_server.py

test:
	.venv\Scripts\pytest tests/ -v

dev:
	# Run both Flask and WebSocket server together (dev only)
	$env:FLASK_ENV="development"; .venv\Scripts\python run.py & .venv\Scripts\python websocket_server.py

