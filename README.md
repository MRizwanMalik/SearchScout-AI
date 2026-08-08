# 🔎 SearchScout AI — Intelligent Business, Lead & Talent Discovery

**SearchScout AI** is a full-stack search and enrichment platform designed to discover local businesses, sales prospects, job opportunities, and relevant talent across multiple data sources.

It combines a **FastAPI backend**, a **React + Vite frontend**, multi-provider search, and contact enrichment to turn targeted searches into structured, exportable results.

---

## 📚 Table of Contents

- [📋 Introduction](#-introduction)
- [🌟 Key Features](#-key-features)
- [🧠 How It Works](#-how-it-works)
- [🛠️ Tech Stack](#️-tech-stack)
- [🗂️ Project Structure](#️-project-structure)
- [⚙️ Requirements](#️-requirements)
- [🚀 Getting Started](#-getting-started)
- [🔐 Environment Variables](#-environment-variables)
- [🔍 Usage](#-usage)
- [📡 API Example](#-api-example)
- [📊 Search Providers](#-search-providers)
- [📤 Export & Lead Management](#-export--lead-management)
- [⚠️ Production Notes](#️-production-notes)
- [🛣️ Roadmap](#️-roadmap)
- [🤝 Development](#-development)
- [📬 Contact](#-contact)
- [📜 License](#-license)

---

## 📋 Introduction

**SearchScout AI** helps users search for highly targeted opportunities from one control panel.

The platform supports two major discovery workflows:

### 🏢 Business & Lead Discovery

Search by:

- Country
- Region
- City
- Area
- Business type
- Free-text business query

The system can identify businesses with or without websites and enrich available records with public contact information such as **phone numbers, email addresses, and website links**.

### 👥 Talent & Opportunity Discovery

SearchScout AI is also designed for targeted discovery workflows where users need to identify:

- Relevant talent for a specific role
- Job-specific candidates
- Professional prospects
- Hiring opportunities
- Search results from supported external sources

This makes the project useful for both **lead generation** and **talent sourcing** workflows.

---

## 🌟 Key Features

- 🌍 **Location Targeting** — Search by country, region, city, and area.
- 🏢 **Business Discovery** — Find businesses by category or free-text query.
- 👥 **Talent Discovery** — Support targeted candidate and professional search workflows.
- 🔎 **Multi-Provider Search** — Google Places, SerpAPI, and OpenStreetMap / Overpass.
- 📞 **Contact Enrichment** — Extract publicly available phone numbers and emails when available.
- 🌐 **Website Detection** — Separate businesses with websites from businesses without websites.
- 📊 **Split Result Views** — All / No Website / With Website.
- 📥 **CSV Export** — Export filtered search results for further analysis.
- ⚡ **FastAPI Backend** — Async API architecture for search and enrichment.
- ⚛️ **React Control Panel** — Modern frontend built with React, TypeScript, and Vite.
- 🔐 **Environment-Based Configuration** — API keys and runtime settings are kept outside source code.
- 🧩 **Modular Architecture** — Providers, enrichment, models, API routes, and utilities are separated cleanly.

---

## 🧠 How It Works

```text
User Search
    │
    ▼
Target Selection
Country → Region → City → Area → Business / Talent Query
    │
    ▼
SearchScout API
    │
    ├── Google Places
    ├── SerpAPI
    └── OpenStreetMap / Overpass
    │
    ▼
Result Normalization
    │
    ▼
Contact / Website Enrichment
    │
    ├── Phone
    ├── Email
    └── Website
    │
    ▼
Structured Results
    │
    ├── All Results
    ├── With Website
    └── Without Website
    │
    ▼
CSV Export / Further Outreach
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| 🐍 Backend | Python, FastAPI |
| ⚛️ Frontend | React, TypeScript, Vite |
| 🌍 Business Search | Google Places API, SerpAPI, OpenStreetMap / Overpass |
| 🧭 Geocoding | OpenStreetMap Nominatim |
| 🔎 Enrichment | Public website lookup and contact extraction |
| 📦 Package Management | pip, npm |
| 📤 Export | CSV |
| 🔐 Configuration | `.env` |
| 🚀 Local API Server | Uvicorn |

---

## 🗂️ Project Structure

```text
SearchScout-AI/
├── backend/
│   ├── .venv/
│   ├── app/
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── schemas.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── agent.py
│   │   │   ├── email_finder.py
│   │   │   ├── providers.py
│   │   │   └── web_lookup.py
│   │   ├── utils/
│   │   │   ├── __init__.py
│   │   │   └── contacts.py
│   │   ├── __init__.py
│   │   ├── config.py
│   │   └── main.py
│   └── requirements.txt
│
├── frontend/
│   ├── dist/
│   │   ├── assets/
│   │   └── index.html
│   ├── src/
│   │   ├── components/
│   │   ├── lib/
│   │   ├── styles/
│   │   ├── App.tsx
│   │   ├── main.tsx
│   │   └── vite-env.d.ts
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── tsconfig.json
│   └── vite.config.ts
│
├── data/
│   └── exports/
├── .env
├── .env.example
├── .gitignore
├── README.md
└── start.ps1
```

> **Note:** `.venv`, `node_modules`, `dist`, `.env`, caches, and generated exports should normally remain excluded from Git where appropriate.

---

## ⚙️ Requirements

### Backend

- **Python 3.10+**
- **FastAPI**
- **Uvicorn**
- Dependencies listed in `backend/requirements.txt`

### Frontend

- **Node.js 18+**
- **npm**
- React
- TypeScript
- Vite

### Optional API Access

For broader search coverage, configure one or more provider keys:

- **Google Places API**
- **SerpAPI**

Without API keys, the application can use **OpenStreetMap / Overpass** as its free fallback for supported local-business searches.

---

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/MRizwanMalik/SearchScout-AI.git
cd SearchScout-AI
```

### 2. Configure Environment Variables

Copy the example environment file:

```powershell
Copy-Item .env.example .env
```

Then add your API keys and configuration values to `.env`.

---

### 3. Start the Backend

```powershell
cd backend

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend API:

```text
http://127.0.0.1:8000
```

Interactive API documentation:

```text
http://127.0.0.1:8000/docs
```

---

### 4. Start the Frontend

Open a new PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

Frontend UI:

```text
http://127.0.0.1:5173
```

---

### 5. Or Use the Launcher

From the project root:

```powershell
.\start.ps1
```

This provides a convenient way to start the project locally.

---

## 🔐 Environment Variables

Create a `.env` file from `.env.example`.

Example:

```env
GOOGLE_PLACES_API_KEY=
SERPAPI_API_KEY=

MAX_CONCURRENT_ENRICHMENTS=5

NOMINATIM_USER_AGENT=SearchScoutAI/1.0
```

### Available Provider Keys

| Variable | Purpose |
|---|---|
| `GOOGLE_PLACES_API_KEY` | Google Places search |
| `SERPAPI_API_KEY` | SerpAPI Google Maps search |
| `MAX_CONCURRENT_ENRICHMENTS` | Limits parallel enrichment work |
| `NOMINATIM_USER_AGENT` | User-Agent for OpenStreetMap Nominatim |

> Never commit real API keys or secrets to GitHub.

---

## 🔍 Usage

### Business Discovery

1. Select a **country**.
2. Enter or select the **region/state**.
3. Select the **city**.
4. Add an optional **area**.
5. Enter a **business type**, such as:
   - Dental clinic
   - Restaurant
   - Salon
   - Pharmacy
   - Gym
   - Software company
6. Select a search provider.
7. Set the maximum number of results.
8. Enable contact enrichment if required.
9. Run the search.
10. Review:
    - **All**
    - **No Website**
    - **With Website**
11. Export useful results to CSV.

### Talent / Prospect Discovery

Use targeted search criteria to identify relevant professional prospects or talent for a particular job, skill set, or sourcing requirement through the supported discovery workflow.

SearchScout AI is intended to centralize discovery and enrichment rather than manually checking multiple sources one by one.

---

## 📡 API Example

### Request

```http
POST /api/search
Content-Type: application/json
```

```json
{
  "location": {
    "country": "Pakistan",
    "city": "Lahore",
    "area": "Gulberg",
    "region": "Punjab"
  },
  "business_type": "dental clinic",
  "max_results": 30,
  "enrich_contacts": true,
  "provider": "auto"
}
```

### Response

The API returns structured lead data including result groups such as:

```json
{
  "leads": [],
  "leads_without_website": [],
  "leads_with_website": [],
  "summary": {}
}
```

Depending on provider availability, records may include:

- Business / prospect name
- Address or location
- Phone
- Email
- Website
- Source/provider
- Enrichment status

---

## 📊 Search Providers

| Provider | Best For | API Key | Notes |
|---|---|---:|---|
| 🌐 Google Places | Broad local-business coverage | ✅ | Recommended for production local search |
| 🔎 SerpAPI | Google Maps-based results | ✅ | Useful alternative provider |
| 🗺️ OpenStreetMap / Overpass | Free fallback | ❌ | Stronger for well-mapped categories |

### Auto Mode

When `provider` is set to:

```text
auto
```

SearchScout AI can choose an available configured provider and fall back to free sources when paid provider keys are unavailable.

---

## 📤 Export & Lead Management

Search results can be filtered before export.

Typical export use cases include:

- Sales prospecting
- Market research
- Local business outreach
- Website-development lead generation
- Recruitment research
- Talent sourcing
- Candidate shortlisting
- Competitive analysis

CSV exports can be stored in:

```text
data/exports/
```

---

## ⚠️ Production Notes

- Respect the Terms of Service of every external provider.
- Respect API quotas and rate limits.
- Only use public information for contact enrichment.
- Avoid storing or exposing sensitive personal data unnecessarily.
- Keep API keys in environment variables.
- Do not commit `.env` to GitHub.
- Use concurrency limits for enrichment requests.
- OpenStreetMap Nominatim should be used with an appropriate User-Agent.
- For larger search volumes, Google Places or SerpAPI may provide better coverage than free fallback sources.
- Add authentication and authorization before exposing the API publicly.
- Validate and sanitize all user-controlled search inputs.
- Add logging, monitoring, retries, and caching for production-scale deployments.

---

## 🛣️ Roadmap

Planned improvements can include:

- 🤖 AI-assisted query generation
- 👥 Advanced talent sourcing workflows
- 💼 Job opportunity discovery
- 🎯 Skill-based candidate filtering
- 🧠 Candidate/job relevance scoring
- 📊 Lead scoring and ranking
- 🔁 Duplicate detection
- 🗃️ Search history
- ⭐ Saved prospects
- 📧 Outreach workflow integration
- 🧾 Excel export
- 🗄️ Persistent database storage
- 🔐 Authentication and user accounts
- 🌐 Additional search providers
- 📈 Analytics dashboard
- ☁️ Cloud deployment
- 🐳 Docker deployment
- ⚙️ Background job queues for large enrichment tasks

---

## 🤝 Development

Contributions and improvements can focus on:

- New search providers
- Better contact extraction
- Candidate/talent discovery integrations
- Search ranking
- Data normalization
- Duplicate removal
- Export formats
- Authentication
- Database persistence
- UI/UX improvements
- Automated testing
- Docker and cloud deployment

To contribute:

```bash
git checkout -b feature/your-feature
git commit -m "Add your feature"
git push origin feature/your-feature
```

Then open a pull request.

---

## 📬 Contact

**Muhammad Rizwan Malik**

- 🐙 **GitHub:** [MRizwanMalik](https://github.com/MRizwanMalik)
- 🔗 **LinkedIn:** [Muhammad Rizwan Malik](https://www.linkedin.com/in/muhammad-rizwan-699298232/)
- 🌐 **Portfolio:** [mrizwanmalik.github.io/portfolio](https://mrizwanmalik.github.io/portfolio/)
- 📧 **Email:** malikrizwancosc046@gmail.com

---

## 📜 License

This repository is currently intended for **private / internal use** unless a license is explicitly added.

If you plan to make the repository open source, add an appropriate `LICENSE` file and update this section accordingly.

---

### 🔎 Search smarter. Discover faster. Turn searches into opportunities with SearchScout AI.
