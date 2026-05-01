from pathlib import Path

text = Path(r'E:\大创\buck&boost\static\js\ai_core.js').read_text(encoding='utf-8')
checks = {
    'selected_model_dataset': "qwenModelSelect.dataset.selectedModel" in text,
    'mode_change_with_model': "setModelMode(this.value, qwenModelSelect ? qwenModelSelect.value : 'qwen3.5-plus')" in text,
    'qwen_model_change_binding': "qwenModelSelect.addEventListener('change'" in text,
    'timeout_copy': '请求超时 60 秒' in text,
    'qwen_models_copy': 'qwen3.5-plus' in text and 'qwen3-max' in text,
}
with open(r'E:\大创\buck&boost\temp_qwen_frontend_check.txt', 'w', encoding='utf-8') as f:
    for k, v in checks.items():
        f.write(f'{k}={v}\n')
print('DONE')

