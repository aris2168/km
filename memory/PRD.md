# Forum Members → Excel Exporter

## Problem statement
Εργαλείο που διαβάζει δημόσια δεδομένα μελών από το φόρουμ kitrinomavro.com (Invision Community) και παράγει .xlsx με στήλη A = avatar (ενσωματωμένη εικόνα 64x64 στο κελί) και στήλη B = username.

## User choices
- Όλα τα μέλη · avatar 64x64 · στήλες avatar+username · χωρίς cache (fresh scraping) · public scraping (χωρίς API key) · UI στα Ελληνικά.

## Architecture
- Frontend: React (JS) single-page dashboard, tactical/brutalist theme (design_guidelines.json), Phosphor icons, sonner toasts, polling status.
- Backend: FastAPI + httpx + BeautifulSoup (scraping), openpyxl (Excel με embedded images), PIL (resize 64x64). In-memory job store, asyncio background task.
- No DB used (fresh scraping per choice).

## Key discovery about kitrinomavro.com
- Site root redirects to /board (IPS Invision).
- Guest-restricted: members directory (/members/) redirects to forum home; /profile/ & hovercard return 403. No members sitemap.
- ONLY public source of username+avatar = post author panes inside topics.
- Sitemap index (sitemap.php) lists ~1591 forum topics. Scraper reads these, fetches each topic's first page, extracts unique (username, avatar) from `aside.cAuthorPane` → `h3.cAuthorPane_author` (username) + `.ipsUserPhoto img` (avatar).

## Implemented (2026-06)
- POST /api/export/start {max_topics, delay} → job_id (background scrape)
- GET /api/export/status/{id} → phase, processed/total, members_found, message, download_ready
- GET /api/export/download/{id} → kitrinomavro_members.xlsx
- Excel: header row, col A avatars (64x64 embedded, white-padded square), col B usernames, sorted alpha.
- Rate limiting: semaphore(6) + configurable delay between requests.
- UI: control panel (topic limit input + Start), live terminal log, progress bar, 3 metrics (topics/members/avatars), green download button, error box.
- Verified: full flow via curl (5 & 3 topics), xlsx inspected (46 embedded 64x64 images), UI screenshots idle/running/done.

## Known scope limitation
- "Όλα τα μέλη" περιορίζεται στα μέλη που εμφανίζονται δημόσια (έχουν ποστάρει), επειδή το φόρουμ δεν εκθέτει λίστα μελών/profiles σε επισκέπτες. Πλήρης λίστα θα απαιτούσε login ή REST API key.

## Predictions feature (2026-06)
- Νέο tab «Προβλέψεις → Excel». Ο χρήστης δίνει το link της πρώτης πρόβλεψης· το backend κάνει login στο φόρουμ (KM_USERNAME/KM_PASSWORD στο .env), βρίσκει τη σελίδα εκκίνησης (findComment), σαρώνει από εκεί μέχρι το τελευταίο post του topic.
- Το topic προβλέψεων είναι κλειστό για guests (IPS error 2F173/H) → απαιτείται login. Επιβεβαιωμένο login flow: GET /login/ csrfKey → POST auth/password/remember_me/_processLogin.
- Κρατά την ΤΕΛΕΥΤΑΙΑ έγκυρη πρόβλεψη ανά χρήστη. Normalizer μετατρέπει 2-1/2_1/2 1/2:1/δυο ενα/δυο με ενα/τρία μηδέν κλπ → κανονική μορφή "A-B" (0-20, όχι δύο διψήφια, αποφυγή ετών/ωρών).
- Excel: Username | Αρχικό κείμενο | Πρόβλεψη. Endpoints: /api/predictions/{start,status,download}.
- Verified: pages 156-158 → 53 users, 53 valid predictions; Excel inspected; UI screenshots (both tabs + full flow).

## Backlog / next
- P1: full topic pagination (scan όλες τις σελίδες κάθε topic, όχι μόνο 1η) για μεγαλύτερη κάλυψη μελών.
- P2: optional login/API-key mode για πραγματικά ΟΛΑ τα μέλη.
- P2: preview grid των μελών στο UI πριν το download.
