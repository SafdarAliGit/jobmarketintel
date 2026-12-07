# User Guide

## Starting the application
1. Open **JMI Control Board** from the Start menu / application menu (or the desktop shortcut).
2. Press **▶ Start All**. Wait until *Django backend*, *AI/NLP engine* and *Background worker* show **● running**.
3. Press **🌐 Open Application** — the web interface opens in your browser at `http://127.0.0.1:<port>`.
4. Sign in with the account created during installation (or one your administrator gave you).

Closing the Control Board asks whether to keep the services running in the background or stop them.

## Roles
| Role | Can do |
|---|---|
| **Student** | View dashboards, jobs and skills; manage own skills; run own skill-gap analysis and report |
| **Career Counselor** | Everything a student can, plus import data, reports, and skill gaps of assigned students |
| **University** | Like counselor, scoped to students of the same organisation |
| **Administrator** | Everything, including users, settings, online mode, taxonomy, NLP evaluation and backups |

## Pages
- **Dashboard** — headline counts, top-10 skills per target category, skill demand trend, jobs per category over time, emerging technologies. Every chart shows its sample size (*n*) and has a **table view** (grid icon).
- **Jobs** — full-text search and filters (category, country, seniority, work mode, contract, skill, experience, salary, dates). Click a job to see extracted skills (with the evidence sentence), qualifications, salary and classification. Users with *edit* rights can correct category, seniority and skills; corrections survive re-processing.
- **Skills & Trends** — top 20 skills, historical trends for any skills you type, co-occurrence heat map, full skill frequency table (click a skill to see its jobs).
- **Skill Gap** — add your skills with proficiency 1–5; the page compares them to market demand for the chosen category/country/seniority, shows top-10 coverage, gaps (HIGH/MEDIUM/LOW/IMPROVE) and skills frequently required together with yours. *Download a PDF report* from the same page.
- **Salary & Experience** — annualised advertised salaries by category and seniority, salary vs. experience, distribution of experience requirements. Different currencies are never mixed: choose a currency, or ask your administrator to enter exchange rates.
- **Locations** — world map, remote/hybrid/onsite split, top cities with their top skill, skill × country heat map.
- **Import Data** — see the [Import guide](import-guide.md).
- **Reports** — PDF or CSV for top skills, trends, emerging technologies, salary, location, skill gap or a filtered job export.

## What the numbers mean
- **Share** = jobs mentioning the skill ÷ all jobs in the selection.
- **Trends** use the posting date; jobs without a posting date are counted in totals but excluded from time series (the page says how many).
- **Emerging technologies** compare the latest *N* months with the *N* months before, with a minimum number of supporting jobs (configurable).
- Nothing is estimated or invented: with no data, pages say so.
