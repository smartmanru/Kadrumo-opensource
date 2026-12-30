import os
import secrets
import sqlite3
import time
from contextlib import contextmanager, closing
from hashlib import scrypt, sha256
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, SecretStr

app = FastAPI()
database = os.getenv("KADRUMO_DB", "library.sqlite")


@contextmanager
def db():
    with closing(sqlite3.connect(database)) as conn, conn:
        yield conn


with db() as conn:
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS accounts(email TEXT PRIMARY KEY, salt BLOB, verifier BLOB);
    CREATE TABLE IF NOT EXISTS sessions(id BLOB PRIMARY KEY, email TEXT, expires INTEGER);
    CREATE TABLE IF NOT EXISTS films(email TEXT, slug TEXT, title TEXT, PRIMARY KEY(email,slug));
    """)


class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: SecretStr = Field(min_length=10, max_length=128)


class Film(BaseModel):
    title: str = Field(min_length=1, max_length=150)


@app.get("/")
def home():
    return FileResponse(Path(__file__).with_name("index.html"))


def verifier(data, salt):
    return scrypt(data.password.get_secret_value().encode(), salt=salt, n=16384, r=8, p=2)


@app.post("/v1/register")
def register(data: Credentials):
    salt = secrets.token_bytes(16)
    try:
        with db() as c:
            c.execute("INSERT INTO accounts VALUES(?,?,?)",
                      (data.email.casefold(), salt, verifier(data, salt)))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Email already registered")
    return login(data)


@app.post("/v1/login")
def login(data: Credentials):
    email = data.email.casefold()
    with db() as c:
        account = c.execute("SELECT salt,verifier FROM accounts WHERE email=?", (email,)).fetchone()
        if not account or not secrets.compare_digest(verifier(data, account[0]), account[1]):
            raise HTTPException(401)
        token = secrets.token_urlsafe(32)
        c.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
        c.execute("INSERT INTO sessions VALUES(?,?,?)",
                  (sha256(token.encode()).digest(), email, time.time()+86400))
    return {"token": token}


def session(header):
    if not header.startswith("Bearer "):
        raise HTTPException(401)
    digest = sha256(header[7:].encode()).digest()
    with db() as c:
        row = c.execute("SELECT email FROM sessions WHERE id=? AND expires>?",
                        (digest, time.time())).fetchone()
    if not row:
        raise HTTPException(401)
    return digest, row[0]


@app.post("/v1/logout")
def logout(authorization: str = Header("")):
    with db() as c:
        c.execute("DELETE FROM sessions WHERE id=?", (session(authorization)[0],))
    return {}


@app.get("/v1/library")
def library(authorization: str = Header("")):
    email = session(authorization)[1]
    with db() as c:
        return {"titles": [r[0] for r in c.execute(
            "SELECT title FROM films WHERE email=? ORDER BY rowid DESC", (email,))]}


@app.put("/v1/library")
def add(film: Film, authorization: str = Header("")):
    email = session(authorization)[1]
    title = film.title.strip()
    if not title:
        raise HTTPException(422)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO films VALUES(?,?,?)", (email, title.casefold(), title))
    return library(authorization)
