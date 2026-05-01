import json
import os
from urllib import request, error

DEFAULT_BASE_URL = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
DEFAULT_MODEL = 'qwen3.5-plus'
DEFAULT_API_KEY = ''
DEFAULT_TIMEOUT = 45


def call_qwen(prompt: str, api_key: str = '', base_url: str = DEFAULT_BASE_URL, model: str = DEFAULT_MODEL, timeout: int = DEFAULT_TIMEOUT):
    api_key = api_key or os.environ.get('QWEN_API_KEY', DEFAULT_API_KEY)
    base_url = (base_url or os.environ.get('QWEN_BASE_URL', DEFAULT_BASE_URL)).rstrip('/')
    model = model or os.environ.get('QWEN_MODEL', DEFAULT_MODEL)
    timeout = int(os.environ.get('QWEN_TIMEOUT', timeout))

    payload = {
        'model': model,
        'messages': [
            {'role': 'system', 'content': '你是一个简洁、可靠的中文 AI 助手。'},
            {'role': 'user', 'content': prompt},
        ],
        'temperature': 0.3,
        'stream': False,
    }

    req = request.Request(
        f'{base_url}/chat/completions',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {api_key}',
        },
        method='POST',
    )

    try:
        with request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode('utf-8'))
        message = body['choices'][0]['message']['content']
        return {
            'status': 'success',
            'model': model,
            'base_url': base_url,
            'content': message,
            'raw': body,
        }
    except error.HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='ignore')
        return {
            'status': 'error',
            'message': f'HTTPError: {exc.code} {exc.reason}',
            'detail': detail,
        }
    except Exception as exc:
        return {
            'status': 'error',
            'message': str(exc),
        }


if __name__ == '__main__':
    demo_prompt = '你的功能是什么?'
    result = call_qwen(demo_prompt)
    print(json.dumps(result, ensure_ascii=False, indent=2))
