import secrets
import string
import uuid

from PySide6.QtCore import Qt
from PySide6.QtGui import QShortcut, QKeySequence, QAction
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QDialog, QFormLayout, QDialogButtonBox, QMessageBox,
    QLabel, QHeaderView, QPlainTextEdit, QMenu, QInputDialog, QFileDialog
)
from cryptography.fernet import InvalidToken

from jenpass import storage


class RecordDialog(QDialog):
    """Модальное окно добавления/редактирования записи."""

    def __init__(self, parent=None, record=None):
        super().__init__(parent)
        self.setWindowTitle("Запись")
        self.setMinimumWidth(400)

        self.service = QLineEdit()
        self.login = QLineEdit()
        self.password = QPlainTextEdit()
        self.note = QLineEdit()

        if record:
            self.service.setText(record.get("service", ""))
            self.login.setText(record.get("login", ""))
            self.password.setPlainText(record.get("password", ""))
            self.note.setText(record.get("note", ""))

        gen_btn = QPushButton("Сгенерировать")
        gen_btn.clicked.connect(self._generate_password)

        password_row = QHBoxLayout()
        password_row.addWidget(self.password)
        password_row.addWidget(gen_btn)

        form = QFormLayout()
        form.addRow("Сервис:", self.service)
        form.addRow("Логин:", self.login)
        form.addRow("Пароль:", password_row)
        form.addRow("Заметка:", self.note)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

    def get_data(self) -> dict:
        return {
            "service": self.service.text().strip(),
            "login": self.login.text().strip(),
            "password": self.password.toPlainText(),
            "note": self.note.text().strip(),
        }

    def _generate_password(self):
        """Генерирует случайный пароль (16 символов) и вставляет в поле."""
        alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
        pwd = "".join(secrets.choice(alphabet) for _ in range(16))
        self.password.setPlainText(pwd)


