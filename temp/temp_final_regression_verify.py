from app import app

client = app.test_client()
client.post('/register', json={'username':'final_reg_user','email':'final_reg_user@example.com','password':'12345678'})
client.post('/login', json={'email':'final_reg_user@example.com','password':'12345678'})

results = {}
results['mode_deepseek'] = client.post('/api/v2/model_mode', json={'mode':'deepseek','model':'deepseek-v3.2'}).get_json()
results['mode_qwen'] = client.post('/api/v2/model_mode', json={'mode':'qwen','model':'qwen3.5-flash'}).get_json()
results['mode_offline'] = client.post('/api/v2/model_mode', json={'mode':'offline','model':'offline-simulated-engine'}).get_json()
results['chat_offline'] = client.post('/api/v2/chat', json={'message':'请解释帕累托前沿图', 'topology':'buck', 'ai_mode':'offline', 'ai_model':'offline-simulated-engine'}).get_json()
results['chat_deepseek'] = client.post('/api/v2/chat', json={'message':'请介绍Boost设计重点', 'topology':'boost', 'ai_mode':'deepseek', 'ai_model':'deepseek-v3.2'}).get_json()
results['figures_boost'] = client.get('/api/v2/figures/boost').get_json()
with open(r'E:\大创\buck&boost\temp_final_regression_verify.txt', 'w', encoding='utf-8') as f:
    f.write(f"deepseek_mode_status={(results['mode_deepseek'].get('data') or {}).get('selected_mode')}\n")
    f.write(f"qwen_mode_model={(results['mode_qwen'].get('data') or {}).get('model')}\n")
    f.write(f"offline_mode_model={(results['mode_offline'].get('data') or {}).get('model')}\n")
    f.write(f"offline_chat_has_reply={bool(((results['chat_offline'].get('data') or {}).get('reply')))}\n")
    f.write(f"deepseek_chat_mode={((results['chat_deepseek'].get('data') or {}).get('model_status') or {}).get('selected_mode')}\n")
    f.write(f"boost_brief_keys={list((((results['figures_boost'].get('data') or {}).get('brief')) or {}).keys())}\n")
print('DONE')

