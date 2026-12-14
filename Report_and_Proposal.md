# THE RSA HEIST — Proposal & Technical Report

## Part 1: Project Proposal

* **Project Title:** THE RSA HEIST — Glass-Box Digital Evidence Vault
* **Team Members:** Tasneem Saleh (`2400770`), Khaled Mohamed (`2400757`), Rawan Ibrahim (`2400778`), Sayed Mohamed (`2400826`), Omar AbdelAziz Abdelfatah (`2400734`)
* **Problem Statement & Scenario:**
  An investigative journalist holds sensitive digital evidence regarding a cybercrime and must transmit it to an investigator. Plain transmission exposes the evidence to eavesdropping, undetected modification, and sender impersonation. Our system solves confidentiality, integrity, and sender authentication using RSA implemented from scratch.
* **Planned System Design:**
  * **Confidentiality (Hybrid + Pure RSA):** Evidence is packaged into a **`.vault` forensic bundle**. In **Hybrid Mode**, a 256-bit session key is encrypted with the **Investigator's public key** via RSA-OAEP (`SHA-256` + `MGF1`), while the payload is encrypted with pure-Python **ChaCha20 (RFC 8439) + HMAC-SHA256**. Pure **Chunked RSA-OAEP** is also supported for direct benchmarking.
  * **Authentication & Integrity:** The Journalist signs the canonical JSON of the **entire** `.vault` bundle (metadata, filename, timestamp, SHA-256 hash, and ciphertext) using their **private key** `(d_jour, n_jour)`, preventing even metadata-level tampering.
* **RSA Features Implemented:**
  * From-scratch prime generation (Miller-Rabin), Extended GCD, KeyGen, OAEP, Digital Signatures, `.vault` Chain-of-Custody packaging, and an **RSA Key Security Auditor**.
  * **BONUS 1:** Chinese Remainder Theorem (CRT) decryption acceleration using Garner's formula, benchmarked across 768-, 1024-, and 2048-bit keys.
  * **BONUS 2:** 4-tab **Glass-Box Interactive Web Frontend** (`app.py`) supporting text/file upload, live `.vault` JSON tamper editing, live benchmark charts, step-by-step attack traces, and key auditing.
* **Attack Challenges Investigated:**
  1. Common Modulus Attack (Extended GCD Bézout trace)
  2. Small Public Exponent Attack (`e = 3`, single ciphertext) **& Håstad's Broadcast Attack** (using CRT across 3 recipients)
  3. Wiener's Attack (Continued Fractions + Convergents trace)
* **Language, Tools & Environment:**
  Python 3.11+ (Standard Library only: `secrets`, `hashlib`, `hmac`, `math`, `unittest`, `http.server`), ensuring zero external dependency conflicts.

---

## Part 2: System Architecture & Mathematical Implementation

### 1. Key Generation
1. Generate two distinct large primes $p$ and $q$ using 40-round Miller-Rabin primality testing.
2. Compute $n = p \cdot q$ and $\phi(n) = (p - 1)(q - 1)$.
3. Choose public exponent $e = 65537$ such that $\gcd(e, \phi(n)) = 1$.
4. Compute private exponent $d \equiv e^{-1} \pmod{\phi(n)}$ via the iterative Extended Euclidean Algorithm.

### 2. Hybrid Encryption (`.vault` Bundle) vs. Pure Chunked RSA-OAEP
Raw ("textbook") RSA is deterministic, malleable, and slow for bulk files. We implement **RSAES-OAEP** (SHA-256 + MGF1) for key transport and pair it with **ChaCha20 + HMAC-SHA256** (Encrypt-then-MAC) inside a tamper-evident `.vault` bundle.

In our live 4 KB payload benchmark (1024-bit RSA):
* **Hybrid Mode:** `5.68 ms` encrypt + `5.78 ms` CRT decrypt (`11.46 ms` total).
* **Pure Chunked RSA-OAEP:** `5.61 ms` encrypt + `87.52 ms` CRT decrypt (`93.13 ms` total).
* **Result:** Hybrid mode is **8.1x faster end-to-end**, demonstrating why production vaults combine RSA-OAEP with symmetric authenticated encryption.

### 3. CRT Decryption Acceleration (BONUS)
Precomputing $d_p = d \bmod (p - 1)$, $d_q = d \bmod (q - 1)$, and $q_{\text{inv}} = q^{-1} \bmod p$ enables Garner's formula:
* $m_1 = c^{d_p} \bmod p$, $m_2 = c^{d_q} \bmod q$
* $h = (q_{\text{inv}} \cdot (m_1 - m_2)) \bmod p$
* $m = m_2 + h \cdot q$

Measured CRT speedup across key sizes:
* **768-bit:** `1.533 ms` (Standard) vs `0.501 ms` (CRT) — **3.06x faster**
* **1024-bit:** `3.509 ms` (Standard) vs `1.208 ms` (CRT) — **2.91x faster**
* **2048-bit:** `23.546 ms` (Standard) vs `6.825 ms` (CRT) — **3.45x faster**

