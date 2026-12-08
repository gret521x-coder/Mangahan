---
name: build-app
description: Scaffolds and builds applications (web apps, PWAs, terminal tools) with a minimal-dependency, run-first workflow. Use when the user asks to make, build, or start an app, tool, or website, or to add a feature to one.
---

# Building Apps, Run-First

## 0. Pin down the target before writing code

Confirm in one short message (or infer from context) three things:

- **Where it runs** — web page (best on tablets/phones), terminal/Termux CLI,
  or desktop.
- **Data** — none, localStorage, SQLite, plain files?
- **The one sentence** — "the user opens it and does ___".

Environment defaults:

- Termux/tablet → **single-page web app** (HTML+JS opened in the browser) or a
  Python CLI. Avoid native APK builds on-device (no Android SDK in Termux).
- Prefer **zero build tooling**: one HTML file or one script beats a bundler
  unless the project has outgrown it. Every dependency must earn its keep.

## 1. Walking skeleton first

Stub the whole path end-to-end before any feature: UI renders → a button
works → data saves → reload keeps it. Ugly is fine, fake data is fine. Then
build in **feature slices**, each one left running:

> slice = the smallest addition a user can actually *use*

## 2. Structure while it grows

- Entry point, logic, and UI/render kept separate; state lives in ONE place.
- Functions under ~40 lines, named for what they mean to the user.
- Handle the sad paths as you go: empty state, bad input, no network.
- After every slice: does it still run? If the project is in git, commit.

## 3. Definition of done

- Runs from clean checkout using only the README's own instructions.
- Empty/error states handled; no console errors during a normal pass.
- If it has UI: usable narrow (phone) and wide (tablet).

## Report format

What runs **right now** → exact command to run it → next 3 slices.
