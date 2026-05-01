from pathlib import Path
from app import app
from src_core.service import PowerService

service_models = PowerService.get_available_qwen_models()
status = PowerService.get_model_status(app.config, requested_mode='qwen')
client = app.test_client()
resp = client.post('/api/v2/model_mode', json={'mode': 'qwen', 'model': 'qwen3-max'})
with open(r'E:\大���\buck&boost\temp_qwen_model_verify.txt', 'w', encoding='utf-8') as f:
    f.write(f'service_models={service_models}\n')
    f.write(f'default_timeout={app.config.get("QWEN_TIMEOUT")}\n')
    f.write(f'default_model={app.config.get("QWEN_MODEL")}\n')
    f.write(f'status_model={status.get("model")}\n')
    f.write(f'api_status={resp.status_code}\n')
    f.write(f'api_payload={resp.get_json()}\n')
print('DONE')

