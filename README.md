<div align="center">

# The RSA Heist — Digital Evidence Vault

**Zero-dependency, pure-Python forensic evidence vault & interactive RSA cryptanalysis lab.**

[[https://github.com/tasneemsaleh23/rsa-heist-evidence-vault/actions/workflows/ci.yml/badge.svg]](https://github.com/tasneemsaleh23/rsa-heist-evidence-vault/actions/workflows/ci.yml)
[https://img.shields.io/badge/Python-3.8%2B-14452f?style=for-the-badge&logo=python&logoColor=white]
[https://img.shields.io/badge/Dependencies-Stdlib%20Only-1b4332?style=for-the-badge]
[https://img.shields.io/badge/Tests-14%2F14%20Passing-2d6a4f?style=for-the-badge]
[https://img.shields.io/badge/License-MIT-40916c?style=for-the-badge]

[Interface Preview](#interface-preview) · [Architecture](#system-architecture) · [Attack Lab](#attack-lab-4-challenges) · [Benchmarks](#verified-benchmarks) · [Quick Start](#quick-start) · [Team](#team)

</div>

---

## Overview

**The RSA Heist** models an end-to-end cybercrime evidence handoff between an investigative journalist and a forensic investigator. Every cryptographic primitive—40-round Miller-Rabin primality testing, Extended GCD, RSA-OAEP (`SHA-256` + `MGF1`), ChaCha20 (RFC 8439), HMAC-SHA256, CRT decryption acceleration, and full-bundle digital signatures—is implemented **from scratch in pure Python** with zero third-party packages.

### What Makes It Stand Out
* **Tamper-Evident `.vault` Bundles:** Signs the canonical JSON of metadata, filename, timestamp, SHA-256 digest, and ciphertext—even renaming a file triggers immediate rejection.
* **Hybrid vs. Pure RSA Benchmarking:** Compares **ChaCha20-HMAC + RSA-OAEP** against **Chunked RSA-OAEP** with user-configurable payload sizes and iterations.
* **CRT Acceleration (Garner's Formula):** Precomputes $d_p, d_q, q_{\text{inv}}$ for **~3x–3.5x faster** decryption.
* **Glass-Box Attack Lab:** Four live cryptanalysis demonstrations showing exact Bézout coefficients, CRT broadcasts, Continued Fractions convergents, and Fermat steps.
* **Key Security Auditor:** Flags weak modulus sizes, small $e$, Wiener-bound violations, and close primes $\vert{}p - q\vert{}$.

---

## Interface Preview

> Capture two screenshots from `http://127.0.0.1:8000` and drop them into `docs/screenshots/`.

| Light Mode — Modern Editorial Tech | Dark Mode — Cyber-Emerald |
| :---: | :---: |
| [docs/screenshots/light-home.png] | [docs/screenshots/dark-home.png] |

---

## System Architecture

```mermaid
flowchart LR
    J["Journalist (Evidence + d_jour)"] --> S1["ChaCha20 (RFC 8439) + HMAC-SHA256"]
    J --> S2["RSA-OAEP (SHA-256 + MGF1) Key Wrap"]
    S1 --> B["Canonical .vault Bundle + Metadata"]
    S2 --> B
    B --> SIG["Full-Bundle RSA Digital Signature"]
    SIG --> V["Tamper-Evident .vault Transmission"]
    V --> I["Investigator Verify & CRT Decrypt"]
```

---

## Web App Pages & Tools

| Page / Tool | Capabilities |
| :--- | :--- |
| **Home** | Editorial hero, quick navigation, Attack Challenges overview, and session key fingerprints |
| **Digital Evidence Vault** | Text/file `.vault` sealing, Hybrid vs. Chunked mode, live JSON tamper simulator, and printable **Forensic Report** |
| **RSA Lab** | Custom KeyGen (`768 / 1024 / 2048`-bit), Direct RSA-OAEP Encrypt & Standard vs. CRT Decrypt, Live Benchmarks, and Key Auditor |
| **Digital Signatures** | Standalone `SHA-256` + RSA signing and verification with clear valid/tampered status |
| **Attack Lab** | Interactive mathematical traces and mitigations for all 4 RSA attack challenges |
| **CLI (`cli.py`)** | Terminal commands for `keygen`, `seal`, `open`, `attack`, and `audit` |

---

## Attack Lab (4 Challenges)

| # | Attack | Root Vulnerability | Glass-Box Output |
| :---: | :--- | :--- | :--- |
| **1** | **Common Modulus** | Shared $n$ across users with coprime $(e_1, e_2)$ | Exact Bézout identity $a \cdot e_1 + b \cdot e_2 = 1$ |
| **2A** | **Small Public Exponent** | $e = 3$ with no padding ($M^3 < n$) | Exact integer cube root recovery |
| **2B** | **Håstad's Broadcast** | Same unpadded $M$ sent to 3 recipients ($e = 3$) | CRT combination across $(n_1, n_2, n_3)$ + cube root |
| **3** | **Wiener's Attack** | Small private exponent $d < \frac{1}{3} n^{1/4}$ | Continued fraction expansion & convergents table |
| **4** | **Fermat Factorization** | Close primes where $\Vert{}p - q\Vert{}$ is small | Step-by-step $a^2 - n = b^2$ factorization |

---

## Verified Benchmarks

| Benchmark | Standard / Baseline | Optimized | Speedup |
| :--- | :--- | :--- | :---: |
| **CRT Decryption (768-bit)** | `1.533 ms` | `0.501 ms` (CRT) | **3.06x** |
| **CRT Decryption (1024-bit)** | `3.509 ms` | `1.208 ms` (CRT) | **2.91x** |
| **CRT Decryption (2048-bit)** | `23.546 ms` | `6.825 ms` (CRT) | **3.45x** |
| **4 KB Payload (1024-bit)** | `93.13 ms` (Chunked RSA) | `11.46 ms` (Hybrid ChaCha20) | **8.1x** |

---

## Quick Start

**Requirements:** Python `3.8+` (zero `pip install` needed).

### Windows (`python` or `py`)
```powershell
python test_rsa_heist.py
python app.py
```

### macOS / Linux (`python3`)
```bash
python3 test_rsa_heist.py
python3 app.py
```

Open **`http://127.0.0.1:8000`** in your browser.

<details>
<summary><strong>CLI Usage & Repository Structure</strong></summary>

```powershell
python cli.py keygen --bits 1024 --out keys.json
python cli.py seal --text "Top Secret Log" --out evidence.vault
python cli.py open --in evidence.vault --keys evidence.vault.demo_keys.json
python cli.py attack --type fermat
python cli.py audit --preset strong_2048
```

```text
rsa-heist-evidence-vault/
├── .github/workflows/ci.yml    # GitHub Actions CI (syntax check + 14 unit tests)
├── docs/screenshots/           # light-home.png & dark-home.png
├── app.py                      # 6-page web UI & HTTP server
├── cli.py                      # Command-line interface
├── rsa_vault.py                # RSA, OAEP, ChaCha20-HMAC, .vault, CRT, Auditor
├── rsa_attacks.py              # Common Modulus, Small e, Hastad, Wiener, Fermat
├── test_rsa_heist.py           # 14 automated unit tests
├── Report_and_Proposal.md      # Proposal & Technical Report
├── README.md                   # Documentation
├── LICENSE                     # MIT License
└── .gitignore                  # Ignore rules
```

</details>

---

## Team

| Team Member | Student ID |
| :--- | :--- |
| **Tasneem Saleh** | `2400770` |
| **Khaled Mohamed** | `2400757` |
| **Rawan Ibrahim** | `2400778` |
| **Sayed Mohamed** | `2400826` |
| **Omar AbdelAziz Abdelfatah** | `2400734` |
