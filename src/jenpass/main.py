import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox, QDialog, QDialogButtonBox, \
    QVBoxLayout, QLabel

from jenpass import crypto, storage
from jenpass.ui import MainWindow


class MasterPasswordDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Moms-passwords!")
        self.setFixedWidth(360)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)  # убрать «?» в заголовке

        self.edit = QLineEdit()
        self.edit.setEchoMode(QLineEdit.Password)
        self.edit.setPlaceholderText("Мастер-пароль")

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Введите мастер-пароль:"))
        layout.addWidget(self.edit)
        layout.addWidget(buttons)

    def password(self) -> str:
        return self.edit.text()


def ask_master_password() -> str | None:
    dlg = MasterPasswordDialog()
    # центрируем на экране
    screen = QApplication.primaryScreen().availableGeometry()
    dlg.move(
        screen.center().x() - dlg.width() // 2,
        screen.center().y() - dlg.height() // 2,
    )
    if dlg.exec() == QDialog.Accepted:
        return dlg.password()
    return None


def main():
    app = QApplication(sys.argv)

    while True:
        password = ask_master_password()
        if password is None:
            sys.exit(0)

        try:
            storage.load_records(password)
            break
        except crypto.InvalidToken:
            QMessageBox.warning(None, "Ошибка", "Неверный мастер-пароль. Попробуйте снова.")

    window = MainWindow(password)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()