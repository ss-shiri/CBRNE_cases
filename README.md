CBRNE Intelligence Platform

Automated weekly CBRNE Public Safety OSINT Monitoring and Bilingual Intelligence Publishing Platform.

The platform uses OpenRouter as its AI gateway to research, analyze, validate, and publish weekly CBRNE public-safety dossiers.

Features
OpenRouter-powered AI research and report generation
Configurable AI model selection
Web search integration through supported OpenRouter tools
English and native-language dossiers
Source URL collection and validation
Structured JSON generation and validation
Automatic HTML website generation
Historical report archiving
Telegram channel publishing
Duplicate publication protection
Automated weekly GitHub Actions execution
Manual workflow execution
Error handling and retry mechanisms
Architecture
text
GitHub Actions
      |
      v
Python Research Pipeline
      |
      v
OpenRouter API
      |
      v
AI Model + Web Search
      |
      v
Research and Source Collection
      |
      v
Structured Bilingual Dossier
      |
      v
Data Validation
      |
      +----------> English Website
      |
      +----------> Native Website
      |
      +----------> Telegram Channel
      |
      v
Historical Archive

AI Provider

The platform uses OpenRouter.

API endpoint:

https://openrouter.ai/api/v1/chat/completions

The AI model is configured through the environment variable:

text
OPENROUTER_MODEL


Default model:

text
openrouter/free


The selected model must support the API features required by the pipeline, including structured JSON output and web search when enabled.

Model availability and tool compatibility depend on the selected OpenRouter model.

Available models:

https://openrouter.ai/models

Requirements
Python 3.12
GitHub repository
OpenRouter API account
OpenRouter API key
Telegram bot (optional)
GitHub Repository Secrets

Configure the following secrets under:

Settings → Secrets and variables → Actions.

Required
text
OPENROUTER_API_KEY

Optional
text
TELEGRAM_BOT_TOKEN
TELEGRAM_CHANNEL_ID


Do not use GEMINI_API_KEY or GEMINI_MODEL.

The platform must use OPENROUTER_API_KEY and OPENROUTER_MODEL exclusively.

GitHub Actions Variables

Recommended configuration:

text
OPENROUTER_MODEL=openrouter/free
SITE_URL=https://ss-shiri.github.io/CBRNE_cases/
PUBLISH_TELEGRAM=true


OPENROUTER_MODEL must be configured as a repository variable or supplied directly through the workflow environment.

Installation

Install Python dependencies:

bash
python -m pip install --upgrade pip
pip install -r requirements.txt

Environment Configuration

Linux/macOS:

bash
export OPENROUTER_API_KEY="YOUR_OPENROUTER_API_KEY"

export OPENROUTER_MODEL="openrouter/free"

export SITE_URL="https://ss-shiri.github.io/CBRNE_cases/"


Never commit API keys to the repository.

Manual Execution

Run the dossier generator:

bash
python scripts/build_dossier.py

Automated Execution

The GitHub Actions workflow runs weekly.

Scheduled execution:

text
Every Monday at 07:00 UTC


Manual execution is also available through:

GitHub → Actions → Weekly CBRNE Intelligence Pipeline → Run workflow.

Report Structure

Each weekly dossier includes:

Case identification
Reporting period
CBRNE classification
Severity assessment
Confidence assessment
Country and region
Executive summary
Technical and safety assessment
OSINT findings
Incident chronology
Verified source references

Each dossier is generated in two languages:

English
Primary language of the jurisdiction concerned
Website Publishing

The platform generates:

text
index.html
index-native.html
archive.html
latest.json


Historical reports are stored in:

text
archive/


Website:

https://ss-shiri.github.io/CBRNE_cases/

Telegram Publishing

Telegram integration is optional.

To enable publishing:

Create a Telegram bot.
Configure TELEGRAM_BOT_TOKEN.
Configure TELEGRAM_CHANNEL_ID.
Grant the bot administrator permissions in the channel.
Enable Telegram publishing in the workflow.

If Telegram integration is not configured, website publishing should remain independent.

Validation and Reliability

The pipeline includes:

API key validation
HTTP error handling
Automatic retries for temporary API failures
JSON parsing and validation
Required-field validation
Source URL validation
Duplicate report protection
GitHub Actions failure reporting

Reports without sufficient verifiable sources must not be published as verified intelligence.

Testing

Install testing dependencies:

bash
pip install pytest


Run:

bash
pytest -v

Safety and Publication Policy

This platform is designed for:

Public safety monitoring
Regulatory intelligence
Environmental monitoring
Public-health awareness
Nuclear and radiological safety reporting
Chemical and biological safety governance
Emergency response awareness
Open-source intelligence analysis

The platform must not publish:

Weapon construction instructions
Hazardous synthesis procedures
Chemical or biological agent production instructions
Operational attack methods
Tactical deployment instructions
Evasion techniques
Other actionable information facilitating harmful activities

All reports must distinguish confirmed information from preliminary reporting and uncertainty.

Sources must be traceable and independently reviewable.

Project Status

AI Provider: OpenRouter

Research: Web-search-enabled OSINT

Output: Bilingual HTML and JSON

Automation: GitHub Actions

Publishing: GitHub Pages and optional Telegram

Repository:

https://github.com/ss-shiri/CBRNE_cases

Website:

https://ss-shiri.github.io/CBRNE_cases/
