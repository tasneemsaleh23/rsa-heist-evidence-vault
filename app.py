"""
app.py — The RSA Heist: Complete 6-Page Editorial & Cyber-Emerald Workstation
=============================================================================
Zero-dependency Python `http.server` app.
Visual Direction:
  - Light Mode: Matches the bottom-left reference (warm cream #F5F4EE,
    organic sage-mist waves, editorial serif headline with sage RSA accent,
    deep forest #0F382B pill CTAs, rich 3D-shaded padlock/document SVG,
    and 3-card overview strip).
  - Dark Mode: Matches the top-right reference (deep obsidian-emerald #061512
    with glowing mint-teal #34D399 accents and glassmorphic surfaces).

Preserves 100% of existing features and adds dedicated endpoints for
standalone RSA Lab (KeyGen + Direct Ops) and Digital Signatures.

Run with:
    python3 app.py
Then open http://127.0.0.1:8000 in your browser.
"""

import base64
import hashlib
import json
import math
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from rsa_attacks import (
    common_modulus_attack_with_trace,
    hastad_broadcast_attack_with_trace,
    setup_common_modulus_example,
    setup_hastad_broadcast_example,
    setup_small_exponent_example,
    setup_wiener_example,
    small_exponent_attack,
    fermat_factorization_attack_with_trace,
    setup_fermat_example,
    wiener_attack_with_trace,
)
from rsa_vault import (
    RSAKeyPair,
    RSAPrivateKey,
    RSAPublicKey,
    audit_rsa_key,
    create_vault_bundle,
    decrypt_data,
    encrypt_data,
    generate_prime,
    generate_rsa_keypair,
    is_probable_prime,
    open_vault_bundle,
    sign_message,
    verify_signature,
)

print("Generating 1024-bit RSA keypairs for Journalist & Investigator...")
JOURNALIST_KEYS = generate_rsa_keypair(1024)
INVESTIGATOR_KEYS = generate_rsa_keypair(1024)
LAB_KEYPAIR: RSAKeyPair = generate_rsa_keypair(1024)
print("Keys ready.")


