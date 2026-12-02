import sys
import sqlite3
from PyQt6.QtWidgets import QApplication, QMainWindow, QTableWidgetItem
from window import Ui_MainWindow

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.load_events_from_db()
        self.load_measurements_from_db()
        self.resize(1200, 750)

        for table in (
                self.ui.tableEvents,
                self.ui.tableMeasurements
        ):
            table.horizontalHeader().setVisible(True)
            table.resizeColumnsToContents()

    def load_events_from_db(self):
        conn = sqlite3.connect('railway.db')
        cursor = conn.cursor()

        cursor.execute('''
            SELECT m.created_at, e.message 
            FROM measurements m
            JOIN events e ON m.id = e.measurement_id
            ORDER BY m.id DESC
        ''')
        rows = cursor.fetchall()
        conn.close()

        self.ui.tableEvents.setRowCount(len(rows))
        for row_idx, row_data in enumerate(rows):
            self.ui.tableEvents.setItem(row_idx, 0, QTableWidgetItem(str(row_data[0])))
            self.ui.tableEvents.setItem(row_idx, 1, QTableWidgetItem(str(row_data[1])))

    def load_measurements_from_db(self):
        conn = sqlite3.connect('railway.db')
        cursor = conn.cursor()

        cursor.execute('''
            SELECT created_at, sensor1, sensor2, angle 
            FROM measurements 
            ORDER BY id DESC
        ''')
        rows = cursor.fetchall()
        conn.close()

        self.ui.tableMeasurements.setRowCount(len(rows))
        for row_idx, row_data in enumerate(rows):
            self.ui.tableMeasurements.setItem(row_idx, 0, QTableWidgetItem(str(row_data[0])))
            self.ui.tableMeasurements.setItem(row_idx, 1, QTableWidgetItem(str(row_data[1])))
            self.ui.tableMeasurements.setItem(row_idx, 2, QTableWidgetItem(str(row_data[2])))
            self.ui.tableMeasurements.setItem(row_idx, 3, QTableWidgetItem(str(row_data[3])))

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())