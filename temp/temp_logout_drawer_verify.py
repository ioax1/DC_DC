from app import app

client = app.test_client()
out = []
client.post('/register', json={'username':'drawer_user','email':'drawer_user@example.com','password':'12345678'})
client.post('/login', json={'email':'drawer_user@example.com','password':'12345678'})
out.append(f"AUTH_BEFORE_LOGOUT={client.get('/api/auth/status').get_json()}")
out.append(f"LOGOUT_RESPONSE={client.post('/logout').get_json()}")
out.append(f"AUTH_AFTER_LOGOUT={client.get('/api/auth/status').get_json()}")
page = client.get('/').get_data(as_text=True)
out.append(f"HAS_AGENT_FAB={'id=\"agentFab\"' in page}")
out.append(f"HAS_AGENT_DRAWER={'id=\"agentDrawer\"' in page}")
out.append(f"HAS_LOGOUT_BTN={'id=\"logoutBtn\"' in page}")
with open('temp_logout_drawer_verify.txt', 'w', encoding='utf-8') as f:
    f.write('\n'.join(out))
print('DONE')

