from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from pathlib import Path
import database
import ai

RESUME_DIR = Path(__file__).parent / "resume"

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)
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

class ResumeCompileRequest(BaseModel):
    latex: str

class ResumeUpdateRequest(BaseModel):
    content: str

class AnalyzeRequest(BaseModel):
    description: str
    company_url: Optional[str] = None
    recruiter_name: Optional[str] = None
    company_about: Optional[str] = None

@app.post("/api/jobs/analyze")
async def analyze_job(req: AnalyzeRequest):
    if not req.description.strip() and not req.company_url:
        raise HTTPException(400, "Descrição vazia")
    try:
        result = await run_in_threadpool(
            ai.analyze, req.description, req.company_url or None,
            req.recruiter_name or None, req.company_about or None
        )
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

@app.get("/api/resume/status")
def resume_status():
    return {"exists": (RESUME_DIR / "resume.tex").exists()}

@app.get("/api/resume/pdf")
async def get_resume_pdf():
    path = RESUME_DIR / "resume.tex"
    if not path.exists():
        raise HTTPException(404, "Currículo não encontrado")
    pdf = await run_in_threadpool(ai.compile_latex, path.read_text())
    if not pdf:
        raise HTTPException(500, "Falha ao compilar o PDF")
    from fastapi.responses import Response
    return Response(content=pdf, media_type="application/pdf")

@app.post("/api/resume/compile")
async def compile_resume(req: ResumeCompileRequest):
    if not req.latex.strip():
        raise HTTPException(400, "Conteúdo LaTeX vazio")
    pdf = await run_in_threadpool(ai.compile_latex, req.latex)
    if not pdf:
        raise HTTPException(500, "Falha ao compilar o PDF")
    from fastapi.responses import Response
    return Response(content=pdf, media_type="application/pdf")

@app.post("/api/resume/from-pdf")
async def resume_from_pdf(file: UploadFile = File(...)):
    if not (file.filename or "").endswith(".pdf"):
        raise HTTPException(400, "Apenas arquivos .pdf são aceitos")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(400, "Arquivo muito grande (máx 10 MB)")
    try:
        latex = await run_in_threadpool(ai.resume_from_pdf, content)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, f"Erro na conversão: {e}")
    return {"latex": latex}

@app.get("/api/resume")
def get_resume_content():
    path = RESUME_DIR / "resume.tex"
    if not path.exists():
        raise HTTPException(404, "Currículo não encontrado")
    return {"content": path.read_text(), "exists": True}

@app.post("/api/resume")
async def upload_resume(file: UploadFile = File(...)):
    if not (file.filename or "").endswith(".tex"):
        raise HTTPException(400, "Apenas arquivos .tex são aceitos")
    content = await file.read()
    if len(content) > 2 * 1024 * 1024:
        raise HTTPException(400, "Arquivo muito grande (máx 2 MB)")
    RESUME_DIR.mkdir(exist_ok=True)
    (RESUME_DIR / "resume.tex").write_bytes(content)
    return {"ok": True}

@app.patch("/api/resume")
def update_resume_content(req: ResumeUpdateRequest):
    if not req.content.strip():
        raise HTTPException(400, "Conteúdo vazio")
    RESUME_DIR.mkdir(exist_ok=True)
    (RESUME_DIR / "resume.tex").write_text(req.content)
    return {"ok": True}

@app.delete("/api/resume")
def delete_resume():
    path = RESUME_DIR / "resume.tex"
    if path.exists():
        path.unlink()
    return {"ok": True}

app.mount("/", StaticFiles(directory="static", html=True), name="static")
