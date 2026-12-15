import json
import os
import shutil
import sys
import tempfile

from jenpass import crypto

DATA_FILE = "data.db"
SALT_FILE = "salt.bin"
BACKUP_FILE = "data.db.bak"


def _app_dir() -> str:
    """Папка, где лежит exe/скрипт — чтобы данные всегда были рядом с программой."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def _path(name: str, base_dir: str | None = None) -> str:
    return os.path.join(base_dir or _app_dir(), name)


def _fsync_dir(path: str) -> None:
    """Durability rename/create. На Windows os.fsync на директорию не поддерживается — best effort."""
    try:
        fd = os.open(path, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    except OSError:
        pass


def load_salt(base_dir: str | None = None) -> bytes:
    path = _path(SALT_FILE, base_dir)
    # Вместо TOCTOU (exists → read / exists → create) — атомарное создание 'xb'.
    while True:
        try:
            with open(path, "rb") as f:
                return f.read()
        except FileNotFoundError:
            pass
        try:
            salt = crypto.generate_salt()
            with open(path, "xb") as f:   # 'x' — атомарный create-if-not-exists
                f.write(salt)
                f.flush()
                os.fsync(f.fileno())
            _fsync_dir(os.path.dirname(path) or ".")
            return salt
        except FileExistsError:
            continue  # другой процесс успел создать соль — перечитаем его


def load_records(master_password: str, base_dir: str | None = None) -> list[dict]:
    """
    Читает и расшифровывает базу.
    Если базы нет — возвращает пустой список (первый запуск).
    Бросает crypto.InvalidToken при неверном пароле.
    """
    salt = load_salt(base_dir)
    key = crypto.derive_key(master_password, salt)
    path = _path(DATA_FILE, base_dir)

    if not os.path.exists(path):
        return []

    with open(path, "rb") as f:
        encrypted = f.read()

    decrypted = crypto.decrypt(encrypted, key)
    return json.loads(decrypted.decode("utf-8"))


def save_records(records: list[dict], master_password: str, base_dir: str | None = None) -> None:
    """
    Атомарно сохраняет записи:
      1. шифрует JSON
      2. пишет во временный файл + fsync
      3. делает .bak старого файла
      4. os.replace(tmp -> data.db)
    """
    salt = load_salt(base_dir)
    key = crypto.derive_key(master_password, salt)
    encrypted = crypto.encrypt(json.dumps(records, ensure_ascii=False).encode("utf-8"), key)

    data_path = _path(DATA_FILE, base_dir)
    dir_name = base_dir or _app_dir()

    fd, tmp_path = tempfile.mkstemp(dir=dir_name, prefix=".data_", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(encrypted)
            f.flush()
            os.fsync(f.fileno())

        if os.path.exists(data_path):
            shutil.copy2(data_path, _path(BACKUP_FILE, base_dir))

        os.replace(tmp_path, data_path)
        _fsync_dir(dir_name)  # rename должен пережить потерю питания (POSIX; Windows — best effort)
    except Exception:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise


def export_encrypted(records: list[dict], master_password: str, path: str) -> None:
    """Шифрует записи и пишет в указанный файл (формат .hush)."""
    salt = crypto.generate_salt()
    key = crypto.derive_key(master_password, salt)
    payload = {
        "salt": salt.hex(),
        "data": crypto.encrypt(
            json.dumps(records, ensure_ascii=False).encode("utf-8"), key
        ).decode("ascii"),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f)


def _normalize_records(raw: object) -> list[dict]:
    """Валидирует структуру записей на границе (импорт/загрузка)."""
    if not isinstance(raw, list):
        raise ValueError("Неверная структура файла: ожидался список записей.")
    out = []
    for r in raw:
        if not isinstance(r, dict):
            raise ValueError("Неверный формат записи: ожидался объект.")
        rec = {
            "service": str(r.get("service", "")),
            "login": str(r.get("login", "")),
            "password": str(r.get("password", "")),
            "note": str(r.get("note", "")),
        }
        if r.get("id"):
            rec["id"] = str(r["id"])
        out.append(rec)
    return out


def import_encrypted(path: str, master_password: str) -> list[dict]:
    """Читает .hush и возвращает список записей. Бросает InvalidToken при неверном пароле."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        salt = bytes.fromhex(payload["salt"])
        token = payload["data"].encode("ascii")
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ValueError("Файл имеет неверный формат (.hush).") from e
    if len(salt) != crypto.SALT_SIZE:
        raise ValueError("Некорректный размер соли в файле.")
    key = crypto.derive_key(master_password, salt)
    decrypted = crypto.decrypt(token, key)
    return _normalize_records(json.loads(decrypted.decode("utf-8")))