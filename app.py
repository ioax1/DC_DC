import os
import logging
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory, redirect, url_for, session
from src_core.service import PowerService
from src_core.circuit import PowerEngine
from src_core.auth import auth_service

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'buckboost-local-secret-key')

# Configuration
UPLOAD_FOLDER = 'uploads'
FIGURES_FOLDER = 'figures'
RESULTS_FOLDER = 'results'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['QWEN_MODEL'] = os.environ.get('QWEN_MODEL', 'qwen3.5-plus')
app.config['AI_MODEL'] = os.environ.get('AI_MODEL', 'offline-simulated-engine')
app.config['QWEN_BASE_URL'] = os.environ.get('QWEN_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
app.config['QWEN_API_KEY'] = os.environ.get('QWEN_API_KEY', '')
app.config['DEEPSEEK_BASE_URL'] = os.environ.get('DEEPSEEK_BASE_URL', app.config['QWEN_BASE_URL'])
app.config['DEEPSEEK_API_KEY'] = os.environ.get('DEEPSEEK_API_KEY', app.config['QWEN_API_KEY'])
app.config['DEEPSEEK_MODEL'] = os.environ.get('DEEPSEEK_MODEL', 'deepseek-v3.2')
app.config['DEEPSEEK_TIMEOUT'] = int(os.environ.get('DEEPSEEK_TIMEOUT', os.environ.get('QWEN_TIMEOUT', '60')))
app.config['MYSQL_HOST'] = os.environ.get('MYSQL_HOST', '127.0.0.1')
app.config['MYSQL_PORT'] = int(os.environ.get('MYSQL_PORT', '3306'))
app.config['MYSQL_USER'] = os.environ.get('MYSQL_USER', 'root')
app.config['MYSQL_PASSWORD'] = os.environ.get('MYSQL_PASSWORD', '123')
app.config['MYSQL_DATABASE'] = os.environ.get('MYSQL_DATABASE', 'buckboost_ai')
app.config['USE_MYSQL'] = os.environ.get('USE_MYSQL', 'false')
app.config['AI_MODE'] = os.environ.get('AI_MODE', 'offline')
app.config['QWEN_TIMEOUT'] = int(os.environ.get('QWEN_TIMEOUT', '60'))
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(FIGURES_FOLDER, exist_ok=True)
os.makedirs(RESULTS_FOLDER, exist_ok=True)

auth_service.init_app(app)
logger.info('Auth storage backend initialized.')


def get_current_user():
    user_id = session.get('user_id')
    if not user_id:
        return None
    return auth_service.get_user_by_id(user_id)


def build_dashboard_context():
    current_user = get_current_user()
    return {
        'current_user': current_user,
        'is_authenticated': bool(current_user),
        'model_status': PowerService.get_model_status(app.config, requested_mode=app.config.get('AI_MODE', 'offline')),
        'figure_catalog': PowerService.get_figure_catalog(FIGURES_FOLDER),
        'year': datetime.now().year,
    }

def login_required_json(view_func):
    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if not get_current_user():
            return jsonify({'status': 'error', 'message': '请先登录后再使用该功能。'}), 401
        return view_func(*args, **kwargs)
    return wrapper

@app.route('/')
def index():
    return render_template('about.html', **build_dashboard_context())

@app.route('/dashboard')
def dashboard_page():
    return render_template('ai_dashboard.html', **build_dashboard_context())

@app.route('/legacy_dashboard')
def legacy_index():
    return redirect(url_for('dashboard_page'))

@app.route('/about')
def about_page():
    return render_template('about.html', **build_dashboard_context())

@app.route('/manual')
def manual_page():
    return render_template('manual.html', **build_dashboard_context())

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'GET':
        return render_template('login.html', **build_dashboard_context())

    payload = request.get_json(silent=True) or request.form.to_dict()
    result = auth_service.login_user(payload)
    if result.get('status') == 'success':
        session['user_id'] = result['user']['id']
    return jsonify(result), (200 if result.get('status') == 'success' else 400)

@app.route('/register', methods=['GET', 'POST'])
def register_page():
    if request.method == 'GET':
        return render_template('register.html', **build_dashboard_context())

    payload = request.get_json(silent=True) or request.form.to_dict()
    result = auth_service.register_user(payload)
    if result.get('status') == 'success':
        session['user_id'] = result['user']['id']
    return jsonify(result), (200 if result.get('status') == 'success' else 400)

@app.route('/logout', methods=['POST'])
def logout_page():
    session.pop('user_id', None)
    return jsonify({'status': 'success', 'message': '已安全退出登录。'})

@app.route('/api/auth/status')
def auth_status():
    user = get_current_user()
    return jsonify({'status': 'success', 'authenticated': bool(user), 'user': user})

@app.route('/calculate', methods=['POST'])
def calculate():
    """
    Legacy Buck Calculation Route.
    Now delegates to the unified PowerEngine.
    """
    try:
        # 1. Adapt Input
        params = request.json or request.form.to_dict()
        circuit_params = {
            'topology': 'buck',
            'Vin': float(params.get('Vin', 0)),
            'Vout': float(params.get('Vout', 0)),
            'Iout': float(params.get('Iout', 0)),
            'Fs': float(params.get('Fs', 0)) # kHz
        }
        
        # 2. Execute Logic via New Core
        result = PowerEngine.simulate('buck', circuit_params)
        
        # 3. Adapt Output to match Legacy Format exactly
        return jsonify({
            '占空比': round(result['duty_cycle'], 4),
            '电感电流纹波(ΔIL)': round(result['loss_breakdown']['magnetic'], 4), # Crude approximation or placeholder 
            '电感值(L)': round(result['inductor_val'], 2),
            '电容值(C)': round(result['capacitor_val'], 2),
            '二极管平均电流': 0.0, # Not computed in simulate but available in object if needed. simulate returns dict.
            '开关管峰值电流': 0.0,
            '效率(η)': round(result['efficiency'], 2),
            '电压纹波(%)': round(result['ripple'], 4)
        })
    except Exception as e:
        logger.error(f"Error in legacy calc: {e}")
        return jsonify({"error": str(e)})

@app.route('/calculate_boost', methods=['POST'])
def calculate_boost_route():
    """
    Legacy Boost Calculation Route.
    """
    try:
        params = request.json or request.form.to_dict()
        circuit_params = {
            'topology': 'boost',
            'Vin': float(params.get('Vin', 0)),
            'Vout': float(params.get('Vout', 0)),
            'Iout': float(params.get('Iout', 0)),
            'Fs': float(params.get('Fs', 0))
        }
        
        result = PowerEngine.simulate('boost', circuit_params)
        
        return jsonify({
            '占空比': round(result['duty_cycle'], 4),
            '电感电流纹波(ΔIL)': 0.0,
            '电感值(L)': round(result['inductor_val'], 2),
            '电容值(C)': round(result['capacitor_val'], 2),
            '二极管平均电流': 0.0,
            '开关管峰值电流': 0.0,
            '效率(η)': round(result['efficiency'], 2),
            '电压纹波(%)': round(result['ripple'], 4)
        })
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route('/calculate_flyback', methods=['POST'])
def calculate_flyback_route():
    try:
        params = request.json or request.form.to_dict()
        circuit_params = {
            'topology': 'flyback',
            'Vin': float(params.get('Vin', 0)),
            'Vout': float(params.get('Vout', 0)),
            'Iout': float(params.get('Iout', 0)),
            'Fs': float(params.get('Fs', 0))
        }
        result = PowerEngine.simulate('flyback', circuit_params)
        return jsonify({
            '占空比': round(result['duty_cycle'], 4),
            '效率(η)': round(result['efficiency'], 2),
            '电压纹波(%)': round(result['ripple'], 4)
        })
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route('/calculate_forward', methods=['POST'])
def calculate_forward_route():
    try:
        params = request.json or request.form.to_dict()
        circuit_params = {
            'topology': 'forward',
            'Vin': float(params.get('Vin', 0)),
            'Vout': float(params.get('Vout', 0)),
            'Iout': float(params.get('Iout', 0)),
            'Fs': float(params.get('Fs', 0))
        }
        result = PowerEngine.simulate('forward', circuit_params)
        return jsonify({
            '占空比': round(result['duty_cycle'], 4),
            '效率(η)': round(result['efficiency'], 2),
            '电压纹波(%)': round(result['ripple'], 4)
        })
    except Exception as e:
        return jsonify({"error": str(e)})

@app.route('/optimize', methods=['POST'])
def optimize():
    try:
        solutions = PowerService.get_optimization_results(os.path.join(RESULTS_FOLDER, 'top_solutions.json'))
        if not solutions:
            return jsonify({'status': 'error', 'message': '暂无 Buck 优化结果，请先运行 main_buck.py 生成数据。'})
        return jsonify({'status': 'success', 'solutions': solutions})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/optimize_boost', methods=['POST'])
def optimize_boost():
    try:
        solutions = PowerService.get_optimization_results(os.path.join(RESULTS_FOLDER, 'boost_top_solutions.json'))
        if not solutions:
            return jsonify({'status': 'error', 'message': '暂无 Boost 优化结果，请先运行 main_boost.py 生成数据。'})
        return jsonify({'status': 'success', 'solutions': solutions})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/optimize_flyback', methods=['POST'])
def optimize_flyback():
    try:
        solutions = PowerService.get_optimization_results(os.path.join(RESULTS_FOLDER, 'flyback', 'top_solutions.json'))
        if not solutions:
            return jsonify({'status': 'error', 'message': '暂无 Flyback 优化结果，请先运行 main_flyback_forward.py 生成数据。'})
        return jsonify({'status': 'success', 'solutions': solutions})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/optimize_forward', methods=['POST'])
def optimize_forward():
    try:
        solutions = PowerService.get_optimization_results(os.path.join(RESULTS_FOLDER, 'forward', 'top_solutions.json'))
        if not solutions:
            return jsonify({'status': 'error', 'message': '暂无 Forward 优化结果，请先运行 main_flyback_forward.py 生成数据。'})
        return jsonify({'status': 'success', 'solutions': solutions})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)})

