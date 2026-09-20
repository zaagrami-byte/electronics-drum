"""Point d'entrée de l'application Electronic Drum."""
import sys
from pathlib import Path

# permettre "python main.py" depuis la racine du projet sans installation
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication

from src.app_controller import AppController
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("ElectronicDrum")
    controller = AppController()
    controller.start()
    window = MainWindow(controller)
    window.show()
    try:
        code = app.exec()
    finally:
        controller.shutdown()
    sys.exit(code)


if __name__ == "__main__":
    main()