HTML_PAGE = """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>The RSA Heist — Digital Evidence Vault</title>
<style>
  :root[data-theme="light"] {
    --bg: #f5f4ee;
    --surface: rgba(255, 255, 255, 0.92);
    --surface-solid: #ffffff;
    --surface-soft: #f0efe8;
    --surface-glass: rgba(247, 246, 240, 0.85);
    --border: #dfe2da;
    --text: #10241d;
    --text-muted: #4b5e57;
    --text-subtle: #73847d;
    --forest: #0f382b;
    --forest-hover: #0a281f;
    --sage: #2e765c;
    --sage-light: #d7e7df;
    --sage-soft: rgba(46, 118, 92, 0.11);
    --sage-border: rgba(46, 118, 92, 0.28);
    --glow: rgba(46, 118, 92, 0.16);
    --ok: #15803d;
    --ok-soft: #ecfdf5;
    --ok-border: #a7f3d0;
    --warn: #b45309;
    --warn-soft: #fffbeb;
    --warn-border: #fde68a;
    --err: #b91c1c;
    --err-soft: #fef2f2;
    --err-border: #fecaca;
    --shadow-sm: 0 4px 16px rgba(16, 36, 29, 0.05);
    --shadow-md: 0 14px 36px rgba(16, 36, 29, 0.08);
  }

  :root[data-theme="dark"] {
    --bg: #061512;
    --surface: rgba(12, 33, 28, 0.88);
    --surface-solid: #0c211c;
    --surface-soft: #102a24;
    --surface-glass: rgba(10, 29, 24, 0.82);
    --border: #1b3d34;
    --text: #eef7f4;
    --text-muted: #9ec0b4;
    --text-subtle: #6d9285;
    --forest: #34d399;
    --forest-hover: #22c58b;
    --sage: #6ee7b7;
    --sage-light: #12382f;
    --sage-soft: rgba(52, 211, 153, 0.14);
    --sage-border: rgba(52, 211, 153, 0.34);
    --glow: rgba(52, 211, 153, 0.22);
    --ok: #34d399;
    --ok-soft: rgba(52, 211, 153, 0.14);
    --ok-border: rgba(52, 211, 153, 0.35);
    --warn: #fbbf24;
    --warn-soft: rgba(251, 191, 36, 0.14);
    --warn-border: rgba(251, 191, 36, 0.35);
    --err: #f87171;
    --err-soft: rgba(248, 113, 113, 0.14);
    --err-border: rgba(248, 113, 113, 0.35);
    --shadow-sm: 0 4px 18px rgba(0, 0, 0, 0.35);
    --shadow-md: 0 16px 40px rgba(0, 0, 0, 0.45);
  }

  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
    background-color: var(--bg);
    color: var(--text);
    line-height: 1.6;
    min-height: 100vh;
    overflow-x: hidden;
    position: relative;
    transition: background-color 0.25s ease, color 0.25s ease;
  }

  /* Organic Background Waves & Floating Spheres (Reference Visuals) */
  .bg-decor {
    position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden;
  }
  .bg-wave-tr {
    position: absolute; top: -120px; right: -100px; width: 640px; height: 640px;
    border-radius: 50%;
    background: radial-gradient(circle, var(--glow) 0%, rgba(46, 118, 92, 0.04) 52%, transparent 72%);
  }
  .bg-wave-bl {
    position: absolute; bottom: -160px; left: -120px; width: 580px; height: 580px;
    border-radius: 50%;
    background: radial-gradient(circle, var(--glow) 0%, transparent 68%);
  }
  .bg-orb-1 {
    position: absolute; top: 96px; right: 48px; width: 68px; height: 68px; border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, var(--surface-solid), var(--sage-light));
    opacity: 0.75; box-shadow: var(--shadow-sm);
  }
  .bg-orb-2 {
    position: absolute; bottom: 80px; right: 90px; width: 34px; height: 34px; border-radius: 50%;
    background: radial-gradient(circle at 30% 30%, var(--surface-solid), var(--sage-light));
    opacity: 0.6;
  }

  .serif { font-family: 'Georgia', 'Playfair Display', 'Times New Roman', serif; }
  .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }

  .container { max-width: 1160px; margin: 0 auto; padding: 0 28px; position: relative; z-index: 2; }

  /* NAVBAR */
  .navbar {
    position: sticky; top: 0; z-index: 40;
    background: var(--surface-glass);
    backdrop-filter: blur(14px);
    border-bottom: 1px solid var(--border);
  }
  .nav-inner {
    max-width: 1160px; margin: 0 auto; padding: 14px 28px;
    display: flex; align-items: center; justify-content: space-between; gap: 16px;
  }
  .brand {
    display: flex; align-items: center; gap: 10px;
    font-weight: 700; font-size: 1.05rem; color: var(--text); cursor: pointer; text-decoration: none;
  }
  .brand-shield {
    width: 34px; height: 34px; border-radius: 10px;
    background: #0f382b; color: #a7f3d0;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 2px 8px rgba(15, 56, 43, 0.22);
  }
  .nav-links { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .nav-link {
    background: transparent; border: 1px solid transparent; border-radius: 999px;
    padding: 7px 14px; font-size: 0.88rem; font-weight: 500;
    color: var(--text-muted); cursor: pointer; transition: all 0.15s ease;
    display: inline-flex; align-items: center; gap: 5px;
  }
  .nav-link:hover { color: var(--text); background: var(--sage-soft); }
  .nav-link.active {
    color: var(--text); font-weight: 600;
    background: var(--surface-solid); border-color: var(--border); box-shadow: var(--shadow-sm);
  }

  /* Dropdown for RSA Lab */
  .dropdown { position: relative; }
  .dropdown-menu {
    display: none; position: absolute; top: 105%; left: 0; min-width: 225px;
    background: var(--surface-solid); border: 1px solid var(--border);
    border-radius: 14px; padding: 8px; box-shadow: var(--shadow-md); z-index: 50;
  }
  .dropdown:hover .dropdown-menu, .dropdown.open .dropdown-menu { display: block; }
  .dropdown-item {
    display: block; width: 100%; text-align: left; background: transparent; border: none;
    border-radius: 9px; padding: 9px 12px; font-size: 0.85rem; font-weight: 500;
    color: var(--text-muted); cursor: pointer;
  }
  .dropdown-item:hover { background: var(--sage-soft); color: var(--text); }

  .theme-btn {
    width: 38px; height: 38px; border-radius: 999px;
    border: 1px solid var(--border); background: var(--surface-solid);
    color: var(--text); display: flex; align-items: center; justify-content: center;
    cursor: pointer; transition: all 0.15s ease; box-shadow: var(--shadow-sm);
  }
  .theme-btn:hover { border-color: var(--sage); color: var(--sage); }

  /* PAGES */
  .page { display: none; padding: 34px 0 64px; }
  .page.active { display: block; }

  /* HOME HERO */
  .hero {
    display: grid; grid-template-columns: 1.12fr 0.88fr; gap: 36px;
    align-items: center; padding: 18px 0 34px;
  }
  .eyebrow {
    font-size: 0.76rem; font-weight: 700; letter-spacing: 0.17em;
    text-transform: uppercase; color: var(--sage); margin-bottom: 12px;
  }
  .hero-title {
    font-size: clamp(2.6rem, 4.8vw, 3.85rem);
    line-height: 1.05; font-weight: 700; margin: 0 0 14px; letter-spacing: -0.02em;
  }
  .hero-title .accent { color: var(--sage); }
  .hero-tagline { font-size: 1.25rem; font-weight: 600; margin: 0 0 10px; }
  .hero-desc { font-size: 1rem; color: var(--text-muted); max-width: 490px; margin: 0 0 26px; }
  .cta-row { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }

  .btn-pill {
    display: inline-flex; align-items: center; gap: 8px;
    border-radius: 999px; padding: 11px 22px; font-size: 0.89rem; font-weight: 600;
    cursor: pointer; transition: all 0.15s ease; border: 1px solid transparent;
  }
  .btn-forest { background: var(--forest); color: #fff; box-shadow: var(--shadow-sm); }
  :root[data-theme="dark"] .btn-forest { color: #04130f; font-weight: 700; }
  .btn-forest:hover { background: var(--forest-hover); transform: translateY(-1px); }
  .btn-outline { background: var(--surface-solid); color: var(--text); border-color: var(--border); box-shadow: var(--shadow-sm); }
  .btn-outline:hover { border-color: var(--sage); color: var(--sage); }
  .btn-warn { background: var(--warn-soft); color: var(--warn); border-color: var(--warn-border); }

  /* HERO 3D ILLUSTRATION STAGE */
  .hero-stage {
    position: relative; display: flex; align-items: center; justify-content: center;
    padding: 12px;
  }
  .hero-stage::before {
    content: ""; position: absolute; width: 320px; height: 320px; border-radius: 50%;
    background: radial-gradient(circle, var(--glow) 0%, transparent 70%);
    z-index: 0;
  }
  .hero-stage svg { position: relative; z-index: 1; filter: drop-shadow(0 18px 28px rgba(15, 56, 43, 0.16)); }

  /* BOTTOM 3 HERO CARDS (Exact Reference Layout) */
  .hero-cards-3 {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 36px;
  }
  .hero-mini-card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 18px; padding: 18px 22px; box-shadow: var(--shadow-sm);
    display: flex; align-items: center; gap: 15px; cursor: pointer;
    transition: all 0.18s ease; text-align: left;
  }
  .hero-mini-card:hover { transform: translateY(-2px); box-shadow: var(--shadow-md); border-color: var(--sage-border); }
  .mini-icon {
    width: 44px; height: 44px; border-radius: 12px; flex-shrink: 0;
    background: var(--sage-soft); color: var(--sage);
    display: flex; align-items: center; justify-content: center;
  }
  .hero-mini-card h3 { margin: 0; font-size: 0.98rem; font-weight: 700; color: var(--text); line-height: 1.3; }
  .hero-mini-card span { display: block; font-size: 0.78rem; color: var(--text-muted); margin-top: 2px; }

  /* FEATURE OVERVIEW GRID & ATTACK INTRO */
  .section-head { margin: 32px 0 16px; display: flex; align-items: flex-end; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
  .section-head h2 { margin: 0; font-size: 1.48rem; font-weight: 700; }
  .section-head p { margin: 4px 0 0; font-size: 0.9rem; color: var(--text-muted); }

  .overview-grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 34px; }
  .ed-card {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: 18px; padding: 22px; box-shadow: var(--shadow-sm); margin-bottom: 18px;
  }
  .ed-card.clickable { cursor: pointer; transition: all 0.18s ease; text-align: left; display: flex; flex-direction: column; justify-content: space-between; }
  .ed-card.clickable:hover { transform: translateY(-3px); box-shadow: var(--shadow-md); border-color: var(--sage-border); }
  .ed-subcard {
    background: var(--surface-soft); border: 1px solid var(--border);
    border-radius: 13px; padding: 15px;
  }

  .attack-intro-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-top: 16px; }
  .tag-eyebrow { font-size: 0.72rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em; color: var(--sage); margin-bottom: 5px; }

  .session-strip {
    margin-top: 22px; padding: 13px 18px; background: var(--surface);
    border: 1px solid var(--border); border-radius: 14px; box-shadow: var(--shadow-sm);
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
    font-size: 0.83rem; color: var(--text-muted);
  }

  /* FORM CONTROLS & WORKSPACE ELEMENTS */
  .page-title-block { margin-bottom: 22px; }
  .page-title-block h1 { margin: 0 0 6px; font-size: 2rem; font-weight: 700; }
  .page-title-block p { margin: 0; color: var(--text-muted); font-size: 0.96rem; max-width: 720px; }

  .pipeline-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 20px; }
  .pipe-num {
    display: inline-flex; align-items: center; justify-content: center;
    width: 24px; height: 24px; border-radius: 999px;
    background: var(--sage-soft); color: var(--sage); font-weight: 700; font-size: 0.78rem; margin-right: 7px;
  }

  label { display: block; font-weight: 600; font-size: 0.84rem; margin: 10px 0 5px; }
  input[type="text"], input[type="number"], input[type="file"], select, textarea {
    width: 100%; background: var(--surface-soft); color: var(--text);
    border: 1px solid var(--border); border-radius: 10px; padding: 9px 12px;
    font-family: inherit; font-size: 0.88rem;
  }
  input:focus, select:focus, textarea:focus { outline: 2px solid var(--sage-border); border-color: var(--sage); }
  textarea { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.81rem; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
  .grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 12px; margin-bottom: 16px; }
  .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-top: 12px; }

  .status-pill { display: inline-block; padding: 3px 11px; border-radius: 999px; font-size: 0.75rem; font-weight: 700; border: 1px solid transparent; }
  .status-ok { background: var(--ok-soft); color: var(--ok); border-color: var(--ok-border); }
  .status-warn { background: var(--warn-soft); color: var(--warn); border-color: var(--warn-border); }
  .status-err { background: var(--err-soft); color: var(--err); border-color: var(--err-border); }

  table.c-table { width: 100%; border-collapse: collapse; font-size: 0.83rem; margin-top: 10px; }
  table.c-table th, table.c-table td { border: 1px solid var(--border); padding: 8px 11px; text-align: left; }
  table.c-table th { background: var(--surface-soft); font-weight: 600; }
  pre.c-pre {
    background: var(--surface-soft); border: 1px solid var(--border); border-radius: 10px;
    padding: 12px; font-size: 0.81rem; overflow-x: auto; white-space: pre-wrap; word-break: break-all;
  }
  .bar-track { background: var(--surface-soft); border: 1px solid var(--border); border-radius: 8px; height: 24px; overflow: hidden; margin-top: 6px; }
  .bar-fill { height: 100%; display: flex; align-items: center; padding-left: 10px; font-size: 0.76rem; font-weight: 700; color: #fff; background: var(--forest); }
  :root[data-theme="dark"] .bar-fill { color: #04130f; }
  .bar-fill.crt { background: var(--sage); }
  .bar-fill.chunked { background: #64748b; color: #fff !important; }

  @media (max-width: 960px) {
    .hero, .hero-cards-3, .overview-grid-4, .attack-intro-grid, .pipeline-3, .grid-2, .grid-3 { grid-template-columns: 1fr; }
    .nav-inner { flex-wrap: wrap; }
  }
</style>
</head>
<body>
  <!-- Decorative Layered Background -->
  <div class="bg-decor">
    <div class="bg-wave-tr"></div>
    <div class="bg-wave-bl"></div>
    <div class="bg-orb-1"></div>
    <div class="bg-orb-2"></div>
  </div>

  <!-- TOP NAVIGATION -->
  <header class="navbar">
    <div class="nav-inner">
      <a class="brand" onclick="goPage('home')">
        <div class="brand-shield">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><rect x="9" y="10" width="6" height="5" rx="1"/><path d="M10 10V8.5a2 2 0 0 1 4 0V10"/></svg>
        </div>
        <span>The RSA Heist</span>
      </a>

      <nav class="nav-links">
        <button class="nav-link active" data-page="home" onclick="goPage('home')">Home</button>
        <button class="nav-link" data-page="vault" onclick="goPage('vault')">Vault</button>
        <div class="dropdown" id="labDropdown">
          <button class="nav-link" data-page="lab" onclick="goPage('lab')">RSA Lab &#9662;</button>
          <div class="dropdown-menu">
            <button class="dropdown-item" onclick="goPage('lab', 'sec-keygen')">Key Generation &amp; RSA Ops</button>
            <button class="dropdown-item" onclick="goPage('lab', 'sec-bench')">CRT &amp; Hybrid Benchmarks</button>
            <button class="dropdown-item" onclick="goPage('lab', 'sec-auditor')">Key Security Auditor</button>
          </div>
        </div>
        <button class="nav-link" data-page="signatures" onclick="goPage('signatures')">Signatures</button>
        <button class="nav-link" data-page="attacks" onclick="goPage('attacks')">Attacks</button>
        <button class="nav-link" data-page="about" onclick="goPage('about')">About</button>
      </nav>

      <button class="theme-btn" id="themeBtn" onclick="toggleTheme()" title="Toggle Light / Dark Mode">
        <svg id="themeIcon" width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
      </button>
    </div>
  </header>

  <div class="container">
    <!-- ===================================================================
         1. HOME PAGE
         =================================================================== -->
    <section id="page-home" class="page active">
      <div class="hero">
        <div>
          <div class="eyebrow">Cryptography &bull; Digital Forensics</div>
          <h1 class="hero-title serif">The <span class="accent">RSA</span> Heist</h1>
          <p class="hero-tagline">Protect. Verify. Investigate.</p>
          <p class="hero-desc">
            Build your Digital Evidence Vault and explore the power &mdash; and limits &mdash; of RSA.
          </p>
          <div class="cta-row">
            <button class="btn-pill btn-forest" onclick="goPage('vault')">
              Start Exploring <span>&rarr;</span>
            </button>
            <button class="btn-pill btn-outline" onclick="goPage('about')">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>
              Learn More
            </button>
          </div>
        </div>

        <!-- Rich 3D-Shaded Cybersecurity Illustration (Document + Padlock + Pedestal + Orbitals) -->
        <div class="hero-stage">
          <svg viewBox="0 0 420 330" width="100%" style="max-width:420px;" fill="none" xmlns="http://www.w3.org/2000/svg">
            <defs>
              <radialGradient id="pedTop" cx="50%" cy="35%" r="60%">
                <stop offset="0%" stop-color="#dfe8e3"/>
                <stop offset="55%" stop-color="#8da69b"/>
                <stop offset="100%" stop-color="#28473c"/>
              </radialGradient>
              <linearGradient id="pedSide" x1="90" y1="245" x2="330" y2="245" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#17332a"/>
                <stop offset="50%" stop-color="#4d6e62"/>
                <stop offset="100%" stop-color="#112720"/>
              </linearGradient>
              <linearGradient id="paper3d" x1="120" y1="36" x2="255" y2="240" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#ffffff"/>
                <stop offset="65%" stop-color="#eef3ef"/>
                <stop offset="100%" stop-color="#cfdcd5"/>
              </linearGradient>
              <linearGradient id="lockBody" x1="205" y1="145" x2="310" y2="252" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#2c4e42"/>
                <stop offset="45%" stop-color="#143127"/>
                <stop offset="100%" stop-color="#091b15"/>
              </linearGradient>
              <linearGradient id="shackle3d" x1="220" y1="90" x2="292" y2="155" gradientUnits="userSpaceOnUse">
                <stop offset="0%" stop-color="#769689"/>
                <stop offset="50%" stop-color="#203d33"/>
                <stop offset="100%" stop-color="#0c2019"/>
              </linearGradient>
              <radialGradient id="keyGlow" cx="50%" cy="50%" r="50%">
                <stop offset="0%" stop-color="#a7f3d0"/>
                <stop offset="100%" stop-color="#34d399"/>
              </radialGradient>
            </defs>

            <!-- Soft shadow beneath pedestal -->
            <ellipse cx="212" cy="282" rx="132" ry="20" fill="#0f382b" fill-opacity="0.16"/>

            <!-- Orbital rings -->
            <ellipse cx="205" cy="168" rx="168" ry="56" transform="rotate(-17 205 168)" stroke="#2e765c" stroke-opacity="0.35" stroke-width="1.5"/>
            <ellipse cx="205" cy="168" rx="144" ry="44" transform="rotate(14 205 168)" stroke="#0f382b" stroke-opacity="0.18" stroke-width="1.1" stroke-dasharray="4 4"/>

            <!-- 3D Pedestal -->
            <path d="M88 242 C88 228, 332 228, 332 242 L332 258 C332 276, 88 276, 88 258 Z" fill="url(#pedSide)"/>
            <ellipse cx="210" cy="242" rx="122" ry="22" fill="url(#pedTop)"/>
            <ellipse cx="210" cy="242" rx="98" ry="15" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1.2"/>

            <!-- 3D Evidence Document -->
            <rect x="118" y="42" width="134" height="184" rx="14" fill="url(#paper3d)" stroke="#c7d4cd" stroke-width="1.5"/>
            <rect x="138" y="68" width="54" height="9" rx="4.5" fill="#2e765c" fill-opacity="0.55"/>
            <rect x="138" y="92" width="90" height="8" rx="4" fill="#9fb0a8" fill-opacity="0.55"/>
            <rect x="138" y="112" width="84" height="8" rx="4" fill="#9fb0a8" fill-opacity="0.55"/>
            <rect x="138" y="132" width="76" height="8" rx="4" fill="#9fb0a8" fill-opacity="0.55"/>
            <rect x="138" y="152" width="60" height="8" rx="4" fill="#9fb0a8" fill-opacity="0.45"/>
            <rect x="138" y="172" width="44" height="8" rx="4" fill="#2e765c" fill-opacity="0.35"/>

            <!-- 3D Padlock -->
            <path d="M226 146 V118 C226 98, 240 84, 258 84 C276 84, 290 98, 290 118 V146" stroke="url(#shackle3d)" stroke-width="14" stroke-linecap="round"/>
            <path d="M226 146 V118 C226 98, 240 84, 258 84 C276 84, 290 98, 290 118 V146" stroke="#a8c4b8" stroke-opacity="0.35" stroke-width="3" stroke-linecap="round"/>
            <rect x="202" y="142" width="112" height="96" rx="18" fill="url(#lockBody)" stroke="#3e6657" stroke-width="1.5"/>
            <!-- Glossy highlight on lock face -->
            <path d="M214 152 H300" stroke="#ffffff" stroke-opacity="0.22" stroke-width="2" stroke-linecap="round"/>
            <!-- Keyhole -->
            <circle cx="258" cy="182" r="10.5" fill="url(#keyGlow)"/>
            <path d="M253 189 L250 212 H266 L263 189 Z" fill="url(#keyGlow)"/>

            <!-- Sparkle star & floating nodes -->
            <path d="M98 78 L101 87 L110 90 L101 93 L98 102 L95 93 L86 90 L95 87 Z" fill="#10241d"/>
            <circle cx="354" cy="126" r="4.5" fill="#143d30"/>
            <circle cx="62" cy="186" r="3.5" fill="#2e765c"/>
            <circle cx="336" cy="214" r="3" fill="#2e765c" fill-opacity="0.7"/>
          </svg>
        </div>
      </div>

      <!-- 3 BOTTOM REFERENCE CARDS -->
      <div class="hero-cards-3">
        <button class="hero-mini-card" onclick="goPage('vault')">
          <div class="mini-icon">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><line x1="12" y1="8" x2="12" y2="14"/><line x1="9" y1="11" x2="15" y2="11"/></svg>
          </div>
          <div>
            <h3>Secure Your Evidence</h3>
            <span>Hybrid ChaCha20 + RSA-OAEP .vault</span>
          </div>
        </button>

        <button class="hero-mini-card" onclick="goPage('lab')">
          <div class="mini-icon">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>
          </div>
          <div>
            <h3>Explore RSA Techniques</h3>
            <span>KeyGen, CRT Speedup &amp; Benchmarks</span>
          </div>
        </button>

        <button class="hero-mini-card" onclick="goPage('attacks')">
          <div class="mini-icon">
            <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>
          </div>
          <div>
            <h3>Investigate Its Weaknesses</h3>
            <span>Common Modulus, Small e &amp; Wiener</span>
          </div>
        </button>
      </div>

      <!-- FEATURE OVERVIEW CARDS -->
      <div class="section-head">
        <div>
          <h2 class="serif">Complete Cryptographic Suite</h2>
          <p>Every module built from first principles using pure Python.</p>
        </div>
      </div>

      <div class="overview-grid-4">
        <button class="ed-card clickable" onclick="goPage('vault')">
          <div>
            <div class="tag-eyebrow">Module 01</div>
            <h3 style="margin:0 0 6px;">Evidence Vault</h3>
            <p style="margin:0 0 12px; font-size:0.84rem; color:var(--text-muted);">Encrypt text or uploaded files into signed <span class="mono">.vault</span> bundles with live tamper detection.</p>
          </div>
          <span style="font-size:0.82rem; font-weight:700; color:var(--sage);">Enter Vault &rarr;</span>
        </button>

        <button class="ed-card clickable" onclick="goPage('lab')">
          <div>
            <div class="tag-eyebrow">Module 02</div>
            <h3 style="margin:0 0 6px;">RSA Lab &amp; CRT</h3>
            <p style="margin:0 0 12px; font-size:0.84rem; color:var(--text-muted);">Generate keys, run Standard vs. CRT decryption, benchmark scaling, and audit key safety.</p>
          </div>
          <span style="font-size:0.82rem; font-weight:700; color:var(--sage);">Open RSA Lab &rarr;</span>
        </button>

        <button class="ed-card clickable" onclick="goPage('signatures')">
          <div>
            <div class="tag-eyebrow">Module 03</div>
            <h3 style="margin:0 0 6px;">Digital Signatures</h3>
            <p style="margin:0 0 12px; font-size:0.84rem; color:var(--text-muted);">Sign messages with SHA-256 + private key and verify authenticity against tampering.</p>
          </div>
          <span style="font-size:0.82rem; font-weight:700; color:var(--sage);">Test Signatures &rarr;</span>
        </button>

        <button class="ed-card clickable" onclick="goPage('attacks')">
          <div>
            <div class="tag-eyebrow">Module 04</div>
            <h3 style="margin:0 0 6px;">Attack Lab</h3>
            <p style="margin:0 0 12px; font-size:0.84rem; color:var(--text-muted);">Inspect step-by-step Glass-Box exploits against deliberately weak RSA configurations.</p>
          </div>
          <span style="font-size:0.82rem; font-weight:700; color:var(--sage);">Launch Attacks &rarr;</span>
        </button>
      </div>

      <!-- ATTACK CHALLENGES INTRO -->
      <div class="ed-card">
        <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px;">
          <div>
            <div class="eyebrow" style="margin-bottom:4px;">The RSA Heist &bull; Attack Challenges</div>
            <h2 class="serif" style="margin:0; font-size:1.38rem;">Three Classic RSA Vulnerabilities</h2>
          </div>
          <button class="btn-pill btn-outline" onclick="goPage('attacks')">Open Attack Lab &rarr;</button>
        </div>

        <div class="attack-intro-grid">
          <div class="ed-subcard">
            <div class="tag-eyebrow">Challenge 1</div>
            <h4 style="margin:0 0 6px;">Common Modulus Attack</h4>
            <p style="margin:0; font-size:0.83rem; color:var(--text-muted);">Recovers plaintext when two users share modulus <span class="mono">n</span> with coprime exponents using Extended GCD.</p>
          </div>
          <div class="ed-subcard">
            <div class="tag-eyebrow">Challenge 2</div>
            <h4 style="margin:0 0 6px;">Small Exponent &amp; H&aring;stad</h4>
            <p style="margin:0; font-size:0.83rem; color:var(--text-muted);">Breaks unpadded <span class="mono">e=3</span> ciphertexts via exact integer cube roots and CRT broadcast combination.</p>
          </div>
          <div class="ed-subcard">
            <div class="tag-eyebrow">Challenge 3</div>
            <h4 style="margin:0 0 6px;">Wiener's Attack</h4>
            <p style="margin:0; font-size:0.83rem; color:var(--text-muted);">Recovers small private exponent <span class="mono">d &lt; (1/3)n^(1/4)</span> via continued fractions of <span class="mono">e/n</span>.</p>
          </div>
        </div>
      </div>

      <div class="session-strip">
        <div><strong>Active Session Fingerprints (1024-bit):</strong> Journalist <span class="mono" id="jFp">...</span> &bull; Investigator <span class="mono" id="iFp">...</span></div>
        <div class="mono">Pure Python &bull; OAEP + ChaCha20-HMAC + CRT</div>
      </div>
    </section>

    <!-- ===================================================================
         2. DIGITAL EVIDENCE VAULT
         =================================================================== -->
    <section id="page-vault" class="page">
      <div class="page-title-block">
        <div class="eyebrow">Secure Evidence Handling</div>
        <h1 class="serif">Digital Evidence Vault</h1>
        <p>Seal text or uploaded files into a tamper-evident <span class="mono">.vault</span> bundle, verify the Journalist's signature, and decrypt with CRT.</p>
      </div>

      <div class="pipeline-3">
        <div class="ed-subcard">
          <span class="pipe-num">1</span><strong>Journalist Seals</strong>
          <p style="margin:5px 0 0; font-size:0.81rem; color:var(--text-muted);">Encrypts payload (Hybrid ChaCha20-HMAC or Chunked RSA-OAEP) and signs metadata + ciphertext.</p>
        </div>
        <div class="ed-subcard">
          <span class="pipe-num">2</span><strong>Forensic .vault Bundle</strong>
          <p style="margin:5px 0 0; font-size:0.81rem; color:var(--text-muted);">Stores SHA-256 original hash, key fingerprints, HMAC tag, and Chain of Custody.</p>
        </div>
        <div class="ed-subcard">
          <span class="pipe-num">3</span><strong>Investigator Verifies</strong>
          <p style="margin:5px 0 0; font-size:0.81rem; color:var(--text-muted);">Validates signature first, decrypts via CRT, and confirms SHA-256 integrity.</p>
        </div>
      </div>

      <div class="ed-card">
        <h3 style="margin:0 0 6px;">Create &amp; Seal Evidence</h3>
        <div class="grid-2">
          <div>
            <label>Encryption Architecture</label>
            <select id="encMode">
              <option value="hybrid">Hybrid Mode (RSA-OAEP + ChaCha20-HMAC) [Recommended]</option>
              <option value="chunked_rsa">Pure Chunked RSA-OAEP [Educational Baseline]</option>
            </select>
          </div>
          <div>
            <label>Upload Evidence File (optional, overrides text)</label>
            <input type="file" id="fileInput" />
          </div>
        </div>

        <label>Evidence Message</label>
        <textarea id="plainText" rows="3">CONFIDENTIAL: Cybercrime server logs confirm unauthorized access at 02:14 UTC.</textarea>

        <div class="row">
          <button class="btn-pill btn-forest" onclick="sealAndOpen()">Seal (.vault), Sign &amp; Decrypt</button>
          <button class="btn-pill btn-outline" onclick="document.getElementById('fileInput').value=''">Clear File</button>
        </div>
      </div>

      <div id="vaultResult" style="display:none;">
        <div class="grid-4">
          <div class="ed-subcard"><div style="font-size:0.74rem; color:var(--text-muted);">VAULT INTEGRITY</div><div id="decStatus" style="margin-top:4px; font-weight:700;"></div></div>
          <div class="ed-subcard"><div style="font-size:0.74rem; color:var(--text-muted);">SENDER SIGNATURE</div><div id="sigStatus" style="margin-top:4px; font-weight:700;"></div></div>
          <div class="ed-subcard"><div style="font-size:0.74rem; color:var(--text-muted);">ENCRYPTION MODE</div><div id="modeOut" class="mono" style="margin-top:4px; font-weight:700;"></div></div>
          <div class="ed-subcard"><div style="font-size:0.74rem; color:var(--text-muted);">CRT DECRYPT TIME</div><div id="crtTime" class="mono" style="margin-top:4px; font-weight:700;"></div></div>
        </div>

        <div class="ed-card">
          <h3 style="margin:0 0 4px;">Live Forensic .vault Inspector &amp; Tamper Simulator</h3>
          <p style="margin:0 0 10px; font-size:0.84rem; color:var(--text-muted);">Edit any field in the JSON below or trigger a quick tamper to verify rejection.</p>
          <textarea id="vaultJsonBox" rows="9"></textarea>
          <div class="row">
            <button class="btn-pill btn-forest" onclick="reverifyEditedVault()">Re-Verify &amp; Decrypt</button>
            <button class="btn-pill btn-warn" onclick="tamperQuick('filename')">Tamper: Rename File</button>
            <button class="btn-pill btn-warn" onclick="tamperQuick('ciphertext')">Tamper: Flip Ciphertext</button>
            <button class="btn-pill btn-outline" onclick="downloadVaultFile()">Download .vault</button>
            <button class="btn-pill btn-outline" onclick="exportForensicReport()">Export Forensic Report</button>
            <span id="downloadDecWrap"></span>
          </div>
        </div>

        <div class="ed-card">
          <h3 style="margin:0 0 8px;">Investigator Decrypted Output</h3>
          <pre id="decryptedOut" class="c-pre"></pre>
        </div>
      </div>
    </section>

    <!-- ===================================================================
         3. RSA LAB (KeyGen + Direct Ops + Benchmarks + Auditor)
         =================================================================== -->
    <section id="page-lab" class="page">
      <div class="page-title-block">
        <div class="eyebrow">Mathematical Operations &amp; Performance</div>
        <h1 class="serif">RSA Lab</h1>
        <p>Generate custom RSA keys, test Standard vs. CRT encryption/decryption, run user-configured benchmarks, and audit key safety.</p>
      </div>

      <!-- 3A: Key Generation & Direct RSA Operations -->
      <div id="sec-keygen" class="ed-card">
        <h2 class="serif" style="margin:0 0 6px; font-size:1.3rem;">1. RSA Key Generation &amp; Direct Operations</h2>
        <p style="margin:0 0 12px; font-size:0.85rem; color:var(--text-muted);">Generates primes <span class="mono">p, q</span> via Miller-Rabin and computes <span class="mono">d</span> &amp; CRT parameters (<span class="mono">dp, dq, q_inv</span>).</p>
        <div class="row" style="margin-top:0;">
          <select id="labKeyBits" style="max-width:180px;">
            <option value="768">768-bit Key</option>
            <option value="1024" selected>1024-bit Key</option>
            <option value="2048">2048-bit Key</option>
          </select>
          <button class="btn-pill btn-forest" onclick="labGenerateKeys()">Generate New RSA Keypair</button>
        </div>
        <div id="labKeyOut" style="margin-top:14px;"></div>

        <hr style="border:none; border-top:1px solid var(--border); margin:20px 0;" />
        <h3 style="margin:0 0 8px; font-size:1rem;">Direct RSA-OAEP Encrypt &amp; Standard vs. CRT Decrypt</h3>
        <input type="text" id="labPlainInput" value="RSA mathematical operation verification test." />
        <div class="row"><button class="btn-pill btn-outline" onclick="labRunOps()">Encrypt &amp; Compare Standard vs. CRT</button></div>
        <div id="labOpsOut" style="margin-top:12px;"></div>
      </div>

      <!-- 3B: Live Benchmarks -->
      <div id="sec-bench" class="ed-card">
        <h2 class="serif" style="margin:0 0 6px; font-size:1.3rem;">2. Live Benchmarks (User-Configured)</h2>
        <p style="margin:0 0 12px; font-size:0.85rem; color:var(--text-muted);">Enter your payload size and iterations to inspect individual run timings and exact RSA-OAEP block counts.</p>
        <div class="grid-2">
          <div><label>Payload Size (Bytes)</label><input type="number" id="benchPayload" value="4096" min="64" max="65536" /></div>
          <div><label>Iterations per Key Size (1-10)</label><input type="number" id="benchIters" value="3" min="1" max="10" /></div>
        </div>
        <div class="grid-2" style="margin-top:8px;">
          <div>
            <label>Key Sizes for Standard vs. CRT Scaling</label>
            <div class="row" style="margin-top:6px;">
              <label style="margin:0;"><input type="checkbox" class="ks-cb" value="768" checked /> 768-bit</label>
              <label style="margin:0;"><input type="checkbox" class="ks-cb" value="1024" checked /> 1024-bit</label>
              <label style="margin:0;"><input type="checkbox" class="ks-cb" value="1536" /> 1536-bit</label>
              <label style="margin:0;"><input type="checkbox" class="ks-cb" value="2048" checked /> 2048-bit</label>
            </div>
          </div>
          <div>
            <label>Hybrid Comparison Key Size</label>
            <select id="benchHybridKey">
              <option value="768">768-bit</option>
              <option value="1024" selected>1024-bit</option>
              <option value="2048">2048-bit</option>
            </select>
          </div>
        </div>
        <div class="row"><button class="btn-pill btn-forest" onclick="runBenchmarks()">Run Live Benchmark</button></div>
      </div>
      <div id="benchOut" style="display:none;"></div>

      <!-- 3C: Key Security Auditor -->
      <div id="sec-auditor" class="ed-card">
        <h2 class="serif" style="margin:0 0 6px; font-size:1.3rem;">3. RSA Key Security Auditor</h2>
        <p style="margin:0 0 12px; font-size:0.85rem; color:var(--text-muted);">Checks modulus bit length, small <span class="mono">e</span>, Wiener's bound, and Fermat prime proximity.</p>
        <div class="row">
          <button class="btn-pill btn-forest" onclick="auditPreset('strong_2048')">Strong 2048-bit Key</button>
          <button class="btn-pill btn-warn" onclick="auditPreset('wiener_weak')">Wiener-Weak Key</button>
          <button class="btn-pill btn-warn" onclick="auditPreset('fermat_weak')">Fermat-Close-Primes Key</button>
          <button class="btn-pill btn-warn" onclick="auditPreset('small_e')">Small e=3 Key</button>
        </div>
        <div class="grid-2" style="margin-top:10px;">
          <div><label>Custom Public Exponent (e)</label><input type="text" id="customE" placeholder="e.g. 3 or 65537" /></div>
          <div><label>Custom Modulus (n in decimal)</label><input type="text" id="customN" placeholder="Paste decimal modulus n" /></div>
        </div>
        <div class="row"><button class="btn-pill btn-outline" onclick="auditCustom()">Audit Custom (e, n)</button></div>
      </div>
      <div id="auditOut" style="display:none;"></div>
    </section>

    <!-- ===================================================================
         4. DIGITAL SIGNATURES
         =================================================================== -->
    <section id="page-signatures" class="page">
      <div class="page-title-block">
        <div class="eyebrow">Authentication &amp; Integrity</div>
        <h1 class="serif">Digital Signatures</h1>
        <p>Sign messages with the Journalist's private key (<span class="mono">SHA-256</span> + ASN.1 padding) and verify authenticity with the public key.</p>
      </div>

      <div class="grid-2">
        <div class="ed-card">
          <h3 style="margin:0 0 6px;">1. Sign Message (Journalist)</h3>
          <label>Message to Sign</label>
          <textarea id="sigMsgInput" rows="4">Evidence #104: Verified server breach log at 02:14 UTC.</textarea>
          <div class="row">
            <button class="btn-pill btn-forest" onclick="signStandalone()">Sign with Private Key</button>
          </div>
          <div id="sigDigestOut" style="margin-top:12px; font-size:0.82rem; color:var(--text-muted);"></div>
        </div>

        <div class="ed-card">
          <h3 style="margin:0 0 6px;">2. Verify Signature (Investigator)</h3>
          <label>Message to Verify (edit to simulate tampering)</label>
          <textarea id="verifyMsgInput" rows="2">Evidence #104: Verified server breach log at 02:14 UTC.</textarea>
          <label>Signature (Hex)</label>
          <textarea id="verifySigHex" rows="3" placeholder="Sign a message on the left first..."></textarea>
          <div class="row">
            <button class="btn-pill btn-forest" onclick="verifyStandalone()">Verify Signature</button>
            <button class="btn-pill btn-warn" onclick="tamperSigBox()">Flip 1 Hex Char</button>
          </div>
          <div id="verifyResultOut" style="margin-top:14px;"></div>
        </div>
      </div>
    </section>

    <!-- ===================================================================
         5. ATTACK LAB (Three Clearly Separated Challenges)
         =================================================================== -->
    <section id="page-attacks" class="page">
      <div class="page-title-block">
        <div class="eyebrow">The RSA Heist &bull; Cryptanalysis</div>
        <h1 class="serif">Attack Lab</h1>
        <p>Investigate all three deliberately vulnerable RSA setups and inspect the Glass-Box algebraic recovery steps.</p>
      </div>

      <!-- Challenge 1 -->
      <div class="ed-card">
        <div class="tag-eyebrow">Challenge 1</div>
        <h2 class="serif" style="margin:0 0 6px; font-size:1.35rem;">Common Modulus Attack</h2>
        <p style="margin:0 0 12px; font-size:0.88rem; color:var(--text-muted);">
          <strong>Vulnerability:</strong> Two users share the same modulus <span class="mono">n</span> with coprime public exponents <span class="mono">e1, e2</span>. Extended GCD finds <span class="mono">a, b</span> where <span class="mono">a*e1 + b*e2 = 1</span>, recovering <span class="mono">M = C1^a * C2^b mod n</span> without any private key.
        </p>
        <button class="btn-pill btn-forest" onclick="runAttack('common_modulus', 'atkOut1')">Run Common Modulus Attack</button>
        <div id="atkOut1" style="margin-top:14px;"></div>
      </div>

      <!-- Challenge 2 -->
      <div class="ed-card">
        <div class="tag-eyebrow">Challenge 2</div>
        <h2 class="serif" style="margin:0 0 6px; font-size:1.35rem;">Small Public Exponent Attack &amp; H&aring;stad Broadcast</h2>
        <p style="margin:0 0 12px; font-size:0.88rem; color:var(--text-muted);">
          <strong>Vulnerability:</strong> Encrypting with <span class="mono">e = 3</span> and no OAEP padding. When <span class="mono">M^3 &lt; n</span>, an integer cube root recovers <span class="mono">M</span> directly; when <span class="mono">M^3 &gt; n_i</span> across 3 recipients, H&aring;stad's Attack uses the <strong>Chinese Remainder Theorem</strong> before taking the cube root.
        </p>
        <div class="row" style="margin-top:0;">
          <button class="btn-pill btn-forest" onclick="runAttack('small_exponent', 'atkOut2')">Run 2A: Single Ciphertext (M^3 &lt; n)</button>
          <button class="btn-pill btn-outline" onclick="runAttack('hastad', 'atkOut2')">Run 2B: H&aring;stad Broadcast (CRT + e=3)</button>
        </div>
        <div id="atkOut2" style="margin-top:14px;"></div>
      </div>

      <!-- Challenge 3 -->
      <div class="ed-card">
        <div class="tag-eyebrow">Challenge 3</div>
        <h2 class="serif" style="margin:0 0 6px; font-size:1.35rem;">Wiener's Attack (Small Private Exponent)</h2>
        <p style="margin:0 0 12px; font-size:0.88rem; color:var(--text-muted);">
          <strong>Vulnerability:</strong> Selecting <span class="mono">d &lt; (1/3)*n^(1/4)</span> makes <span class="mono">k/d</span> appear as a convergent in the continued fraction expansion of <span class="mono">e/n</span>, allowing full key recovery and factorization of <span class="mono">n</span>.
        </p>
        <button class="btn-pill btn-forest" onclick="runAttack('wiener', 'atkOut3')">Run Wiener's Attack (Show Convergents)</button>
        <div id="atkOut3" style="margin-top:14px;"></div>
      </div>

      <!-- Challenge 4 -->
      <div class="ed-card">
        <div class="tag-eyebrow">Challenge 4</div>
        <h2 class="serif" style="margin:0 0 6px; font-size:1.35rem;">Fermat Factorization Attack (Close Primes)</h2>
        <p style="margin:0 0 12px; font-size:0.88rem; color:var(--text-muted);">
          <strong>Vulnerability:</strong> When <span class="mono">|p - q|</span> is small, <span class="mono">n</span> lies close to a perfect square <span class="mono">a^2</span>. Starting from <span class="mono">ceil(sqrt(n))</span>, Fermat's method tests <span class="mono">a^2 - n = b^2</span> to factor <span class="mono">n = (a + b)(a - b)</span> in just a few steps.
        </p>
        <button class="btn-pill btn-forest" onclick="runAttack('fermat', 'atkOut4')">Run Fermat Factorization Attack</button>
        <div id="atkOut4" style="margin-top:14px;"></div>
      </div>
    </section>

    <!-- ===================================================================
         6. ABOUT / DOCUMENTATION
         =================================================================== -->
    <section id="page-about" class="page">
      <div class="page-title-block">
        <div class="eyebrow">Architecture &amp; Foundations</div>
        <h1 class="serif">About &amp; Documentation</h1>
        <p>System workflow, cryptographic building blocks, benchmark takeaways, and responsible-use boundaries.</p>
      </div>

      <div class="grid-2">
        <div class="ed-card">
          <h3 class="serif" style="margin:0 0 8px;">Scenario &amp; Security Goals</h3>
          <p style="font-size:0.88rem; color:var(--text-muted); margin:0;">
            An investigative journalist must transmit sensitive cybercrime evidence to an investigator. The Digital Evidence Vault guarantees <strong>Confidentiality</strong> (only the investigator decrypts), <strong>Integrity</strong> (tampering is rejected via canonical signing + HMAC + OAEP), and <strong>Authentication</strong> (verified Journalist signature).
          </p>
        </div>
        <div class="ed-card">
          <h3 class="serif" style="margin:0 0 8px;">System Workflow</h3>
          <p style="font-size:0.88rem; color:var(--text-muted); margin:0;">
            In <strong>Hybrid Mode</strong>, payloads are encrypted with pure-Python <strong>ChaCha20 + HMAC-SHA256</strong> while the 256-bit session key is protected by <strong>RSA-OAEP</strong>. The entire <span class="mono">.vault</span> JSON (including metadata and filename) is signed by the Journalist and decrypted by the Investigator using <strong>CRT</strong>.
          </p>
        </div>
      </div>

      <div class="ed-card">
        <h3 class="serif" style="margin:0 0 10px;">Cryptographic Concepts Implemented from Scratch</h3>
        <div class="grid-3">
          <div class="ed-subcard">
            <strong>Prime Gen &amp; KeyGen</strong>
            <p style="font-size:0.82rem; color:var(--text-muted); margin:6px 0 0;">40-round Miller-Rabin primality test and iterative Extended Euclidean Algorithm for <span class="mono">d = e^-1 mod phi(n)</span>.</p>
          </div>
          <div class="ed-subcard">
            <strong>OAEP &amp; Signatures</strong>
            <p style="font-size:0.82rem; color:var(--text-muted); margin:6px 0 0;">SHA-256 + MGF1 randomized OAEP padding prevents deterministic ciphertexts and bit-flipping malleability.</p>
          </div>
          <div class="ed-subcard">
            <strong>CRT Acceleration</strong>
            <p style="font-size:0.82rem; color:var(--text-muted); margin:6px 0 0;">Garner's formula computes <span class="mono">c^dp mod p</span> and <span class="mono">c^dq mod q</span> (~3x faster on 2048-bit keys).</p>
          </div>
        </div>
      </div>

      <div class="ed-card">
        <h3 class="serif" style="margin:0 0 8px;">Implementation Details &amp; Limitations</h3>
        <ul style="margin:0; padding-left:18px; font-size:0.88rem; color:var(--text-muted);">
          <li>Session keys default to <strong>1024-bit</strong> for snappy browser demos; production systems require <strong>2048-bit or 3072-bit</strong> keys (available in RSA Lab).</li>
          <li>Pure Python BigInt arithmetic is used for educational transparency rather than constant-time C/hardware primitives.</li>
          <li>All attack demonstrations operate strictly on deliberately weak, self-generated educational keys.</li>
        </ul>
      </div>
    </section>
  </div>

<script>
let lastFilename = "evidence.txt";

function applyTheme(theme) {
  document.documentElement.setAttribute('data-theme', theme);
  localStorage.setItem('rsa_heist_ref_theme', theme);
  const icon = document.getElementById('themeIcon');
  if (theme === 'dark') {
    icon.innerHTML = '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>';
  } else {
    icon.innerHTML = '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
  }
}
function toggleTheme() {
  const curr = document.documentElement.getAttribute('data-theme') || 'light';
  applyTheme(curr === 'light' ? 'dark' : 'light');
}
applyTheme(localStorage.getItem('rsa_heist_ref_theme') || 'light');

function goPage(name, sectionId) {
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
  document.getElementById('page-' + name).classList.add('active');
  const btn = document.querySelector(`.nav-link[data-page="${name}"]`);
  if (btn) btn.classList.add('active');
  if (sectionId) {
    setTimeout(() => {
      const el = document.getElementById(sectionId);
      if (el) el.scrollIntoView({ behavior: 'smooth' });
    }, 50);
  } else {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
}

fetch('/api/info').then(r => r.json()).then(info => {
  document.getElementById('jFp').textContent = info.journalist_fp;
  document.getElementById('iFp').textContent = info.investigator_fp;
});

/* --- VAULT --- */
function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(',')[1]);
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

async function sealAndOpen() {
  const fileEl = document.getElementById('fileInput');
  let filename = "evidence.txt", isBinaryFile = false, dataB64 = null;
  if (fileEl.files.length > 0) {
    const f = fileEl.files[0]; filename = f.name; isBinaryFile = true;
    dataB64 = await readFileAsBase64(f);
  } else {
    dataB64 = btoa(unescape(encodeURIComponent(document.getElementById('plainText').value)));
  }
  lastFilename = filename;
  const res = await fetch('/api/vault/seal', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data_b64: dataB64, filename: filename, mode: document.getElementById('encMode').value })
  });
  const out = await res.json();
  document.getElementById('vaultJsonBox').value = JSON.stringify(out.bundle, null, 2);
  renderVaultOpenResult(out.open_result, isBinaryFile, filename);
}

function tamperQuick(kind) {
  let bundle;
  try { bundle = JSON.parse(document.getElementById('vaultJsonBox').value); }
  catch (e) { alert("Invalid JSON"); return; }
  if (kind === 'filename') bundle.metadata.filename = "tampered_" + bundle.metadata.filename;
  else if (kind === 'ciphertext') {
    const ct = bundle.ciphertext_b64;
    bundle.ciphertext_b64 = (ct[0] === 'A' ? 'B' : 'A') + ct.slice(1);
  }
  document.getElementById('vaultJsonBox').value = JSON.stringify(bundle, null, 2);
  reverifyEditedVault();
}

async function reverifyEditedVault() {
  let bundle;
  try { bundle = JSON.parse(document.getElementById('vaultJsonBox').value); }
  catch (e) { alert("Invalid JSON: " + e.message); return; }
  const res = await fetch('/api/vault/open', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ bundle: bundle })
  });
  renderVaultOpenResult(await res.json(), false, bundle.metadata ? bundle.metadata.filename : lastFilename);
}

let lastVaultOpenResult = null;
function renderVaultOpenResult(out, isBinaryFile, filename) {
  lastVaultOpenResult = out;
  document.getElementById('vaultResult').style.display = 'block';
  document.getElementById('decStatus').innerHTML = out.ok ? '<span class="status-pill status-ok">VERIFIED &amp; DECRYPTED</span>' : '<span class="status-pill status-err">REJECTED (TAMPERED)</span>';
  document.getElementById('sigStatus').innerHTML = out.ok ? '<span class="status-pill status-ok">VALID SENDER</span>' : '<span class="status-pill status-err">INVALID / TAMPERED</span>';
  document.getElementById('modeOut').textContent = out.mode || 'N/A';
  document.getElementById('crtTime').textContent = out.decrypt_ms !== undefined ? out.decrypt_ms + ' ms' : 'N/A';
  const wrap = document.getElementById('downloadDecWrap'); wrap.innerHTML = '';
  if (out.ok) {
    if (isBinaryFile) document.getElementById('decryptedOut').textContent = 'File verified & decrypted (' + out.size + ' bytes).';
    else {
      try { document.getElementById('decryptedOut').textContent = decodeURIComponent(escape(atob(out.decrypted_b64))); }
      catch (e) { document.getElementById('decryptedOut').textContent = 'Binary payload decrypted (' + out.size + ' bytes).'; }
    }
    const a = document.createElement('a');
    a.href = 'data:application/octet-stream;base64,' + out.decrypted_b64;
    a.download = 'decrypted_' + filename; a.textContent = 'Download Decrypted';
    a.className = 'btn-pill btn-outline'; a.style.textDecoration = 'none';
    wrap.appendChild(a);
  } else {
    document.getElementById('decryptedOut').textContent = 'SECURITY ALERT: ' + out.error;
  }
}

function downloadVaultFile() {
  const blob = new Blob([document.getElementById('vaultJsonBox').value], { type: 'application/json' });
  const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = lastFilename + '.vault'; a.click();
}

function exportForensicReport() {
  let bundle = {};
  try { bundle = JSON.parse(document.getElementById('vaultJsonBox').value || '{}'); } catch (e) {}
  const meta = bundle.metadata || {};
  const out = lastVaultOpenResult || {};
  const verified = !!out.ok;
  const statusText = verified ? 'VERIFIED &amp; AUTHENTIC' : 'REJECTED / TAMPERED';
  const statusColor = verified ? '#166534' : '#991b1b';
  const custody = (bundle.chain_of_custody || []).map(c =>
    `<li><strong>${c.actor || 'System'}</strong> &mdash; ${c.action || ''} <span style="color:#666;">(${c.timestamp_utc || ''})</span></li>`
  ).join('') || '<li>No chain of custody records</li>';
  const html = `<!doctype html><html><head><meta charset="utf-8"><title>Forensic Chain-of-Custody Report</title>
  <style>body{font-family:Georgia,serif;max-width:780px;margin:36px auto;padding:0 24px;color:#111;line-height:1.55;}
  h1{margin-bottom:4px;color:#14452f;} .sub{color:#555;font-size:0.9rem;margin-bottom:24px;}
  .badge{display:inline-block;padding:4px 12px;border-radius:999px;font-weight:700;font-family:sans-serif;font-size:0.82rem;border:1px solid ${statusColor};color:${statusColor};}
  table{width:100%;border-collapse:collapse;margin:18px 0;font-family:sans-serif;font-size:0.9rem;}
  th,td{border:1px solid #d5ddd8;padding:10px 12px;text-align:left;} th{background:#f3f6f4;width:32%;}
  code{font-family:monospace;font-size:0.85rem;word-break:break-all;}
  @media print{.no-print{display:none;}}</style></head><body>
  <div class="no-print" style="text-align:right;margin-bottom:12px;"><button onclick="window.print()" style="padding:8px 16px;cursor:pointer;">Print / Save as PDF</button></div>
  <h1>The RSA Heist &mdash; Forensic Evidence Report</h1>
  <div class="sub">Generated on ${new Date().toISOString()} &bull; Pure-Python Digital Evidence Vault</div>
  <div class="badge">${statusText}</div>
  <table>
    <tr><th>Evidence Filename</th><td>${meta.filename || lastFilename}</td></tr>
    <tr><th>Encryption Mode</th><td><code>${out.mode || meta.mode || 'N/A'}</code></td></tr>
    <tr><th>Original Size</th><td>${meta.original_size_bytes ?? out.size ?? 'N/A'} bytes</td></tr>
    <tr><th>SHA-256 Digest</th><td><code>${meta.original_sha256 || 'N/A'}</code></td></tr>
    <tr><th>Journalist Fingerprint</th><td><code>${meta.journalist_fingerprint || 'N/A'}</code></td></tr>
    <tr><th>Investigator Fingerprint</th><td><code>${meta.investigator_fingerprint || 'N/A'}</code></td></tr>
    <tr><th>CRT Decryption Time</th><td>${out.decrypt_ms !== undefined ? out.decrypt_ms + ' ms' : 'N/A'}</td></tr>
    <tr><th>Verification Details</th><td>${verified ? 'RSA Digital Signature &amp; SHA-256 integrity verified.' : (out.error || 'Verification failed.')}</td></tr>
  </table>
  <h3>Chain of Custody</h3><ul>${custody}</ul></body></html>`;
  const win = window.open('', '_blank');
  if (win) { win.document.open(); win.document.write(html); win.document.close(); }
  else {
    const blob = new Blob([html], { type: 'text/html' });
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'forensic_report_' + (meta.filename || 'evidence') + '.html'; a.click();
  }
}

/* --- RSA LAB: KEYGEN & DIRECT OPS --- */
async function labGenerateKeys() {
  const bits = parseInt(document.getElementById('labKeyBits').value, 10) || 1024;
  document.getElementById('labKeyOut').innerHTML = '<div class="ed-subcard">Generating primes &amp; CRT parameters...</div>';
  const res = await fetch('/api/rsa/keygen', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ key_size: bits })
  });
  const k = await res.json();
  document.getElementById('labKeyOut').innerHTML = `
    <div class="grid-2">
      <div class="ed-subcard"><div class="tag-eyebrow">Public Key (${k.bits}-bit)</div><div class="mono" style="font-size:0.78rem; word-break:break-all;"><strong>FP:</strong> ${k.fingerprint}<br/><strong>e:</strong> ${k.e}<br/><strong>n:</strong> ${k.n_preview}</div></div>
      <div class="ed-subcard"><div class="tag-eyebrow">Private &amp; CRT Key</div><div class="mono" style="font-size:0.78rem; word-break:break-all;"><strong>d:</strong> ${k.d_preview}<br/><strong>dp / dq:</strong> ${k.dp_preview} / ${k.dq_preview}<br/><strong>p, q bits:</strong> ${k.p_bits}, ${k.q_bits}</div></div>
    </div>`;
}
labGenerateKeys();

async function labRunOps() {
  const msg = document.getElementById('labPlainInput').value;
  const res = await fetch('/api/rsa/ops', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg })
  });
  const out = await res.json();
  document.getElementById('labOpsOut').innerHTML = `
    <div class="ed-subcard">
      <div><span class="status-pill status-ok">Standard == CRT Verified</span> &nbsp; <strong>Standard:</strong> ${out.standard_ms} ms &bull; <strong>CRT:</strong> ${out.crt_ms} ms (${out.speedup}x)</div>
      <div class="mono" style="font-size:0.78rem; margin-top:8px; word-break:break-all;"><strong>Ciphertext (Hex):</strong> ${out.cipher_hex_preview}<br/><strong>Recovered:</strong> ${out.recovered}</div>
    </div>`;
}

/* --- BENCHMARKS --- */
async function runBenchmarks() {
  const keySizes = Array.from(document.querySelectorAll('.ks-cb:checked')).map(cb => parseInt(cb.value, 10));
  if (keySizes.length === 0) { alert("Select at least one key size."); return; }
  const div = document.getElementById('benchOut'); div.style.display = 'block';
  div.innerHTML = '<div class="ed-card">Running live cryptographic benchmarks...</div>';
  const res = await fetch('/api/benchmarks', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      key_sizes: keySizes,
      payload_bytes: parseInt(document.getElementById('benchPayload').value, 10) || 4096,
      iterations: parseInt(document.getElementById('benchIters').value, 10) || 3,
      hybrid_key_bits: parseInt(document.getElementById('benchHybridKey').value, 10) || 1024
    })
  });
  const data = await res.json();
  let html = `<div class="ed-card"><h3>1. Standard vs. CRT Decryption (${data.iterations} runs each)</h3>`;
  data.crt_scaling.forEach(row => {
    const maxMs = Math.max(row.standard_ms, row.crt_ms, 0.1);
    html += `<div style="margin-bottom:14px;">
      <div><strong>${row.bits}-bit Key</strong> (${row.modulus_bytes} bytes) — <span class="status-pill status-ok">${row.speedup}x faster with CRT</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${Math.max(12,(row.standard_ms/maxMs)*100)}%">Standard avg: ${row.standard_ms} ms</div></div>
      <div class="bar-track"><div class="bar-fill crt" style="width:${Math.max(12,(row.crt_ms/maxMs)*100)}%">CRT avg: ${row.crt_ms} ms</div></div>
      <div class="mono" style="font-size:0.76rem; color:var(--text-muted); margin-top:4px;">Std runs: [${row.std_runs_ms.join(', ')}] ms | CRT runs: [${row.crt_runs_ms.join(', ')}] ms</div>
    </div>`;
  });
  const h = data.hybrid_vs_chunked;
  const maxTot = Math.max(h.hybrid_total_ms, h.chunked_total_ms, 0.1);
  html += `</div><div class="ed-card"><h3>2. Hybrid vs. Pure Chunked RSA (${h.payload_bytes} bytes, ${h.key_bits}-bit)</h3>
    <div class="bar-track"><div class="bar-fill crt" style="width:${Math.max(12,(h.hybrid_total_ms/maxTot)*100)}%">Hybrid: ${h.hybrid_total_ms} ms (${h.hybrid_blocks} RSA block)</div></div>
    <div class="bar-track"><div class="bar-fill chunked" style="width:${Math.max(12,(h.chunked_total_ms/maxTot)*100)}%">Chunked: ${h.chunked_total_ms} ms (${h.chunked_blocks} RSA blocks)</div></div>
    <table class="c-table"><tr><th>Metric</th><th>Hybrid Mode</th><th>Pure Chunked RSA-OAEP</th></tr>
      <tr><td>RSA-OAEP Operations</td><td>${h.hybrid_blocks} block</td><td>${h.chunked_blocks} blocks (${h.max_chunk_bytes} B/block)</td></tr>
      <tr><td>Encrypt / Decrypt (CRT)</td><td>${h.hybrid_encrypt_ms} ms / ${h.hybrid_decrypt_crt_ms} ms</td><td>${h.chunked_encrypt_ms} ms / ${h.chunked_decrypt_crt_ms} ms</td></tr>
      <tr><td>End-to-End Speedup</td><td colspan="2"><span class="status-pill status-ok">${h.total_speedup}x faster</span></td></tr></table></div>`;
  div.innerHTML = html;
}

/* --- DIGITAL SIGNATURES --- */
async function signStandalone() {
  const msg = document.getElementById('sigMsgInput').value;
  const res = await fetch('/api/signatures/sign', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg })
  });
  const out = await res.json();
  document.getElementById('verifyMsgInput').value = msg;
  document.getElementById('verifySigHex').value = out.signature_hex;
  document.getElementById('sigDigestOut').innerHTML = `<strong>SHA-256 Digest:</strong> <span class="mono">${out.sha256_hex}</span>`;
  verifyStandalone();
}

async function verifyStandalone() {
  const msg = document.getElementById('verifyMsgInput').value;
  const sigHex = document.getElementById('verifySigHex').value.trim();
  const res = await fetch('/api/signatures/verify', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: msg, signature_hex: sigHex })
  });
  const out = await res.json();
  document.getElementById('verifyResultOut').innerHTML = out.valid
    ? '<span class="status-pill status-ok">VALID SIGNATURE — Authentic &amp; Unmodified</span>'
    : '<span class="status-pill status-err">INVALID SIGNATURE — Tampered Message or Signature!</span>';
}

function tamperSigBox() {
  const box = document.getElementById('verifySigHex');
  if (!box.value) return;
  box.value = (box.value[0] === 'a' ? 'b' : 'a') + box.value.slice(1);
  verifyStandalone();
}

/* --- ATTACKS --- */
async function runAttack(kind, targetId) {
  const res = await fetch('/api/attack', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ attack: kind }) });
  const out = await res.json();
  const div = document.getElementById(targetId);
  let html = `<div class="ed-subcard">
    <div style="margin-bottom:8px;"><strong>${out.challenge}</strong> &nbsp; <span class="status-pill ${out.success ? 'status-ok' : 'status-err'}">${out.success ? 'EXPLOIT SUCCEEDED' : 'FAILED'}</span></div>
    <div style="font-size:0.83rem; margin-bottom:10px; color:var(--text-muted);"><strong>Mitigation:</strong> ${out.mitigation}</div>`;
  if (out.trace && out.trace.convergents_tested) {
    html += `<p class="mono" style="font-size:0.8rem;"><strong>CF(e/n) Prefix:</strong> [${out.trace.continued_fraction_prefix.join(', ')} ...]<br/><strong>True d:</strong> ${out.true_d}<br/><strong>Recovered d:</strong> ${out.recovered_d}</p>
      <table class="c-table"><tr><th>Step</th><th>k</th><th>Candidate d</th><th>Status</th></tr>`;
    out.trace.convergents_tested.forEach(r => { html += `<tr><td>${r.step}</td><td class="mono">${r.k}</td><td class="mono">${r.d_cand}</td><td>${r.status}</td></tr>`; });
    html += `</table>`;
  } else html += `<pre class="c-pre mono">${JSON.stringify(out, null, 2)}</pre>`;
  div.innerHTML = html + `</div>`;
}

/* --- AUDITOR --- */
async function auditPreset(preset) {
  const res = await fetch('/api/audit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ preset: preset }) });
  renderAudit(await res.json());
}
async function auditCustom() {
  const eVal = document.getElementById('customE').value.trim(), nVal = document.getElementById('customN').value.trim();
  if (!eVal || !nVal) { alert("Enter both e and n."); return; }
  const res = await fetch('/api/audit', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ custom_e: eVal, custom_n: nVal }) });
  renderAudit(await res.json());
}
function renderAudit(out) {
  const div = document.getElementById('auditOut'); div.style.display = 'block';
  if (out.error) { div.innerHTML = `<div class="ed-card"><span class="status-pill status-err">${out.error}</span></div>`; return; }
  const cls = out.overall_status === 'SECURE' ? 'status-ok' : (out.overall_status === 'WARNING' ? 'status-warn' : 'status-err');
  let html = `<div class="ed-card"><h3>Audit Result (${out.modulus_bits}-bit): <span class="status-pill ${cls}">${out.overall_status}</span></h3>
    <table class="c-table"><tr><th>Check</th><th>Status</th><th>Finding</th></tr>`;
  out.findings.forEach(f => {
    const c = f.status === 'PASS' ? 'status-ok' : (f.status === 'WARNING' ? 'status-warn' : 'status-err');
    html += `<tr><td><strong>${f.check}</strong></td><td><span class="status-pill ${c}">${f.status}</span></td><td>${f.detail}</td></tr>`;
  });
  div.innerHTML = html + `</table></div>`;
}
</script>
</body>
</html>
"""


class VaultHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/info":
            self._send_json({
                "journalist_fp": JOURNALIST_KEYS.public.fingerprint,
                "investigator_fp": INVESTIGATOR_KEYS.public.fingerprint,
            })
        else:
            self.send_error(404, "Not Found")

    def _open_bundle_response(self, bundle: dict) -> dict:
        try:
            res = open_vault_bundle(bundle, INVESTIGATOR_KEYS.private, JOURNALIST_KEYS.public, use_crt=True)
            return {
                "ok": True,
                "mode": res["mode"],
                "decrypt_ms": res["decrypt_ms"],
                "size": len(res["plaintext"]),
                "decrypted_b64": base64.b64encode(res["plaintext"]).decode("ascii"),
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def do_POST(self):
        global LAB_KEYPAIR
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length).decode("utf-8"))

        if self.path == "/api/vault/seal":
            plaintext = base64.b64decode(req["data_b64"])
            bundle = create_vault_bundle(
                plaintext,
                req.get("filename", "evidence.txt"),
                INVESTIGATOR_KEYS.public,
                JOURNALIST_KEYS.private,
                JOURNALIST_KEYS.public,
                mode=req.get("mode", "hybrid"),
            )
            self._send_json({"bundle": bundle, "open_result": self._open_bundle_response(bundle)})

        elif self.path == "/api/vault/open":
            self._send_json(self._open_bundle_response(req["bundle"]))

        elif self.path == "/api/rsa/keygen":
            bits = max(768, min(2048, int(req.get("key_size", 1024))))
            LAB_KEYPAIR = generate_rsa_keypair(bits)
            n_str = str(LAB_KEYPAIR.public.n)
            d_str = str(LAB_KEYPAIR.private.d)
            self._send_json({
                "bits": LAB_KEYPAIR.public.n.bit_length(),
                "fingerprint": LAB_KEYPAIR.public.fingerprint,
                "e": LAB_KEYPAIR.public.e,
                "n_preview": n_str[:32] + "..." + n_str[-16:],
                "d_preview": d_str[:32] + "..." + d_str[-16:],
                "dp_preview": str(LAB_KEYPAIR.private.dp)[:20] + "...",
                "dq_preview": str(LAB_KEYPAIR.private.dq)[:20] + "...",
                "p_bits": LAB_KEYPAIR.private.p.bit_length(),
                "q_bits": LAB_KEYPAIR.private.q.bit_length(),
            })

        elif self.path == "/api/rsa/ops":
            msg = req.get("message", "").encode("utf-8")
            ct = encrypt_data(msg, LAB_KEYPAIR.public)
            t0 = time.perf_counter()
            pt_std = decrypt_data(ct, LAB_KEYPAIR.private, use_crt=False)
            std_ms = round((time.perf_counter() - t0) * 1000, 3)
            t1 = time.perf_counter()
            pt_crt = decrypt_data(ct, LAB_KEYPAIR.private, use_crt=True)
            crt_ms = round((time.perf_counter() - t1) * 1000, 3)
            assert pt_std == pt_crt
            self._send_json({
                "standard_ms": std_ms,
                "crt_ms": crt_ms,
                "speedup": round(std_ms / max(0.001, crt_ms), 2),
                "cipher_hex_preview": ct[:48].hex() + ("..." if len(ct) > 48 else ""),
                "recovered": pt_crt.decode("utf-8", errors="replace"),
            })

        elif self.path == "/api/signatures/sign":
            msg = req.get("message", "").encode("utf-8")
            sig = sign_message(msg, JOURNALIST_KEYS.private)
            self._send_json({
                "sha256_hex": hashlib.sha256(msg).hexdigest(),
                "signature_hex": sig.hex(),
            })

        elif self.path == "/api/signatures/verify":
            msg = req.get("message", "").encode("utf-8")
            try:
                sig_bytes = bytes.fromhex(req.get("signature_hex", ""))
                valid = verify_signature(msg, sig_bytes, JOURNALIST_KEYS.public)
            except ValueError:
                valid = False
            self._send_json({"valid": valid})

        elif self.path == "/api/benchmarks":
            key_sizes = [int(k) for k in req.get("key_sizes", [768, 1024, 2048]) if 768 <= int(k) <= 2048]
            if not key_sizes:
                key_sizes = [1024]
            iterations = max(1, min(10, int(req.get("iterations", 3))))
            payload_bytes = max(64, min(65536, int(req.get("payload_bytes", 4096))))
            hybrid_key_bits = max(768, min(2048, int(req.get("hybrid_key_bits", 1024))))

            crt_scaling = []
            for bits in key_sizes:
                kp = generate_rsa_keypair(bits)
                ct = encrypt_data(b"Benchmark Evidence Block", kp.public)
                std_runs, crt_runs = [], []
                for _ in range(iterations):
                    t0 = time.perf_counter()
                    pt1 = decrypt_data(ct, kp.private, use_crt=False)
                    std_runs.append(round((time.perf_counter() - t0) * 1000, 3))

                    t1 = time.perf_counter()
                    pt2 = decrypt_data(ct, kp.private, use_crt=True)
                    crt_runs.append(round((time.perf_counter() - t1) * 1000, 3))
                    assert pt1 == pt2

                std_avg = round(sum(std_runs) / iterations, 3)
                crt_avg = round(sum(crt_runs) / iterations, 3)
                crt_scaling.append({
                    "bits": bits,
                    "modulus_bytes": kp.public.byte_length,
                    "std_runs_ms": std_runs,
                    "crt_runs_ms": crt_runs,
                    "standard_ms": std_avg,
                    "crt_ms": crt_avg,
                    "speedup": round(std_avg / max(0.001, crt_avg), 2),
                })

            kp_h = generate_rsa_keypair(hybrid_key_bits)
            sample = os.urandom(payload_bytes)
            max_chunk = kp_h.public.byte_length - 2 * hashlib.sha256().digest_size - 2
            chunked_blocks = max(1, math.ceil(payload_bytes / max_chunk))

            t0 = time.perf_counter()
            b_hyb = create_vault_bundle(sample, "bench.bin", kp_h.public, kp_h.private, kp_h.public, mode="hybrid")
            hyb_enc = round((time.perf_counter() - t0) * 1000, 2)
            t1 = time.perf_counter()
            open_vault_bundle(b_hyb, kp_h.private, kp_h.public, use_crt=True)
            hyb_dec = round((time.perf_counter() - t1) * 1000, 2)

            t2 = time.perf_counter()
            b_chk = create_vault_bundle(sample, "bench.bin", kp_h.public, kp_h.private, kp_h.public, mode="chunked_rsa")
            chk_enc = round((time.perf_counter() - t2) * 1000, 2)
            t3 = time.perf_counter()
            open_vault_bundle(b_chk, kp_h.private, kp_h.public, use_crt=True)
            chk_dec = round((time.perf_counter() - t3) * 1000, 2)

            hyb_tot = round(hyb_enc + hyb_dec, 2)
            chk_tot = round(chk_enc + chk_dec, 2)
            self._send_json({
                "iterations": iterations,
                "crt_scaling": crt_scaling,
                "hybrid_vs_chunked": {
                    "payload_bytes": payload_bytes,
                    "key_bits": hybrid_key_bits,
                    "max_chunk_bytes": max_chunk,
                    "hybrid_blocks": 1,
                    "chunked_blocks": chunked_blocks,
                    "hybrid_encrypt_ms": hyb_enc,
                    "hybrid_decrypt_crt_ms": hyb_dec,
                    "hybrid_total_ms": hyb_tot,
                    "chunked_encrypt_ms": chk_enc,
                    "chunked_decrypt_crt_ms": chk_dec,
                    "chunked_total_ms": chk_tot,
                    "total_speedup": round(chk_tot / max(0.01, hyb_tot), 1),
                },
            })

        elif self.path == "/api/attack":
            kind = req.get("attack")
            if kind == "common_modulus":
                d = setup_common_modulus_example(b"Confidential Leak #1", key_bits=512)
                rec, trace = common_modulus_attack_with_trace(d["n"], d["e1"], d["e2"], d["c1"], d["c2"])
                self._send_json({
                    "challenge": "Challenge 1 — Common Modulus Attack",
                    "original_message": d["original_message"].decode(),
                    "recovered_message": rec.decode(),
                    "trace": trace,
                    "mitigation": "Never share a modulus n across users; generate independent (p, q) per keypair and use OAEP padding.",
                    "success": rec == d["original_message"],
                })
            elif kind == "small_exponent":
                d = setup_small_exponent_example(b"TopSecret", key_bits=1024, e=3)
                rec = small_exponent_attack(d["c"], d["e"])
                self._send_json({
                    "challenge": "Challenge 2A — Small Public Exponent (M^3 < n)",
                    "e": d["e"],
                    "n_bits": d["n"].bit_length(),
                    "original_message": d["original_message"].decode(),
                    "recovered_message": rec.decode(),
                    "mitigation": "Use randomized OAEP padding so M_padded^e >> n, and use e = 65537.",
                    "success": rec == d["original_message"],
                })
            elif kind == "hastad":
                d = setup_hastad_broadcast_example(key_bits=512, e=3)
                rec, trace = hastad_broadcast_attack_with_trace(d["moduli"], d["ciphertexts"], d["e"])
                self._send_json({
                    "challenge": "Challenge 2B — Hastad Broadcast Attack (CRT + e=3)",
                    "m_cubed_exceeds_single_n": d["m_cubed_exceeds_n1"],
                    "original_message": d["original_message"].decode(),
                    "recovered_message": rec.decode(),
                    "trace": trace,
                    "mitigation": "Apply randomized OAEP padding per recipient so ciphertexts do not share the same underlying M^3.",
                    "success": rec == d["original_message"],
                })
            elif kind == "wiener":
                d = setup_wiener_example(key_bits=512)
                res, trace = wiener_attack_with_trace(d["e"], d["n"])
                self._send_json({
                    "challenge": "Challenge 3 — Wiener's Attack (Small Private Exponent d)",
                    "true_d": str(d["true_d"]),
                    "recovered_d": str(res[0]) if res else None,
                    "trace": trace,
                    "mitigation": "Choose e = 65537 first so d is large, and use CRT for fast decryption instead of shrinking d.",
                    "success": res is not None and res[0] == d["true_d"],
                })
            elif kind == "fermat":
                d = setup_fermat_example(key_bits=512, max_offset=4096)
                factors, trace = fermat_factorization_attack_with_trace(d["n"])
                self._send_json({
                    "challenge": "Challenge 4 — Fermat Factorization Attack (Close Primes)",
                    "n_bits": d["n"].bit_length(),
                    "delta_pq": d["delta_pq"],
                    "steps": trace.get("steps"),
                    "trace": trace,
                    "mitigation": "Generate p and q independently so |p - q| > 2 * n^(1/4).",
                    "success": factors is not None and set(factors) == {d["true_p"], d["true_q"]},
                })
            else:
                self._send_json({"error": "Unknown attack"}, status=400)

        elif self.path == "/api/audit":
            if "custom_e" in req and "custom_n" in req:
                try:
                    res = audit_rsa_key(int(req["custom_e"]), int(req["custom_n"]))
                except ValueError:
                    res = {"error": "Invalid integer format for e or n."}
                self._send_json(res)
                return

            preset = req.get("preset")
            if preset == "strong_2048":
                kp = generate_rsa_keypair(2048)
                res = audit_rsa_key(kp.public.e, kp.public.n, kp.private.d, kp.private.p, kp.private.q)
            elif preset == "wiener_weak":
                w = setup_wiener_example(512)
                res = audit_rsa_key(w["e"], w["n"], w["true_d"], w["true_p"], w["true_q"])
            elif preset == "fermat_weak":
                p = generate_prime(512)
                q = p + 2
                while not is_probable_prime(q):
                    q += 2
                res = audit_rsa_key(65537, p * q, p=p, q=q)
            elif preset == "small_e":
                d = setup_small_exponent_example(b"Hi", key_bits=1024, e=3)
                res = audit_rsa_key(d["e"], d["n"])
            else:
                res = {"error": "Unknown preset"}
            self._send_json(res)
        else:
            self.send_error(404, "Not Found")


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 8000))
    host = "0.0.0.0" if "PORT" in os.environ else "127.0.0.1"
    server = HTTPServer((host, port), VaultHandler)
    print(f"Server running at http://{host}:{port} (Press Ctrl+C to stop)")
    server.serve_forever()
