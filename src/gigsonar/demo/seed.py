"""40 labeled sample leads for the demo. Every one is stored with is_sample=1 and
a SAMPLE badge in the UI, so they can never be mistaken for real leads."""
from __future__ import annotations

import random
import time

from ..db import DB
from ..models import Lead, RawPost
from ..pipeline import Pipeline, url_hash
from ..config import Settings

_HOUR = 3600

# (source, feed_name, title, body, budget_min, budget_max, currency, age_hours)
SAMPLES = [
    ("freelancer", "Freelancer.com", "Telegram bot for restaurant table reservations",
     "I need a Telegram bot that lets customers book a table at my restaurant. Bot should show available slots, "
     "confirm bookings, and remind the customer 2 hours before. Python preferred. Looking to hire someone this week.",
     150, 400, "USD", 2),
    ("freelancer", "Freelancer.com", "Scrape product prices from 5 e-commerce sites daily",
     "Looking for a developer to build a web scraper that collects prices for ~2000 SKUs from five websites every day "
     "and writes them to Google Sheets. Must handle bot protection politely (low rate). Budget is flexible for clean code.",
     250, 750, "USD", 5),
    ("freelancer", "Freelancer.com", "Automate invoice generation from Stripe to PDF",
     "We want an automation that pulls Stripe payments every night and generates PDF invoices emailed to customers. "
     "Python + FastAPI backend already exists, you add the worker. Urgent, need it done by next Friday.",
     300, 600, "USD", 1),
    ("freelancer", "Freelancer.com", "Discord moderation bot with auto-role and logging",
     "Need a Discord bot: auto-assign roles on join, log deleted messages, simple anti-spam. Slash commands. "
     "Small community, nothing fancy. Must be delivered with setup instructions.",
     80, 200, "USD", 9),
    ("freelancer", "Freelancer.com", "FastAPI backend for a booking marketplace MVP",
     "Looking for a backend dev to build a FastAPI MVP: auth, listings, bookings, Stripe checkout. Postgres. "
     "Docker setup appreciated. 3-4 weeks of work, hiring ASAP.",
     1500, 3000, "USD", 3),
    ("freelancer", "Freelancer.com", "Instagram hashtag scraper to CSV",
     "I need someone to extract post counts and top posts for a list of 500 hashtags into a CSV. "
     "One-off job, should be quick for someone who has done it before.",
     30, 80, "USD", 20),
    ("freelancer", "Freelancer.com", "Telegram bot that mirrors signals between channels",
     "Need a bot that forwards messages from one Telegram channel to another with formatting rules and a whitelist. "
     "Admin panel to manage rules would be a plus.",
     100, 250, "USD", 12),
    ("freelancer", "Freelancer.com", "Python script to rename 40k photos by EXIF date",
     "Simple job: script that reads EXIF dates and renames/moves photos into folders by year and month. "
     "Must handle missing EXIF gracefully. Deliver as a .exe or clear instructions.",
     20, 50, "USD", 30),
    ("freelancer", "Freelancer.com", "Lead generation bot for WhatsApp (official API)",
     "Looking for a developer experienced with the WhatsApp Business API to build a lead-capture flow: "
     "greeting, 3 qualifying questions, push answers to our CRM webhook.",
     400, 900, "USD", 6),
    ("freelancer", "Freelancer.com", "Automate daily sales report from Shopify to Slack",
     "Every morning at 8am I want yesterday's sales summary posted to our Slack channel. Shopify API. "
     "Small script, cron is fine. Looking for someone reliable for future tweaks too.",
     50, 120, "USD", 16),
    ("freelancer", "Freelancer.com", "Web scraping expert for real-estate listings (long term)",
     "We aggregate rental listings from 12 local sites. Need a maintainable scraper setup with proxy rotation and "
     "deduplication, run weekly. Ongoing monthly maintenance budget.",
     500, 1000, "USD", 26),
    ("freelancer", "Freelancer.com", "Telegram quiz bot with leaderboard",
     "Bot asks daily quiz questions in a group, tracks scores, posts a weekly leaderboard. Python + aiogram preferred.",
     120, 300, "USD", 40),
    ("freelancer", "Freelancer.com", "Google Sheets to PDF invoice automation",
     "When a row is marked 'done' in our sheet, generate a PDF invoice from a template and email it. Apps Script or Python.",
     60, 150, "USD", 50),
    ("freelancer", "Freelancer.com", "FastAPI microservice for image resizing",
     "Need a tiny FastAPI service: upload image, get back resized variants. Dockerized, deployed on our VPS. "
     "Half a day of work for the right person.",
     100, 200, "USD", 4),
    ("freelancer", "Freelancer.com", "Chatbot for customer support FAQ on Telegram",
     "Our customers keep asking the same 20 questions. Want a Telegram bot that answers from a FAQ sheet and "
     "hands off to a human when it can't answer.",
     200, 450, "USD", 8),
    ("freelancer", "Freelancer.com", "Data extraction from PDF bank statements",
     "Extract transactions from 300 PDF bank statements into Excel. Accuracy matters more than speed. "
     "Show me a sample of 1 statement before we proceed.",
     150, 350, "USD", 22),
    ("freelancer", "Freelancer.com", "Selenium automation for form filling (internal tool)",
     "Automate a repetitive internal workflow: log into our vendor portal, fill 3 forms, download the resulting CSV. "
     "Selenium or Playwright. Runs on our office PC.",
     100, 250, "USD", 14),
    ("freelancer", "Freelancer.com", "Telegram bot for gym class bookings",
     "Members book classes via Telegram. Admin can set the weekly schedule and capacity. Waitlist when full. "
     "Clean, simple, Arabic + English text.",
     180, 500, "USD", 10),
    ("freelancer", "Freelancer.com", "Scrape competitor app reviews from app stores",
     "Collect reviews (rating, text, date) for 6 competitor apps from Google Play and the App Store into a database. "
     "Monthly refresh. Python.",
     200, 400, "USD", 44),
    ("freelancer", "Freelancer.com", "Fix and extend an existing Telegram shop bot",
     "We have a Telegram shop bot (Python, aiogram 2). It needs bug fixes and a new promo-code feature. "
     "You should be comfortable reading other people's code.",
     250, 600, "USD", 18),
    ("hackernews", "Ask HN", "Ask HN: Who wants to be hired? (automation/Python, Cairo)",
     "I automate boring things for small businesses: scrapers, Telegram/Discord bots, FastAPI backends. "
     "Rate $25-35/h, available 20h/week starting now.",
     None, None, "", 6),
    ("hackernews", "Ask HN", "Ask HN: Best way to hire a freelancer for a small scraping job?",
     "I need someone to pull public pricing data from ~10 sites into a sheet weekly. Budget around $300. "
     "Where do you find reliable people for this?",
     None, None, "", 28),
    ("hackernews", "Show HN", "Show HN: I built a tool that tracks flight prices",
     "Hey HN, I made this fun side project that scrapes flight prices and graphs them. Built it over a weekend, "
     "here's how it works. Feedback welcome!",
     None, None, "", 3),
    ("hackernews", "Ask HN", "Ask HN: How do I get started with Python?",
     "Complete beginner here. What resources do you recommend for learning Python in 2026?",
     None, None, "", 15),
    ("rss", "We Work Remotely - Programming", "Automation Engineer (Python) - Remote Contract",
     "We're hiring a contractor to build internal automations: glue our CRM, billing, and support tools together "
     "with Python. 20-30h/week, 3 months, possible extension. Fully remote.",
     None, None, "", 7),
    ("rss", "Remotive", "Backend Developer (FastAPI/Postgres) - Freelance",
     "Looking for a freelance backend developer to own our API layer. FastAPI, Postgres, Docker. "
     "You'll work directly with the founders. Start immediately.",
     None, None, "", 19),
    ("rss", "Himalayas", "Data Scraping Specialist - Part-time Remote",
     "We need someone to maintain and extend our data collection pipelines. Experience with scraping at scale, "
     "rotating proxies, and data cleaning required.",
     None, None, "", 33),
    ("rss", "We Work Remotely - Programming", "Full-time Senior Java Developer - Remote",
     "Join our platform team building enterprise Java services. 5+ years Spring experience required. "
     "This is a full-time salaried role with benefits.",
     None, None, "", 11),
    ("rss", "Working Nomads", "Telegram Bot Developer for Web3 Community",
     "Our community needs a Telegram bot for onboarding new members, verification, and announcements. "
     "Contract, remote, start this month.",
     None, None, "", 25),
    ("rss", "Remotive", "Python Automation Consultant",
     "Short-term consulting engagement: audit our manual reporting workflows and automate the top 3. "
     "Deliverables: scripts + docs + handover call.",
     None, None, "", 48),
    # distractors: should score LOW so the demo shows the radar filtering, not just matching
    ("rss", "Himalayas", "Free webinar: learn Python automation basics",
     "Join our free webinar where we teach the basics of Python automation. No experience needed. Sign up now!",
     None, None, "", 5),
    ("hackernews", "Show HN", "Show HN: A tutorial on building your first web scraper",
     "I wrote a beginner-friendly tutorial on web scraping with BeautifulSoup. Hope it helps someone!",
     None, None, "", 9),
    ("freelancer", "Freelancer.com", "Need 5000 Instagram followers for my page",
     "I want to buy followers for my Instagram page. Cheap and fast only.",
     10, 20, "USD", 2),
    ("freelancer", "Freelancer.com", "Logo design for my crypto NFT project",
     "Design a cool logo for our new NFT collection. Must be delivered in 24 hours.",
     30, 60, "USD", 13),
    ("rss", "Remotive", "Hiring: Full-time Onsite Accountant (Berlin)",
     "Established firm looking for an onsite accountant in Berlin. German language required. Full-time only.",
     None, None, "", 27),
    ("hackernews", "Ask HN", "Ask HN: Is crypto dead?",
     "Serious question. What do people think about the state of the industry?",
     None, None, "", 36),
    ("freelancer", "Freelancer.com", "Telegram bot for airdrop referrals (crypto)",
     "Need a bot that tracks referrals for our token airdrop. Payment in tokens only.",
     0, 0, "USD", 8),
    ("rss", "We Work Remotely - Programming", "DevOps Engineer - Kubernetes, AWS (Full-time)",
     "We're looking for a full-time DevOps engineer to own our Kubernetes clusters on AWS. On-call rotation.",
     None, None, "", 42),
    ("freelancer", "Freelancer.com", "Urgent: WordPress site hacked, need cleanup",
     "My WordPress site is showing spam links. Need someone to clean it and secure it. Must start today.",
     50, 100, "USD", 1),
    ("freelancer", "Freelancer.com", "Copy-paste data entry, 2000 rows",
     "Copy data from PDF files into Excel. No programming needed, just accuracy. Lowest bid wins.",
     15, 30, "USD", 21),
]

