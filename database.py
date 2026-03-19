import sqlite3
import bcrypt
from config import DB_PATH

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            parol TEXT NOT NULL,
            ism TEXT,
            familya TEXT,
            r TEXT NOT NULL,
            c TEXT DEFAULT '#00d4ff',
            lavozim TEXT,
            tabel TEXT,
            bolim TEXT,
            avatar TEXT,
            pin TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            liniya TEXT NOT NULL,
            bolim TEXT NOT NULL,
            holat TEXT DEFAULT 'aktiv',
            start_iso TEXT NOT NULL,
            end_iso TEXT,
            izoh TEXT,
            bajarilgan TEXT,
            izoh_kim TEXT,
            izoh_kim_ism TEXT,
            izoh_vaqt TEXT,
            dasgoh TEXT,
            sarf_qism TEXT,
            sarf_miqdor REAL DEFAULT 0,
            sarf_birlik TEXT,
            ombor_raqam TEXT,
            dur INTEGER DEFAULT 0,
            tavsiya TEXT,
            tavsiya_qoshildi INTEGER DEFAULT 0,
            tahrirlandi INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id TEXT NOT NULL,
            from_key TEXT NOT NULL,
            from_nom TEXT,
            text TEXT,
            img TEXT,
            sig_id INTEGER,
            ts TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS chat_reads (
            message_id INTEGER NOT NULL,
            user_key TEXT NOT NULL,
            PRIMARY KEY (message_id, user_key)
        );

        CREATE TABLE IF NOT EXISTS ombor_mahsulotlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kod TEXT,
            nom TEXT NOT NULL,
            tur TEXT DEFAULT 'Ehtiyot qism',
            son REAL DEFAULT 0,
            min_son REAL DEFAULT 0,
            birlik TEXT DEFAULT 'dona',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS ombor_harakatlar (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            mahsulot_id INTEGER NOT NULL,
            tur TEXT NOT NULL,
            miq REAL DEFAULT 0,
            sana TEXT,
            izoh TEXT,
            kim TEXT
        );

        CREATE TABLE IF NOT EXISTS push_subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_key TEXT NOT NULL,
            endpoint TEXT NOT NULL UNIQUE,
            p256dh TEXT,
            auth TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_signals_holat ON signals(holat);
        CREATE INDEX IF NOT EXISTS idx_signals_bolim ON signals(bolim);
        CREATE INDEX IF NOT EXISTS idx_chat_room ON chat_messages(room_id);
    """)

    # Default foydalanuvchilar
    default_users = [
        ('admin', 'admin123', 'Administrator', None,       'ADMIN', '#ff3355'),
        ('m',     'mpass',    'Bekzod',   'Toshmatov',     'M',     '#00d4ff'),
        ('p',     'ppass',    'Sherzod',  'Nazarov',       'P',     '#ff6b35'),
        ('q',     'qpass',    'Dilnoza',  'Yusupova',      'Q',     '#a78bfa'),
        ('k',     'kpass',    'Kamol',    'Raximov',       'K',     '#7b869e'),
        ('r',     'rpass',    'Rustam',   'Karimov',       'R',     '#34d399'),
        ('b',     'bpass',    'Bobur',    'Mirzayev',      'B',     '#f59e0b'),
        ('s',     'spass',    'Sarvinoz', 'Xoliqova',      'S',     '#e879f9'),
        ('t',     'tpass',    'Temur',    'Abdullayev',    'T',     '#fb923c'),
        ('o',     'opass',    'Otabek',   'Sobirov',       'O',     '#10b981'),
    ]

    for key, parol, ism, familya, r, color in default_users:
        existing = c.execute("SELECT id FROM users WHERE key=?", (key,)).fetchone()
        if not existing:
            hashed = bcrypt.hashpw(parol.encode(), bcrypt.gensalt()).decode()
            c.execute(
                "INSERT INTO users (key,parol,ism,familya,r,c) VALUES (?,?,?,?,?,?)",
                (key, hashed, ism, familya, r, color)
            )

    conn.commit()
    conn.close()
    print("✅ Database tayyor")


def db_to_signal(row):
    if not row:
        return None
    d = dict(row)
    return {
        'id':             d.get('id'),
        'liniya':         d.get('liniya'),
        'bolim':          d.get('bolim'),
        'holat':          d.get('holat'),
        'startISO':       d.get('start_iso'),
        'endISO':         d.get('end_iso'),
        'izoh':           d.get('izoh'),
        'bajarilgan':     d.get('bajarilgan'),
        'izohKim':        d.get('izoh_kim'),
        'izohKimIsm':     d.get('izoh_kim_ism'),
        'izohVaqt':       d.get('izoh_vaqt'),
        'dasgoh':         d.get('dasgoh'),
        'sarfQism':       d.get('sarf_qism'),
        'sarfMiqdor':     d.get('sarf_miqdor', 0),
        'sarfBirlik':     d.get('sarf_birlik'),
        'omborRaqam':     d.get('ombor_raqam'),
        'dur':            d.get('dur', 0),
        'tavsiya':        d.get('tavsiya'),
        'tavsiyaQoshildi': bool(d.get('tavsiya_qoshildi')),
        'tahrirlandi':    bool(d.get('tahrirlandi')),
    }
