"""Deterministic Ollama protocol fixture; never part of the runtime image."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time

DIGEST = 'b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2'
entered, release = threading.Event(), threading.Event()

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        raw = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(raw)))
        self.end_headers()
        try:
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path == '/api/tags':
            self.reply(200, {'models': [{'name': 'gemma4:e2b', 'digest': DIGEST}]})
        elif self.path == '/control/status':
            self.reply(200, {'entered': entered.is_set()})
        elif self.path == '/control/release':
            release.set()
            self.reply(200, {'ok': True})
        elif self.path == '/control/reset':
            entered.clear()
            release.clear()
            self.reply(200, {'ok': True})
        else:
            self.reply(404, {})

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers.get('Content-Length', '0'))))
        if self.path != '/api/chat':
            self.reply(404, {})
            return
        messages = data.get('messages', [])
        question = messages[-1].get('content', '')
        if data.get('options', {}).get('num_ctx') != 4096 or any('general-chat-private-marker' in m.get('content', '') for m in messages):
            self.reply(400, {'error': 'Invalid model context'})
            return
        if '[hold]' in question:
            entered.set()
            release.wait(20)
        if '[timeout]' in question:
            time.sleep(10)
        if '[error]' in question:
            self.reply(500, {'error': 'private-model-error'})
            return
        if '[empty]' in question:
            answer = ''
        else:
            answer = '분모를 4로 맞추면 1/2은 2/4입니다. 따라서 2/4 + 1/4 = 3/4입니다.'
        self.reply(200, {'model': 'gemma4:e2b', 'created_at': '2026-11-30T00:00:00Z', 'message': {'role': 'assistant', 'content': answer}, 'done': True, 'done_reason': 'stop', 'prompt_eval_count': 100, 'eval_count': 40, 'total_duration': 1000000})

ThreadingHTTPServer(('127.0.0.1', 11435), Handler).serve_forever()
