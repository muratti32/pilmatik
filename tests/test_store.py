from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from pilmatik.adapters.sqlite_store import SqliteStore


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
            store.execute_raw(
                "INSERT INTO atim (zaman, sonuc, ogrenci_no, puan_yazildi) "
                "VALUES ('2026-01-01T00:00:00+00:00', 'kabul', '999', 1)"
            )
    finally:
        store.close()


def test_student_number_is_unique_and_not_empty(tmp_path: Path) -> None:
    store = SqliteStore(tmp_path / "p.db")
    try:
        store.execute_raw(
            "INSERT INTO ogrenci (okul_no, ad_soyad, kayit_zamani) VALUES ('12', 'Ali', 'x')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            store.execute_raw(
                "INSERT INTO ogrenci (okul_no, ad_soyad, kayit_zamani) VALUES ('12', 'Veli', 'x')"
            )
        with pytest.raises(sqlite3.IntegrityError):
            store.execute_raw(
                "INSERT INTO ogrenci (okul_no, ad_soyad, kayit_zamani) VALUES ('', 'Veli', 'x')"
            )
        with pytest.raises(sqlite3.IntegrityError):
            store.execute_raw(
                "INSERT INTO ogrenci (okul_no, ad_soyad, kayit_zamani) VALUES (NULL, 'Veli', 'x')"
            )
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
