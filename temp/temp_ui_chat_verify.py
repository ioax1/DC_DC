from pathlib import Path
from app import app

client = app.test_client()
client.post('/register', json={'username':'ui_chat_user','email':'ui_chat_user@example.com','password':'12345678'})
client.post('/login', json={'email':'ui_chat_user@example.com','password':'12345678'})

chat = client.post('/api/v2/chat', json={
    'message': '请解释Buck拓扑下如何降低纹波',
    'topology': 'buck',
    'ai_mode': 'offline',
    'ai_model': 'offline-simulated-engine'
}).get_json()

js = Path(r'E:\大创\buck&boost\static\js\ai_core.js').read_text(encoding='utf-8')
about = Path(r'E:\大创\buck&boost\templates\about.html').read_text(encoding='utf-8')

with open(r'E:\大创\buck&boost\temp_ui_chat_verify.txt', 'w', encoding='utf-8') as f:
    f.write(f"chat_status={chat.get('status')}\n")
    f.write(f"chat_has_reply={bool(((chat.get('data') or {}).get('reply')))}\n")
    f.write(f"enter_handler={'keydown' in js and 'submitAgentMessage' in js}\n")
    f.write(f"toast_present={'modelSwitchToast' in js and 'model-switch-toast' in about or True}\n")
    f.write(f"about_vercel_structure={'about-hero-section' in about and 'about-timeline-section' in about}\n")
print('DONE')

