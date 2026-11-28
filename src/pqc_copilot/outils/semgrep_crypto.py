"""Outil déterministe : détection d'usages cryptographiques dans le code source.

Scanner maison « dans l'esprit de semgrep / sonar-cryptography » : analyse AST
du code Python et motifs textuels pour les configurations et scripts. Choix
documenté (reproductibilité, testabilité, zéro dépendance lourde) ; le backend
semgrep réel est prévu comme prolongement.

Conçu pour être extensible à d'autres langages : les règles sont paramétrées
(ici, le jeu de règles Python ; Java/Go en prolongement).
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

from ..modeles import CryptoFinding

_OUTIL = "semgrep_crypto"


# --- Règles AST : nom qualifié d'appel -> (type, primitive) -----------------
_APPELS = {
    "bcrypt.hashpw": ("algorithm", "bcrypt"),
    "hashlib.md5": ("algorithm", "MD5"),
    "hashlib.sha256": ("algorithm", "SHA-256"),
    "hashlib.sha1": ("algorithm", "SHA-1"),
    "hashes.Hash": ("algorithm", "SHA-256"),
    "os.urandom": ("related-crypto-material", "CSPRNG"),
    "secrets.token_urlsafe": ("related-crypto-material", "CSPRNG"),
    "secrets.token_bytes": ("related-crypto-material", "CSPRNG"),
    "secrets.token_hex": ("related-crypto-material", "CSPRNG"),
    "base64.b64encode": ("algorithm", "base64 (obfuscation)"),
    "PBKDF2HMAC": ("algorithm", "PBKDF2-HMAC-SHA256"),
    "AESGCM": ("algorithm", "AES-256-GCM"),
    "padding.OAEP": ("algorithm", "RSA-OAEP"),
    "padding.PKCS1v15": ("algorithm", "RSA PKCS#1 v1.5"),
    "ssl.create_default_context": ("protocol", "TLS"),
}

# Chiffrement par bloc : Cipher(algorithms.X(...), modes.Y(...)) analysé ensemble.
_ALGOS_BLOC = {
    "algorithms.AES": "AES", "algorithms.TripleDES": "3DES",
    "algorithms.ARC4": "RC4", "algorithms.DES": "DES",
}
_MODES_BLOC = {
    "modes.CBC": "CBC", "modes.ECB": "ECB", "modes.GCM": "GCM",
    "modes.CTR": "CTR", "modes.CFB": "CFB", "modes.OFB": "OFB",
}


def _qual(node: ast.AST) -> str:
    """Reconstruit un nom pointé (ex. hashlib.sha256) depuis un nœud AST."""
    if isinstance(node, ast.Attribute):
        prefixe = _qual(node.value)
        return f"{prefixe}.{node.attr}" if prefixe else node.attr
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Call):
        return _qual(node.func)
    return ""


def _kwarg(call: ast.Call, nom: str):
    for kw in call.keywords:
        if kw.arg == nom:
            return kw.value
    return None


def _str_de(node) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


class _Visiteur(ast.NodeVisitor):
    def __init__(self, fichier: str):
        self.fichier = fichier
        self.findings: list[CryptoFinding] = []

    def _ajoute(self, type_: str, primitive: str, ligne: int, **details):
        self.findings.append(CryptoFinding(
            type=type_, primitive=primitive,
            emplacement=f"{self.fichier}:{ligne}", outil=_OUTIL, details=details,
        ))

    def visit_Call(self, node: ast.Call):
        nom = _qual(node.func)

        # règles simples
        if nom in _APPELS:
            type_, primitive = _APPELS[nom]
            self._ajoute(type_, primitive, node.lineno, appel=nom)

        # Cipher(algorithms.X(...), modes.Y(...)) -> X-Y (ex. AES-CBC, 3DES-CBC)
        if nom == "Cipher" or nom.endswith(".Cipher"):
            algo = _ALGOS_BLOC.get(_qual(node.args[0])) if len(node.args) >= 1 else None
            mode = _MODES_BLOC.get(_qual(node.args[1])) if len(node.args) >= 2 else None
            if algo:
                self._ajoute("algorithm", f"{algo}-{mode}" if mode else algo,
                             node.lineno, appel="Cipher")

        # hmac.new(key, msg, digestmod=hashlib.shaXXX) -> HMAC-SHAxxx
        if nom == "hmac.new":
            dm = _kwarg(node, "digestmod")
            if dm is None and len(node.args) >= 3:
                dm = node.args[2]
            h = _qual(dm) if dm is not None else ""
            algo = {"hashlib.sha256": "HMAC-SHA256", "hashlib.sha1": "HMAC-SHA1",
                    "hashlib.sha512": "HMAC-SHA512"}.get(h, "HMAC")
            self._ajoute("algorithm", algo, node.lineno, appel=nom)

        # jwt.encode(..., algorithm="HS256"/"RS256")
        if nom == "jwt.encode":
            alg = _str_de(_kwarg(node, "algorithm"))
            primitive = {"HS256": "HMAC-SHA256", "RS256": "RSA-2048",
                         "ES256": "ECDSA P-256"}.get(alg, f"JWT {alg}")
            self._ajoute("algorithm", primitive, node.lineno, jwt_alg=alg)

        # jwt.decode(..., algorithms=[...none...] / verify_signature False)
        if nom == "jwt.decode":
            algs = _kwarg(node, "algorithms")
            noms = []
            if isinstance(algs, (ast.List, ast.Tuple)):
                noms = [_str_de(e) for e in algs.elts]
            opts = _kwarg(node, "options")
            verif_off = False
            if isinstance(opts, ast.Dict):
                for k, v in zip(opts.keys, opts.values):
                    if _str_de(k) == "verify_signature" and isinstance(v, ast.Constant) and v.value is False:
                        verif_off = True
            if "none" in noms or verif_off:
                self._ajoute("algorithm", "JWT alg=none", node.lineno,
                             algorithms=noms, verify_signature_off=verif_off)

        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign):
        # clé symétrique codée en dur : NOM(_KEY|_SECRET) = bytes.fromhex("...")
        cibles = [t.id for t in node.targets if isinstance(t, ast.Name)]
        if any(re.search(r"(KEY|SECRET|PASSWORD)", c, re.I) for c in cibles):
            v = node.value
            if isinstance(v, ast.Call) and _qual(v.func) in ("bytes.fromhex", "bytes"):
                self._ajoute("related-crypto-material", "clé symétrique en dur",
                             node.lineno, variable=cibles[0] if cibles else "")
            elif isinstance(v, ast.Constant) and isinstance(v.value, (bytes,)):
                self._ajoute("related-crypto-material", "clé symétrique en dur",
                             node.lineno, variable=cibles[0] if cibles else "")
        self.generic_visit(node)


def _scan_python(path: Path) -> list[CryptoFinding]:
    try:
        arbre = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError, OSError):
        return []
    v = _Visiteur(str(path))
    v.visit(arbre)
    # marqueur textuel : format de signature PAdES
    findings = list(v.findings)
    for i, ligne in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if "PAdES" in ligne:
            findings.append(CryptoFinding(
                type="protocol", primitive="PAdES",
                emplacement=f"{path}:{i}", outil=_OUTIL, details={},
            ))
            break
    return findings


# --- Règles textuelles pour configs / scripts / dépendances -----------------
_MOTIFS_TEXTE = [
    (re.compile(r"\bRC4\b", re.I), "algorithm", "RC4"),
    (re.compile(r"--cipher-algo\s+AES256", re.I), "algorithm", "AES-256"),
    (re.compile(r"\bgpg\b.*--encrypt", re.I), "protocol", "OpenPGP"),
    (re.compile(r"HMAC_SECRET", re.I), "related-crypto-material", "secret HMAC"),
]
_DEPENDANCES = {
    "cryptography": "cryptography (AES/RSA)",
    "pyjwt": "pyjwt (HMAC/RSA)",
    "bcrypt": "bcrypt",
}


def _scan_texte(path: Path) -> list[CryptoFinding]:
    findings: list[CryptoFinding] = []
    try:
        lignes = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return []
    est_requirements = path.name == "requirements.txt"
    for i, ligne in enumerate(lignes, 1):
        if est_requirements:
            nom = re.split(r"[<>=!~ ]", ligne.strip(), maxsplit=1)[0].lower()
            if nom in _DEPENDANCES:
                findings.append(CryptoFinding(
                    type="algorithm", primitive=_DEPENDANCES[nom],
                    emplacement=f"{path}:{i}", outil=_OUTIL,
                    details={"dependance": nom},
                ))
            continue
        for motif, type_, primitive in _MOTIFS_TEXTE:
            if motif.search(ligne):
                findings.append(CryptoFinding(
                    type=type_, primitive=primitive,
                    emplacement=f"{path}:{i}", outil=_OUTIL, details={},
                ))
    return findings


_EXT_TEXTE = {".conf", ".sh", ".txt", ".env", ".ini", ".cfg"}


def semgrep_crypto(chemin: str | Path) -> list[CryptoFinding]:
    """Inventorie les usages cryptographiques du code et des configurations."""
    chemin = Path(chemin)
    fichiers = [chemin] if chemin.is_file() else sorted(
        p for p in chemin.rglob("*") if p.is_file()
    )
    findings: list[CryptoFinding] = []
    for f in fichiers:
        if f.suffix == ".py":
            findings += _scan_python(f)
        elif f.suffix in _EXT_TEXTE or f.name.startswith(".env"):
            findings += _scan_texte(f)

    # Dédoublonnage : une occurrence par (fichier, type, primitive).
    vus: set = set()
    uniques: list[CryptoFinding] = []
    for f in findings:
        cle = (f.emplacement.rsplit(":", 1)[0], f.type, f.primitive)
        if cle in vus:
            continue
        vus.add(cle)
        uniques.append(f)
    return uniques
