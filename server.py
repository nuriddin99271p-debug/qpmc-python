import eventlet
eventlet.monkey_patch()

from flask import Flask, request, jsonify, send_from_directory
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
import jwt
import bcrypt
import sqlite3
import os
import json
from datetime import datetime, timezone
from functools import wraps

from config import PORT, JWT_SECRET, ESP_SECRET
from database import init_db, get_db, db_to_signal

app = Flask(__name__, static_folder='public', static_url_path='')
app.config['SECRET_KEY'] = JWT_SECRET
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# Online foydalanuvchilar
online_users = {}

ROL_INFO = {
    'ADMIN': {'canClose':'MPQ','canCall':True, 'isAdmin':True},
    'M':     {'canClose':'M',  'canCall':True, 'isAdmin':False},
    'P':     {'canClose':'P',  'canCall':True, 'isAdmin':False, 'isIshlab':True},
    'Q':     {'canClose':'Q',  'canCall':True, 'isAdmin':False},
    'K':     {'canClose':'',   'canCall':False,'isAdmin':False},
    'R':     {'canClose':'',   'canCall':False,'isAdmin':False,'isReja':True},
    'B':     {'canClose':'P',  'canCall':True, 'isAdmin':False,'isBajaruvchi':True,'isIshlab':True},
    'S':     {'canClose':'Q',  'canCall':False,'isAdmin':False,'isSifat':True},
    'T':     {'canClose':'M',  'canCall':False,'isAdmin':False,'isBoshTexnik':True},
    'O':     {'canClose':'',   'canCall':False,'isAdmin':False,'isOmbor':True},
}

# ═══ AUTH DECORATOR ═══
def auth_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '')
        if not token:
            return jsonify({'error': 'Token kerak'}), 401
        try:
            user = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
            request.user = user
        except Exception:
            return jsonify({'error': "Token noto'g'ri"}), 401
        return f(*args, **kwargs)
    return decorated

def now_iso():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')

# ═══ AUTH ═══
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json or {}
    username = (data.get('username') or '').strip().lower()
    parol    = (data.get('parol')    or '').strip()

    if not username or not parol:
        return jsonify({'error': 'Username va parol kerak'}), 400

    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE key=?', (username,)).fetchone()
    conn.close()

    if not user:
        return jsonify({'error': "Username yoki parol noto'g'ri"}), 401

    if not bcrypt.checkpw(parol.encode(), user['parol'].encode()):
        return jsonify({'error': "Username yoki parol noto'g'ri"}), 401

    rol_info = ROL_INFO.get(user['r'], {})
    payload = {
        'key':     user['key'],
        'n':       user['ism'] or '',
        'familya': user['familya'] or '',
        'r':       user['r'],
        'c':       user['c'] or '#00d4ff',
        'lavozim': user['lavozim'] or '',
        **rol_info
    }
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    return jsonify({'token': token, 'user': payload})

# ═══ USERS ═══
@app.route('/api/users', methods=['GET'])
@auth_required
def get_users():
    conn = get_db()
    users = conn.execute(
        'SELECT key,ism,familya,r,c,lavozim,tabel,bolim FROM users'
    ).fetchall()
    conn.close()
    return jsonify([dict(u) for u in users])

@app.route('/api/users/<key>', methods=['PUT'])
@auth_required
def update_user(key):
    if not request.user.get('isAdmin') and request.user.get('key') != key:
        return jsonify({'error': "Ruxsat yo'q"}), 403
    data = request.json or {}
    conn = get_db()
    conn.execute(
        'UPDATE users SET ism=?,familya=?,lavozim=?,tabel=?,bolim=? WHERE key=?',
        (data.get('ism'), data.get('familya'), data.get('lavozim'),
         data.get('tabel'), data.get('bolim'), key)
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/users/<key>/parol', methods=['PUT'])
@auth_required
def update_parol(key):
    if not request.user.get('isAdmin') and request.user.get('key') != key:
        return jsonify({'error': "Ruxsat yo'q"}), 403
    parol = (request.json or {}).get('parol', '')
    if len(parol) < 3:
        return jsonify({'error': 'Parol kamida 3 belgi'}), 400
    hashed = bcrypt.hashpw(parol.encode(), bcrypt.gensalt()).decode()
    conn = get_db()
    conn.execute('UPDATE users SET parol=? WHERE key=?', (hashed, key))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/users/<key>/avatar', methods=['PUT'])
@auth_required
def update_avatar(key):
    if request.user.get('key') != key and not request.user.get('isAdmin'):
        return jsonify({'error': "Ruxsat yo'q"}), 403
    avatar = (request.json or {}).get('avatar')
    conn = get_db()
    conn.execute('UPDATE users SET avatar=? WHERE key=?', (avatar, key))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})

