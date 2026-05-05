# 🛡️ Automate Blacklist Submission
> An 🤖 AI-powered browser agent that automates the reporting of malicious domains to platforms like **Google Safe Browsing**, **Netcraft**, and **Spamhaus**. This tool standardizes blacklist submissions, reduces manual effort, and improves response time in domain takedown workflows.


## 📋 Table of Contents
- [🚀 Overview](#-overview)
- [📁 Project Structure](#-project-structure)
- [✨ Features](#-features)
- [⚙️  Tech Stack](#️-tech-stack)
- [📦 Setup & Installation](#-setup--installation)
- [▶️  Usage](#️-usage)
- [📥 Input Format](#-input-format)
- [📊 Output](#-output)
- [📸 Evidence Collection](#-evidence-collection)
- [🧠 LLM Strategy](#-llm-strategy)
- [⚠️  Known Limitations](#️-known-limitations)


## 🚀 Overview
In phishing/malware workflows, security teams must:
- Identify malicious domains  
- Report them across multiple providers  
- Track submission status and evidence  

**This project automates the submission + tracking layer**, turning a repetitive task into a scalable system.
| Manual Process           | Automated Process                  |
|--------------------------|------------------------------------|
| 15-30 min per submission | 2-5 min per submission             |
| Prone to human error     | Consistent and reliable            |
| No evidence tracking     | Auto-captured screenshots & videos |
| Limited scalability      | Unlimited batch processing         |


## 📁 Project Structure
```text
Automate-Blacklist-Submission/
│
├── main.py                # Main execution script
├── pyproject.toml         # Python dependencies
├── .env_example           # Environment template
├── .gitignore             # Git ignore rules
│
├── prompts/               # LLM prompt templates
│   ├── google_safe.txt
│   ├── netcraft.txt
│   └── spamhaus.txt
│
├── input/                 # Input data directory
│   ├── blacklist_domains/
│   │   └── blacklist_domains.csv
│   └── submission_company_domains/
│       └── submission_company_domains.csv
│
├── log/                   # Log output directory
│   └── submission_log.csv
│
├── screenshots/           # Evidence directory
│   ├── video/             # Session recordings
│   └── picture/           # Screenshots
│
└── README.md              # This file
```


## ✨ Features
- 🤖 **AI-driven browser automation** (no brittle selectors)  
- 🌐 **Multi-portal submission** (Google Safe Browsing, Netcraft, Spamhaus)  
- 🧠 **LLM-powered decision making** (with intelligent fallback logic)  
- 📊 **Automatic logging** of all submissions with status tracking  
- 📸 **Screenshot capture** for proof of submission  
- 🎥 **Full session video recording** for audit trails  
- 🔐 **Secure credential handling** via `.env` configuration  
- 🧩 **Prompt-driven architecture** (no code changes needed for new portals)
- 📝 **CSV-based input** for easy batch processing


## ⚙️  Tech Stack
| Technology          | Purpose                         |
|---------------------|---------------------------------|
| Python 3.11         | Core programming language       |
| browser-use         | AI browser agent framework      |
| Playwright          | Browser automation engine       |
| Gemini / OpenRouter | LLM for intelligent navigation  |
| pandas              | Data processing & CSV handling  |
| python-dotenv       | Environment variable management |


## 📦 Setup & Installation
### 1. Clone Repository
```bash
git clone https://github.com/Navneet-95/Automate-Blacklist-Submission.git
cd Automate-Blacklist-Submission
```

### 2. Create Virtual Environment
- Mac
```bash
python3.11 -m venv .venv
source .venv/bin/activate
```

- Windows: PowerShell as Administrator
```bash
python -m venv .venv
source .venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install "browser-use[video]" python-dotenv pandas playwright langchain langchain-openai
```

### 4. Install Browser
```bash
playwright install chromium
```

### 5. Configure Environment
- Create .env file with your credentials:
```bash
cp .env_example .env
```

- Edit .env and add:
  - API Key
  - Username and Passowrd
```env
# LLM Configuration
OPENROUTER_API_KEY=your_openrouter_api_key

# Login/Password Configuration
# NOTE: Required: Spamhaus, Optional: Others
PORTAL_USERNAME_GOOGLE_LOGIN=your_email
PORTAL_PASSWORD_GOOGLE_PASSWORD=your_password

PORTAL_USERNAME_NETCRAFT_LOGIN=your_email
PORTAL_PASSWORD_NETCRAFT_PASSWORD=your_password

PORTAL_USERNAME_SPAMHAUS_LOGIN=your_email
PORTAL_PASSWORD_SPAMHAUS_PASSWORD=your_password
```

### 6. Global Installation
- Globally install **ffmpeg** on the system
- Mac
```bash
brew install ffmpeg
ffmpeg -version
```

- Windows: PowerShell as Administrator
```bash
winget install ffmpeg
ffmpeg -version
```


## ▶️  Usage
Run the main script:
```bash
python main.py
```


## 📥 Input Format

### Blacklist Domains
- Place your domains CSV at: input/blacklist_domains/blacklist_domains.csv
- Required columns:
  - domain      - The malicious domain name
  - category    - Type of threat (phishing, malware, scam)
  - url         - Full URL with evidence
  - description - Brief description of the threat
```csv
domain,category,url,description
example.com,phishing,https://example.com/login,Fake login page
```

### Submission Portals
- Configure submission targets at: input/submission_company_domains/submission_company_domains.csv
``` csv
url
https://safebrowsing.google.com/safebrowsing/report_phish/
https://report.netcraft.com/report
https://submit.spamhaus.org/submit
```


## 📊 Output

### Submission Log
Results are saved to: log/submission_log.csv
```csv
timestamp,blacklist_domain,submission_domain,outcome_status,error_message_or_reason_of_success_or_fail,is_readme_limitation
2026-05-04 14:37:41,fakebank.co,https://report.netcraft.com/report,success,no error submitted successfully,NO
```


##  📸 Evidence Collection
All evidence is automatically captured during each submission session:
|Type	              |Location	              |Format|
|---------------------|-----------------------|------|
|Session Videos       |screenshots/video/	  |MP4   |
|Screenshots	      |screenshots/picture/   |PNG   |
|Submission Data	  |log/submission_log.csv |CSV   |


## 🐍 Naming Convention
```text
videos/submission_{domain}_{portal}_{timestamp}.mp4
pictures/screenshot_{domain}_{portal}_{step}_{timestamp}.png
```


## 🧠 LLM Strategy
The agent uses a dual-model approach for reliability:
- Primary (Pro)
- Backup (Flash)


## ⚠️  Known Limitations
Current limitation of the workflow:
- reCAPTCHA v3.
- MFA-enabled accounts.
- Portal UI changes.
- Rate limiting.
- JavaScript-heavy forms.

Impact of limitations on the workflow:
- May block automation.
- Requires approval.
- May break automations.
- Throttled submissions.
- Slower processing.

Workaround to resolve the limitation:
- Manual intervention required.
- Use dedicated service accounts.
- Update prompts (no code change).
- Configure delays between attempts.
- Enable longer timeouts.
