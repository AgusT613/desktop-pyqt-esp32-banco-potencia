import sys
from PyQt6.QtWidgets import QApplication
from desktop import app as application

if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = application.DashboardApp()
    ventana.showMaximized()
    sys.exit(app.exec())