class MainWindow(QMainWindow):
    def __init__(self, master_password: str):
        super().__init__()
        self.master_password = master_password
        self.records: list[dict] = storage.load_records(master_password)
        self._loading = False

        # миграция старых записей без id + гарантия уникальности
        self._ensure_unique_ids()

        self.setWindowTitle("HushHush")
        self.resize(900, 600)
        self._build_ui()
        self._refresh_table()

    def _ensure_unique_ids(self) -> None:
        """Каждая запись обязана иметь уникальный id — иначе ломается
        сопоставление строк таблицы через UserRole."""
        seen = set()
        for r in self.records:
            rid = r.get("id")
            if not rid or rid in seen:
                rid = str(uuid.uuid4())
                r["id"] = rid
            seen.add(rid)

    # ---------- построение интерфейса ----------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # верхняя панель: меню + поиск + добавить
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск...")
        self.search.textChanged.connect(self._refresh_table)

        add_btn = QPushButton("Добавить запись")
        add_btn.clicked.connect(self._add_record)

        menu_btn = QPushButton("Меню")
        menu = QMenu(menu_btn)

        export_action = QAction("Экспорт…", self)
        export_action.triggered.connect(self._export)

        import_action = QAction("Импорт…", self)
        import_action.triggered.connect(self._import)

        menu.addAction(export_action)
        menu.addAction(import_action)
        menu_btn.setMenu(menu)

        top.addWidget(menu_btn)
        top.addWidget(self.search)
        top.addWidget(add_btn)
        layout.addLayout(top)

        # таблица
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Сервис", "Логин", "Пароль", "Заметка"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.DoubleClicked | QTableWidget.EditKeyPressed)
        self.table.itemChanged.connect(self._on_item_changed)
        self.table.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self.table.setSortingEnabled(False)
        layout.addWidget(self.table)

        delete_shortcut = QShortcut(QKeySequence.Delete, self.table)
        delete_shortcut.activated.connect(self._delete_record)

        up_shortcut = QShortcut(QKeySequence("Ctrl+Up"), self.table)
        up_shortcut.activated.connect(self._move_up)

        down_shortcut = QShortcut(QKeySequence("Ctrl+Down"), self.table)
        down_shortcut.activated.connect(self._move_down)

        # нижняя панель: счётчик + вверх/вниз + удалить
        bottom = QHBoxLayout()
        self.counter = QLabel("Всего записей: 0")

        up_btn = QPushButton("Вверх")
        up_btn.clicked.connect(self._move_up)

        down_btn = QPushButton("Вниз")
        down_btn.clicked.connect(self._move_down)

        del_btn = QPushButton("Удалить")
        del_btn.clicked.connect(self._delete_record)

        bottom.addWidget(self.counter)
        bottom.addStretch()
        bottom.addWidget(up_btn)
        bottom.addWidget(down_btn)
        bottom.addWidget(del_btn)
        layout.addLayout(bottom)

    # ---------- таблица ----------
    def _refresh_table(self):
        self._loading = True
        query = self.search.text().strip().lower()

        self.table.setRowCount(0)
        for rec in self.records:
            if query and query not in " ".join(str(v) for v in rec.values()).lower():
                continue
            row = self.table.rowCount()
            self.table.insertRow(row)
            for col, key in enumerate(["service", "login", "password", "note"]):
                full = rec.get(key, "")
                value = full
                if key == "password" and len(full) > 40:
                    value = full[:40] + "…"
                item = QTableWidgetItem(value)
                if key != "password":
                    item.setFlags(item.flags() | Qt.ItemIsEditable)
                else:
                    item.setToolTip("Двойной клик — посмотреть и изменить")
                if col == 0:
                    item.setData(Qt.UserRole, rec.get("id"))
                    item.setToolTip(full)
                self.table.setItem(row, col, item)

        self.counter.setText(f"Всего записей: {len(self.records)}")
        self._loading = False

    def _selected_record(self):
        """Возвращает запись, соответствующую выделенной строке, или None."""
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        rec_id = item.data(Qt.UserRole)
        if rec_id is None:
            return None
        for rec in self.records:
            if rec.get("id") == rec_id:
                return rec
        return None

    def _on_item_changed(self, item: QTableWidgetItem):
        """Автосохранение при правке ячейки (кроме колонки «Пароль»)."""
        if self._loading:
            return
        row = item.row()
        col = item.column()
        key = ["service", "login", "password", "note"][col]
        first = self.table.item(row, 0)
        if first is None:
            return
        rec_id = first.data(Qt.UserRole)
        if rec_id is None:
            return
        for rec in self.records:
            if rec.get("id") == rec_id:
                rec[key] = item.text()
                self._save()
                return

    def _filtered(self) -> list[dict]:
        """Записи в том порядке, в котором они показаны в таблице (с учётом поиска)."""
        query = self.search.text().strip().lower()
        if not query:
            return list(self.records)
        return [rec for rec in self.records
                if query in " ".join(str(v) for v in rec.values()).lower()]

    # ---------- действия ----------
    def _add_record(self):
        dlg = RecordDialog(self)
        if dlg.exec() == QDialog.Accepted:
            data = dlg.get_data()
            data["id"] = str(uuid.uuid4())
            self.records.append(data)
            self._save()
            self._refresh_table()

    def _delete_record(self):
        rec = self._selected_record()
        if rec is None:
            return
        confirm = QMessageBox.question(
            self, "Удалить", f"Удалить запись «{rec.get('service', '')}»?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if confirm == QMessageBox.Yes:
            self.records.remove(rec)
            self._save()
            self._refresh_table()

    def _move(self, delta: int) -> None:
        """Перемещение относительно видимых (отфильтрованных) соседей."""
        rec = self._selected_record()
        if rec is None:
            return
        visible = self._filtered()
        pos = next((i for i, r in enumerate(visible) if r is rec), None)
        if pos is None:
            return
        nbr_pos = pos + delta
        if not (0 <= nbr_pos < len(visible)):
            return
        i, j = self.records.index(rec), self.records.index(visible[nbr_pos])
        self.records[i], self.records[j] = self.records[j], self.records[i]
        if not self._save():
            self.records[i], self.records[j] = self.records[j], self.records[i]
            return
        self._refresh_table()
        self.table.selectRow(nbr_pos)

    def _move_up(self):
        self._move(-1)

    def _move_down(self):
        self._move(+1)

    def _save(self) -> bool:
        """Централизованная обработка ошибок записи."""
        try:
            storage.save_records(self.records, self.master_password)
            return True
        except Exception as e:
            QMessageBox.critical(
                self, "Ошибка сохранения",
                f"Изменения НЕ сохранены на диск:\n{e}\n\n"
                "Проверьте подключение носителя и свободное место.",
            )
            return False

    def closeEvent(self, event):
        """Сохраняем только если закрытие действительно подтверждено Qt."""
        if not event.isAccepted():
            super().closeEvent(event)
            return
        try:
            if not self._save():
                answer = QMessageBox.question(
                    self, "Закрытие",
                    "База не была сохранена. Закрыть всё равно?",
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
                )
                if answer != QMessageBox.Yes:
                    event.ignore()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось корректно завершить работу:\n{e}")
            event.ignore()
        super().closeEvent(event)

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт", "passwords.hush", "HushHush (*.hush)"
        )
        if not path:
            return
        if not path.endswith(".hush"):
            path += ".hush"
        try:
            storage.export_encrypted(self.records, self.master_password, path)
            QMessageBox.information(self, "Экспорт", f"Сохранено в {path}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось экспортировать:\n{e}")

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Импорт", "", "HushHush (*.hush)"
        )
        if not path:
            return
        pwd, ok = QInputDialog.getText(
            self, "Пароль файла", "Мастер-пароль от экспортированного файла:",
            QLineEdit.Password
        )
        if not ok or not pwd:
            return
        try:
            imported = storage.import_encrypted(path, pwd)
        except InvalidToken:
            QMessageBox.warning(self, "Ошибка", "Неверный пароль или повреждённый файл.")
            return
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось импортировать:\n{e}")
            return

        msg = QMessageBox(self)
        msg.setWindowTitle("Импорт")
        msg.setText(f"Загружено записей: {len(imported)}.\nЧто сделать?")
        replace_btn = msg.addButton("Заменить текущие", QMessageBox.AcceptRole)
        add_btn = msg.addButton("Добавить к текущим", QMessageBox.ActionRole)
        msg.addButton("Отмена", QMessageBox.RejectRole)
        msg.exec()

        previous = self.records
        if msg.clickedButton() == replace_btn:
            warn = QMessageBox.question(
                self, "Импорт",
                f"Текущие {len(self.records)} записей будут удалены и заменены "
                f"импортируемыми ({len(imported)}). Продолжить?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if warn != QMessageBox.Yes:
                return
            self.records = imported
            self._ensure_unique_ids()
        elif msg.clickedButton() == add_btn:
            existing = {(r.get("service"), r.get("login")) for r in self.records}
            added = 0
            skipped = 0
            for r in imported:
                key = (r.get("service"), r.get("login"))
                if key in existing:
                    skipped += 1
                    continue
                self.records.append(r)
                existing.add(key)
                added += 1
            self._ensure_unique_ids()
            QMessageBox.information(
                self, "Импорт", f"Добавлено: {added}, пропущено дубликатов: {skipped}."
            )
        else:
            return

        if not self._save():
            self.records = previous
            self._refresh_table()
            return
        self._refresh_table()

    def _on_cell_double_clicked(self, row, col):
        """Двойной клик по колонке «Пароль» открывает диалог с полной фразой."""
        if col != 2:
            return
        item = self.table.item(row, 0)
        if item is None:
            return
        rec_id = item.data(Qt.UserRole)
        if rec_id is None:
            return
        rec = None
        for r in self.records:
            if r.get("id") == rec_id:
                rec = r
                break
        if rec is None:
            return
        dlg = RecordDialog(self, record=rec)
        if dlg.exec() == QDialog.Accepted:
            rec.update(dlg.get_data())
            self._save()
            self._refresh_table()