from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import database

app = FastAPI()
database.init_db()

class JobUpdate(BaseModel):
    status: Optional[str] = None
    referral_requested: Optional[bool] = None
    notes: Optional[str] = None
    url: Optional[str] = None
    applied_at: Optional[str] = None

class JobCreate(BaseModel):
    company: str
    role: str
    url: Optional[str] = ""
    description: Optional[str] = ""
    recruiter_message: Optional[str] = ""
    resume_file: Optional[str] = ""
    status: Optional[str] = "salva"

@app.get("/api/jobs")
def get_jobs():
    with database.get_conn() as conn:
        rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]

@app.get("/api/jobs/{job_id}")
def get_job(job_id: int):
    with database.get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", [job_id]).fetchone()
        if not row:
            raise HTTPException(404, "Job not found")
        return dict(row)

@app.post("/api/jobs")
def create_job(job: JobCreate):
    with database.get_conn() as conn:
        cursor = conn.execute(
            """INSERT INTO jobs (company, role, url, description, recruiter_message, resume_file, status)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            [job.company, job.role, job.url, job.description,
             job.recruiter_message, job.resume_file, job.status]
        )
        conn.commit()
        return {"id": cursor.lastrowid}

@app.patch("/api/jobs/{job_id}")
def update_job(job_id: int, update: JobUpdate):
    data = {k: v for k, v in update.model_dump().items() if v is not None}
    if not data:
        raise HTTPException(400, "No fields to update")
    if "referral_requested" in data:
        data["referral_requested"] = int(data["referral_requested"])
    set_clause = ", ".join(f"{k} = ?" for k in data)
    values = list(data.values()) + [job_id]
    with database.get_conn() as conn:
        conn.execute(f"UPDATE jobs SET {set_clause} WHERE id = ?", values)
        conn.commit()
    return {"ok": True}

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int):
    with database.get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id = ?", [job_id])
        conn.commit()
    return {"ok": True}

app.mount("/", StaticFiles(directory="static", html=True), name="static")
