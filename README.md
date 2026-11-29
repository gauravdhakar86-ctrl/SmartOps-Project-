# SmartOps – Intelligent Server Monitoring & Self-Healing System

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![AWS](https://img.shields.io/badge/AWS-EC2-orange)
![SQLite](https://img.shields.io/badge/Database-SQLite-blue)
![Status](https://img.shields.io/badge/Deployment-Live-success)

**SmartOps** is an intelligent server monitoring and diagnostic platform designed to monitor system health, identify resource-related issues, analyze root causes, and provide intelligent recovery recommendations.

## Live Deployment

- **Live Dashboard:** http://13.233.246.36
- **GitHub Repository:** https://github.com/gauravdhakar86-ctrl/SmartOps-Project-

> Note: The live dashboard currently uses HTTP. HTTPS configuration is a planned improvement.

## Project Overview

SmartOps continuously monitors server resource utilization and provides visibility into CPU, RAM, and disk usage.

It combines real-time monitoring, process analysis, historical metrics, alert generation, and Root Cause Analysis (RCA) to help administrators understand potential infrastructure issues.

The recovery workflow is recommendation-based and does not automatically terminate processes or execute system recovery actions.

## Key Features

- Real-time CPU, RAM, and disk monitoring.
- Server health dashboard.
- Process analysis and resource usage insights.
- Warning and critical alert generation.
- Historical monitoring metrics.
- Root Cause Analysis (RCA).
- Intelligent diagnostic recommendations.
- Authentication and protected API endpoints.
- Persistent monitoring using Linux systemd services.
- AWS EC2 deployment with Nginx reverse proxy.

## Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, FastAPI |
| Frontend | React, Vite |
| Database | SQLite |
| Monitoring | psutil |
| Cloud | AWS EC2 |
| Web Server | Nginx |
| Operating System | Amazon Linux 2023 |
| Deployment | Linux systemd |
| Version Control | Git, GitHub |


## Project Architecture & Overview

![SmartOps Architecture](docs/smartops-overview.png)


## System Architecture

```text
             User / Administrator
                     |
                     v
             React Dashboard
                     |
                     v
                Nginx
                     |
                     v
              FastAPI Backend
                     |
          +----------+----------+
          |                     |
          v                     v
      SQLite DB          Intelligence Engine
          |                     |
          v                     v
    Historical Data       RCA & Diagnostics
                                |
                                v
                      Recovery Recommendations


             Monitoring Agent
                     |
                     v
               psutil Metrics
                     |
                     v
             CPU / RAM / Disk
                     |
                     v
                 SQLite DB
```

## AWS Deployment

SmartOps is deployed on an AWS EC2 instance using Amazon Linux 2023.

Deployment components:

- AWS EC2: Hosts the application.
- Nginx: Serves the React frontend and proxies API requests.
- FastAPI: Runs the backend API.
- SQLite: Stores monitoring metrics and application data.
- systemd: Automatically starts the backend and monitoring services after reboot.

## Monitoring Thresholds

| Resource | Warning | Critical |
|---|---:|---:|
| CPU | 80% | 95% |
| RAM | 80% | 95% |
| Disk | 90% | 98% |

Monitoring interval: 5 seconds.

## Local Installation

### 1. Clone the repository

```bash
git clone https://github.com/gauravdhakar86-ctrl/SmartOps-Project-.git
cd SmartOps-Project-
```

### 2. Create Python virtual environment

```bash
python -m venv venv
```

Activate on Windows:

```powershell
venv\Scripts\activate
```

Activate on Linux:

```bash
source venv/bin/activate
```

### 3. Install backend dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Configure the required application environment variables, including a strong JWT secret, according to the backend configuration.

Never commit secrets or production credentials.

### 5. Start the backend

```bash
uvicorn backend.api:app --reload
```

### 6. Start the monitoring agent

In another terminal:

```bash
python main.py
```

### 7. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open the local frontend URL displayed by Vite.

## Project Structure

```text
SmartOps/
│
├── agent/
│   ├── monitor.py
│   ├── process_analyzer.py
│   ├── intelligence_engine.py
│   └── diagnostic_engine.py
│
├── backend/
│   ├── api.py
│   ├── database.py
│   └── create_admin.py
│
├── frontend/
│   ├── src/
│   └── package.json
│
├── main.py
├── requirements.txt
└── README.md
```

## Security & Safety

- Protected API endpoints use authentication.
- Production secrets must be stored outside source control.
- Monitoring and diagnostics are designed to inspect system health.
- Recovery recommendations are analysis-only.
- No automatic process termination or destructive recovery actions are performed.

## Future Enhancements

- HTTPS with SSL certificate.
- Advanced alert notifications.
- Multi-server monitoring.
- Improved historical analytics.
- Cloud infrastructure health reporting.
- Expanded diagnostic capabilities.



## Application Screenshots

### Dashboard Overview
![Dashboard](docs/screenshots/Overview.png)

### Alerts Management
![Alerts](docs/screenshots/Alerts.png)

### Root Cause Analysis
![RCA](docs/screenshots/RCA.png)


## Author

**Gaurav Dhakar**

MCA – Artificial Intelligence & Data Science

Interests: Cloud Computing | AWS | Python | Networking | Infrastructure Monitoring

GitHub: https://github.com/gauravdhakar86-ctrl

---

*SmartOps – Monitor. Analyze. Recommend.*
