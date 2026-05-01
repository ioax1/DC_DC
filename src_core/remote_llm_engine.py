import json
import os
import time
from urllib import request, error


class RemoteLLMEngine:
    def _resolve_provider_config(self, provider: str, config: dict | None = None):
        config = config or {}
        provider = (provider or 'qwen').lower()
        if provider == 'deepseek':
            return {
                'provider': 'deepseek',
                'api_key': config.get('DEEPSEEK_API_KEY') or os.environ.get('DEEPSEEK_API_KEY') or config.get('QWEN_API_KEY') or os.environ.get('QWEN_API_KEY') or '',
                'base_url': ((config.get('DEEPSEEK_BASE_URL') or os.environ.get('DEEPSEEK_BASE_URL') or config.get('QWEN_BASE_URL') or os.environ.get('QWEN_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1')).rstrip('/'),
                'model': config.get('DEEPSEEK_MODEL') or config.get('AI_MODEL') or os.environ.get('DEEPSEEK_MODEL') or 'deepseek-v3.2',
                'timeout': int(config.get('DEEPSEEK_TIMEOUT') or os.environ.get('DEEPSEEK_TIMEOUT') or config.get('QWEN_TIMEOUT') or os.environ.get('QWEN_TIMEOUT') or 60),
            }
        return {
            'provider': 'qwen',
            'api_key': config.get('QWEN_API_KEY') or os.environ.get('QWEN_API_KEY') or '',
            'base_url': ((config.get('QWEN_BASE_URL') or os.environ.get('QWEN_BASE_URL') or 'https://dashscope.aliyuncs.com/compatible-mode/v1')).rstrip('/'),
            'model': config.get('QWEN_MODEL') or config.get('AI_MODEL') or os.environ.get('QWEN_MODEL') or 'qwen3.5-flash',
            'timeout': int(config.get('QWEN_TIMEOUT') or os.environ.get('QWEN_TIMEOUT') or 60),
        }

    def chat(self, prompt: str, system_prompt: str, provider: str, config: dict | None = None):
        resolved = self._resolve_provider_config(provider, config)
        if not resolved['api_key']:
            raise RuntimeError(f"{provider.upper()} API Key 未配置")
        payload = {
            'model': resolved['model'],
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': prompt},
            ],
            'temperature': 0.3,
            'stream': False,
        }
        req = request.Request(
            f"{resolved['base_url']}/chat/completions",
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json', 'Authorization': f"Bearer {resolved['api_key']}"},
            method='POST'
        )
        started_at = time.perf_counter()
        try:
            with request.urlopen(req, timeout=resolved['timeout']) as resp:
                body = json.loads(resp.read().decode('utf-8'))
            return {
                'content': body['choices'][0]['message']['content'],
                'elapsed_seconds': round(time.perf_counter() - started_at, 2),
                'model': resolved['model'],
                'provider': resolved['provider'],
                'base_url': resolved['base_url'],
            }
        except error.HTTPError as exc:
            detail = exc.read().decode('utf-8', errors='ignore')
            raise RuntimeError(f"{provider.upper()} 接口调用失败: HTTP {exc.code} {exc.reason}; {detail}")
        except Exception as exc:
            raise RuntimeError(f"{provider.upper()} 接口调用失败({round(time.perf_counter() - started_at, 2)}s): {exc}")


remote_llm_engine = RemoteLLMEngine()

