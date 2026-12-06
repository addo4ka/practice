import sys
import sqlite3
import random
from datetime import datetime
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem
from PyQt6.QtCore import QTimer
from window import Ui_MainWindow

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.resize(1200, 750)

        self.phase = 0

        for table in (self.ui.tableEvents, self.ui.tableMeasurements):
            table.horizontalHeader().setVisible(True)

        self.load_events_from_db()
        self.load_measurements_from_db()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.simulate_sensor_data)
        self.timer.start(1000)

    def simulate_sensor_data(self):
        conn = sqlite3.connect("railway.db")
        cursor = conn.cursor()

        threshold = cursor.execute(
            "SELECT threshold FROM settings WHERE id = 1"
        ).fetchone()[0]

        self.phase = (self.phase + 1) % 4

        messages = [
            "Переезд свободен",
            "Поезд приближается",
            "Поезд между датчиками",
            "Поезд проходит второй датчик"
        ]

        if self.phase == 1:
            sensor1 = random.randint(2, threshold)
        else:
            sensor1 = random.randint(threshold + 1, 400)

        if self.phase == 3:
            sensor2 = random.randint(2, threshold)
        else:
            sensor2 = random.randint(threshold + 1, 400)

        occupied = 1 if self.phase != 0 else 0
        angle = 90 if occupied else 0
        alarm = occupied

        time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            INSERT INTO measurements
                (created_at, sensor1, sensor2, occupied, angle, alarm)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (time_now, sensor1, sensor2, occupied, angle, alarm))

        measurement_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO events (measurement_id, message)
            VALUES (?, ?)
        """, (measurement_id, messages[self.phase]))

        conn.commit()
        conn.close()

        self.load_events_from_db()
        self.load_measurements_from_db()

        self.ui.labelSensor1Value.setText(f"{sensor1} см")
        self.ui.labelSensor2Value.setText(f"{sensor2} см")
        self.ui.labelBarrierAngle.setText(f"{angle}°")

        if occupied:
            self.ui.labelBarrierState.setText("Закрыт")
            self.ui.labelBarrierState.setStyleSheet("color: #f38ba8; font-weight: 600;")
        else:
            self.ui.labelBarrierState.setText("Открыт")
            self.ui.labelBarrierState.setStyleSheet("color: #4ade80; font-weight: 600;")

        for label, value in (
            (self.ui.labelSensor1State, sensor1),
            (self.ui.labelSensor2State, sensor2)
        ):
            if value <= threshold:
                label.setText("Занято")
                label.setStyleSheet("color: #f38ba8; font-weight: 600;")
            else:
                label.setText("Свободно")
                label.setStyleSheet("color: #4ade80; font-weight: 600;")

    def load_events_from_db(self):
        conn = sqlite3.connect("railway.db")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT m.created_at, e.message
            FROM measurements m
            JOIN events e ON m.id = e.measurement_id
            ORDER BY m.id DESC
            LIMIT 15
        """)

        rows = cursor.fetchall()
        conn.close()

        self.ui.tableEvents.setRowCount(len(rows))

        for row_idx, row_data in enumerate(rows):
            for col_idx, value in enumerate(row_data):
                self.ui.tableEvents.setItem(
                    row_idx,
                    col_idx,
                    QTableWidgetItem(str(value))
                )
        self.ui.tableEvents.resizeColumnsToContents()

    def load_measurements_from_db(self):
        conn = sqlite3.connect("railway.db")
        cursor = conn.cursor()

        cursor.execute("""
            SELECT created_at, sensor1, sensor2, angle
            FROM measurements
            ORDER BY id DESC
            LIMIT 15
        """)

        rows = cursor.fetchall()
        conn.close()

        self.ui.tableMeasurements.setRowCount(len(rows))

        for row_idx, row_data in enumerate(rows):
            for col_idx, value in enumerate(row_data):
                self.ui.tableMeasurements.setItem(
                    row_idx,
                    col_idx,
                    QTableWidgetItem(str(value))
                )
        self.ui.tableMeasurements.resizeColumnsToContents()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())