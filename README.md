# CBRNE Intelligence

Automated weekly CBRNE OSINT monitoring and
bilingual intelligence publishing platform.

## Features

- Weekly Gemini-powered OSINT research
- Google Search Grounding
- English and native-language dossiers
- Verified source URL collection
- Structured JSON validation
- Automatic HTML website generation
- Historical report archive
- Telegram channel publishing
- Duplicate publication protection
- GitHub Actions automation

## Architecture

Research
   |
   v
Gemini + Google Search
   |
   v
Structured Dossier
   |
   v
Validation
   |
   +------ Website
   |
   +------ Telegram
   |
   v
Archive

## Requirements

Python 3.12

## GitHub Secrets

GEMINI_API_KEY
TELEGRAM_BOT_TOKEN
TELEGRAM_CHANNEL_ID
SITE_URL

## Manual Execution

pip install -r requirements.txt

python scripts/build_dossier.py

## Run Tests

pip install pytest

pytest -v

## Website

https://ss-shiri.github.io/CBRNE_cases/

## Telegram

Configure a Telegram bot and grant it
administrator publishing permissions in your channel.

## Safety Policy

This platform is intended for public safety,
regulatory monitoring, incident awareness,
and open-source intelligence analysis.

It does not publish hazardous synthesis
instructions, weapon construction procedures,
or operational attack-enabling information.
