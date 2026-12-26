"""Private study. Only random invitation digests are deployed."""

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

DIGESTS = {
    "8b3adbf93eb56da1811d56b40d60259305404893156adf5500d3bf873ec4c3ce": "P01",
    "0bedb80ce650ede80bd2ddf49b182100656e729fa8c8b6d45f36ff803d311cd8": "P02",
    "e8c5388bd525d62358a787bf0dae850bf9f176e2572c8c5cb6294fc5183ea69a": "P03",
    "b5487f98886e3b6aa3e9d20698256afe4fadd5b926607b87164f6a2ecff1997f": "P04",
    "92a22b3ec056fc62eddbbb7e5a03235c781d772c0483461d805a874806704f23": "P05",
    "6736a6cca40921b14aa5371b2444cc50f039875c6a4b1599afe401af65828823": "TEST",
    "d16f83a58021423884214bdab66b3c3717d161799faf3ba719bf562f822cac2f": "admin",
}
ORDERS = [
    [1, 5, 2, 3, 6, 4],
    [1, 5, 2, 3, 6, 4],
    [4, 6, 3, 2, 5, 1],
    [4, 6, 3, 2, 5, 1],
    [6, 3, 4, 5, 1, 2],
]


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    position: int = Field(ge=1, le=6)
    conflict: Literal["yes", "no", "skip"]
    days: int = Field(ge=0, le=3660)
    seconds: float = Field(gt=0, le=86400)
    confidence: int = Field(ge=1, le=5)
    ease: int = Field(ge=1, le=5)
    feedback: str = Field(max_length=300)


def identity(request):
    auth = request.headers.get("authorization", "")
    pid = DIGESTS.get(hashlib.sha256(auth.removeprefix("Bearer ").encode()).hexdigest())
    if not pid or not auth.startswith("Bearer "):
        raise HTTPException(403, "Private invitation required.")
    return pid


@contextmanager
def database():
    url = os.getenv("STUDY_DATABASE_URL")
    local = os.getenv("STUDY_TEST_DB")
    try:
        if url:
            import psycopg

            conn = psycopg.connect(url, connect_timeout=8)
        elif local and os.getenv("ENVIRONMENT") != "production":
            conn = sqlite3.connect(local)
        else:
            raise HTTPException(503, "Study storage unavailable.")
        try:
            with conn:

                def sql(q, args=()):
                    return conn.execute(q.replace("?", "%s") if url else q, args)

                sql(
                    "CREATE TABLE IF NOT EXISTS cm_reviews (pid TEXT, step INTEGER, answer TEXT NOT NULL, PRIMARY KEY(pid,step))"
                )
                yield sql
        finally:
            conn.close()
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Study storage unavailable. Retry safely.") from None


def progress(request: Request):
    pid = identity(request)
    with database() as sql:
        if pid == "admin":
            records = [
                json.loads(r[0]) for r in sql("SELECT answer FROM cm_reviews ORDER BY pid,step")
            ]
            return {
                "pid": pid,
                "rows": [r for r in records if r["participant"] != "TEST"],
                "test": [r for r in records if r["participant"] == "TEST"],
            }
        return {
            "pid": pid,
            "count": sql("SELECT COUNT(*) FROM cm_reviews WHERE pid=?", (pid,)).fetchone()[0],
        }


def submit(request: Request, a: Answer):
    pid = identity(request)
    if pid == "admin":
        raise HTTPException(403)
    n = 0 if pid == "TEST" else int(pid[-1]) - 1
    tasks = json.loads((Path(__file__).resolve().parents[2] / "user-study/tasks.json").read_text())
    t = tasks[ORDERS[n][a.position - 1]]
    done = a.conflict != "skip"
    yes = a.conflict == "yes"
    row = dict(
        participant=pid,
        task=t["id"],
        mode="assisted" if (a.position <= 3) == (n % 2 == 1) else "manual",
        order=a.position,
        seconds=a.seconds,
        conflict=a.conflict,
        days=a.days,
        correct=int(done and yes == t["conflict"] and a.days == t["days"]),
        missed=int(not yes and t["conflict"]),
        completed=int(done),
        confidence=a.confidence,
        ease=a.ease,
        feedback=a.feedback,
    )
    with database() as sql:
        count = sql("SELECT COUNT(*) FROM cm_reviews WHERE pid=?", (pid,)).fetchone()[0]
        if (
            count != a.position - 1
            or sql(
                "INSERT INTO cm_reviews VALUES(?,?,?) ON CONFLICT DO NOTHING",
                (pid, a.position, json.dumps(row)),
            ).rowcount
            != 1
        ):
            raise HTTPException(409, "Already recorded or out of order. Reload to resume.")
    return {"count": a.position}
