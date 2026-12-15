"""Varianta 08: unde își ține programul datele (separat de Varianta 07.x).

Toate datele lui 08 stau în foldere „Varianta08”, ca încercările din 08 să nu schimbe momentele, stelele,
cadrele sau cheia salvate de 07.x (care folosesc „Varianta07”). Din 07 se poate doar CITI, opțional
(`legacy_store_path_07`), la cererea utilizatorului; nimic din acest program nu scrie acolo.
"""
import os

VARIANT_DIR = "Varianta08"
LEGACY_VARIANT_DIR = "Varianta07"        # doar citire (preluarea opțională a momentelor salvate în 07.x)


def _base(env: str) -> str:
    return os.environ.get(env) or os.path.expanduser("~")


def roaming_dir(*parts: str) -> str:
    """%APPDATA%\\OrganizareMedia\\Varianta08\\... (setări, momente, stele, profilul de gusturi)."""
    return os.path.join(_base("APPDATA"), "OrganizareMedia", VARIANT_DIR, *parts)


def local_dir(*parts: str) -> str:
    """%LOCALAPPDATA%\\OrganizareMedia\\Varianta08\\... (cache: cadre, planuri)."""
    return os.path.join(_base("LOCALAPPDATA"), "OrganizareMedia", VARIANT_DIR, *parts)


def legacy_store_path_07() -> str:
    """program_momente.json al Variantei 07.x. Se deschide DOAR pentru citire."""
    return os.path.join(_base("APPDATA"), "OrganizareMedia", LEGACY_VARIANT_DIR, "program_momente.json")