@app.route('/api/users/<key>/avatar', methods=['GET'])
@auth_required
def get_avatar(key):
    conn = get_db()
    user = conn.execute('SELECT avatar FROM users WHERE key=?', (key,)).fetchone()
    conn.close()
    return jsonify({'avatar': user['avatar'] if user else None})

# ═══ SIGNALS ═══
@app.route('/api/signals', methods=['GET'])
@auth_required
def get_signals():
    conn = get_db()
    rows = conn.execute(
        'SELECT * FROM signals ORDER BY start_iso DESC LIMIT 500'
    ).fetchall()
    conn.close()
    return jsonify([db_to_signal(r) for r in rows])

@app.route('/api/signals', methods=['POST'])
@auth_required
def create_signal():
    data = request.json or {}
    liniya = data.get('liniya')
    bolim  = data.get('bolim')
    if not liniya or not bolim:
        return jsonify({'error': 'liniya va bolim kerak'}), 400

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO signals (liniya,bolim,holat,start_iso) VALUES (?,?,'aktiv',?)",
        (liniya, bolim, now_iso())
    )
    conn.commit()
    signal = db_to_signal(conn.execute('SELECT * FROM signals WHERE id=?', (cur.lastrowid,)).fetchone())
    conn.close()

    socketio.emit('signal:new', signal)
    return jsonify(signal)

@app.route('/api/signals/<int:sid>/izoh', methods=['PUT'])
@auth_required
def add_izoh(sid):
    data = request.json or {}
    conn = get_db()
    row = conn.execute('SELECT * FROM signals WHERE id=?', (sid,)).fetchone()
    if not row:
        conn.close()
        return jsonify({'error': 'Signal topilmadi'}), 404

    start = datetime.fromisoformat(row['start_iso'].replace(' ', 'T'))
    dur = int((datetime.now(timezone.utc) - start.replace(tzinfo=timezone.utc)).total_seconds() / 60)

    user = request.user
    kim_ism = user.get('n','') + (' ' + user.get('familya','') if user.get('familya') else '')

    conn.execute("""
        UPDATE signals SET
            holat='arxiv', end_iso=?, izoh=?, bajarilgan=?,
            izoh_kim=?, izoh_kim_ism=?, izoh_vaqt=?,
            dasgoh=?, sarf_qism=?, sarf_miqdor=?,
            sarf_birlik=?, ombor_raqam=?, tavsiya=?, dur=?
        WHERE id=?
    """, (
        now_iso(),
        data.get('izoh'), data.get('bajarilgan'),
        user.get('key'), kim_ism, now_iso(),
        data.get('dasgoh'), data.get('sarfQism'),
        data.get('sarfMiqdor', 0), data.get('sarfBirlik'),
        data.get('omborRaqam'), data.get('tavsiya'), dur, sid
    ))
    conn.commit()
    signal = db_to_signal(conn.execute('SELECT * FROM signals WHERE id=?', (sid,)).fetchone())
    conn.close()

    socketio.emit('signal:updated', signal)
    return jsonify(signal)

