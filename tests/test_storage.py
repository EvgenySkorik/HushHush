import os

import pytest
from cryptography.fernet import InvalidToken

from jenpass import storage

MASTER = "test-master-password"


def test_first_run_returns_empty_list(tmp_path):
    """Первый запуск: базы нет → пустой список, соль создана."""
    records = storage.load_records(MASTER, base_dir=str(tmp_path))
    assert records == []
    assert (tmp_path / storage.SALT_FILE).exists()
    assert not (tmp_path / storage.DATA_FILE).exists()


def test_save_and_load_roundtrip(tmp_path):
    """Сохранили → прочитали те же данные."""
    records = [
        {"service": "Google", "login": "me", "password": "qwerty", "note": "личная"},
        {"service": "GitHub", "login": "nick", "password": "ghp_abc", "note": "работа"},
    ]
    storage.save_records(records, MASTER, base_dir=str(tmp_path))
    loaded = storage.load_records(MASTER, base_dir=str(tmp_path))
    assert loaded == records


def test_wrong_password_raises(tmp_path):
    """Неверный мастер-пароль → InvalidToken."""
    storage.save_records([{"service": "A", "login": "b", "password": "c", "note": ""}],
                         MASTER, base_dir=str(tmp_path))
    with pytest.raises(InvalidToken):
        storage.load_records("wrong-password", base_dir=str(tmp_path))


def test_salt_is_persistent(tmp_path):
    """Соль создаётся один раз и не меняется между вызовами."""
    storage.load_records(MASTER, base_dir=str(tmp_path))
    salt1 = (tmp_path / storage.SALT_FILE).read_bytes()
    storage.load_records(MASTER, base_dir=str(tmp_path))
    salt2 = (tmp_path / storage.SALT_FILE).read_bytes()
    assert salt1 == salt2


def test_data_file_is_encrypted(tmp_path):
    """На диске не должно быть читаемого JSON."""
    records = [{"service": "S", "login": "L", "password": "P", "note": "N"}]
    storage.save_records(records, MASTER, base_dir=str(tmp_path))
    raw = (tmp_path / storage.DATA_FILE).read_bytes()
    assert b"Google" not in raw
    assert b'"password"' not in raw
    assert b"P" not in raw[:1]


def test_backup_created_on_second_save(tmp_path):
    """При втором сохранении появляется .bak с предыдущей версией."""
    rec1 = [{"service": "A", "login": "b", "password": "c", "note": ""}]
    rec2 = [{"service": "X", "login": "y", "password": "z", "note": ""}]

    storage.save_records(rec1, MASTER, base_dir=str(tmp_path))
    assert not (tmp_path / storage.BACKUP_FILE).exists()

    storage.save_records(rec2, MASTER, base_dir=str(tmp_path))
    assert (tmp_path / storage.BACKUP_FILE).exists()

    old = storage.load_records(MASTER, base_dir=str(tmp_path))
    assert old == rec2


def test_no_temp_files_left_after_save(tmp_path):
    """После успешного сохранения временных файлов не остаётся."""
    storage.save_records([{"service": "A", "login": "b", "password": "c", "note": ""}],
                         MASTER, base_dir=str(tmp_path))
    leftovers = [p for p in os.listdir(tmp_path) if p.endswith(".tmp")]
    assert leftovers == []


def test_atomic_write_keeps_old_file_on_crash(tmp_path, monkeypatch):
    """
    Если os.replace упал — старый data.db остаётся целым,
    а временный файл подчищается.
    """
    rec1 = [{"service": "A", "login": "b", "password": "c", "note": ""}]
    storage.save_records(rec1, MASTER, base_dir=str(tmp_path))

    old_bytes = (tmp_path / storage.DATA_FILE).read_bytes()

    rec2 = [{"service": "NEW", "login": "x", "password": "y", "note": ""}]

    def broken_replace(src, dst):
        raise OSError("simulated crash")

    monkeypatch.setattr(storage.os, "replace", broken_replace)

    with pytest.raises(OSError):
        storage.save_records(rec2, MASTER, base_dir=str(tmp_path))

    assert (tmp_path / storage.DATA_FILE).read_bytes() == old_bytes
    assert storage.load_records(MASTER, base_dir=str(tmp_path)) == rec1

    leftovers = [p for p in os.listdir(tmp_path) if p.endswith(".tmp")]
    assert leftovers == []