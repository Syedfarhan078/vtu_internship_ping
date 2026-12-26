# VTU Internship Alert Watcher 🚀

An automated internship monitoring tool that tracks new internship opportunities on [VTU Internyet](https://vtu.internyet.in/) and sends email notifications whenever a new listing is detected.

Built with Python, the VTU public API, Gmail SMTP, and GitHub Actions. The watcher runs automatically in the cloud, so there is no need to keep your computer switched on.

## ✨ Features

- **Automatic Monitoring:** Periodically checks the VTU Internyet public API for new internship listings.
- **Stipend & Free Internships:** Monitors both stipend-based and free/unpaid internship opportunities.
- **Instant Email Alerts:** Sends email notifications through Gmail SMTP when a new internship is detected.
- **Duplicate Prevention:** Uses unique internship IDs to avoid repeatedly notifying about previously detected listings.
- **Persistent Tracking:** Stores previously seen internship IDs in a JSON file.
- **Cloud Automation:** Uses GitHub Actions to execute the watcher automatically.
- **No Login Required:** Fetches publicly available internship information without requiring a VTU Internyet account.

## 🛠️ Tech Stack

| Technology | Purpose |
|---|---|
| Python | Core application |
| Requests | API communication |
| JSON | Internship ID tracking |
| SMTP | Email notifications |
| Gmail App Password | Secure email authentication |
| GitHub Actions | Automated cloud execution |
| python-dotenv | Local environment variable management |

## ⚙️ How It Works

1. GitHub Actions triggers the Python script on its scheduled interval.
2. The script requests the latest internship listings from the VTU Internyet API.
3. It retrieves internship information, including ID, title, type, stipend, fee, duration, and application link.
4. Each internship ID is compared against previously stored IDs.
5. Newly detected internships trigger an email notification.
6. Successfully notified internship IDs are saved in `seen_internships.json`.
7. GitHub Actions commits the updated tracking file to the repository.

### Workflow

```text
GitHub Actions (Every 5 Minutes)
              |
              v
       VTU Public API
              |
              v
      Fetch Internships
              |
              v
    Compare Existing IDs
              |
        +-----+-----+
        |           |
      New?        Existing
        |           |
        v           v
   Send Email     Skip
        |
        v
 Update JSON State
        |
        v
 Commit to GitHub
```

## 🔗 API Information

**Endpoint:**

```text
https://vtuapi.internyet.in/api/v2/internships
```

**Query Parameters:**

| Parameter | Value |
|---|---|
| `page` | `1` |
| `sort_by` | `latest` |
| `internship_type` | Optional: `Stipend` |

The application makes requests without authentication and processes the JSON response returned by the API.

**Note:** The current implementation checks the first API page and explicitly checks the Stipend category as well.

## 📁 Project Structure

```text
vtu_internship_ping/
│
├── .github/
│   └── workflows/
│       └── watch.yml
│
├── .gitignore
├── requirements.txt
├── seen_internships.json
├── vtu_internship_watcher.py
└── README.md
```

| File | Description |
|---|---|
| `vtu_internship_watcher.py` | Main internship monitoring script |
| `seen_internships.json` | Stores previously detected internship IDs |
| `requirements.txt` | Python dependencies |
| `.env` | Local environment variables (not committed) |
| `.github/workflows/watch.yml` | GitHub Actions automation configuration |

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/vtu_internship_ping.git
cd vtu_internship_ping
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate it:

**Windows:**

```powershell
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a `.env` file in the project root:

```env
SMTP_EMAIL=your_gmail@gmail.com
SMTP_APP_PASSWORD=your_google_app_password
ALERT_EMAIL_TO=your_notification_email@gmail.com
```

Use a Google App Password rather than your regular Gmail password.

### 5. Run the Watcher

```bash
python vtu_internship_watcher.py
```

The script performs one monitoring cycle and exits.

On its first run without an existing tracking file, it initializes the baseline without sending notifications for existing listings.

## 📧 Gmail Configuration

To enable email notifications:

1. Enable 2-Step Verification on your Google account.
2. Generate a Google App Password.
3. Store the credentials in your local `.env` file.
4. For GitHub Actions, configure the following repository secrets:

| Secret Name | Description |
|---|---|
| `SMTP_EMAIL` | Gmail sender address |
| `SMTP_APP_PASSWORD` | Gmail App Password |
| `ALERT_EMAIL_TO` | Email address receiving alerts |

Navigate to:

**GitHub Repository → Settings → Secrets and variables → Actions**

Add the three repository secrets.

Never commit your `.env` file or expose your App Password.

## ☁️ GitHub Actions Automation

The project uses GitHub Actions to run automatically without requiring a continuously running local computer.

**Scheduled execution:** Every 5 minutes.

Workflow file:

```text
.github/workflows/watch.yml
```

The workflow:

- Checks out the repository.
- Sets up Python.
- Installs dependencies.
- Runs the internship watcher.
- Commits updated internship IDs when changes occur.

You can also trigger the workflow manually from the GitHub Actions tab using **Run workflow**.

**Important:** GitHub scheduled workflows can experience execution delays. A five-minute schedule does not guarantee execution at the exact minute.

## 🔔 Example Email Notification

```text
Subject: New VTU Stipend Internship

🚨 New VTU Internship (Stipend)

Role: Software Development Intern

Stipend: 10000
Duration: 6 month

Apply here:
https://vtu.internyet.in/internships/example
```

## 🔮 Future Improvements

- Support pagination to monitor more internship listings.
- Add retry mechanisms for temporary API failures.
- Introduce additional notification channels.
- Add internship filtering based on stipend, duration, and role.
- Implement daily monitoring summaries.
- Improve logging and monitoring of workflow executions.

## 🔒 Security

- Credentials are stored using environment variables and GitHub Repository Secrets.
- `.env` is excluded through `.gitignore`.
- No VTU account credentials are required.
- Gmail authentication uses a Google App Password.

## 📚 Useful Links

- [VTU Internyet](https://vtu.internyet.in/)
- [Python Documentation](https://docs.python.org/3/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [Google App Passwords](https://support.google.com/accounts/answer/185833)

## 👨‍💻 Author

**Syed Farhan Ahmed**

- GitHub: [@Syedfarhan078](https://github.com/Syedfarhan078)

---

*Built to make discovering new internship opportunities easier through automation.*