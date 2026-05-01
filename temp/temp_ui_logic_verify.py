from app import app

client = app.test_client()
results = []
results.append(f"HOME_GUEST={client.get('/').status_code}")
register = client.post('/register', json={'username':'ui_fix_user','email':'ui_fix_user@example.com','password':'12345678'})
results.append(f"REGISTER={register.status_code}")
login = client.post('/login', json={'email':'ui_fix_user@example.com','password':'12345678'})
results.append(f"LOGIN={login.status_code}")
home = client.get('/')
text = home.get_data(as_text=True)
results.append(f"HOME_AUTH={home.status_code}")
results.append(f"SNAPSHOT_AUTH_TEXT_OK={'当前已登录，可立即启动分析' in text}")
results.append(f"AGENT_BUTTON_OK={'id=\"agentFab\"' in text and 'id=\"agentDrawer\"' in text}")
results.append(f"MANUAL={client.get('/manual').status_code}")
results.append(f"ABOUT={client.get('/about').status_code}")
with open('temp_ui_logic_verify.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(results))
print('DONE')

