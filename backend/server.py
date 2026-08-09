from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import re
import asyncio
import logging
import uuid
from io import BytesIO
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Optional

import httpx
from bs4 import BeautifulSoup
from PIL import Image as PILImage
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Font, Alignment, PatternFill

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

BASE = "https://www.kitrinomavro.com/board"
SITEMAP = BASE + "/sitemap.php"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "el,en;q=0.9"}

AVATAR_PX = 64
EXPORT_DIR = Path("/tmp/exports")
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI()
api_router = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# In-memory job store (fresh scraping, no persistence needed)
JOBS: Dict[str, dict] = {}


def is_default_avatar(url: str) -> bool:
    if not url:
        return True
    low = url.lower()
    return ("default_photo" in low or "letter_photos" in low
            or ("/set_resources_" in low and "default" in low))


async def fetch_topic_urls(client: httpx.AsyncClient) -> list:
    """Read the sitemap index and collect all forum topic URLs."""
    urls = []
    try:
        r = await client.get(SITEMAP)
        files = re.findall(r"<loc>(.*?)</loc>", r.text)
    except Exception as e:
        logger.error("sitemap index failed: %s", e)
        return urls
    topic_files = [f for f in files if "forums_Topic" in f]
    for f in topic_files:
        f = f.replace("http://", "https://")
        try:
            rr = await client.get(f)
            locs = re.findall(r"<loc>(.*?)</loc>", rr.text)
            urls.extend([u.replace("http://", "https://") for u in locs])
        except Exception as e:
            logger.error("sitemap file failed %s: %s", f, e)
    seen = set()
    out = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            out.append(u)
    return out


def parse_members(html: str) -> list:
    """Extract (username, avatar_url) from post author panes of a topic page."""
    soup = BeautifulSoup(html, "html.parser")
    found = []
    for aside in soup.select("aside.cAuthorPane"):
        name_el = aside.select_one("h3.cAuthorPane_author")
        if not name_el:
            continue
        username = name_el.get_text(strip=True)
        if not username:
            continue
        avatar = None
        photo = aside.select_one("li.cAuthorPane_photo .ipsUserPhoto img")
        if photo:
            avatar = photo.get("src") or photo.get("data-src")
        found.append((username, avatar))
    return found


async def download_avatar(client: httpx.AsyncClient, url: str) -> Optional[bytes]:
    try:
        r = await client.get(url, timeout=30)
        if r.status_code == 200 and r.content:
            return r.content
    except Exception:
        return None
    return None


