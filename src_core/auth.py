import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any, List
from werkzeug.security import check_password_hash, generate_password_hash


class AuthService:
    """学生项目默认使用 SQLite；若显式启用 MySQL 且可连接，则使用 MySQL。"""

    def __init__(self):
        self.app = None
        self.sqlite_path = Path(__file__).resolve().parents[1] / 'data' / 'local_users.db'
        self.storage_backend = 'unknown'

    def init_app(self, app):
        self.app = app
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_schema()

    def _mysql_available(self):
        try:
            import pymysql  # noqa: F401
            return True
        except Exception:
            return False

    def _adapt_query(self, query: str, use_mysql: bool) -> str:
        return query.replace('?', '%s') if use_mysql else query

    def _ensure_mysql_database(self):
        import pymysql
        conn = pymysql.connect(
            host=self.app.config.get('MYSQL_HOST', '127.0.0.1'),
            port=int(self.app.config.get('MYSQL_PORT', 3306)),
            user=self.app.config.get('MYSQL_USER', 'root'),
            password=self.app.config.get('MYSQL_PASSWORD', '123'),
            charset='utf8mb4',
            autocommit=True,
            cursorclass=pymysql.cursors.DictCursor,
        )
        try:
            with conn.cursor() as cursor:
                db_name = self.app.config.get('MYSQL_DATABASE', 'buckboost_ai')
                cursor.execute(f'CREATE DATABASE IF NOT EXISTS `{db_name}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci')
        finally:
            conn.close()

    def _get_mysql_connection(self):
        import pymysql
        self._ensure_mysql_database()
        return pymysql.connect(
            host=self.app.config.get('MYSQL_HOST', '127.0.0.1'),
            port=int(self.app.config.get('MYSQL_PORT', 3306)),
            user=self.app.config.get('MYSQL_USER', 'root'),
            password=self.app.config.get('MYSQL_PASSWORD', '123'),
            database=self.app.config.get('MYSQL_DATABASE', 'buckboost_ai'),
            charset='utf8mb4',
            autocommit=True,
            cursorclass=pymysql.cursors.DictCursor,
        )

    def _get_sqlite_connection(self):
        conn = sqlite3.connect(self.sqlite_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _should_use_mysql(self):
        if not self.app:
            return False
        return str(self.app.config.get('USE_MYSQL', 'false')).lower() in {'1', 'true', 'yes', 'on'}

    def _execute(self, query, args=(), fetchone=False, fetchall=False, write=False):
        if self._should_use_mysql() and self._mysql_available():
            conn = None
            try:
                conn = self._get_mysql_connection()
                self.storage_backend = 'mysql'
                with conn.cursor() as cursor:
                    cursor.execute(self._adapt_query(query, True), args)
                    if write:
                        conn.commit()
                    if fetchone:
                        return cursor.fetchone()
                    if fetchall:
                        return cursor.fetchall()
                    return None
            except Exception as exc:
                self.storage_backend = 'sqlite-fallback'
                if self.app:
                    self.app.logger.warning('MySQL unavailable, fallback to SQLite: %s', exc)
            finally:
                try:
                    if conn:
                        conn.close()
                except Exception:
                    pass

        self.storage_backend = 'sqlite'
        conn = self._get_sqlite_connection()
        try:
            cursor = conn.cursor()
            cursor.execute(self._adapt_query(query, False), args)
            if write:
                conn.commit()
            if fetchone:
                row = cursor.fetchone()
                return dict(row) if row else None
            if fetchall:
                return [dict(item) for item in cursor.fetchall()]
            return None
        finally:
            conn.close()

    def _ensure_schema(self):
        user_sql = (
            'CREATE TABLE IF NOT EXISTS users ('
            'id INTEGER PRIMARY KEY AUTOINCREMENT,'
            'username VARCHAR(64) NOT NULL UNIQUE,'
            'email VARCHAR(128) NOT NULL UNIQUE,'
            'password_hash VARCHAR(255) NOT NULL,'
            'created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP'
            ')'
        )
        history_sql = (
            'CREATE TABLE IF NOT EXISTS analysis_history ('
            'id INTEGER PRIMARY KEY AUTOINCREMENT,'
            'user_id INTEGER,'
            'topology VARCHAR(32) NOT NULL,'
            'vin REAL,'
            'vout REAL,'
            'iout REAL,'
            'fs REAL,'
            'efficiency REAL,'
            'ripple REAL,'
            'summary TEXT,'
            'created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP'
            ')'
        )
        report_sql = (
            'CREATE TABLE IF NOT EXISTS saved_reports ('
            'id INTEGER PRIMARY KEY AUTOINCREMENT,'
            'user_id INTEGER,'
            'title VARCHAR(128) NOT NULL,'
            'report_body TEXT NOT NULL,'
            'report_format VARCHAR(32) DEFAULT "markdown",'
            'created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP'
            ')'
        )
        self._execute(user_sql, write=True)
        self._execute(history_sql, write=True)
        self._execute(report_sql, write=True)
        try:
            self._execute('ALTER TABLE saved_reports ADD COLUMN report_format VARCHAR(32) DEFAULT "markdown"', write=True)
        except Exception:
            pass

    def get_storage_backend(self):
        return self.storage_backend

    def get_user_by_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        if not user_id:
            return None
        user = self._execute('SELECT id, username, email, created_at FROM users WHERE id = ?', (user_id,), fetchone=True)
        return user

    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        if not email:
            return None
        user = self._execute('SELECT * FROM users WHERE email = ?', (email,), fetchone=True)
        return user

    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        if not username:
            return None
        return self._execute('SELECT * FROM users WHERE username = ?', (username,), fetchone=True)

    def register_user(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        username = (payload or {}).get('username', '').strip()
        email = (payload or {}).get('email', '').strip()
        password = (payload or {}).get('password', '')

        if len(username) < 2:
            return {'status': 'error', 'message': '用户名至少需要 2 个字符。'}
        if '@' not in email:
            return {'status': 'error', 'message': '请输入有效邮箱地址。'}
        if len(password) < 6:
            return {'status': 'error', 'message': '密码至少需要 6 位。'}
        if self.get_user_by_username(username):
            return {'status': 'error', 'message': '该用户名已被占用，请更换用户名。', 'field': 'username'}
        if self.get_user_by_email(email):
            return {'status': 'error', 'message': '该邮箱已注册，请直接登录或更换邮箱。', 'field': 'email'}

        pwd_hash = generate_password_hash(password)
        try:
            self._execute(
                'INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)',
                (username, email, pwd_hash),
                write=True
            )
        except Exception:
            return {'status': 'error', 'message': '用户名或邮箱已存在，请更换后重试。'}
        user = self.get_user_by_email(email)
        return {'status': 'success', 'message': '注册成功，已自动登录。', 'user': self._sanitize_user(user)}

    def login_user(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        email = (payload or {}).get('email', '').strip()
        password = (payload or {}).get('password', '')
        user = self.get_user_by_email(email)
        if not user or not check_password_hash(user['password_hash'], password):
            return {'status': 'error', 'message': '邮箱或密码错误。'}
        return {'status': 'success', 'message': '登录成功。', 'user': self._sanitize_user(user)}

    def save_analysis_history(self, user_id: Optional[int], payload: Dict[str, Any], analysis: Dict[str, Any]) -> None:
        if not user_id:
            return
        metrics = (analysis or {}).get('design_metrics', {})
        self._execute(
            'INSERT INTO analysis_history (user_id, topology, vin, vout, iout, fs, efficiency, ripple, summary) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                user_id,
                str((payload or {}).get('topology', 'buck')),
                float((payload or {}).get('Vin', 0) or 0),
                float((payload or {}).get('Vout', 0) or 0),
                float((payload or {}).get('Iout', 0) or 0),
                float((payload or {}).get('Fs', 0) or 0),
                float(metrics.get('efficiency', 0) or 0),
                float(metrics.get('ripple', 0) or 0),
                str((analysis or {}).get('optimization_hint', ''))[:500],
            ),
            write=True
        )

    def list_history(self, user_id: Optional[int], limit: int = 20) -> List[Dict[str, Any]]:
        if not user_id:
            return []
        rows = self._execute(
            'SELECT id, topology, vin, vout, iout, fs, efficiency, ripple, summary, created_at FROM analysis_history WHERE user_id = ? ORDER BY id DESC LIMIT ?',
            (user_id, int(limit)),
            fetchall=True
        )
        return rows or []

    def save_report(self, user_id: Optional[int], title: str, report_body: str, report_format: str = 'markdown') -> Dict[str, Any]:
        if not user_id:
            return {'status': 'error', 'message': '请先登录后再保存报告。'}
        self._execute(
            'INSERT INTO saved_reports (user_id, title, report_body, report_format) VALUES (?, ?, ?, ?)',
            (user_id, title[:128], report_body, report_format[:32]),
            write=True
        )
        return {'status': 'success', 'message': '报告已保存。'}

    def list_reports(self, user_id: Optional[int], limit: int = 20) -> List[Dict[str, Any]]:
        if not user_id:
            return []
        rows = self._execute(
            'SELECT id, title, report_body, report_format, created_at FROM saved_reports WHERE user_id = ? ORDER BY id DESC LIMIT ?',
            (user_id, int(limit)),
            fetchall=True
        )
        return rows or []

    def _sanitize_user(self, user: Optional[Dict[str, Any]]):
        if not user:
            return None
        return {
            'id': user['id'],
            'username': user['username'],
            'email': user['email'],
            'created_at': user.get('created_at') if isinstance(user, dict) else None,
        }


auth_service = AuthService()

