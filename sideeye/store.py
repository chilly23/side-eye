from __future__ import annotations

import json
import re
import shutil
import stat
import sqlite3
import threading
import os
from collections import Counter
from contextlib import contextmanager, nullcontext
from datetime import date, datetime
from pathlib import Path


def atomic_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    with tmp.open('wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes
        move = ctypes.WinDLL('kernel32', use_last_error=True).MoveFileExW
        move.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
        move.restype = wintypes.BOOL
        if not move(str(tmp), str(path), 0x1 | 0x8):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        tmp.replace(path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def atomic_json(path: Path, value: object) -> None:
    atomic_bytes(path, json.dumps(value, ensure_ascii=False, indent=2).encode('utf-8'))


class Store:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.raw = self.root / 'days'
        self.reports = self.root / 'reports'
        self.raw.mkdir(parents=True, exist_ok=True)
        self.reports.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.recovery_notice = ''
        try:
            with self.connect() as db:
                if db.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
                    raise sqlite3.DatabaseError('Damaged index')
        except sqlite3.DatabaseError:
            # Preserve damaged indexes for diagnosis. Rebuild from committed JPEGs on Start.
            stamp=datetime.now().strftime('%Y%m%d%H%M%S%f')
            for suffix in ('','-journal','-wal','-shm'):
                path=self.root/('activity.sqlite'+suffix)
                if path.exists():
                    path.replace(self.root/('activity.damaged-'+stamp+suffix))
            self.recovery_notice='Index interrupted. Screenshots retained; Start rebuilds the timeline.'
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS samples (file TEXT PRIMARY KEY, day TEXT, ts TEXT, app TEXT, title TEXT, idle REAL, bytes INTEGER)')
            db.execute('CREATE INDEX IF NOT EXISTS sample_day ON samples(day)')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.root / 'activity.sqlite', timeout=20)
        try:
            db.execute('PRAGMA synchronous=FULL')
            with db:
                yield db
        finally:
            db.close()

    def day_path(self, day: str) -> Path:
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', day):
            raise ValueError('Invalid day')
        date.fromisoformat(day)
        path = self.raw / day
        if path.is_symlink() or path.resolve().parent != self.raw.resolve():
            raise ValueError('Unsafe day folder')
        return path

    def add(self, image, now: datetime, app: str, title: str, idle: float):
        day = now.date().isoformat()
        folder = self.day_path(day) / 'frames'
        folder.mkdir(parents=True, exist_ok=True)
        name = now.strftime('%H%M%S_%f') + '.jpg'
        path = folder / name
        tmp = path.with_suffix('.tmp')
        import io
        data = io.BytesIO()
        image.save(data, format='JPEG', quality=75)
        atomic_bytes(path, data.getvalue())
        relative = str(path.relative_to(self.root))
        with self.lock, self.connect() as db:
            db.execute('INSERT INTO samples VALUES (?,?,?,?,?,?,?)',
                       (relative, day, now.isoformat(), app, title, idle, path.stat().st_size))

    def samples(self, day: str) -> list[dict]:
        self.day_path(day)
        with self.connect() as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute('SELECT * FROM samples WHERE day=? ORDER BY ts', (day,))]

    def recover(self, day: str):
        """Recover a JPEG committed just before a crash interrupted the index insert."""
        folder = self.day_path(day) / 'frames'
        with self.lock, self.connect() as db:
            known = {row[0] for row in db.execute('SELECT file FROM samples WHERE day=?', (day,))}
            for path in folder.glob('*.jpg'):
                if path.is_symlink() or not path.resolve().is_relative_to(self.day_path(day).resolve()):
                    raise ValueError('Unsafe frame path')
                relative = str(path.relative_to(self.root))
                if relative not in known:
                    try:
                        from PIL import Image
                        stamp = datetime.strptime(day + path.stem, '%Y-%m-%d%H%M%S_%f').isoformat()
                        with Image.open(path) as image:
                            image.verify()
                    except (ValueError, OSError):
                        continue  # Damaged/uncommitted files are retained until day cleanup.
                    db.execute('INSERT INTO samples VALUES (?,?,?,?,?,?,?)',
                               (relative, day, stamp, 'Recovered sample', '', 0, path.stat().st_size))

    def stats(self, day: str) -> dict:
        with self.connect() as db:
            count, size = db.execute('SELECT COUNT(*),COALESCE(SUM(bytes),0) FROM samples WHERE day=?', (day,)).fetchone()
            total = db.execute('SELECT COALESCE(SUM(bytes),0) FROM samples').fetchone()[0]
        return {'count': count, 'bytes': size, 'total_bytes': total}

    def pending(self, today: date) -> list[str]:
        with self.connect() as db:
            indexed = {r[0] for r in db.execute('SELECT DISTINCT day FROM samples WHERE day<?',(today.isoformat(),))}
        folders = {p.name for p in self.raw.iterdir()
                   if p.is_dir() and re.fullmatch(r'\d{4}-\d{2}-\d{2}', p.name) and p.name < today.isoformat()}
        return sorted(indexed | folders)

    def metrics(self, rows: list[dict]) -> dict:
        hours = [0] * 24
        apps = Counter()
        idle = 0
        for row in rows:
            hours[datetime.fromisoformat(row['ts']).hour] += 1
            apps[row['app'] or 'Unknown app'] += 1
            idle += row['idle'] >= 60
        return {'frames': len(rows), 'hours': hours, 'apps': apps.most_common(5),
                'sampled_minutes': round(len(rows) * 5 / 60, 1), 'idle_samples': idle}

    def save_report(self, day: str, report: dict):
        from .reports import render_html
        self.day_path(day)
        report = dict(report, day=day)
        html_path = self.reports / f'{day}.html'
        atomic_bytes(html_path, render_html(report).encode('utf-8'))
        # JSON is the commit marker; cleanup may only run after both files exist.
        atomic_json(self.reports / f'{day}.json', report)

    def purge(self, day: str, guard=nullcontext):
        folder = self.day_path(day)
        if not (self.reports / f'{day}.json').is_file() or not (self.reports / f'{day}.html').is_file():
            raise ValueError('A durable report is required before cleanup')
        report = json.loads((self.reports / f'{day}.json').read_text('utf-8'))
        if report.get('day') != day or not isinstance(report.get('metrics'), dict):
            raise ValueError('Invalid report; raw data retained')
        if folder.exists():
            items = [folder, *folder.rglob('*')]
            # Validate the complete set before the first deletion, including junctions.
            for item in items:
                reparse = getattr(item.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
                if item.is_symlink() or reparse:
                    raise ValueError('Refusing linked capture directory')
                if not item.resolve().is_relative_to(self.raw.resolve()):
                    raise ValueError('Capture path escaped storage')
            for item in sorted(items, key=lambda p: len(p.parts), reverse=True):
                # One file per consent lock: Stop never waits for an entire day's deletion.
                with guard():
                    item.rmdir() if item.is_dir() else item.unlink(missing_ok=True)
        with guard(), self.lock:
            with self.connect() as db:
                db.execute('PRAGMA secure_delete=ON')
                db.execute('DELETE FROM samples WHERE day=?', (day,))

    def report_list(self):
        return sorted(self.reports.glob('????-??-??.json'), reverse=True)