@app.route('/figures/<path:filename>')
def serve_figure(filename):
    return send_from_directory(FIGURES_FOLDER, filename)

@app.route('/static/images/<path:filename>')
def serve_image(filename):
    return send_from_directory(os.path.join('static', 'images'), filename)

# --- New 2026 AI Routes ---

import math

def sanitize_for_json(obj):
    """
    Recursively replace NaN and Infinity with None (null in JSON)
    to ensure browser compatibility.
    """
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    elif isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [sanitize_for_json(v) for v in obj]
    return obj

def normalize_analysis_payload(data):
    data = data or {}
    clean_data = {}
    required_fields = ['Vin', 'Vout', 'Iout', 'Fs']
    topology = str(data.get('topology', 'buck')).lower()
    if topology not in {'buck', 'boost', 'flyback', 'forward'}:
        raise ValueError('topology 仅支持 buck、boost、flyback 或 forward')
    clean_data['topology'] = topology
    clean_data['ai_mode'] = str(data.get('ai_mode', app.config.get('AI_MODE', 'offline'))).lower()
    if clean_data['ai_mode'] not in {'offline', 'qwen', 'deepseek'}:
        raise ValueError('ai_mode 仅支持 offline、qwen 或 deepseek')
    clean_data['ai_model'] = str(data.get('ai_model', app.config.get('AI_MODEL', PowerService.get_default_model_for_mode(clean_data['ai_mode']))))
    if clean_data['ai_model'] == 'offline-simulated-engine' and clean_data['ai_mode'] != 'offline':
        clean_data['ai_model'] = PowerService.get_default_model_for_mode(clean_data['ai_mode'])
    for field in required_fields:
        if field not in data:
            raise ValueError(f'缺少必要参数: {field}')
        try:
            clean_data[field] = float(data[field])
        except (ValueError, TypeError):
            raise ValueError(f'参数格式错误: {field}={data[field]}')
    if clean_data['Vin'] <= 0 or clean_data['Vout'] <= 0 or clean_data['Iout'] <= 0 or clean_data['Fs'] <= 0:
        raise ValueError('Vin、Vout、Iout、Fs 必须大于 0')
    for k, v in data.items():
        if k not in required_fields:
            clean_data[k] = v
    return clean_data

