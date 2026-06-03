from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from typing import Optional
from pathlib import Path
import database
import ai

RESUME_DIR = Path(__file__).parent / "resume"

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
    tokens_used: Optional[int] = 0

class AnalyzeRequest(BaseModel):
    description: str
    company_url: Optional[str] = None
    recruiter_name: Optional[str] = None

@app.post("/api/jobs/analyze")
async def analyze_job(req: AnalyzeRequest):
    is_gupy = req.company_url and ".gupy.io" in req.company_url
    if not req.description.strip() and not is_gupy:
        raise HTTPException(400, "Descrição vazia")
    try:
        result = await run_in_threadpool(ai.analyze, req.description, req.company_url or None, req.recruiter_name or None)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Erro na análise: {e}")
    return result

@app.get("/api/balance")
async def get_balance():
    import requests as req
    data = await run_in_threadpool(ai.balance)
    if not data or not data.get("is_available"):
        return {"available": False}

    infos = data.get("balance_infos", [])
    currency = infos[0].get("currency", "USD") if infos else "USD"
    total    = sum(float(b.get("total_balance", 0)) for b in infos)

    brl = None
    try:
        r = req.get(f"https://api.frankfurter.app/latest?from={currency}&to=BRL", timeout=5)
        brl = total * r.json()["rates"]["BRL"]
    except Exception:
        pass

    # estimate analyses remaining — blended DeepSeek rate: ~$0.60 per 1M tokens (USD)
    COST_PER_TOKEN_USD = 0.60 / 1_000_000
    total_usd = total if currency == "USD" else total / 7.2
    with database.get_conn() as conn:
        row = conn.execute(
            "SELECT AVG(tokens_used) as avg FROM jobs WHERE tokens_used > 0"
        ).fetchone()
    avg_tokens = row["avg"] or 5000
    cost_per_analysis = avg_tokens * COST_PER_TOKEN_USD
    analyses_left = int(total_usd / cost_per_analysis) if cost_per_analysis else None

    return {
        "available":     True,
        "brl":           round(brl, 2) if brl is not None else None,
        "original":      f"{currency} {total:.2f}",
        "analyses_left": analyses_left,
    }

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
            """INSERT INTO jobs (company, role, url, description, recruiter_message, resume_file, status, tokens_used)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [job.company, job.role, job.url, job.description,
             job.recruiter_message, job.resume_file, job.status, job.tokens_used]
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

@app.get("/api/jobs/{job_id}/resume")
def download_resume(job_id: int):
    with database.get_conn() as conn:
        row = conn.execute("SELECT resume_file FROM jobs WHERE id = ?", [job_id]).fetchone()
    if not row or not row["resume_file"]:
        raise HTTPException(404, "Currículo não encontrado")
    path = RESUME_DIR / row["resume_file"]
    if not path.exists():
        raise HTTPException(404, "Arquivo não encontrado")
    return FileResponse(path, filename=row["resume_file"], media_type="application/pdf")

@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int):
    with database.get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id = ?", [job_id])
        conn.commit()
    return {"ok": True}

app.mount("/", StaticFiles(directory="static", html=True), name="static")
