from app import app

client = app.test_client()
client.post('/register', json={'username':'chat_mode_user','email':'chat_mode_user@example.com','password':'12345678'})
client.post('/login', json={'email':'chat_mode_user@example.com','password':'12345678'})

checks = {}
checks['switch_to_deepseek'] = client.post('/api/v2/model_mode', json={'mode':'deepseek','model':'deepseek-v3.2'}).get_json()
checks['switch_to_qwen'] = client.post('/api/v2/model_mode', json={'mode':'qwen','model':'qwen3.5-flash'}).get_json()
checks['offline_chat'] = client.post('/api/v2/chat', json={'message':'请介绍帕累托前沿图和参数灵敏度分析图', 'topology':'buck', 'ai_mode':'offline', 'ai_model':'offline-simulated-engine'}).get_json()
checks['figure_brief'] = client.get('/api/v2/figures/buck').get_json()
with open(r'E:\大创\buck&boost\temp_chat_and_mode_verify.txt', 'w', encoding='utf-8') as f:
    f.write(f"deepseek_ok={checks['switch_to_deepseek'].get('status') == 'success'}\n")
    f.write(f"qwen_ok={checks['switch_to_qwen'].get('status') == 'success'}\n")
    f.write(f"offline_chat_has_reply={bool(((checks['offline_chat'].get('data') or {}).get('reply')))}\n")
    f.write(f"offline_chat_mentions_pareto={'帕累托' in (((checks['offline_chat'].get('data') or {}).get('reply')) or '')}\n")
    f.write(f"figure_brief_keys={list((((checks['figure_brief'].get('data') or {}).get('brief')) or {}).keys())}\n")
print('DONE')