@app.route('/api/v2/model_mode', methods=['GET', 'POST'])
def model_mode():
    if request.method == 'GET':
        return jsonify({'status': 'success', 'data': PowerService.get_model_status(app.config, requested_mode=app.config.get('AI_MODE', 'offline'))})
    payload = request.get_json(silent=True) or request.form.to_dict()
    mode = str(payload.get('mode', app.config.get('AI_MODE', 'offline'))).lower()
    model = str(payload.get('model', app.config.get('AI_MODEL', app.config.get('QWEN_MODEL', 'offline-simulated-engine')))).strip()
    valid_models = {item['id'] for item in PowerService.get_available_ai_models()}
    if mode not in {'offline', 'deepseek', 'qwen'}:
        return jsonify({'status': 'error', 'message': '模式仅支持 offline、deepseek 或 qwen'}), 400
    if model and model not in valid_models:
        return jsonify({'status': 'error', 'message': '当前模型不在支持列表中'}), 400
    if mode == 'qwen' and model not in PowerService.get_available_qwen_models():
        return jsonify({'status': 'error', 'message': 'Qwen 模式下模型仅支持 qwen3.5-flash、qwen3.5-plus 或 qwen3-max'}), 400
    if mode == 'deepseek' and model not in PowerService.get_available_deepseek_models():
        return jsonify({'status': 'error', 'message': 'DeepSeek 模式下模型仅支持 deepseek-v3.2 或 deepseek-r1'}), 400
    if mode == 'offline':
        model = 'offline-simulated-engine'
    app.config['AI_MODE'] = mode
    app.config['AI_MODEL'] = model
    if mode == 'qwen':
        app.config['QWEN_MODEL'] = model
    return jsonify({'status': 'success', 'data': PowerService.get_model_status(app.config, requested_mode=mode)})

