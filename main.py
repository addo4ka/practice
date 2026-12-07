import sys
import sqlite3
import random
from datetime import datetime
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QMessageBox
from PyQt6.QtCore import QTimer
from window import Ui_MainWindow


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.resize(1200, 750)

        self.phase = 0
        self.manual_mode = False
        self.current_angle = 0

        for table in (self.ui.tableEvents, self.ui.tableMeasurements):
            table.horizontalHeader().setVisible(True)

        self.load_events_from_db()
        self.load_measurements_from_db()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.simulate_sensor_data)
        self.timer.start(1000)

        self.ui.btnModeAuto.clicked.connect(self.set_auto_mode)
        self.ui.btnModeManual.clicked.connect(self.set_manual_mode)

        self.ui.btnBarrierOpen.clicked.connect(lambda: self.manual_barrier_control(0))
        self.ui.btnBarrierClose.clicked.connect(lambda: self.manual_barrier_control(90))

        self.ui.btnSignal.clicked.connect(self.toggle_signal)
        self.ui.btnBuzzer.clicked.connect(self.toggle_buzzer)

    def set_auto_mode(self):
        self.manual_mode = False
        self.ui.btnBarrierOpen.setEnabled(False)
        self.ui.btnBarrierClose.setEnabled(False)
        self.ui.btnSignal.setEnabled(False)
        self.ui.btnBuzzer.setEnabled(False)
        self.ui.btnSignal.setStyleSheet("")
        self.ui.btnBuzzer.setStyleSheet("")

    def set_manual_mode(self):
        self.manual_mode = True
        self.ui.btnBarrierOpen.setEnabled(True)
        self.ui.btnBarrierClose.setEnabled(True)
        self.ui.btnSignal.setEnabled(True)
        self.ui.btnBuzzer.setEnabled(True)

    def manual_barrier_control(self, angle):
        if not self.manual_mode: return


        if angle == 0:
            conn = sqlite3.connect('railway.db')
            cursor = conn.cursor()
            last_sensor = cursor.execute(
                'SELECT sensor1, sensor2 FROM measurements ORDER BY id DESC LIMIT 1').fetchone()
            conn.close()

            if last_sensor and (last_sensor[0] <= 50 or last_sensor[1] <= 50):
                msg = QMessageBox(self)
                msg.setWindowTitle("Блокировка")
                msg.setText("Нельзя открыть шлагбаум!\nНа переезде находится поезд.")
                msg.setIcon(QMessageBox.Icon.Warning)
                msg.setStyleSheet("""
                                QMessageBox { background-color: #1d1a2b; }
                                QLabel { color: #ffffff; font-size: 14px; }
                                QPushButton { background-color: #262238; color: white; border: 1px solid #2d2942; padding: 5px 15px; border-radius: 5px; }
                                QPushButton:hover { background-color: #7c5cff; }
                            """)
                msg.exec()
                return

        self.current_angle = angle
        self.ui.labelBarrierAngle.setText(f"{angle}°")
        self.ui.labelBarrierState.setText("Открыт" if angle == 0 else "Закрыт")
        color = "#4ade80" if angle == 0 else "#f38ba8"
        self.ui.labelBarrierState.setStyleSheet(f"color: {color}; font-weight: 600;")

    def toggle_signal(self):
        if self.ui.btnSignal.isChecked():
            self.ui.btnSignal.setStyleSheet("background: #f38ba8; color: white; border-radius: 10px;")
            self.ui.ledRed.setStyleSheet("background: #ff0000; border-radius:7px;")
            self.ui.ledGreen.setStyleSheet("background: #5a2a33; border-radius:7px;")
        else:
            self.ui.btnSignal.setStyleSheet("")
            self.ui.ledRed.setStyleSheet("background: #5a2a33; border-radius:7px;")
            self.ui.ledGreen.setStyleSheet("background: #4ade80; border-radius:7px;")

    def toggle_buzzer(self):
        if self.ui.btnBuzzer.isChecked():
            self.ui.btnBuzzer.setStyleSheet("background: #f9e2af; color: black; border-radius: 10px;")
        else:
            self.ui.btnBuzzer.setStyleSheet("")

    def simulate_sensor_data(self):
        conn = sqlite3.connect("railway.db")
        cursor = conn.cursor()
        threshold = cursor.execute("SELECT threshold FROM settings WHERE id = 1").fetchone()[0]

        self.phase = (self.phase + 1) % 4
        messages = ["Переезд свободен", "Поезд приближается", "Поезд между датчиками", "Поезд проходит второй датчик"]

        sensor1 = random.randint(2, threshold) if self.phase == 1 else random.randint(threshold + 1, 400)
        sensor2 = random.randint(2, threshold) if self.phase == 3 else random.randint(threshold + 1, 400)

        occupied = 1 if self.phase != 0 else 0
        alarm = occupied
        time_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        cursor.execute('''
                        INSERT INTO measurements (created_at, sensor1, sensor2, occupied, angle, alarm)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
        time_now, sensor1, sensor2, occupied, self.current_angle if self.manual_mode else (90 if occupied else 0),
        alarm))

        measurement_id = cursor.lastrowid
        cursor.execute('INSERT INTO events (measurement_id, message) VALUES (?, ?)',
                       (measurement_id, messages[self.phase]))
        conn.commit()
        conn.close()

        self.load_events_from_db()
        self.load_measurements_from_db()

        self.ui.labelSensor1Value.setText(f"{sensor1} см")
        self.ui.labelSensor2Value.setText(f"{sensor2} см")

        if not self.manual_mode:
            self.ui.labelBarrierAngle.setText(f"{90 if occupied else 0}°")
            self.ui.labelBarrierState.setText("Закрыт" if occupied else "Открыт")

            if occupied:
                self.ui.ledRed.setStyleSheet("background: #ff0000; border-radius:7px;")
                self.ui.ledGreen.setStyleSheet("background: #5a2a33; border-radius:7px;")
            else:
                self.ui.ledRed.setStyleSheet("background: #5a2a33; border-radius:7px;")
                self.ui.ledGreen.setStyleSheet("background: #4ade80; border-radius:7px;")

        for label, value in ((self.ui.labelSensor1State, sensor1), (self.ui.labelSensor2State, sensor2)):
            if value <= threshold:
                label.setText("Занято")
                label.setStyleSheet("color: #f38ba8; font-weight: 600;")
            else:
                label.setText("Свободно")
                label.setStyleSheet("color: #4ade80; font-weight: 600;")

    def load_events_from_db(self):
        conn = sqlite3.connect("railway.db")
        cursor = conn.cursor()
        cursor.execute(
            '''SELECT m.created_at, e.message FROM measurements m JOIN events e ON m.id = e.measurement_id ORDER BY m.id DESC LIMIT 15''')
        rows = cursor.fetchall()
        conn.close()
        self.ui.tableEvents.setRowCount(len(rows))
        for row_idx, row_data in enumerate(rows):
            for col_idx, value in enumerate(row_data):
                self.ui.tableEvents.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
        self.ui.tableEvents.resizeColumnsToContents()

    def load_measurements_from_db(self):
        conn = sqlite3.connect("railway.db")
        cursor = conn.cursor()
        cursor.execute('''SELECT created_at, sensor1, sensor2, angle FROM measurements ORDER BY id DESC LIMIT 15''')
        rows = cursor.fetchall()
        conn.close()
        self.ui.tableMeasurements.setRowCount(len(rows))
        for row_idx, row_data in enumerate(rows):
            for col_idx, value in enumerate(row_data):
                self.ui.tableMeasurements.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
                self.ui.tableMeasurements.resizeColumnsToContents()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())