URLS = {
    "freelancer": "https://www.freelancer.com/projects/demo/{}",
    "hackernews": "https://news.ycombinator.com/item?id=demo{}",
    "rss": "https://example.com/jobs/demo-{}",
}


def seed_demo(db: DB, count: int | None = None) -> int:
    """Insert sample leads through the real scoring path. Returns how many were new."""
    random.seed(7)
    pipeline = Pipeline(db, Settings(), alerters=[])
    keywords = db.list_keywords(enabled_only=True)
    if not keywords:
        from ..pipeline import seed_default_keywords
        seed_default_keywords(db)
        keywords = db.list_keywords(enabled_only=True)
    now = time.time()
    added = 0
    for i, (source, feed, title, body, bmin, bmax, cur, age_h) in enumerate(SAMPLES[:count]):
        post = RawPost(source=source, external_id=f"sample-{i}", title=title, body=body,
                       url=URLS[source].format(1000 + i), author="demo", created_at=now - age_h * _HOUR,
                       budget_min=bmin, budget_max=bmax, currency=cur, feed_name=feed)
        lead = pipeline.build_lead(post, keywords, is_sample=True)
        lead_id = db.insert_lead(lead, url_hash=url_hash(post))
        if lead_id is not None:
            added += 1
    db.touch_source("demo", ok=True, new_leads=added)
    return added
