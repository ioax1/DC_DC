from pathlib import Path

text = Path(r'E:\大创\buck&boost\static\js\ai_core.js').read_text(encoding='utf-8')
checks = {
    'mode_change_binding': "aiModeSelect.addEventListener('change'" in text,
    'agent_open_binding': "agentFab.addEventListener('click'" in text,
    'agent_close_binding': "agentDrawerClose.addEventListener('click'" in text,
    'logout_binding': "logoutBtn.addEventListener('click'" in text,
    'set_model_mode_impl': "async function setModelMode(mode)" in text,
}
with open(r'E:\大创\buck&boost\temp_frontend_binding_check.txt', 'w', encoding='utf-8') as f:
    for key, value in checks.items():
        f.write(f'{key}={value}\n')
print('DONE')

