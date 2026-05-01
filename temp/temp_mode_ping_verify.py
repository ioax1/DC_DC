from app import app

client = app.test_client()
client.post('/register', json={'username':'mode_ping_user','email':'mode_ping_user@example.com','password':'12345678'})
client.post('/login', json={'email':'mode_ping_user@example.com','password':'12345678'})

mode_ds = client.post('/api/v2/model_mode', json={'mode':'deepseek','model':'deepseek-v3.2'}).get_json()
ping_ds = client.post('/api/v2/model_ping', json={'ai_mode':'deepseek','ai_model':'deepseek-v3.2','prompt':'请回复：DeepSeek联通正常'}).get_json()
mode_qw = client.post('/api/v2/model_mode', json={'mode':'qwen','model':'qwen3.5-flash'}).get_json()
with open(r'E:\大创\buck&boost\temp_mode_ping_verify.txt', 'w', encoding='utf-8') as f:
    f.write(f"deepseek_mode={(mode_ds.get('data') or {}).get('selected_mode')}\n")
    f.write(f"deepseek_ping_status={ping_ds.get('status')}\n")
    f.write(f"deepseek_ping_provider={((ping_ds.get('data') or {}).get('provider'))}\n")
    f.write(f"qwen_mode_model={(mode_qw.get('data') or {}).get('model')}\n")
print('DONE')

