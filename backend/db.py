import os
import sqlite3
import json
from typing import Optional, Dict, Any

DB_PATH = os.environ.get("NOTREALLY_DB_PATH", os.path.join(os.path.dirname(__file__), "notreally.db"))


def get_conn() -> sqlite3.Connection:
	# timeout lets the background analysis thread and the polling request thread
	# wait briefly for each other instead of failing with "database is locked".
	conn = sqlite3.connect(DB_PATH, timeout=30)
	conn.row_factory = sqlite3.Row
	return conn


def init_db() -> None:
	conn = get_conn()
	try:
		conn.execute(
			"""
			CREATE TABLE IF NOT EXISTS jobs (
				id TEXT PRIMARY KEY,
				filename TEXT,
				filepath TEXT,
				status TEXT,
				created_at TEXT,
				results_json TEXT,
				progress INTEGER DEFAULT 0,
				stage TEXT
			)
			"""
		)
		# Migrate older databases created before the progress/stage columns existed.
		cols = {row[1] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
		if "progress" not in cols:
			conn.execute("ALTER TABLE jobs ADD COLUMN progress INTEGER DEFAULT 0")
		if "stage" not in cols:
			conn.execute("ALTER TABLE jobs ADD COLUMN stage TEXT")
		conn.commit()
	finally:
		conn.close()


def insert_job(job_id: str, filename: str, filepath: str, status: str, created_at: str, progress: int = 0, stage: str = "queued") -> None:
	conn = get_conn()
	try:
		conn.execute(
			"INSERT INTO jobs (id, filename, filepath, status, created_at, results_json, progress, stage) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
			(job_id, filename, filepath, status, created_at, None, int(progress), stage),
		)
		conn.commit()
	finally:
		conn.close()


def update_job_progress(job_id: str, progress: int, stage: Optional[str] = None) -> None:
	"""Update only the live progress (and optionally the stage) of a running job."""
	conn = get_conn()
	try:
		if stage is not None:
			conn.execute(
				"UPDATE jobs SET progress = ?, stage = ? WHERE id = ?",
				(int(progress), stage, job_id),
			)
		else:
			conn.execute(
				"UPDATE jobs SET progress = ? WHERE id = ?",
				(int(progress), job_id),
			)
		conn.commit()
	finally:
		conn.close()


def update_job_result(job_id: str, status: str, results: Optional[Dict[str, Any]], progress: Optional[int] = None, stage: Optional[str] = None) -> None:
	conn = get_conn()
	try:
		results_json = json.dumps(results) if results is not None else None
		if progress is None:
			progress = 100 if status == "completed" else 0
		if stage is None:
			stage = status
		conn.execute(
			"UPDATE jobs SET status = ?, results_json = ?, progress = ?, stage = ? WHERE id = ?",
			(status, results_json, int(progress), stage, job_id),
		)
		conn.commit()
	finally:
		conn.close()


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
	conn = get_conn()
	try:
		cur = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
		row = cur.fetchone()
		if not row:
			return None
		data = dict(row)
		results = json.loads(data["results_json"]) if data.get("results_json") else None
		return {
			"job_id": data["id"],
			"status": data["status"],
			"results": results,
			"created_at": data["created_at"],
			"filename": data["filename"],
			"progress": data.get("progress") or 0,
			"stage": data.get("stage"),
		}
	finally:
		conn.close()
