from fastapi import FastAPI, APIRouter, HTTPException
from fastapi.responses import FileResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
import os
import re
import asyncio
import logging
import uuid
import unicodedata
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


# ==========================================================================
#  PREDICTIONS  (login-protected topic → normalized score Excel)
# ==========================================================================

LOGIN_URL = BASE + "/index.php?/login/"

GREEK_NUM = {
    "μηδεν": 0, "ενα": 1, "ενας": 1, "μια": 1, "μιαν": 1,
    "δυο": 2, "δυω": 2, "τρια": 3, "τρεις": 3, "τεσσερα": 4, "τεσσερις": 4,
    "πεντε": 5, "εξι": 6, "εξη": 6, "επτα": 7, "εφτα": 7,
    "οκτω": 8, "οχτω": 8, "εννεα": 9, "εννια": 9,
    "δεκα": 10, "εντεκα": 11, "εντεκαα": 11, "δωδεκα": 12,
}


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn")


def normalize_prediction(raw: str) -> Optional[str]:
    """Convert any prediction text (2-1, 2_1, 2 1, δυο ενα, δυο με ενα, 2:1 …)
    into canonical 'A-B'. Returns None if no plausible score found."""
    if not raw:
        return None
    t = strip_accents(raw).lower()
    # greek number words -> digits
    for w, d in sorted(GREEK_NUM.items(), key=lambda x: -len(x[0])):
        t = re.sub(r"\b" + w + r"\b", str(d), t)
    # connector words -> dash
    t = re.sub(r"\b(?:με|προς|εναντι|εναντιον)\b", "-", t)
    # scan for first "num <sep> num"
    for m in re.finditer(r"(\d{1,2})\s*(?:[-–—:/_.,]+|\s)\s*(\d{1,2})", t):
        a, b = int(m.group(1)), int(m.group(2))
        if a > 20 or b > 20:
            continue
        if a > 9 and b > 9:   # never two two-digit numbers
            continue
        # avoid catching part of a 4+ digit number (e.g. 2025)
        start, end = m.start(1), m.end(2)
        if start > 0 and t[start - 1].isdigit():
            continue
        if end < len(t) and t[end].isdigit():
            continue
        return f"{a}-{b}"
    return None


async def km_login() -> httpx.AsyncClient:
    """Return an authenticated AsyncClient (logged into the forum)."""
    user = os.environ.get("KM_USERNAME")
    pw = os.environ.get("KM_PASSWORD")
    if not user or not pw:
        raise RuntimeError("Δεν έχουν οριστεί στοιχεία σύνδεσης στο backend.")
    client = httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=60)
    r = await client.get(LOGIN_URL)
    soup = BeautifulSoup(r.text, "html.parser")
    form = None
    for f in soup.find_all("form"):
        if f.find("input", {"name": "auth"}):
            form = f
            break
    if not form:
        await client.aclose()
        raise RuntimeError("Δεν βρέθηκε η φόρμα σύνδεσης.")
    csrf_el = form.find("input", {"name": "csrfKey"})
    action = form.get("action") or LOGIN_URL
    data = {
        "csrfKey": csrf_el.get("value") if csrf_el else "",
        "auth": user, "password": pw,
        "remember_me": "1", "_processLogin": "usernamepassword",
    }
    await client.post(action, data=data, headers={"Referer": LOGIN_URL})
    if "ips4_member_id" not in client.cookies:
        await client.aclose()
        raise RuntimeError("Αποτυχία σύνδεσης — έλεγξε username/password.")
    return client


def parse_start_link(url: str):
    """Extract (topic_id, start_comment_id, page_hint) from a pasted post link."""
    tid = re.search(r"/topic/(\d+)", url)
    topic_id = tid.group(1) if tid else None
    cid = (re.search(r"[?&]comment=(\d+)", url)
           or re.search(r"#comment-(\d+)", url)
           or re.search(r"#findComment-(\d+)", url)
           or re.search(r"comment=(\d+)", url))
    start_cid = int(cid.group(1)) if cid else 0
    pg = re.search(r"/page/(\d+)", url)
    page_hint = int(pg.group(1)) if pg else None
    return topic_id, start_cid, page_hint


def parse_posts(html: str):
    """Yield (comment_id, username, text) for each post on a topic page."""
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for art in soup.select("article[id^=elComment_]"):
        m = re.search(r"elComment_(\d+)", art.get("id") or "")
        if not m:
            continue
        cid = int(m.group(1))
        name_el = art.select_one("aside h3.cAuthorPane_author")
        username = name_el.get_text(strip=True) if name_el else None
        body = art.select_one("[data-role=commentContent]")
        text = body.get_text(" ", strip=True) if body else ""
        if username:
            out.append((cid, username, text))
    return out


