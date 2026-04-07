# Smart Warehouse Monitoring System — Backend API

## Project Structure

```
warehouse/
├── database.py           ← SQLAlchemy models (4 tables)
├── schemas.py            ← Pydantic request / response models
├── helmet_service.py     ← YOLO inference logic (extracted from main.py)
├── api.py                ← FastAPI endpoints
├── attendance_main.py    ← Updated Tkinter app (sends events to API)
├── requirements.txt
└── best.pt               ← your trained YOLOv8 model (place here)
```

---

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Place your trained model
cp /path/to/best.pt ./best.pt

# 3. Start the API server
uvicorn api:app --reload --host 0.0.0.0 --port 8000
```

The database file `smart_warehouse.db` is created automatically on first run.

---

## API Endpoints

### Health
| Method | URL | Description |
|--------|-----|-------------|
| GET | `/` | Health check |

### Employees
| Method | URL | Description |
|--------|-----|-------------|
| POST | `/employees` | Register new employee |
| GET | `/employees` | List all employees |

### Attendance (from face recognition system)
| Method | URL | Description |
|--------|-----|-------------|
| POST | `/attendance/log` | Log login or logout event |
| GET | `/attendance/logs` | Get all records (filters: name, action, date range) |
| GET | `/attendance/today` | Today's summary with current headcount |

### Helmet / PPE Detection
| Method | URL | Description |
|--------|-----|-------------|
| POST | `/detect/helmet` | Upload video → run YOLO → save to DB → return results |
| GET | `/helmet/logs` | List all detection sessions |
| GET | `/helmet/stats` | Overall compliance statistics |
| GET | `/violations` | List individual violation detections |

---

## Interactive API Docs

After starting the server, open:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**:      http://localhost:8000/redoc

---

## Example: Upload a video for helmet detection

```bash
curl -X POST http://localhost:8000/detect/helmet \
  -F "video=@test1.mp4" \
  -F "conf_threshold=0.4" \
  -F "sample_every=1"
```

Response:
```json
{
  "log_id": 1,
  "video_filename": "test1.mp4",
  "total_frames": 342,
  "total_persons": 187,
  "total_helmets": 154,
  "total_violations": 33,
  "compliance_rate": 82.4,
  "overall_status": "VIOLATION",
  "output_video_path": "annotated_outputs/test1_annotated.mp4",
  "frame_results": [...]
}
```

---

## Example: Log an attendance event

```bash
curl -X POST http://localhost:8000/attendance/log \
  -H "Content-Type: application/json" \
  -d '{"employee_name": "Ahmed", "action": "in", "source": "camera"}'
```

---

## Switch to PostgreSQL

In `database.py`, replace the `DATABASE_URL` line:

```python
DATABASE_URL = "postgresql://user:password@localhost:5432/smart_warehouse"
```

And in `requirements.txt`, uncomment:
```
psycopg2-binary==2.9.9
```

---

## Database Tables

| Table | Description |
|-------|-------------|
| `employees` | Registered workers (name, department, face pickle path) |
| `attendance_logs` | Every login / logout event with timestamp |
| `helmet_logs` | One row per processed video (summary counts + status) |
| `violations` | One row per individual violation detection (with bounding box) |