@app.route('/api/v2/analyze', methods=['POST'])
@login_required_json
def ai_analyze():
    """
    The new Flagship API Endpoint.
    Returns rich data including DeepSeek Reasoning.
    """
    try:
        data = {}
        if request.is_json:
            data = request.get_json()
        else:
            try:
                data = request.form.to_dict()
                if not data and request.data:
                    import json
                    data = json.loads(request.data)
            except:
                pass

        data = data or {}
        clean_data = normalize_analysis_payload(data)

        logger.info('Calling PowerService for topology=%s mode=%s', clean_data.get('topology'), clean_data.get('ai_mode'))
        analysis = PowerService.analyze_circuit(clean_data, app.config)
        logger.info('Analysis result keys: %s', list(analysis.keys()))

        if 'error' in analysis:
            return jsonify({'status': 'error', 'message': analysis['error']}), 500

        current_user = get_current_user()
        if current_user:
            auth_service.save_analysis_history(current_user['id'], clean_data, analysis)

        # Sanitize before sending
        safe_analysis = sanitize_for_json(analysis)

        return jsonify({
            'status': 'success',
            'data': safe_analysis
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        logger.exception('AI Analysis failed')
        return jsonify({'status': 'error', 'message': f'服务器异常: {str(e)}'}), 500

@app.route('/api/user/history')
def user_history():
    user = get_current_user()
    if not user:
        return jsonify({'status': 'error', 'message': '请先登录后查看历史记录。'}), 401
    return jsonify({'status': 'success', 'data': auth_service.list_history(user['id'])})

@app.route('/api/user/reports')
def user_reports():
    user = get_current_user()
    if not user:
        return jsonify({'status': 'error', 'message': '请先登录后查看报告。'}), 401
    return jsonify({'status': 'success', 'data': auth_service.list_reports(user['id'])})

@app.route('/api/v2/report', methods=['POST'])
@login_required_json
def create_report():
    user = get_current_user()
    payload = request.get_json(silent=True) or {}
    report_format = str(payload.get('format', 'markdown')).lower()
    try:
        clean_payload = normalize_analysis_payload(payload)
    except ValueError as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 400
    analysis = PowerService.analyze_circuit(clean_payload, app.config)
    if 'error' in analysis:
        return jsonify({'status': 'error', 'message': analysis['error']}), 400
    report = PowerService.build_report(clean_payload, analysis, report_format=report_format)
    save_result = auth_service.save_report(user['id'] if user else None, report['title'], report['body'], report_format=report_format) if payload.get('save_report') else {'status': 'success'}
    return jsonify({'status': 'success', 'data': {'report': report, 'save_result': save_result}})

@app.route('/api/v2/recommendations', methods=['POST'])
@login_required_json
def get_recommendations():
    payload = request.get_json(silent=True) or {}
    try:
        clean_payload = normalize_analysis_payload(payload)
    except ValueError as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 400
    analysis = PowerService.analyze_circuit(clean_payload, app.config)
    if 'error' in analysis:
        return jsonify({'status': 'error', 'message': analysis['error']}), 400
    return jsonify({'status': 'success', 'data': PowerService.generate_parameter_recommendations(clean_payload, analysis)})

@app.route('/api/v2/figures/<topology>')
def get_figure_metadata(topology):
    return jsonify({
        'status': 'success',
        'data': {
            **PowerService.get_topology_visual_assets(topology, FIGURES_FOLDER),
            'brief': PowerService.get_topology_visual_brief(topology)
        }
    })

@app.route('/workspace')
def workspace_page():
    if not get_current_user():
        return redirect(url_for('login_page'))
    return render_template('workspace.html', **build_dashboard_context())

@app.route('/api/v2/qwen_ping', methods=['POST'])
@login_required_json
def qwen_ping():
    payload = request.get_json(silent=True) or {}
    prompt = str(payload.get('prompt', '请仅回复：Qwen 联通正常'))
    try:
        from src_core.qwen_engine import qwen_engine
        result = qwen_engine.ping(prompt, app.config)
        return jsonify({'status': 'success', 'data': result})
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 500

@app.route('/api/v2/report/save_current', methods=['POST'])
@login_required_json
def save_current_report():
    payload = request.get_json(silent=True) or {}
    report_format = str(payload.get('format', 'markdown')).lower()
    try:
        clean_payload = normalize_analysis_payload(payload)
    except ValueError as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 400
    analysis = PowerService.analyze_circuit(clean_payload, app.config)
    if 'error' in analysis:
        return jsonify({'status': 'error', 'message': analysis['error']}), 400
    report = PowerService.build_report(clean_payload, analysis, report_format=report_format)
    user = get_current_user()
    save_result = auth_service.save_report(user['id'], report['title'], report['body'], report_format=report_format)
    return jsonify({'status': 'success', 'data': {'report': report, 'save_result': save_result}})

@app.route('/api/v2/chat', methods=['POST'])
@login_required_json
def chat_with_assistant():
    payload = request.get_json(silent=True) or {}
    try:
        result = PowerService.build_chat_reply(payload, app.config)
        return jsonify({'status': 'success', 'data': result})
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 500

@app.route('/api/v2/model_ping', methods=['POST'])
@login_required_json
def model_ping():
    payload = request.get_json(silent=True) or {}
    prompt = str(payload.get('prompt', '请简洁回复：模型联通正常'))
    mode = str(payload.get('ai_mode', app.config.get('AI_MODE', 'offline'))).lower()
    model = str(payload.get('ai_model', app.config.get('AI_MODEL', PowerService.get_default_model_for_mode(mode))))
    runtime_config = {**app.config, 'AI_MODEL': model, 'QWEN_MODEL': model if mode == 'qwen' else app.config.get('QWEN_MODEL'), 'DEEPSEEK_MODEL': model if mode == 'deepseek' else app.config.get('DEEPSEEK_MODEL')}
    try:
        if mode == 'qwen':
            from src_core.qwen_engine import qwen_engine
            result = qwen_engine.ping(prompt, runtime_config)
            return jsonify({'status': 'success', 'data': result})
        if mode == 'deepseek':
            from src_core.deepseek_engine import deepseek_core
            result = deepseek_core.generate_remote_reply(prompt, runtime_config, model_name=model)
            return jsonify({'status': 'success', 'data': result})
        result = PowerService.build_chat_reply({'message': prompt, 'ai_mode': 'offline', 'ai_model': 'offline-simulated-engine'}, runtime_config)
        return jsonify({'status': 'success', 'data': {'content': result.get('reply', ''), 'model': 'offline-simulated-engine', 'provider': 'offline'}})
    except Exception as exc:
        return jsonify({'status': 'error', 'message': str(exc)}), 500

if __name__ == '__main__':

    app.run(debug=True, port=8888)