async def run_predictions(job_id: str, start_url: str, delay: float):
    job = JOBS[job_id]
    client = None
    try:
        topic_id, start_cid, page_hint = parse_start_link(start_url)
        if not topic_id:
            job.update(status="error", message="Μη έγκυρο link — δεν βρέθηκε topic id.")
            return
        job.update(phase="login", message="Σύνδεση στο φόρουμ…")
        client = await km_login()

        base_topic = f"{BASE}/index.php?/topic/{topic_id}-x/"

        # total pages
        r = await client.get(base_topic)
        if r.status_code != 200:
            job.update(status="error",
                       message="Δεν υπάρχει πρόσβαση στο topic (permission).")
            return
        soup = BeautifulSoup(r.text, "html.parser")
        pag = soup.select_one(".ipsPagination")
        last_page = 1
        if pag and pag.get("data-pages"):
            last_page = int(pag.get("data-pages"))
        else:
            nums = [int(x) for x in re.findall(r"/page/(\d+)/", str(pag or ""))]
            last_page = max(nums) if nums else 1

        # start page
        start_page = page_hint or 1
        if start_cid:
            rr = await client.get(base_topic + f"&do=findComment&comment={start_cid}")
            pm = re.search(r"/page/(\d+)/", str(rr.url))
            start_page = int(pm.group(1)) if pm else 1

        job["total"] = max(1, last_page - start_page + 1)
        job.update(phase="scanning")

        # collect posts in range (comment_id >= start_cid), keep last per user
        last_valid = {}   # user -> (cid, raw, norm)
        last_any = {}      # user -> (cid, raw)
        scanned = 0
        for p in range(start_page, last_page + 1):
            if job.get("status") == "cancelled":
                return
            try:
                pr = await client.get(base_topic + f"page/{p}/")
                for cid, user, text in parse_posts(pr.text):
                    if cid < start_cid:
                        continue
                    if user not in last_any or cid > last_any[user][0]:
                        last_any[user] = (cid, text)
                    norm = normalize_prediction(text)
                    if norm and (user not in last_valid or cid > last_valid[user][0]):
                        last_valid[user] = (cid, text, norm)
            except Exception as e:
                logger.warning("predictions page %s failed: %s", p, e)
            scanned += 1
            job["processed"] = scanned
            job["members_found"] = len(last_any)
            job["message"] = (f"Σάρωση σελίδας {start_page + scanned - 1}/{last_page} "
                              f"· {len(last_any)} χρήστες")
            await asyncio.sleep(delay)

        # build rows: prefer last valid prediction, else last post text
        job.update(phase="building", message="Δημιουργία αρχείου Excel…")
        rows = []
        for user in last_any:
            if user in last_valid:
                _, raw, norm = last_valid[user]
                rows.append((user, raw, norm))
            else:
                _, raw = last_any[user]
                rows.append((user, raw, ""))
        rows.sort(key=lambda x: x[0].lower())

        wb = Workbook()
        ws = wb.active
        ws.title = "Predictions"
        header_fill = PatternFill("solid", fgColor="111827")
        hfont = Font(color="FFFFFF", bold=True, size=12)
        headers_row = ["Username", "Αρχικό κείμενο", "Πρόβλεψη"]
        for i, h in enumerate(headers_row, start=1):
            c = ws.cell(row=1, column=i, value=h)
            c.fill = header_fill
            c.font = hfont
            c.alignment = Alignment(horizontal="center", vertical="center")
        ws.column_dimensions["A"].width = 26
        ws.column_dimensions["B"].width = 55
        ws.column_dimensions["C"].width = 12
        ws.row_dimensions[1].height = 22
        row = 2
        for user, raw, norm in rows:
            ws.cell(row=row, column=1, value=user)
            ws.cell(row=row, column=2, value=raw)
            pc = ws.cell(row=row, column=3, value=norm)
            pc.alignment = Alignment(horizontal="center")
            if norm:
                pc.font = Font(bold=True)
            row += 1

        fpath = EXPORT_DIR / f"{job_id}.xlsx"
        wb.save(fpath)
        parsed = sum(1 for _, _, n in rows if n)
        job.update(status="done", phase="done", file=str(fpath),
                   total_members=len(rows), with_avatar=parsed,
                   message=(f"Ολοκληρώθηκε · {len(rows)} χρήστες "
                            f"({parsed} με έγκυρη πρόβλεψη)"),
                   finished_at=datetime.now(timezone.utc).isoformat())
    except Exception as e:
        logger.exception("predictions job failed")
        job.update(status="error", message=f"Σφάλμα: {e}")
    finally:
        if client:
            await client.aclose()


@api_router.post("/predictions/start")
async def start_predictions(payload: Optional[dict] = None):
    payload = payload or {}
    start_url = (payload.get("start_url") or "").strip()
    delay = float(payload.get("delay") or 0.25)
    if not start_url:
        raise HTTPException(400, "Λείπει το link της πρώτης πρόβλεψης.")
    job_id = str(uuid.uuid4())
    JOBS[job_id] = {
        "id": job_id, "status": "running", "phase": "queued",
        "processed": 0, "total": 0, "members_found": 0,
        "message": "Έναρξη…", "file": None, "kind": "predictions",
        "started_at": datetime.now(timezone.utc).isoformat(),
    }
    asyncio.create_task(run_predictions(job_id, start_url, delay))
    return {"job_id": job_id}


@api_router.get("/predictions/status/{job_id}")
async def predictions_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    data = {k: v for k, v in job.items() if k != "file"}
    data["download_ready"] = job.get("status") == "done"
    return data


@api_router.get("/predictions/download/{job_id}")
async def predictions_download(job_id: str):
    job = JOBS.get(job_id)
    if not job or job.get("status") != "done" or not job.get("file"):
        raise HTTPException(404, "Export not ready")
    return FileResponse(
        job["file"],
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="kitrinomavro_predictions.xlsx",
    )



app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)
