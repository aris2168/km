# Τοπική Εκτέλεση (Offline) — Kitrinomavro Export Tools

Οδηγίες για να τρέχεις το εργαλείο στον δικό σου υπολογιστή, όποτε το θέλεις.

> ⚠️ Το εργαλείο τρέχει τοπικά, αλλά για το scraping χρειάζεται **σύνδεση στο internet**
> (για να διαβάσει το φόρουμ kitrinomavro.com).

---

## 1. Τι πρέπει να έχεις εγκατεστημένο (μία φορά)

- **Python 3.11+** → https://www.python.org/downloads/
- **Node.js 20+** → https://nodejs.org/  (και μετά: `npm install -g yarn`)
- **MongoDB**: ΔΕΝ χρειάζεται να το εγκαταστήσεις. Οι λειτουργίες (μέλη/προβλέψεις)
  δεν το χρησιμοποιούν — αρκεί να υπάρχει η μεταβλητή `MONGO_URL` στο `.env` (βλ. πιο κάτω).

---

## 2. Ρύθμιση Backend

Άνοιξε ένα terminal στον φάκελο `backend/`:

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

Βεβαιώσου ότι υπάρχει αρχείο `backend/.env` με το εξής περιεχόμενο:

```
MONGO_URL="mongodb://localhost:27017"
DB_NAME="km_local"
CORS_ORIGINS="*"
KM_USERNAME="ΤΟ_USERNAME_ΣΟΥ_ΣΤΟ_ΦΟΡΟΥΜ"
KM_PASSWORD="Ο_ΚΩΔΙΚΟΣ_ΣΟΥ_ΣΤΟ_ΦΟΡΟΥΜ"
```

Ξεκίνα το backend:

```bash
uvicorn server:app --host 0.0.0.0 --port 8001
```

Άφησέ το να τρέχει σε αυτό το terminal.

---

## 3. Ρύθμιση Frontend

Άνοιξε **δεύτερο** terminal στον φάκελο `frontend/`:

```bash
cd frontend
yarn install
```

Δημιούργησε/άλλαξε το αρχείο `frontend/.env` ώστε να δείχνει στο τοπικό backend:

```
REACT_APP_BACKEND_URL=http://localhost:8001
```

Ξεκίνα το frontend:

```bash
yarn start
```

Θα ανοίξει αυτόματα στον browser: **http://localhost:3000**

---

## 4. Χρήση

- **ΜΕΛΗ → EXCEL**: πάτα «Ξεκίνα εξαγωγή» (κενό όριο = όλα τα μέλη).
- **ΠΡΟΒΛΕΨΕΙΣ → EXCEL**: επικόλλησε το link της πρώτης πρόβλεψης και πάτα
  «Μάζεψε προβλέψεις». Κατέβασε το `.xlsx`.

---

## 5. Την επόμενη φορά (γρήγορη εκκίνηση)

Terminal 1:
```bash
cd backend && source .venv/bin/activate && uvicorn server:app --port 8001
```
Terminal 2:
```bash
cd frontend && yarn start
```

(Στα Windows χρησιμοποίησε `.venv\Scripts\activate` αντί για `source .venv/bin/activate`.)