@app.route('/api/signals/<int:sid>/holat', methods=['PUT'])
@auth_required
def update_holat(sid):
    holat = (request.json or {}).get('holat')
    conn = get_db()
    conn.execute('UPDATE signals SET holat=? WHERE id=?', (holat, sid))
    conn.commit()
    signal = db_to_signal(conn.execute('SELECT * FROM signals WHERE id=?', (sid,)).fetchone())
    conn.close()
    socketio.emit('signal:updated', signal)
    return jsonify(signal)

# ═══ CHAT ═══
@app.route('/api/chat/<room_id>', methods=['GET'])
@auth_required
def get_chat(room_id):
    conn = get_db()
    msgs = conn.execute("""
        SELECT m.*, GROUP_CONCAT(r.user_key) as read_by
        FROM chat_messages m
        LEFT JOIN chat_reads r ON m.id = r.message_id
        WHERE m.room_id = ?
        GROUP BY m.id
        ORDER BY m.ts ASC LIMIT 100
    """, (room_id,)).fetchall()
    conn.close()
    return jsonify([{
        'id': m['id'], 'roomId': m['room_id'],
        'from': m['from_key'], 'fromN': m['from_nom'],
        'text': m['text'] or '', 'img': m['img'],
        'sigId': m['sig_id'], 'ts': m['ts'],
        'read': m['read_by'].split(',') if m['read_by'] else []
    } for m in msgs])

@app.route('/api/chat/<room_id>', methods=['POST'])
@auth_required
def send_chat(room_id):
    data   = request.json or {}
    user   = request.user
    from_nom = user.get('n','') + (' ' + user.get('familya','') if user.get('familya') else '')

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO chat_messages (room_id,from_key,from_nom,text,img,sig_id,ts) VALUES (?,?,?,?,?,?,?)",
        (room_id, user.get('key'), from_nom,
         data.get('text',''), data.get('img'), data.get('sigId'), now_iso())
    )
    mid = cur.lastrowid
    conn.execute('INSERT OR IGNORE INTO chat_reads (message_id,user_key) VALUES (?,?)', (mid, user.get('key')))
    conn.commit()
    conn.close()

    msg = {
        'id': mid, 'roomId': room_id,
        'from': user.get('key'), 'fromN': from_nom,
        'text': data.get('text',''), 'img': data.get('img'),
        'sigId': data.get('sigId'), 'ts': now_iso(),
        'read': [user.get('key')]
    }
    socketio.emit('chat:message', msg, to=room_id)
    return jsonify(msg)

@app.route('/api/chat/<room_id>/read', methods=['POST'])
@auth_required
def mark_read(room_id):
    message_ids = (request.json or {}).get('messageIds', [])
    conn = get_db()
    for mid in message_ids:
        conn.execute('INSERT OR IGNORE INTO chat_reads (message_id,user_key) VALUES (?,?)',
                     (mid, request.user.get('key')))
    conn.commit()
    conn.close()
    socketio.emit('chat:read', {'userKey': request.user.get('key'), 'messageIds': message_ids}, to=room_id)
    return jsonify({'ok': True})

# ═══ OMBOR ═══
@app.route('/api/ombor', methods=['GET'])
@auth_required
def get_ombor():
    conn = get_db()
    list_ = conn.execute('SELECT * FROM ombor_mahsulotlar ORDER BY nom').fetchall()
    hars  = conn.execute('SELECT * FROM ombor_harakatlar ORDER BY sana DESC').fetchall()
    conn.close()

    result = []
    for m in list_:
        m = dict(m)
        result.append({
            'id': m['id'], 'kod': m['kod'], 'nom': m['nom'],
            'tur': m['tur'], 'son': m['son'],
            'minSon': m['min_son'], 'birlik': m['birlik'],
            'harakatlar': [
                {'id':h['id'],'tur':h['tur'],'miq':h['miq'],
                 'sana':h['sana'],'izoh':h['izoh'],'kim':h['kim']}
                for h in hars if h['mahsulot_id'] == m['id']
            ]
        })
    return jsonify(result)

