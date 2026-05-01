from app import app
from src_core.service import PowerService

client = app.test_client()
status = PowerService.get_model_status(app.config, requested_mode='deepseek')
client.post('/register', json={'username':'model_report_user','email':'model_report_user@example.com','password':'12345678'})
client.post('/login', json={'email':'model_report_user@example.com','password':'12345678'})
mode_resp = client.post('/api/v2/model_mode', json={'mode':'deepseek','model':'deepseek-r1'})
report_resp = client.post('/api/v2/report/save_current', json={'topology':'buck','Vin':'48','Vout':'12','Iout':'5','Fs':'100','ai_mode':'deepseek','ai_model':'deepseek-r1','format':'markdown'})
with open(r'E:\大创\buck&boost\temp_multi_model_verify.txt', 'w', encoding='utf-8') as f:
    f.write(f'available_models={[item["id"] for item in PowerService.get_available_ai_models()]}\n')
    f.write(f'deepseek_status={status}\n')
    f.write(f'mode_resp={mode_resp.status_code} {mode_resp.get_json()}\n')
    report_json = report_resp.get_json() or {}
    body = (((report_json.get("data") or {}).get("report") or {}).get("body") or '')
    f.write(f'report_contains_model={"deepseek-r1" in body and "模型适用场景" in body}\n')
print('DONE')

