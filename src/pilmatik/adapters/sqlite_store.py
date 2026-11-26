from __future__ import annotations

import sqlite3
import tempfile
from datetime import datetime
from pathlib import Path

from pilmatik.core.models import Atim, AtimSonucu, Ogrenci, RaporSatiri, Supheli, SupheliSebep

SCHEMA = """
CREATE TABLE IF NOT EXISTS ogrenci (
    okul_no TEXT NOT NULL PRIMARY KEY CHECK (okul_no <> ''),
    ad_soyad TEXT NOT NULL,
    kayit_zamani TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ayar (
    anahtar TEXT NOT NULL PRIMARY KEY,
    deger TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS donem (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    baslangic TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS atim (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zaman TEXT NOT NULL,
    sonuc TEXT NOT NULL CHECK (sonuc IN ('kabul', 'iade', 'sikisma')),
    ogrenci_no TEXT REFERENCES ogrenci (okul_no),
    puan_yazildi INTEGER NOT NULL DEFAULT 0 CHECK (puan_yazildi IN (0, 1)),
    iptal_edildi INTEGER NOT NULL DEFAULT 0 CHECK (iptal_edildi IN (0, 1)),
    iptal_gerekce TEXT,
    iptal_zamani TEXT,
    sikisma_onayi INTEGER NOT NULL DEFAULT 0 CHECK (sikisma_onayi IN (0, 1)),
    veri_toplama INTEGER NOT NULL DEFAULT 0 CHECK (veri_toplama IN (0, 1))
);
CREATE TABLE IF NOT EXISTS supheli (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    zaman TEXT NOT NULL,
    sebep TEXT NOT NULL CHECK (sebep IN ('hizli_ardisik', 'beklenmeyen_ir2')),
    ogrenci_no TEXT REFERENCES ogrenci (okul_no),
    atim_id INTEGER REFERENCES atim (id)
);
"""


