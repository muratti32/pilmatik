from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest

from pilmatik.adapters.sqlite_store import SqliteStore
from pilmatik.core.models import Atim, AtimSonucu, Ogrenci

NOW = datetime(2026, 3, 2, 9, 0, tzinfo=UTC)


def test_pragmas_are_set(tmp_path: Path) -> None:
    store = SqliteStore(tmp_path / "p.db")
    try:
        assert store.pragma("foreign_keys") == 1
        assert store.pragma("journal_mode") == "wal"
        assert store.pragma("synchronous") == 2
    finally:
        store.close()


def test_throw_cannot_reference_unknown_student(tmp_path: Path) -> None:
    store = SqliteStore(tmp_path / "p.db")
    try:
        with pytest.raises(sqlite3.IntegrityError):
            store.kaydet_atim(Atim(NOW, AtimSonucu.KABUL, "999", True))
    finally:
        store.close()


def test_student_number_is_unique_and_not_empty(tmp_path: Path) -> None:
    store = SqliteStore(tmp_path / "p.db")
    try:
        store.kaydet_ogrenci(Ogrenci("12", "Ali", NOW))
        with pytest.raises(sqlite3.IntegrityError):
            store.kaydet_ogrenci(Ogrenci("12", "Veli", NOW))
        with pytest.raises(sqlite3.IntegrityError):
            store.kaydet_ogrenci(Ogrenci("", "Veli", NOW))
    finally:
        store.close()


def test_settings_roundtrip_overwrite_and_persist(tmp_path: Path) -> None:
    path = tmp_path / "p.db"
    store = SqliteStore(path)
    try:
        assert store.ayar_oku("gunluk_sinir") is None
        store.ayar_yaz("gunluk_sinir", "30")
        store.ayar_yaz("gunluk_sinir", "25")
    finally:
        store.close()
    reopened = SqliteStore(path)
    try:
        assert reopened.ayar_oku("gunluk_sinir") == "25"
    finally:
        reopened.close()
