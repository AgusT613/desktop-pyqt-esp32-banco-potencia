import sys
from PyQt6.QtWidgets import QApplication
from desktop import app as application

if __name__ == "__main__":
    qt_app = QApplication(sys.argv)
    window = application.DashboardApp()
    window.showMaximized()
    sys.exit(qt_app.exec())