def make_square_png(raw: bytes, px: int = AVATAR_PX) -> Optional[bytes]:
    try:
        img = PILImage.open(BytesIO(raw)).convert("RGBA")
    except Exception:
        return None
    bg = PILImage.new("RGBA", img.size, (255, 255, 255, 255))
    bg.paste(img, (0, 0), img)
    img = bg.convert("RGB")
    img.thumbnail((px, px), PILImage.LANCZOS)
    canvas = PILImage.new("RGB", (px, px), (255, 255, 255))
    canvas.paste(img, ((px - img.width) // 2, (px - img.height) // 2))
    out = BytesIO()
    canvas.save(out, format="PNG")
    return out.getvalue()


async def run_export(job_id: str, max_topics: int, delay: float):
    job = JOBS[job_id]
    limits = httpx.Limits(max_connections=6, max_keepalive_connections=6)
    try:
        async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True,
                                     timeout=30, limits=limits) as client:
            job.update(phase="collecting", message="Συλλογή λίστας topics…")
            topics = await fetch_topic_urls(client)
            if max_topics and max_topics > 0:
                topics = topics[:max_topics]
            job["total"] = len(topics)
            if not topics:
                job.update(status="error", message="Δεν βρέθηκαν topics για σάρωση.")
                return

            members: Dict[str, Optional[str]] = {}
            sem = asyncio.Semaphore(6)

            async def scan(url):
                async with sem:
                    try:
                        r = await client.get(url)
                        if r.status_code == 200:
                            for name, av in parse_members(r.text):
                                if name not in members or (not members[name] and av):
                                    members[name] = av
                    except Exception as e:
                        logger.warning("topic failed %s: %s", url, e)
                    finally:
                        job["processed"] += 1
                        job["members_found"] = len(members)
                        job["message"] = (f"Σάρωση {job['processed']}/{job['total']} topics "
                                           f"· {len(members)} μέλη")
                    await asyncio.sleep(delay)

            job.update(phase="scanning")
            tasks = [scan(u) for u in topics]
            for i in range(0, len(tasks), 6):
                if job.get("status") == "cancelled":
                    return
                await asyncio.gather(*tasks[i:i + 6])

            # ---- Download avatars ----
            job.update(phase="downloading",
                       message=f"Κατέβασμα avatars για {len(members)} μέλη…")
            names = sorted(members.keys(), key=lambda s: s.lower())
            avatar_imgs: Dict[str, bytes] = {}
            dl_done = 0
            for name in names:
                url = members[name]
                if url and not is_default_avatar(url):
                    raw = await download_avatar(client, url)
                    if raw:
                        png = make_square_png(raw)
                        if png:
                            avatar_imgs[name] = png
                dl_done += 1
                if dl_done % 5 == 0:
                    job["message"] = f"Κατέβασμα avatars {dl_done}/{len(names)}…"
                await asyncio.sleep(delay / 2 if delay else 0)

            # ---- Build Excel ----
            job.update(phase="building", message="Δημιουργία αρχείου Excel…")
            wb = Workbook()
            ws = wb.active
            ws.title = "Members"
            header_fill = PatternFill("solid", fgColor="111827")
            hfont = Font(color="FFFFFF", bold=True, size=12)
            ws["A1"] = "Avatar"
            ws["B1"] = "Username"
            for c in ("A1", "B1"):
                ws[c].fill = header_fill
                ws[c].font = hfont
                ws[c].alignment = Alignment(horizontal="center", vertical="center")
            ws.column_dimensions["A"].width = AVATAR_PX / 7.0 + 2
            ws.column_dimensions["B"].width = 32
            ws.row_dimensions[1].height = 22

            row = 2
            row_h = AVATAR_PX * 0.75 + 4  # px -> points
            for name in names:
                ws.row_dimensions[row].height = row_h
                if name in avatar_imgs:
                    xi = XLImage(BytesIO(avatar_imgs[name]))
                    xi.width = AVATAR_PX
                    xi.height = AVATAR_PX
                    ws.add_image(xi, f"A{row}")
                cell = ws.cell(row=row, column=2, value=name)
                cell.alignment = Alignment(vertical="center")
                row += 1

            fpath = EXPORT_DIR / f"{job_id}.xlsx"
            wb.save(fpath)
            job.update(status="done", phase="done",
                       file=str(fpath),
                       total_members=len(names),
                       with_avatar=len(avatar_imgs),
                       message=(f"Ολοκληρώθηκε · {len(names)} μέλη "
                                f"({len(avatar_imgs)} με avatar)"),
                       finished_at=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        logger.exception("export job failed")
        job.update(status="error", message=f"Σφάλμα: {e}")


@api_router.get("/")
async def root():
    return {"message": "Forum Members Exporter API"}


@api_router.post("/export/start")
async def start_export(payload: Optional[dict] = None):
    payload = payload or {}
    max_topics = int(payload.get("max_topics") or 0)
    delay = float(payload.get("delay") or 0.15)
    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "id": job_id, "status": "running", "phase": "queued",
        "processed": 0, "total": 0, "members_found": 0,
        "message": "Έναρξη…", "file": None,
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    asyncio.create_task(run_export(job_id, max_topics, delay))
    return {"job_id": job_id}


@api_router.get("/export/status/{job_id}")
async def export_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    data = {k: v for k, v in job.items() if k != "file"}
    data["download_ready"] = job.get("status") == "done"
    return data


@api_router.get("/export/download/{job_id}")
async def export_download(job_id: str):
    job = JOBS.get(job_id)
    if not job or job.get("status") != "done" or not job.get("file"):
        raise HTTPException(404, "Export not ready")
    return FileResponse(
        job["file"],
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="kitrinomavro_members.xlsx",
    )


app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
