import sys
import sqlite3
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem, QMessageBox

from window import Ui_MainWindow
from serial_connection import ArduinoConnection, PORT

DB_PATH = Path(__file__).with_name("railway.db")
PHASES = ["Переезд свободен", "Поезд приближается",
          "Поезд между датчиками", "Поезд проходит второй датчик"]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)
        self.resize(1200, 750)
        self.connection = None
        self.data = None
        self.last_event = None
        self.last_received = 0.0
        self.next_retry = 0.0
        self.notice_until = 0.0
        self.db = sqlite3.connect(DB_PATH, timeout=1)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS settings (
                id INTEGER PRIMARY KEY, threshold INTEGER
            );
            INSERT OR IGNORE INTO settings (id, threshold) VALUES (1, 50);
            CREATE TABLE IF NOT EXISTS measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT, sensor1 INTEGER, sensor2 INTEGER,
                occupied INTEGER, angle INTEGER, alarm INTEGER
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                measurement_id INTEGER, message TEXT
            );
        """)

        for table in (self.ui.tableEvents, self.ui.tableMeasurements):
            table.horizontalHeader().setVisible(True)
        self.load_tables()

        buttons = {self.ui.btnModeAuto: "A", self.ui.btnModeManual: "M",
                   self.ui.btnBarrierOpen: "O", self.ui.btnBarrierClose: "C"}
        for button, command in buttons.items():
            button.clicked.connect(
                lambda checked=False, cmd=command: self.send_command(cmd)
            )
        for button in (self.ui.btnSignal, self.ui.btnBuzzer):
            button.setCheckable(True)
            button.clicked.connect(
                lambda checked: self.send_command("S" if checked else "Q")
            )
            button.setToolTip(
                "Включить или выключить общую сигнализацию, включая зуммер. "
                "Доступно в ручном режиме при свободном переезде."
            )
        self.show_no_data()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_arduino)
        self.timer.start(50)

    def show_notice(self, text):
        print(text)
        self.notice_until = time.monotonic() + 3
        self.statusBar().showMessage(text)

    def show_no_data(self):
        self.data = None
        for label in (self.ui.labelSensor1Value, self.ui.labelSensor2Value,
                      self.ui.labelBarrierAngle):
            label.setText("—")
        for label in (self.ui.labelSensor1State, self.ui.labelSensor2State,
                      self.ui.labelBarrierState):
            label.setText("Нет данных")
            label.setStyleSheet("color: #9893b0;")
        self.ui.ledRed.setStyleSheet("background:#5a2a33; border-radius:7px;")
        self.ui.ledGreen.setStyleSheet("background:#254436; border-radius:7px;")
        self.ui.btnSignal.setChecked(False)
        self.ui.btnBuzzer.setChecked(False)
        for button in (self.ui.btnModeAuto, self.ui.btnModeManual,
                       self.ui.btnBarrierOpen, self.ui.btnBarrierClose,
                       self.ui.btnSignal, self.ui.btnBuzzer):
            button.setEnabled(False)

    def disconnect_arduino(self, reason):
        if self.connection is not None:
            try:
                self.connection.close()
            except OSError:
                pass
        self.connection = None
        self.last_event = None
        self.show_no_data()
        self.next_retry = time.monotonic() + 3
        self.show_notice(reason + "; повторное подключение через 3 с")

    def poll_arduino(self):
        now = time.monotonic()
        if self.connection is None:
            if now < self.next_retry:
                return
            try:
                self.connection = ArduinoConnection()
                self.last_received = now
                self.show_notice(f"Порт {PORT} открыт. Ожидание Arduino…")
            except OSError as error:
                self.disconnect_arduino(f"Не удалось открыть {PORT}: {error}")
            return

        try:
            messages = self.connection.read_messages()
        except OSError as error:
            self.disconnect_arduino(f"Ошибка связи: {error}")
            return

        changed = False
        for kind, value in messages:
            if kind == "data":
                try:
                    self.save_measurement(value)
                except sqlite3.Error as error:
                    self.timer.stop()
                    self.disconnect_arduino(f"Ошибка базы данных: {error}")
                    self.statusBar().showMessage("Ошибка БД. Перезапусти приложение после исправления.")
                    return
                self.last_received = time.monotonic()
                self.data = value
                self.update_indicators()
                changed = True
            elif kind == "ready":
                self.last_event = None
                self.show_no_data()
                self.show_notice("Arduino перезапущена. Ожидание измерений…")
            elif kind == "err":
                descriptions = {
                    "MANUAL_REQUIRED": "Сначала включи ручной режим",
                    "OCCUPIED_OR_FAULT": "Команда заблокирована: переезд занят или ошибка датчика",
                    "UNKNOWN_COMMAND": "Arduino не распознала команду"
                }
                self.show_notice(descriptions.get(value, value))
            elif kind == "ok":
                self.show_notice(f"Arduino приняла команду {value}")
            elif kind == "invalid":
                self.show_notice(f"Повреждённое сообщение пропущено: {value}")
        if changed:
            try:
                self.load_tables()
            except sqlite3.Error as error:
                self.show_notice(f"Не удалось загрузить историю: {error}")
        if time.monotonic() - self.last_received > 5:
            self.disconnect_arduino("Нет корректных измерений более 5 секунд")
        elif self.data is not None and time.monotonic() >= self.notice_until:
            status = "Ошибка датчика; открытие заблокировано" if self.data["fault"] else "Данные поступают"
            self.statusBar().showMessage(f"{PORT}: {status}")

    def save_measurement(self, data):
        signature = tuple(data[k] for k in ("phase", "occupied", "angle", "alarm", "manual", "fault"))
        message = "Ошибка измерения датчика" if data["fault"] else PHASES[data["phase"]]
        mode = "ручной" if data["manual"] else "автоматический"
        message += f"; режим: {mode}; угол: {data['angle']}°; сигнал: {data['alarm']}"
        with self.db:
            cursor = self.db.execute("""
                INSERT INTO measurements
                    (created_at, sensor1, sensor2, occupied, angle, alarm)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                  data["sensor1"], data["sensor2"], data["occupied"],
                  data["angle"], data["alarm"]))
            if signature != self.last_event:
                self.db.execute(
                    "INSERT INTO events (measurement_id, message) VALUES (?, ?)",
                    (cursor.lastrowid, message)
                )
        self.last_event = signature

    def update_indicators(self):
        d = self.data
        for value, value_label, state_label in (
            (d["sensor1"], self.ui.labelSensor1Value, self.ui.labelSensor1State),
            (d["sensor2"], self.ui.labelSensor2Value, self.ui.labelSensor2State)
        ):
            value_label.setText("—" if value == -1 else f"{value} см")
            if value == -1:
                text, color = "Ошибка", "#f38ba8"
            elif value <= 50:
                text, color = "Занято", "#f38ba8"
            elif value < 55:
                text, color = "Пороговая зона", "#f9e2af"
            else:
                text, color = "Свободно", "#4ade80"
            state_label.setText(text)
            state_label.setStyleSheet(f"color:{color}; font-weight:600;")
        closed = d["angle"] == 90
        self.ui.labelBarrierAngle.setText(f"{d['angle']}°")
        self.ui.labelBarrierAngle.setToolTip("Угол, заданный Arduino; датчика положения нет")
        self.ui.labelBarrierState.setText("Закрыт" if closed else "Открыт")
        color = "#f38ba8" if closed else "#4ade80"
        self.ui.labelBarrierState.setStyleSheet(f"color:{color}; font-weight:600;")
        red = "#ff5555" if closed or d["alarm"] else "#5a2a33"
        green = "#4ade80" if not closed and not d["alarm"] else "#254436"
        self.ui.ledRed.setStyleSheet(f"background:{red}; border-radius:7px;")
        self.ui.ledGreen.setStyleSheet(f"background:{green}; border-radius:7px;")
        self.ui.btnModeManual.setChecked(bool(d["manual"]))
        self.ui.btnModeAuto.setChecked(not d["manual"])
        self.ui.btnModeManual.setEnabled(True)
        self.ui.btnModeAuto.setEnabled(True)
        self.ui.btnBarrierClose.setEnabled(bool(d["manual"]))
        self.ui.btnBarrierOpen.setEnabled(bool(d["manual"] and not d["occupied"] and not d["fault"]))
        can_control_alarm = bool(d["manual"] and not d["occupied"] and not d["fault"])
        for button in (self.ui.btnSignal, self.ui.btnBuzzer):
            button.setChecked(bool(d["alarm"]))
            button.setEnabled(can_control_alarm)

    def send_command(self, command):
        if self.connection is None or self.data is None:
            return
        if time.monotonic() - self.last_received > 1:
            self.show_notice("Подожди свежие данные Arduino")
            self.update_indicators()
            return
        try:
            self.connection.send_command(command)
            self.show_notice(f"Отправлена команда {command}; ожидается подтверждение")
        except OSError as error:
            self.disconnect_arduino(f"Не удалось отправить команду: {error}")
            return
        self.update_indicators()

    def load_tables(self):
        requests = (
            (self.ui.tableEvents, """
                SELECT m.created_at, e.message FROM events e
                JOIN measurements m ON m.id = e.measurement_id
                ORDER BY e.id DESC LIMIT 15
            """),
            (self.ui.tableMeasurements, """
                SELECT created_at, sensor1, sensor2, angle
                FROM measurements ORDER BY id DESC LIMIT 15
            """)
        )
        for table, query in requests:
            rows = self.db.execute(query).fetchall()
            table.setRowCount(len(rows))
            for row_idx, row in enumerate(rows):
                for col_idx, value in enumerate(row):
                    if table is self.ui.tableMeasurements and col_idx in (1, 2) and value == -1:
                        value = "Ошибка"
                    table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
            table.resizeColumnsToContents()

    def closeEvent(self, event):
        self.timer.stop()
        if self.connection is not None:
            try:
                self.connection.close()
            except OSError:
                pass
        self.db.close()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    try:
        window = MainWindow()
    except sqlite3.Error as error:
        QMessageBox.critical(None, "Ошибка базы данных", str(error))
        sys.exit(1)
    window.show()
    sys.exit(app.exec())
