# The RSA Heist — Digital Evidence Vault

![Python](https://img.shields.io/badge/Python-3.8%2B-14452f?style=flat-square)
![Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(Stdlib%20Only)-2d6a4f?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-14%2F14%20Passing-1b4332?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-40916c?style=flat-square)

A zero-dependency, pure-Python implementation of a forensic **Digital Evidence Vault** built from scratch using RSA cryptography, paired with an interactive 6-page **Modern Editorial Tech / Cyber-Emerald** web interface, **CRT decryption acceleration**, **Glass-Box RSA Attack Challenges**, a **Key Security Auditor**, a **CLI tool**, and **GitHub Actions CI**.

---

## Team Members

| Team Member | Student ID |
| :--- | :--- |
| **Tasneem Saleh** | `2400770` |
| **Khaled Mohamed** | `2400757` |
| **Rawan Ibrahim** | `2400778` |
| **Sayed Mohamed** | `2400826` |
| **Omar AbdelAziz Abdelfatah** | `2400734` |

---

## System Architecture

```mermaid
flowchart LR
    J["Journalist (Evidence + Private Key d_jour)"] --> S1["ChaCha20 (RFC 8439) + HMAC-SHA256"]
    J --> S2["RSA-OAEP (SHA-256 + MGF1) Session Key Wrap"]
    S1 --> B["Canonical .vault Bundle + Metadata"]
    S2 --> B
    B --> SIG["Full-Bundle RSA Digital Signature"]
    SIG --> V["Tamper-Evident .vault Transmission"]
    V --> I["Investigator Verification & CRT Decryption (Garner's Formula)"]
```

---

## Screenshots

> Run `python app.py`, open `http://127.0.0.1:8000`, and save your screenshots in `docs/screenshots/` using the filenames below.

| Light Mode (Modern Editorial Tech) | Dark Mode (Cyber-Emerald) |
| :---: | :---: |
| ![Light Mode Home](docs/screenshots/light-home.png) | ![Dark Mode Home](docs/screenshots/dark-home.png) |

---

## Features & Modules

### 1. Core Cryptography (`rsa_vault.py`)
* **From-Scratch RSA Primitives:** 40-round Miller-Rabin primality testing, iterative Extended Euclidean Algorithm (`extended_gcd`, `mod_inverse`), `integer_nth_root`, and RSA keypair generation (`p, q, n, phi, e, d`).
* **RSAES-OAEP Padding:** Implemented from scratch with `SHA-256` and `MGF1`.
* **Hybrid Encryption & `.vault` Forensic Bundle:** Pure-Python **ChaCha20 (RFC 8439) + HMAC-SHA256** for fast bulk payload encryption, wrapped with RSA-OAEP session key transport, Chain-of-Custody metadata, and full-bundle Digital Signatures (plus Pure Chunked RSA-OAEP mode for comparison).
* **CRT Decryption Acceleration (Bonus):** Garner's formula (`dp, dq, q_inv`) achieving ~3x–3.5x speedup over standard modular exponentiation.
* **RSA Key Security Auditor:** Evaluates modulus length, public exponent safety, Wiener's bound ($d < \frac{1}{3} n^{1/4}$), and Fermat prime proximity ($|p - q|$).

### 2. Glass-Box RSA Attack Challenges (`rsa_attacks.py`)
1. **Common Modulus Attack:** Recovers plaintext using Bézout coefficients via `extended_gcd` when two keys share $n$ with coprime $(e_1, e_2)$.
2. **Small Public Exponent ($e = 3$) & Håstad's Broadcast Attack:** Recovers unpadded messages when $M^3 < n$ via exact integer cube root, and combines 3 recipient ciphertexts via **CRT** when $M^3 > n_i$.
3. **Wiener's Attack:** Factors $n$ and recovers small private exponent $d$ via Continued Fractions expansion and a full Convergents trace table.
4. **Fermat Factorization Attack:** Factors $n$ when $|p - q|$ is dangerously small using $n = a^2 - b^2$.

### 3. Interactive 6-Page Web Frontend (`app.py`)
* **Home:** Hero overview, quick navigation, Attack Challenges intro, and session key fingerprints (Light Editorial & Dark Cyber-Emerald themes).
* **Digital Evidence Vault:** Text/file sealing into `.vault` bundles, Hybrid vs. Chunked RSA modes, live JSON tamper testing, decryption verification, and printable **Forensic Chain-of-Custody Report** export.
* **RSA Lab:** Interactive Key Generator (`768 / 1024 / 2048`-bit), Direct RSA-OAEP Encrypt & Standard vs. CRT Decrypt, User-Configured Benchmarks, and Key Security Auditor.
* **Digital Signatures:** Standalone message signing (`SHA-256` + RSA) and signature verification with clear valid/tampered feedback.
* **Attack Lab:** Interactive demonstrations with step-by-step mathematical traces and mitigations for all 4 challenges.
* **About / Documentation:** Workflow, cryptographic concepts, and implementation limitations.

---

## Repository Structure

```text
rsa-heist-evidence-vault/
├── .github/
│   └── workflows/
│       └── ci.yml              # GitHub Actions CI (syntax check + 14 unit tests)
├── docs/
│   └── screenshots/            # Place light-home.png & dark-home.png here
├── app.py                      # 6-page interactive web UI & HTTP API server
├── cli.py                      # Command-line interface (keygen, seal, open, attack, audit)
├── rsa_vault.py                # From-scratch RSA, OAEP, ChaCha20-HMAC, .vault, CRT, Auditor
├── rsa_attacks.py              # Common Modulus, Small e, Håstad Broadcast, Wiener, Fermat
├── test_rsa_heist.py           # 14 automated unit tests (unittest)
├── Report_and_Proposal.md      # Project Proposal & Technical Report
├── README.md                   # Project documentation & architecture diagram
├── LICENSE                     # MIT License
└── .gitignore                  # Python, IDE, and OS ignore rules
```

---

## Quick Start

**Requirements:** Python 3.8+ (zero `pip install` needed).

### Windows (`python` or `py`)
```powershell
# 1. Run all 14 automated unit tests
python test_rsa_heist.py

# 2. Launch the interactive web UI
python app.py
```

### macOS / Linux (`python3`)
```bash
python3 test_rsa_heist.py
python3 app.py
```

Then open **`http://127.0.0.1:8000`** in your browser.

### CLI Examples
```powershell
python cli.py keygen --bits 1024 --out keys.json
python cli.py seal --text "Top Secret Log" --out evidence.vault
python cli.py open --in evidence.vault --keys evidence.vault.demo_keys.json
python cli.py attack --type fermat
python cli.py audit --preset strong_2048
```