### 4. Digital Signatures & `.vault` Integrity
The journalist signs the canonical JSON of `(metadata, encrypted_session_key, nonce, ciphertext)` with SHA-256 + deterministic ASN.1 padding. Any modification to the ciphertext, HMAC, or even the `filename` in metadata immediately triggers `SIGNATURE_INVALID`.

---

## Part 3: Attack Challenges Analysis

### Challenge 1 — Common Modulus Attack
* **Vulnerability:** Sharing the same modulus $n$ across two users with coprime public exponents $e_1, e_2$ and encrypting the same unpadded message $M$.
* **Attacker's Available Information:** $n, e_1, e_2, C_1, C_2$.
* **Mathematical Idea:** Since $\gcd(e_1, e_2) = 1$, Extended GCD yields integers $a, b$ where $a \cdot e_1 + b \cdot e_2 = 1$. The attacker computes $M \equiv C_1^a \cdot C_2^b \pmod n$ (inverting $C_i \bmod n$ when an exponent is negative).
* **Example Result:** In `rsa_attacks.py` (`e1 = 17`, `e2 = 65537`, 512-bit $n$), `common_modulus_attack_with_trace` recovered `b"Journalist Leak #1"` and logged the exact Bézout identity.
* **Mitigation:** Never share a modulus $n$ between users; generate independent primes $(p, q)$ per keypair and use randomized padding (OAEP).

### Challenge 2 — Small Public Exponent & Håstad's Broadcast Attack
* **Vulnerability:** Using a small public exponent ($e = 3$) with **no padding**:
  * **Single-message case ($M^3 < n$):** Modular reduction never wraps around ($C = M^3$), so exact integer cube root (`integer_nth_root`) recovers $M$.
  * **Broadcast case ($M^3 > n_i$, Håstad's Attack):** Even when $M^3$ exceeds each individual modulus, sending the same unpadded $M$ to 3 recipients $(n_1, n_2, n_3)$ with $e = 3$ lets the attacker combine $(C_1, C_2, C_3)$ via the **Chinese Remainder Theorem (CRT)** to obtain $C_{\text{combined}} \equiv M^3 \pmod{n_1 n_2 n_3}$. Since $M^3 < n_1 n_2 n_3$, taking the exact integer cube root recovers $M$.
* **Attacker's Available Information:** $(n, e, C)$ for single-message, or $(n_1, n_2, n_3, C_1, C_2, C_3, e=3)$ for broadcast.
* **Example Result:** Both `small_exponent_attack` and `hastad_broadcast_attack_with_trace` recovered the exact plaintexts (`m_cubed_exceeds_n1 = True` verified for Håstad).
* **Mitigation:** Always apply randomized padding (**OAEP**) so $M_{\text{padded}}$ differs per recipient and $M^e \gg n$, and use $e = 65537$.

### Challenge 3 — Wiener's Attack
* **Vulnerability:** Choosing an unusually small private exponent $d$ satisfying $d < \frac{1}{3} n^{1/4}$ (with $q < p < 2q$) to speed up decryption.
* **Attacker's Available Information:** Public key $(e, n)$ only.
* **Mathematical Idea:** From $e \cdot d - k \cdot \phi(n) = 1$, dividing by $d \cdot \phi(n)$ gives $\left\vert{}\frac{e}{\phi(n)} - \frac{k}{d}\right\vert{} = \frac{1}{d \cdot \phi(n)}$. Since $\phi(n) \approx n$, $\frac{k}{d}$ appears as a convergent in the **continued fraction expansion** of $\frac{e}{n}$. Testing each convergent $(k, d')$ recovers $\phi(n) = \frac{e \cdot d' - 1}{k}$ and factors $n$ by solving $x^2 - (n - \phi(n) + 1)x + n = 0$.
* **Example Result:** In `rsa_attacks.py` (512-bit $n$), `wiener_attack_with_trace` logged every convergent tested and recovered the exact $d, p, q$.
* **Mitigation:** Choose $e = 65537$ first and compute $d = e^{-1} \bmod \phi(n)$ (yielding $d \approx n$). Use **CRT** for fast decryption instead of shrinking $d$.

---

## Part 4: Testing Evidence, Key Security Auditor & Limitations

* **Test Coverage (`test_rsa_heist.py`):** All 14 unit tests pass (`OK` in `0.96s`), covering key math, CRT equivalence, OAEP tampering, ChaCha20, `.vault` metadata & ciphertext tampering, hybrid vs. chunked benchmarks, all 4 attacks (including Håstad), and the Key Security Auditor.
* **Key Security Auditor:** Automatically flags modulus sizes $< 2048$ bits, small $e \le 3$, Wiener-bound violations, and Fermat prime proximity ($|p - q| < 2 n^{1/4}$).
* **Limitations & Responsible Use:** Default interactive demo keys are 1024-bit for responsiveness (2048-bit+ recommended in production). All attacks are demonstrated strictly on deliberately weak educational keys.
