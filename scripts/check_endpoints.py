import requests
import json

urls = [
    'http://127.0.0.1:8000/',
    'http://127.0.0.1:8000/api/',
    'http://127.0.0.1:8000/docs',
    'http://127.0.0.1:8000/openapi.json',
    'http://127.0.0.1:8000/dashboard',
    'http://localhost:3000/',
    'http://localhost:3000/dashboard'
]

out = {}
for u in urls:
    try:
        r = requests.get(u, timeout=5)
        text = r.text
        if len(text) > 1000:
            text = text[:1000] + '...'
        out[u] = {'status': r.status_code, 'body_preview': text}
    except Exception as e:
        out[u] = {'error': str(e)}

print(json.dumps(out, indent=2))
