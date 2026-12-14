"""
cli.py — The RSA Heist: Command-Line Interface (Zero External Dependencies)
========================================================================
Provides terminal access to key generation, .vault sealing/opening,
digital signatures, RSA attack demonstrations, and key security auditing.
"""

import argparse
import json
import sys

from rsa_attacks import (
    common_modulus_attack_with_trace,
    fermat_factorization_attack_with_trace,
    hastad_broadcast_attack_with_trace,
    setup_common_modulus_example,
    setup_fermat_example,
    setup_hastad_broadcast_example,
    setup_small_exponent_example,
    setup_wiener_example,
    small_exponent_attack,
    wiener_attack_with_trace,
)
from rsa_vault import (
    RSAPrivateKey,
    RSAPublicKey,
    audit_rsa_key,
    create_vault_bundle,
    generate_prime,
    generate_rsa_keypair,
    is_probable_prime,
    open_vault_bundle,
    sign_message,
    verify_signature,
)


def _save_keypair_json(path: str, kp) -> None:
    data = {
        "public": {"e": kp.public.e, "n": str(kp.public.n), "fingerprint": kp.public.fingerprint},
        "private": {
            "d": str(kp.private.d),
            "p": str(kp.private.p),
            "q": str(kp.private.q),
            "dp": str(kp.private.dp),
            "dq": str(kp.private.dq),
            "q_inv": str(kp.private.q_inv),
        },
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def _load_keypair_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    pub = RSAPublicKey(e=int(data["public"]["e"]), n=int(data["public"]["n"]))
    priv_d = data["private"]
    priv = RSAPrivateKey(
        n=pub.n,
        d=int(priv_d["d"]),
        p=int(priv_d["p"]),
        q=int(priv_d["q"]),
        dp=int(priv_d["dp"]),
        dq=int(priv_d["dq"]),
        q_inv=int(priv_d["q_inv"]),
    )
    return pub, priv


def cmd_keygen(args):
    kp = generate_rsa_keypair(args.bits)
    if args.out:
        _save_keypair_json(args.out, kp)
        print(f"Generated {args.bits}-bit keypair -> {args.out} (fp: {kp.public.fingerprint})")
    else:
        print(json.dumps({
            "bits": kp.public.n.bit_length(),
            "fingerprint": kp.public.fingerprint,
            "e": kp.public.e,
            "n": str(kp.public.n),
        }, indent=2))


def cmd_seal(args):
    if args.input:
        with open(args.input, "rb") as f:
            payload = f.read()
        filename = args.input.split("/")[-1].split("\\")[-1]
    elif args.text is not None:
        payload = args.text.encode("utf-8")
        filename = "message.txt"
    else:
        raise SystemExit("Error: provide --in <file> or --text <string>.")

    jour = generate_rsa_keypair(args.bits)
    inv = generate_rsa_keypair(args.bits)
    if args.journalist_key:
        jour_pub, jour_priv = _load_keypair_json(args.journalist_key)
    else:
        jour_pub, jour_priv = jour.public, jour.private
    if args.investigator_key:
        inv_pub, inv_priv = _load_keypair_json(args.investigator_key)
    else:
        inv_pub, inv_priv = inv.public, inv.private

    bundle = create_vault_bundle(
        payload,
        filename,
        inv_pub,
        jour_priv,
        jour_pub,
        mode=args.mode,
    )
    out_path = args.out or (filename + ".vault")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(bundle, f, indent=2)
    print(f"Sealed {len(payload)} bytes ({args.mode}) -> {out_path}")
    print(f"Journalist FP: {jour_pub.fingerprint} | Investigator FP: {inv_pub.fingerprint}")
    if not args.investigator_key:
        # Also save ephemeral demo keys next to vault so user can open it
        demo_keys_path = out_path + ".demo_keys.json"
        with open(demo_keys_path, "w", encoding="utf-8") as f:
            json.dump({
                "journalist_public": {"e": jour_pub.e, "n": str(jour_pub.n)},
                "investigator_private": {
                    "n": str(inv_priv.n), "d": str(inv_priv.d),
                    "p": str(inv_priv.p), "q": str(inv_priv.q),
                    "dp": str(inv_priv.dp), "dq": str(inv_priv.dq), "q_inv": str(inv_priv.q_inv),
                },
            }, f, indent=2)
        print(f"Saved ephemeral demo keys -> {demo_keys_path}")


def cmd_open(args):
    with open(args.input, "r", encoding="utf-8") as f:
        bundle = json.load(f)

    if args.keys:
        with open(args.keys, "r", encoding="utf-8") as f:
            kd = json.load(f)
        jp = kd["journalist_public"]
        ip = kd["investigator_private"]
        jour_pub = RSAPublicKey(e=int(jp["e"]), n=int(jp["n"]))
        inv_priv = RSAPrivateKey(
            n=int(ip["n"]), d=int(ip["d"]),
            p=int(ip["p"]), q=int(ip["q"]),
            dp=int(ip["dp"]), dq=int(ip["dq"]), q_inv=int(ip["q_inv"]),
        )
    elif args.journalist_key and args.investigator_key:
        jour_pub, _ = _load_keypair_json(args.journalist_key)
        _, inv_priv = _load_keypair_json(args.investigator_key)
    else:
        raise SystemExit("Error: provide --keys <demo_keys.json> or both --journalist-key and --investigator-key.")

    res = open_vault_bundle(bundle, inv_priv, jour_pub, use_crt=not args.no_crt)
    if args.out:
        with open(args.out, "wb") as f:
            f.write(res["plaintext"])
        print(f"Verified & decrypted ({res['mode']}, {res['decrypt_ms']} ms) -> {args.out}")
    else:
        print(f"Verified & decrypted ({res['mode']}, {res['decrypt_ms']} ms):")
        print(res["plaintext"].decode("utf-8", errors="replace"))


def cmd_attack(args):
    t = args.type
    if t == "common_modulus":
        d = setup_common_modulus_example(b"Confidential Leak #1", key_bits=512)
        rec, trace = common_modulus_attack_with_trace(d["n"], d["e1"], d["e2"], d["c1"], d["c2"])
        print(json.dumps({"attack": t, "recovered": rec.decode(), "trace": trace}, indent=2))
    elif t == "small_exponent":
        d = setup_small_exponent_example(b"TopSecret", key_bits=1024, e=3)
        rec = small_exponent_attack(d["c"], d["e"])
        print(json.dumps({"attack": t, "e": d["e"], "recovered": rec.decode()}, indent=2))
    elif t == "hastad":
        d = setup_hastad_broadcast_example(key_bits=512, e=3)
        rec, trace = hastad_broadcast_attack_with_trace(d["moduli"], d["ciphertexts"], d["e"])
        print(json.dumps({"attack": t, "recovered": rec.decode(), "trace": trace}, indent=2))
    elif t == "wiener":
        d = setup_wiener_example(key_bits=512)
        res, trace = wiener_attack_with_trace(d["e"], d["n"])
        print(json.dumps({"attack": t, "true_d": str(d["true_d"]), "recovered_d": str(res[0]) if res else None, "steps": len(trace["convergents_tested"])}, indent=2))
    elif t == "fermat":
        d = setup_fermat_example(key_bits=512)
        (p_rec, q_rec), trace = fermat_factorization_attack_with_trace(d["n"])
        print(json.dumps({"attack": t, "success": {p_rec, q_rec} == {d["true_p"], d["true_q"]}, "trace": trace}, indent=2))


def cmd_audit(args):
    p = args.preset
    if p == "strong_2048":
        kp = generate_rsa_keypair(2048)
        res = audit_rsa_key(kp.public.e, kp.public.n, kp.private.d, kp.private.p, kp.private.q)
    elif p == "wiener_weak":
        w = setup_wiener_example(512)
        res = audit_rsa_key(w["e"], w["n"], w["true_d"], w["true_p"], w["true_q"])
    elif p == "fermat_weak":
        pr = generate_prime(512)
        q = pr + 2
        while not is_probable_prime(q):
            q += 2
        res = audit_rsa_key(65537, pr * q, p=pr, q=q)
    else:
        d = setup_small_exponent_example(b"Hi", key_bits=1024, e=3)
        res = audit_rsa_key(d["e"], d["n"])
    print(json.dumps(res, indent=2))


def main():
    parser = argparse.ArgumentParser(prog="cli.py", description="The RSA Heist — CLI Evidence Vault & Attack Lab")
    sub = parser.add_subparsers(dest="command", required=True)

    p_kg = sub.add_parser("keygen", help="Generate an RSA keypair")
    p_kg.add_argument("--bits", type=int, default=1024)
    p_kg.add_argument("--out", help="Optional JSON output file")
    p_kg.set_defaults(func=cmd_keygen)

    p_seal = sub.add_parser("seal", help="Seal evidence into a .vault bundle")
    p_seal.add_argument("--in", dest="input", help="Input file path")
    p_seal.add_argument("--text", help="Inline text evidence")
    p_seal.add_argument("--out", help="Output .vault file path")
    p_seal.add_argument("--mode", choices=["hybrid", "chunked_rsa"], default="hybrid")
    p_seal.add_argument("--bits", type=int, default=1024)
    p_seal.add_argument("--journalist-key", help="Journalist key JSON")
    p_seal.add_argument("--investigator-key", help="Investigator key JSON")
    p_seal.set_defaults(func=cmd_seal)

    p_open = sub.add_parser("open", help="Verify and decrypt a .vault bundle")
    p_open.add_argument("--in", dest="input", required=True, help=".vault bundle file")
    p_open.add_argument("--out", help="Output decrypted file path")
    p_open.add_argument("--keys", help="Demo keys JSON generated by seal")
    p_open.add_argument("--journalist-key", help="Journalist key JSON")
    p_open.add_argument("--investigator-key", help="Investigator key JSON")
    p_open.add_argument("--no-crt", action="store_true", help="Disable CRT acceleration")
    p_open.set_defaults(func=cmd_open)

    p_atk = sub.add_parser("attack", help="Run an educational RSA attack")
    p_atk.add_argument("--type", choices=["common_modulus", "small_exponent", "hastad", "wiener", "fermat"], required=True)
    p_atk.set_defaults(func=cmd_attack)

    p_aud = sub.add_parser("audit", help="Audit an RSA key configuration")
    p_aud.add_argument("--preset", choices=["strong_2048", "wiener_weak", "fermat_weak", "small_e"], default="strong_2048")
    p_aud.set_defaults(func=cmd_audit)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
