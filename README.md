# DocGuard — Document Authenticity & Forgery Detection

DocGuard is a production-ready, full-stack application designed to verify certificates and digitally verifiable documents. It combines QR code extraction, URL verification, official page scraping, OCR (Optical Character Recognition), data comparison, and image forensics to produce an explainable risk score and authenticity verdict.

## 🚀 Features

- **QR Code Detection**: Automatically detects and decodes QR verification codes.
- **URL Security**: Prevents SSRF, forces HTTPS, follows redirect chains safely, and ensures the domain matches a trusted provider registry.
- **Official Data Retrieval**: Safely scrapes and normalizes official verification pages (e.g., Coursera or generic JSON-LD/OpenGraph structures).
- **OCR Text Extraction**: Uses Tesseract OCR to extract name, ID, course, and date from the uploaded image/PDF.
- **Data Comparison**: Normalizes text and performs fuzzy/exact matching against the official source to catch tampering.
- **Image Forensics**: Performs Error Level Analysis (ELA) and noise variance checks to detect image manipulation.
- **Explainable Scoring**: A rule-based risk engine assigns a score and verdict (`VERIFIED`, `SUSPICIOUS`, `POSSIBLE_FORGERY`, `UNABLE_TO_VERIFY`) with a transparent evidence trail.
- **Admin Dashboard**: Manage trusted providers, view analytics, and track audit logs.

---

## 🏗️ Architecture

The system consists of three distinct components:

1. **Frontend**: Vite + React + Tailwind CSS (SPA)
2. **Backend**: Node.js + Express + MongoDB (API & Database interactions)
3. **Python Service**: FastAPI + OpenCV + PyMuPDF + Tesseract (Heavy lifting for CV and OCR)

---

## 💻 Local Development

### Prerequisites

- **Node.js** (v18+)
- **Python** (v3.13+)
- **MongoDB** (Local or Atlas URI)
- **Tesseract OCR** (Required for OCR, ensure `tesseract` is in your PATH or set `TESSERACT_CMD`)

### 1. Backend Setup

```bash
cd backend
npm install

# Create .env based on .env.example
# Ensure you set your MONGODB_URI and JWT_SECRET
cp .env.example .env

# Seed the database with default providers
npm run seed

# Start the dev server
npm run dev
```

### 2. Python Service Setup

```bash
cd python-service
python -m venv venv
# Activate venv:
# Windows: .\venv\Scripts\activate
# Mac/Linux: source venv/bin/activate

pip install -r requirements.txt

# Create .env
cp .env.example .env

# Start the FastAPI server
python run.py
```

### 3. Frontend Setup

```bash
cd frontend
npm install

# Create .env and set VITE_API_URL to http://localhost:5000/api
cp .env.example .env

# Start the React app
npm run dev
```

---

## 🚢 Deployment

DocGuard is configured for cloud deployment across different providers due to the resource requirements of the Python service.

### 1. Frontend (Vercel)
The frontend is a standard React SPA.
- **Platform**: Vercel
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **Environment Variables**: Set `VITE_API_URL` to your production backend URL.
- **Note**: A `vercel.json` is included to handle client-side routing.

### 2. Backend (Vercel Serverless Functions)
The Node.js backend is configured to run as a serverless function.
- **Platform**: Vercel
- **Root Directory**: `backend`
- **Environment Variables**:
  - `MONGODB_URI`: Your production MongoDB connection string.
  - `JWT_SECRET`: A secure random string.
  - `PYTHON_SERVICE_URL`: The URL of your deployed Python service.
- **Note**: A `vercel.json` is included to correctly route all traffic to `server.js`.

### 3. Python Service (Railway / Render)
The Python service requires system dependencies (like Tesseract and OpenCV) and is not suited for Vercel's strict serverless limits.
- **Platform**: Railway or Render
- **Root Directory**: `python-service`
- **Configuration**: A `Procfile` and `railway.json` are included.
- **System Dependencies**: You must ensure Tesseract OCR is installed on the deployment environment (e.g., using Nixpacks on Railway or a Dockerfile).

## 🛡️ Security Considerations
- Uploaded files are streamed to the Python service and immediately deleted after analysis.
- The URL Security module explicitly blocks private/local IP addresses to prevent Server-Side Request Forgery (SSRF) against internal resources.
- JWT tokens are used for authentication.
- Configured Rate Limiting on backend APIs.

## 📄 License
Demonstration purposes only.
