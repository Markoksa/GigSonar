# Changelog

## 0.1.0

First public release. Radar, explainable scoring, Telegram alerts, pipeline board, analytics, Freelancer.com / Hacker News / RSS sources, demo mode.

Plain-language pass on every screen: clearer labels and hints, empty states, human source names, tutorial text stripped from posts, a fixed mobile layout, and a Hot-score setting that now matches the rings, scoring text and analytics.

Redesign before release: the Harbor look (lifted slate and muted teal, dark and light), a list-plus-detail Radar, a bottom tab bar on phones, page changes without full reloads, and the same system on every page. The Analytics chart now counts today and plots the day each client posted, so it no longer shows a flat line on a fresh install.

Fixed before release: copying `.env.example` to `.env` made startup crash because blank quiet-hours values were rejected. Blank values now mean "off", with a regression test.
