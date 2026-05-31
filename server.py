#!/usr/bin/env python3
import sqlite3
import json
import os
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'accordion.db')

VALID_AGE_GROUPS = ('儿童', '青少年', '成人', '老年')
VALID_LEVELS = ('启蒙', '初级', '中级', '高级', '演奏级')
VALID_STYLES = ('古典', '民族', '流行', '探戈', '其他')
VALID_STATUSES = ('学习中', '已掌握', '暂停')

LEVEL_ORDER = {lv: i for i, lv in enumerate(VALID_LEVELS)}

def validate_enum(field_name, value, valid_set):
    if value not in valid_set:
        raise ValueError(f'{field_name} 值无效: "{value}"，允许值: {"/".join(valid_set)}')

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nickname TEXT NOT NULL,
        age_group TEXT NOT NULL CHECK(age_group IN ('儿童','青少年','成人','老年')),
        level TEXT NOT NULL CHECK(level IN ('启蒙','初级','中级','高级','演奏级')),
        join_date TEXT NOT NULL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS pieces (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        piece_name TEXT NOT NULL,
        composer TEXT,
        style TEXT NOT NULL CHECK(style IN ('古典','民族','流行','探戈','其他')),
        status TEXT NOT NULL CHECK(status IN ('学习中','已掌握','暂停')),
        start_date TEXT NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(id)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS performances (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        date TEXT NOT NULL,
        location TEXT NOT NULL
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS performance_students (
        performance_id INTEGER NOT NULL,
        student_id INTEGER NOT NULL,
        PRIMARY KEY (performance_id, student_id),
        FOREIGN KEY (performance_id) REFERENCES performances(id),
        FOREIGN KEY (student_id) REFERENCES students(id)
    )''')
    conn.commit()
    conn.close()

class Handler(BaseHTTPRequestHandler):
    def _set_headers(self, content_type='application/json', status=200):
        self.send_response(status)
        self.send_header('Content-type', content_type)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        if path == '/' or path == '/index.html':
            self._serve_static('index.html')
            return
        if path == '/app.js':
            self._serve_static('app.js', 'application/javascript')
            return
        if path == '/style.css':
            self._serve_static('style.css', 'text/css')
            return

        try:
            if path == '/api/students':
                data = self._get_students()
            elif path == '/api/pieces':
                data = self._get_pieces(query)
            elif path == '/api/performances':
                data = self._get_performances(query)
            elif path == '/api/student/stat':
                data = self._get_student_stat(query)
            elif path == '/api/monthly/style-stats':
                data = self._get_monthly_style_stats()
            else:
                self._set_headers(status=404)
                self.wfile.write(json.dumps({'error': 'Not Found'}).encode())
                return
            self._set_headers()
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
        except Exception as e:
            self._set_headers(status=500)
            self.wfile.write(json.dumps({'error': str(e)}, ensure_ascii=False).encode())

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        data = json.loads(body) if body else {}

        try:
            if path == '/api/students':
                result = self._add_student(data)
            elif path == '/api/pieces':
                result = self._add_piece(data)
            elif path == '/api/performances':
                result = self._add_performance(data)
            else:
                self._set_headers(status=404)
                self.wfile.write(json.dumps({'error': 'Not Found'}).encode())
                return
            self._set_headers(status=201)
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode())
        except Exception as e:
            self._set_headers(status=400)
            self.wfile.write(json.dumps({'error': str(e)}, ensure_ascii=False).encode())

    def do_PUT(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        data = json.loads(body) if body else {}

        try:
            if path.startswith('/api/pieces/'):
                piece_id = int(path.split('/')[-1])
                result = self._update_piece(piece_id, data)
            elif path.startswith('/api/students/'):
                student_id = int(path.split('/')[-1])
                result = self._update_student(student_id, data)
            else:
                self._set_headers(status=404)
                self.wfile.write(json.dumps({'error': 'Not Found'}).encode())
                return
            self._set_headers()
            self.wfile.write(json.dumps(result, ensure_ascii=False).encode())
        except Exception as e:
            self._set_headers(status=400)
            self.wfile.write(json.dumps({'error': str(e)}, ensure_ascii=False).encode())

    def do_DELETE(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            if path.startswith('/api/students/'):
                student_id = int(path.split('/')[-1])
                self._delete_student(student_id)
            elif path.startswith('/api/pieces/'):
                piece_id = int(path.split('/')[-1])
                self._delete_piece(piece_id)
            elif path.startswith('/api/performances/'):
                perf_id = int(path.split('/')[-1])
                self._delete_performance(perf_id)
            else:
                self._set_headers(status=404)
                self.wfile.write(json.dumps({'error': 'Not Found'}).encode())
                return
            self._set_headers()
            self.wfile.write(json.dumps({'success': True}, ensure_ascii=False).encode())
        except Exception as e:
            self._set_headers(status=400)
            self.wfile.write(json.dumps({'error': str(e)}, ensure_ascii=False).encode())

    def _serve_static(self, filename, content_type='text/html'):
        filepath = os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)
        if os.path.exists(filepath):
            self._set_headers(content_type)
            with open(filepath, 'rb') as f:
                self.wfile.write(f.read())
        else:
            self._set_headers(status=404)
            self.wfile.write(b'Not Found')

    def _get_students(self):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM students ORDER BY join_date DESC')
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows

    def _add_student(self, data):
        required = ['nickname', 'age_group', 'level', 'join_date']
        for k in required:
            if k not in data:
                raise ValueError(f'缺少必要字段: {k}')
        validate_enum('年龄组', data['age_group'], VALID_AGE_GROUPS)
        validate_enum('级别', data['level'], VALID_LEVELS)
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('INSERT INTO students (nickname, age_group, level, join_date) VALUES (?,?,?,?)',
                  (data['nickname'], data['age_group'], data['level'], data['join_date']))
        conn.commit()
        new_id = c.lastrowid
        conn.close()
        return {'id': new_id, **data}

    def _update_student(self, student_id, data):
        if 'age_group' in data:
            validate_enum('年龄组', data['age_group'], VALID_AGE_GROUPS)
        if 'level' in data:
            validate_enum('级别', data['level'], VALID_LEVELS)
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT level FROM students WHERE id=?', (student_id,))
        row = c.fetchone()
        if not row:
            conn.close()
            raise ValueError('学员不存在')
        if 'level' in data:
            current_level = row['level']
            if LEVEL_ORDER[data['level']] <= LEVEL_ORDER[current_level]:
                conn.close()
                raise ValueError(f'级别只能晋升，当前级别: {current_level}，不能降级或保持为: {data["level"]}')
        fields = []
        values = []
        for k in ['nickname', 'age_group', 'level', 'join_date']:
            if k in data:
                fields.append(f'{k}=?')
                values.append(data[k])
        values.append(student_id)
        c.execute(f'UPDATE students SET {", ".join(fields)} WHERE id=?', values)
        conn.commit()
        conn.close()
        return {'id': student_id, **data}

    def _delete_student(self, student_id):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('DELETE FROM performance_students WHERE student_id=?', (student_id,))
        c.execute('DELETE FROM pieces WHERE student_id=?', (student_id,))
        c.execute('DELETE FROM students WHERE id=?', (student_id,))
        conn.commit()
        conn.close()

    def _get_pieces(self, query):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        sql = '''SELECT pieces.*, students.nickname as student_name 
                 FROM pieces LEFT JOIN students ON pieces.student_id = students.id'''
        params = []
        if 'student_id' in query:
            sql += ' WHERE pieces.student_id = ?'
            params.append(int(query['student_id'][0]))
        sql += ' ORDER BY pieces.start_date DESC'
        c.execute(sql, params)
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        return rows

    def _add_piece(self, data):
        required = ['student_id', 'piece_name', 'style', 'status', 'start_date']
        for k in required:
            if k not in data:
                raise ValueError(f'缺少必要字段: {k}')
        validate_enum('风格', data['style'], VALID_STYLES)
        validate_enum('学习状态', data['status'], VALID_STATUSES)
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('INSERT INTO pieces (student_id, piece_name, composer, style, status, start_date) VALUES (?,?,?,?,?,?)',
                  (data['student_id'], data['piece_name'], data.get('composer', ''),
                   data['style'], data['status'], data['start_date']))
        conn.commit()
        new_id = c.lastrowid
        conn.close()
        return {'id': new_id, **data}

    def _update_piece(self, piece_id, data):
        if 'style' in data:
            validate_enum('风格', data['style'], VALID_STYLES)
        if 'status' in data:
            validate_enum('学习状态', data['status'], VALID_STATUSES)
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        fields = []
        values = []
        for k in ['piece_name', 'composer', 'style', 'status', 'start_date']:
            if k in data:
                fields.append(f'{k}=?')
                values.append(data[k])
        values.append(piece_id)
        c.execute(f'UPDATE pieces SET {", ".join(fields)} WHERE id=?', values)
        conn.commit()
        conn.close()
        return {'id': piece_id, **data}

    def _delete_piece(self, piece_id):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('DELETE FROM pieces WHERE id=?', (piece_id,))
        conn.commit()
        conn.close()

    def _get_performances(self, query=None):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        sql = 'SELECT p.* FROM performances p'
        params = []
        if query and 'student_id' in query:
            student_id = int(query['student_id'][0])
            sql += ' JOIN performance_students ps ON p.id = ps.performance_id WHERE ps.student_id = ?'
            params.append(student_id)
        sql += ' ORDER BY p.date DESC'
        c.execute(sql, params)
        perfs = [dict(r) for r in c.fetchall()]
        for p in perfs:
            c.execute('''SELECT s.* FROM students s
                         JOIN performance_students ps ON s.id = ps.student_id
                         WHERE ps.performance_id = ?''', (p['id'],))
            p['students'] = [dict(r) for r in c.fetchall()]
        conn.close()
        return perfs

    def _add_performance(self, data):
        required = ['name', 'date', 'location', 'student_ids']
        for k in required:
            if k not in data:
                raise ValueError(f'缺少必要字段: {k}')
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('INSERT INTO performances (name, date, location) VALUES (?,?,?)',
                  (data['name'], data['date'], data['location']))
        perf_id = c.lastrowid
        for sid in data['student_ids']:
            c.execute('INSERT INTO performance_students (performance_id, student_id) VALUES (?,?)',
                      (perf_id, sid))
        conn.commit()
        conn.close()
        return {'id': perf_id, **data}

    def _delete_performance(self, perf_id):
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute('DELETE FROM performance_students WHERE performance_id=?', (perf_id,))
        c.execute('DELETE FROM performances WHERE id=?', (perf_id,))
        conn.commit()
        conn.close()

    def _get_student_stat(self, query):
        if 'student_id' not in query:
            raise ValueError('缺少 student_id 参数')
        student_id = int(query['student_id'][0])
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('SELECT * FROM students WHERE id=?', (student_id,))
        student = c.fetchone()
        if not student:
            raise ValueError('学员不存在')
        c.execute('SELECT COUNT(*) as cnt FROM pieces WHERE student_id=? AND status="已掌握"', (student_id,))
        mastered = c.fetchone()['cnt']
        c.execute('SELECT * FROM pieces WHERE student_id=? AND status="学习中" ORDER BY start_date DESC', (student_id,))
        learning = [dict(r) for r in c.fetchall()]
        conn.close()
        return {
            'student': dict(student),
            'mastered_count': mastered,
            'learning_pieces': learning
        }

    def _get_monthly_style_stats(self):
        now = datetime.now()
        month_start = now.strftime('%Y-%m-01')
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        c = conn.cursor()
        c.execute('''SELECT style, COUNT(*) as count FROM pieces 
                     WHERE start_date >= ? 
                     GROUP BY style 
                     ORDER BY count DESC''', (month_start,))
        rows = [dict(r) for r in c.fetchall()]
        conn.close()
        style_order = ['古典', '民族', '流行', '探戈', '其他']
        result = []
        for s in style_order:
            found = next((r for r in rows if r['style'] == s), None)
            result.append({'style': s, 'count': found['count'] if found else 0})
        return {'month': now.strftime('%Y年%m月'), 'stats': result}

    def log_message(self, format, *args):
        pass

def main():
    init_db()
    port = 4927
    server = HTTPServer(('localhost', port), Handler)
    print(f'手风琴培训管理系统启动: http://localhost:{port}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
        print('\n服务器已停止')

if __name__ == '__main__':
    main()
