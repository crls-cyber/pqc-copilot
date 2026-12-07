"""Mesures comparatives du démonstrateur TLS post-quantique (`bench_pqc`).

Outil déterministe de l'agent Démonstrateur. Il ne fait aucune cryptographie
lui-même : il pilote OpenSSL 3.5 dans le conteneur `pqc-demo` (via `mesurer.sh`),
puis parse et analyse les mesures. Trois familles :

- **tailles** (déterministes, en DER) : signatures, clés publiques, certificats,
  clés d'échange KEM et **chiffrés d'encapsulation** — ML-DSA-65 et
  SLH-DSA-SHA2-192f/192s face à X25519 / ECDSA / RSA ;
- **temps par opération** (µs/op) : keygen, signature, vérification des schémas
  post-quantiques de signature (SLH-DSA signe bien plus lentement que ML-DSA) ;
- **temps de handshake** (avec variance) : débit de handshake TLS 1.3 (`s_time`),
  et la **latence** qui s'en déduit.

La logique de parsing et d'analyse est pure et testée ; seule la collecte
(`collecter`) lance le conteneur.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


def parser_mesures(texte: str) -> dict[str, object]:
    """Transforme les lignes « cle=valeur » de mesurer.sh en dictionnaire plat.

    Les valeurs purement numériques sont converties en int ou float.
    """
    plat: dict[str, object] = {}
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#") or "=" not in ligne:
            continue
        cle, val = ligne.split("=", 1)
        cle, val = cle.strip(), val.strip()
        if val.isdigit():
            plat[cle] = int(val)
        else:
            try:
                plat[cle] = float(val)
            except ValueError:
                plat[cle] = val
    return plat


def _sous_dict(plat: dict, prefixe: str) -> dict:
    """Extrait {dernier_segment: valeur} pour toutes les clés d'un préfixe."""
    n = len(prefixe)
    return {k[n:]: v for k, v in plat.items() if k.startswith(prefixe)}


def _ops(plat: dict) -> dict:
    """Regroupe les lignes temps.op_us.<alg>.<op> en {alg: {op: µs}}."""
    out: dict[str, dict] = {}
    for k, v in plat.items():
        if k.startswith("temps.op_us."):
            alg, op = k[len("temps.op_us."):].rsplit(".", 1)
            out.setdefault(alg, {})[op] = v
    return out


def _ratio(num, den) -> float | None:
    if isinstance(num, (int, float)) and isinstance(den, (int, float)) and den:
        return round(num / den, 1)
    return None


