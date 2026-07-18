import sys
from desktop import app as application
from PyQt6.QtWidgets import QApplication

if __name__ == "__main__":
    app = QApplication(sys.argv)
    ventana = application.DashboardApp()
    ventana.show()
    sys.exit(app.exec())
