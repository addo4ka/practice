import sqlite3
import random
from datetime import datetime
from pathlib import Path


def create_and_fill_db() :
    conn = sqlite3.connect(Path(__file__).with_name('railway.db'))
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY,
            threshold INTEGER
        )
    ''')

    cursor.execute('''
        INSERT OR IGNORE INTO settings (id, threshold)
        VALUES (1, 50)
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS measurements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT,
            sensor1 INTEGER,
            sensor2 INTEGER,
            occupied INTEGER,
            angle INTEGER,
            alarm INTEGER
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            measurement_id INTEGER,
            message TEXT
        )
    ''')

    threshold = cursor.execute(
        'SELECT threshold FROM settings WHERE id = 1'
    ).fetchone()[0]

    messages = [
        "Переезд свободен",
        "Поезд приближается",
        "Поезд между датчиками",
        "Поезд проходит второй датчик"
    ]

    for i in range(20):
        phase = i % 4

        if phase == 1:
            sensor1 = random.randint(2, threshold)
        else:
            sensor1 = random.randint(threshold + 1, 400)

        if phase == 3:
            sensor2 = random.randint(2, threshold)
        else:
            sensor2 = random.randint(threshold + 1, 400)

        occupied = 1 if phase != 0 else 0
        angle = 90 if occupied else 0
        alarm = occupied

        time_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        cursor.execute('''
            INSERT INTO measurements
                (created_at, sensor1, sensor2, occupied, angle, alarm)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (time_now, sensor1, sensor2, occupied, angle, alarm))

        measurement_id = cursor.lastrowid

        cursor.execute('''
            INSERT INTO events (measurement_id, message)
            VALUES (?, ?)
        ''', (measurement_id, messages[phase]))

    conn.commit()

    count_m = cursor.execute(
        'SELECT COUNT(*) FROM measurements'
    ).fetchone()[0]

    count_e = cursor.execute(
        'SELECT COUNT(*) FROM events'
    ).fetchone()[0]

    print(f"Измерений: {count_m}, Событий: {count_e}")
    print("\nПоследние 5 событий:")

    recent_events = cursor.execute('''
        SELECT m.id, m.sensor1, m.sensor2, e.message
        FROM measurements m
        JOIN events e ON m.id = e.measurement_id
        ORDER BY m.id DESC
        LIMIT 5
    ''').fetchall()

    for row in recent_events:
        print(
            f"ID: {row[0]} | "
            f"Датчик 1: {row[1]} | "
            f"Датчик 2: {row[2]} | "
            f"Событие: {row[3]}"
        )

    conn.close()


if __name__ == "__main__":
    create_and_fill_db()