def analyser(plat: dict) -> dict:
    """Structure les mesures et calcule les surcoûts du post-quantique."""
    tailles = {
        "signature": _sous_dict(plat, "taille.signature."),
        "pubkey_signature": _sous_dict(plat, "taille.pubkey_sig."),
        "certificat": _sous_dict(plat, "taille.cert."),
        "kem_pubkey": _sous_dict(plat, "taille.kem_pubkey."),
        "kem_chiffre": _sous_dict(plat, "taille.kem_chiffre."),
    }
    handshake = _sous_dict(plat, "temps.handshake_cps.")
    ops = _ops(plat)
    chaine = _sous_dict(plat, "taille.chaine.")

    sig, cert, kem = tailles["signature"], tailles["certificat"], tailles["kem_pubkey"]
    chiffre = tailles["kem_chiffre"]

    def _op_ratio(alg_num, alg_den, op):
        return _ratio(ops.get(alg_num, {}).get(op), ops.get(alg_den, {}).get(op))

    surcouts = {
        "signature_mldsa65_vs_ecdsa_p256": _ratio(sig.get("ML-DSA-65"), sig.get("ECDSA-P256")),
        "certificat_mldsa65_vs_ecdsa_p256": _ratio(cert.get("ML-DSA-65"), cert.get("ECDSA-P256")),
        "kem_mlkem768_vs_x25519": _ratio(kem.get("ML-KEM-768"), kem.get("X25519")),
        # X25519 n'est pas un KEM : ce que le pair renvoie est sa cle publique
        # ephemere. Le chiffre ML-KEM se compare donc a cette cle publique,
        # c'est le meme role dans l'echange.
        "kem_chiffre_mlkem768_vs_x25519": _ratio(chiffre.get("ML-KEM-768"), kem.get("X25519")),
        # SLH-DSA (hash-based) vs ML-DSA (reseau euclidien) : taille et temps de signature
        "signature_slhdsa192f_vs_mldsa65": _ratio(sig.get("SLH-DSA-192f"), sig.get("ML-DSA-65")),
        "signature_slhdsa192s_vs_mldsa65": _ratio(sig.get("SLH-DSA-192s"), sig.get("ML-DSA-65")),
        "sign_temps_slhdsa192f_vs_mldsa65": _op_ratio("SLH-DSA-192f", "ML-DSA-65", "sign"),
        "sign_temps_slhdsa192s_vs_mldsa65": _op_ratio("SLH-DSA-192s", "ML-DSA-65", "sign"),
        # Chaine ML-DSA 3 niveaux (feuille + intermediaire envoyes) vs cert auto-signe unique
        "handshake_chaine_vs_cert_unique": _ratio(chaine.get("handshake_certs"), cert.get("ML-DSA-65")),
    }
    # Coût en temps du tout-post-quantique : débit relatif au classique (en %).
    base = handshake.get("ECDSA-P256_X25519")
    pqc = handshake.get("ML-DSA-65_X25519MLKEM768")
    if isinstance(base, (int, float)) and isinstance(pqc, (int, float)) and base:
        surcouts["handshake_debit_tout_pqc_vs_classique_pct"] = round(100 * (pqc - base) / base, 1)

    # Latence moyenne par poignee de main. Grandeur DERIVEE, non mesuree :
    # s_time enchaine les connexions l'une apres l'autre, donc l'inverse du
    # debit donne le temps moyen d'une poignee de main. Publiee a part pour
    # qu'on ne la confonde jamais avec une mesure directe.
    latence = {
        cle: round(1000.0 / v, 3)
        for cle, v in handshake.items()
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v
    }

    resultat = {
        "tailles_octets": tailles,
        "temps_op_us": ops,
        "chaine_octets": chaine,
        "handshake_cps": handshake,
        "handshake_latence_ms": latence,
        "surcouts": surcouts,
    }
    if "env.openssl" in plat:
        resultat["environnement"] = {"openssl": plat["env.openssl"]}
    return resultat


def collecter(image: str = "pqc-demo", pki: str = "demonstrateur/pki",
              script: str = "demonstrateur/mesurer.sh", duree: int = 2) -> str:
    """Lance mesurer.sh dans le conteneur et renvoie sa sortie brute."""
    pki_abs = str(Path(pki).resolve())
    script_abs = str(Path(script).resolve())
    cmd = [
        "docker", "run", "--rm", "-e", f"DUREE={duree}",
        "-v", f"{pki_abs}:/demo/pki",
        "-v", f"{script_abs}:/demo/mesurer.sh:ro",
        "-w", "/demo/pki", image, "sh", "/demo/mesurer.sh",
    ]
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def bench_pqc(image: str = "pqc-demo", pki: str = "demonstrateur/pki",
              script: str = "demonstrateur/mesurer.sh", duree: int = 2,
              sortie: str = "results/metrics.json") -> dict:
    """Collecte, analyse et écrit les métriques du démonstrateur."""
    brut = collecter(image=image, pki=pki, script=script, duree=duree)
    metrics = analyser(parser_mesures(brut))
    chemin = Path(sortie)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    import sys

    m = bench_pqc(duree=int(sys.argv[1]) if len(sys.argv) > 1 else 2)
    print("=== Tailles (octets, DER) ===")
    for fam, d in m["tailles_octets"].items():
        print(f"  {fam}: {d}")
    print("=== Temps par operation (us/op) ===")
    for alg, d in m["temps_op_us"].items():
        print(f"  {alg}: {d}")
    print("=== Handshakes/seconde ===")
    for k, v in m["handshake_cps"].items():
        print(f"  {k}: {v}")
    print("=== Latence par poignee de main (ms, derivee du debit) ===")
    for k, v in m["handshake_latence_ms"].items():
        print(f"  {k}: {v}")
    print("=== Surcouts post-quantique ===")
    for k, v in m["surcouts"].items():
        print(f"  {k}: {v}")