class SqliteStore:
    def __init__(self, path: Path) -> None:
        self._db = sqlite3.connect(path)
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("PRAGMA synchronous=FULL")
        self._db.executescript(SCHEMA)

    def close(self) -> None:
        self._db.close()

    def pragma(self, name: str) -> int | str:
        value: int | str = self._db.execute(f"PRAGMA {name}").fetchone()[0]
        return value

    def kaydet_atim(self, atim: Atim) -> int:
        with self._db:
            cursor = self._db.execute(
                "INSERT INTO atim (zaman, sonuc, ogrenci_no, puan_yazildi, veri_toplama)"
                " VALUES (?, ?, ?, ?, ?)",
                (
                    atim.zaman.isoformat(),
                    atim.sonuc.value,
                    atim.ogrenci_no,
                    int(atim.puan_yazildi),
                    int(atim.veri_toplama),
                ),
            )
        row_id = cursor.lastrowid
        assert row_id is not None
        return row_id

    def atimlar(self) -> list[Atim]:
        rows = self._db.execute(
            "SELECT zaman, sonuc, ogrenci_no, puan_yazildi, veri_toplama FROM atim ORDER BY id"
        ).fetchall()
        return [
            Atim(datetime.fromisoformat(z), AtimSonucu(s), n, bool(p), veri_toplama=bool(v))
            for z, s, n, p, v in rows
        ]

    def sikisma_atimlari(self) -> list[Atim]:
        rows = self._db.execute(
            "SELECT zaman, sonuc, ogrenci_no, puan_yazildi, id FROM atim"
            " WHERE sonuc = 'sikisma' AND sikisma_onayi = 0 ORDER BY id"
        ).fetchall()
        return [
            Atim(datetime.fromisoformat(z), AtimSonucu(s), n, bool(p), i) for z, s, n, p, i in rows
        ]

    def sikisma_onayla(self, atim_id: int) -> None:
        with self._db:
            self._db.execute(
                "UPDATE atim SET sonuc = 'kabul', sikisma_onayi = 1,"
                " puan_yazildi = (ogrenci_no IS NOT NULL)"
                " WHERE id = ? AND sonuc = 'sikisma' AND sikisma_onayi = 0",
                (atim_id,),
            )

    def toplam_pil_sayisi(self) -> int:
        count: int = self._db.execute(
            "SELECT COUNT(*) FROM atim WHERE sonuc = 'kabul' AND veri_toplama = 0"
        ).fetchone()[0]
        return count

    def kaydet_ogrenci(self, ogrenci: Ogrenci) -> None:
        """Raises sqlite3.IntegrityError when the school number is already registered."""
        with self._db:
            self._db.execute(
                "INSERT INTO ogrenci (okul_no, ad_soyad, kayit_zamani) VALUES (?, ?, ?)",
                (ogrenci.okul_no, ogrenci.ad_soyad, ogrenci.kayit_zamani.isoformat()),
            )

    def ogrenci_bul(self, okul_no: str) -> Ogrenci | None:
        row = self._db.execute(
            "SELECT okul_no, ad_soyad, kayit_zamani FROM ogrenci WHERE okul_no = ?", (okul_no,)
        ).fetchone()
        if row is None:
            return None
        return Ogrenci(row[0], row[1], datetime.fromisoformat(row[2]))

    def ad_soyad_duzelt(self, okul_no: str, ad_soyad: str) -> None:
        with self._db:
            self._db.execute(
                "UPDATE ogrenci SET ad_soyad = ? WHERE okul_no = ?", (ad_soyad, okul_no)
            )

    def ogrenci_atimlari(self, okul_no: str) -> list[Atim]:
        rows = self._db.execute(
            "SELECT zaman, sonuc, ogrenci_no, puan_yazildi, id, iptal_edildi, iptal_gerekce,"
            " iptal_zamani FROM atim WHERE ogrenci_no = ? ORDER BY id",
            (okul_no,),
        ).fetchall()
        return [
            Atim(
                datetime.fromisoformat(z),
                AtimSonucu(s),
                n,
                bool(p),
                i,
                bool(c),
                g,
                None if t is None else datetime.fromisoformat(t),
            )
            for z, s, n, p, i, c, g, t in rows
        ]

    def atim_iptal(self, okul_no: str, atim_id: int, gerekce: str, zaman: datetime) -> None:
        with self._db:
            self._db.execute(
                "UPDATE atim SET iptal_edildi = 1, iptal_gerekce = ?, iptal_zamani = ?"
                " WHERE id = ? AND ogrenci_no = ? AND iptal_edildi = 0",
                (gerekce, zaman.isoformat(), atim_id, okul_no),
            )

    def donem_baslat(self, baslangic: datetime) -> None:
        with self._db:
            self._db.execute("INSERT INTO donem (baslangic) VALUES (?)", (baslangic.isoformat(),))

    def donem_puani(self, okul_no: str) -> int:
        """Points written in the current (latest) period; with no period row, all of them."""
        count: int = self._db.execute(
            "SELECT COUNT(*) FROM atim WHERE ogrenci_no = ? AND puan_yazildi = 1"
            " AND iptal_edildi = 0 AND datetime(zaman) >= COALESCE("
            "(SELECT datetime(baslangic) FROM donem ORDER BY id DESC LIMIT 1), datetime(0))",
            (okul_no,),
        ).fetchone()[0]
        return count

    def toplam_puan(self, okul_no: str) -> int:
        count: int = self._db.execute(
            "SELECT COUNT(*) FROM atim"
            " WHERE ogrenci_no = ? AND puan_yazildi = 1 AND iptal_edildi = 0",
            (okul_no,),
        ).fetchone()[0]
        return count

    def rapor_satirlari(self) -> list[RaporSatiri]:
        rows = self._db.execute(
            "SELECT okul_no, ad_soyad FROM ogrenci ORDER BY length(okul_no), okul_no"
        ).fetchall()
        return [RaporSatiri(no, ad, self.donem_puani(no), self.toplam_puan(no)) for no, ad in rows]

    def gunluk_puan(self, okul_no: str, baslangic: datetime, bitis: datetime) -> int:
        count: int = self._db.execute(
            "SELECT COUNT(*) FROM atim WHERE ogrenci_no = ? AND puan_yazildi = 1"
            " AND iptal_edildi = 0"
            " AND datetime(zaman) >= datetime(?) AND datetime(zaman) < datetime(?)",
            (okul_no, baslangic.isoformat(), bitis.isoformat()),
        ).fetchone()[0]
        return count

    def son_kabul_zamanlari(self, okul_no: str, adet: int) -> list[datetime]:
        rows = self._db.execute(
            "SELECT zaman FROM atim WHERE ogrenci_no = ? AND sonuc = 'kabul'"
            " ORDER BY id DESC LIMIT ?",
            (okul_no, adet),
        ).fetchall()
        return [datetime.fromisoformat(z) for (z,) in rows]

    def kaydet_supheli(self, supheli: Supheli) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO supheli (zaman, sebep, ogrenci_no, atim_id) VALUES (?, ?, ?, ?)",
                (
                    supheli.zaman.isoformat(),
                    supheli.sebep.value,
                    supheli.ogrenci_no,
                    supheli.atim_id,
                ),
            )

    def supheli_kayitlari(self, adet: int) -> list[Supheli]:
        rows = self._db.execute(
            "SELECT zaman, sebep, ogrenci_no, atim_id, id FROM supheli ORDER BY id DESC LIMIT ?",
            (adet,),
        ).fetchall()
        return [
            Supheli(datetime.fromisoformat(z), SupheliSebep(s), n, a, i) for z, s, n, a, i in rows
        ]

    def yedek(self) -> bytes:
        with tempfile.TemporaryDirectory() as dizin:
            hedef = Path(dizin) / "yedek.db"
            kopya = sqlite3.connect(hedef)
            try:
                self._db.backup(kopya)  # page-consistent even in WAL mode, unlike a file copy
            finally:
                kopya.close()
            return hedef.read_bytes()

    def ayar_oku(self, anahtar: str) -> str | None:
        row = self._db.execute("SELECT deger FROM ayar WHERE anahtar = ?", (anahtar,)).fetchone()
        value: str | None = None if row is None else row[0]
        return value

    def ayar_yaz(self, anahtar: str, deger: str) -> None:
        with self._db:
            self._db.execute(
                "INSERT INTO ayar (anahtar, deger) VALUES (?, ?)"
                " ON CONFLICT (anahtar) DO UPDATE SET deger = excluded.deger",
                (anahtar, deger),
            )