@app.route('/api/ombor', methods=['POST'])
@auth_required
def add_ombor():
    u = request.user
    if not u.get('isAdmin') and u.get('r') != 'O':
        return jsonify({'error': "Ruxsat yo'q"}), 403
    d = request.json or {}
    conn = get_db()
    cur = conn.execute(
        'INSERT INTO ombor_mahsulotlar (kod,nom,tur,son,min_son,birlik) VALUES (?,?,?,?,?,?)',
        (d.get('kod'), d.get('nom'), d.get('tur','Ehtiyot qism'),
         d.get('son',0), d.get('minSon',0), d.get('birlik','dona'))
    )
    conn.commit()
    conn.close()
    return jsonify({'id': cur.lastrowid, 'ok': True})

@app.route('/api/ombor/<int:mid>/harakat', methods=['POST'])
@auth_required
def ombor_harakat(mid):
    u = request.user
    if not u.get('isAdmin') and u.get('r') not in ('O', 'M'):
        return jsonify({'error': "Ruxsat yo'q"}), 403
    d   = request.json or {}
    tur = d.get('tur', 'chiqim')
    miq = float(d.get('miq', 0))
    kim = u.get('n','') + (' ' + u.get('familya','') if u.get('familya') else '')

    conn = get_db()
    conn.execute(
        'INSERT INTO ombor_harakatlar (mahsulot_id,tur,miq,sana,izoh,kim) VALUES (?,?,?,?,?,?)',
        (mid, tur, miq, d.get('sana', now_iso()[:10]), d.get('izoh'), kim)
    )
    delta = miq if tur == 'kirim' else -miq
    conn.execute('UPDATE ombor_mahsulotlar SET son=MAX(0,son+?) WHERE id=?', (delta, mid))
    conn.commit()
    conn.close()
    socketio.emit('ombor:updated')
    return jsonify({'ok': True})

# ═══ ESP HTTP ═══
@app.route('/api/esp/signal', methods=['POST'])
def esp_signal():
    d = request.json or {}
    if d.get('secret') != ESP_SECRET:
        return jsonify({'error': "Secret noto'g'ri"}), 403
    liniya = d.get('liniya')
    bolim  = d.get('bolim')
    if not liniya or not bolim:
        return jsonify({'error': 'liniya va bolim kerak'}), 400

    conn = get_db()
    cur = conn.execute(
        "INSERT INTO signals (liniya,bolim,holat,start_iso) VALUES (?,?,'aktiv',?)",
        (liniya, bolim, now_iso())
    )
    conn.commit()
    signal = db_to_signal(conn.execute('SELECT * FROM signals WHERE id=?', (cur.lastrowid,)).fetchone())
    conn.close()

    socketio.emit('signal:new', signal)
    return jsonify({'ok': True, 'id': signal['id']})

# ═══ SOCKET.IO ═══
@socketio.on('connect')
def on_connect(auth):
    token = (auth or {}).get('token', '')
    try:
        user = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
        online_users[user['key']] = {'key': user['key'], 'n': user.get('n'), 'r': user.get('r')}
        socketio.emit('users:online', list(online_users.values()))
    except Exception:
        return False

@socketio.on('disconnect')
def on_disconnect():
    token = (request.args or {}).get('token', '')
    try:
        user = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
        online_users.pop(user['key'], None)
        socketio.emit('users:online', list(online_users.values()))
    except Exception:
        pass

@socketio.on('chat:join')
def on_chat_join(room_id):
    join_room(room_id)

@socketio.on('chat:leave')
def on_chat_leave(room_id):
    leave_room(room_id)

# ═══ FRONTEND ═══
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    if path and os.path.exists(os.path.join('public', path)):
        return send_from_directory('public', path)
    return send_from_directory('public', 'index.html')

# ═══ ISHGA TUSHIRISH ═══
if __name__ == '__main__':
    init_db()
    port = int(os.environ.get('PORT', PORT))
    print(f"✅ QPMC Server: http://0.0.0.0:{port}")
    socketio.run(app, host='0.0.0.0', port=port, debug=False, allow_unsafe_werkzeug=True)
