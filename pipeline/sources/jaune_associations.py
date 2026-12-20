"""Source : « jaune budgétaire » — Effort financier de l'État en faveur des
associations (annexe au PLF).

Publié chaque année par les ministères économiques et financiers sur
data.gouv.fr (un dataset par PLF). Contient les VERSEMENTS de l'État par
bénéficiaire, avec le code du programme budgétaire — ce qui alimente
directement la classification COFOG.

Millésimes câblés (MILLESIMES ci-dessous, tous chargés : un exercice chacun) :
- PLF 2025 (versements de l'exercice 2023), dataset data.gouv
  `67884ef83b74bb8c78133b6d`, ressource CSV validée sur fichier réel
  (188 304 lignes, point-virgule, UTF-8 BOM, 2026-07) ;
- PLF 2027 (versements de l'exercice 2025), publié le 09/12/2026 par la DJEPVA
  sur data.education.gouv.fr (moissonné sur data.gouv `6b1a23c3a7ba8d23468b6f28`,
  Licence Ouverte 2.0), validé sur fichier réel (132 894 lignes, 2026-12-20).
  En-têtes renommés : « Nomenclature juridique » (ex-« Catégorie juridique »),
  « Numéro Interne de Classement (NIC) » (ex-« NIC »), « Convention » sans année,
  retours à la ligne dans certains en-têtes (absorbés par common._norm_key).
- PLF 2026 (exercice 2024) : aucun jeu de données publié trouvé (2026-12-20).
ROTATION ANNUELLE : ajouter le millésime suivant à MILLESIMES quand il paraît
(rechercher « effort financier associations » sur data.gouv.fr).

Pièges constatés sur le fichier réel : espaces insécables dans les champs
texte, SIREN non numériques (« NR\nCHORUS » multi-lignes), colonnes datées
(« Objet 2023 », « Convention 2022 ») dont le nom change à chaque millésime.
"""
from __future__ import annotations

from . import common
from ..normalize import dept_from_insee, make_record, to_float

# (url de la ressource CSV, page du jeu, libellé de source, exercice couvert)
MILLESIMES = [
    ("https://www.data.gouv.fr/fr/datasets/r/9527d4a9-6e81-4109-913e-830f8d5b5c86",
     "https://www.data.gouv.fr/fr/datasets/67884ef83b74bb8c78133b6d/",
     "Jaune budgétaire associations — PLF 2025 (data.gouv.fr)", 2023),
    ("https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/"
     "effort-financier-etat-en-faveur-des-associations/exports/csv?use_labels=true",
     "https://www.data.gouv.fr/fr/datasets/6b1a23c3a7ba8d23468b6f28/",
     "Jaune budgétaire associations — PLF 2027 (data.gouv.fr)", 2025),
]


def _pick_prefixe(row: dict, prefixe: str) -> str:
    """Valeur de la première colonne dont le nom commence par `prefixe`
    (les colonnes du jaune sont suffixées de l'année : « Objet 2023 »…)."""
    for k, v in row.items():
        if k and common._norm_key(k).startswith(common._norm_key(prefixe)) and v:
            return v
    return ""


def _type_depuis_cj(cj: str) -> str:
    """La catégorie juridique INSEE est fournie : 92xx = association,
    5xxx = société. Le jaune vise les associations mais contient des
    exceptions — on suit la catégorie plutôt que l'intitulé de l'annexe."""
    cj = (cj or "").strip()
    if cj.startswith("5"):
        return "entreprise"
    return "association"


def fetch() -> list[dict]:
    records: list[dict] = []
    for url, page, nom_source, annee in MILLESIMES:
        n = len(records)
        records.extend(_fetch_millesime(url, page, nom_source, annee))
        if len(records) == n:
            raise RuntimeError(f"Jaune budgétaire : 0 enregistrement extrait pour {nom_source} (millésime à re-pointer ?).")
    return records


def _fetch_millesime(url: str, page: str, nom_source: str, annee: int) -> list[dict]:
    text = common.http_get(url).text
    records: list[dict] = []
    for row in common.read_csv(text):
        nom = common.pick(row, "Dénomination", "denomination")
        if not nom:
            continue
        siren = "".join(c for c in common.pick(row, "SIREN") if c.isdigit())
        rec = make_record(
            nom=nom,
            type_=_type_depuis_cj(common.pick(row, "Catégorie juridique", "Nomenclature juridique")),
            annee=annee,
            montant=to_float(common.pick(row, "Montant")),
            objet=_pick_prefixe(row, "Objet"),
            financeur_type="etat",
            financeur_nom="État (jaune budgétaire)",
            programme=common.pick(row, "Programme"),
            siren=siren if len(siren) == 9 else "",
            commune=common.pick(row, "COG : libellé", "cog libelle"),
            departement=dept_from_insee(cog := common.pick(row, "COG : code")),
            # COG 99xxx = bénéficiaire établi à l'étranger (pays non identifié
            # sans table des codes pays INSEE) : "ZZ" le marque hors France.
            pays="ZZ" if cog.strip().startswith("99") else "FR",
            source=nom_source,
            source_url=page,
            # NIC : distingue deux établissements d'un même SIREN recevant un
            # versement identique (cause du doublon d'id au premier run réel).
            ref=common.pick(row, "NIC", "Numéro Interne de Classement (NIC)"),
        )
        rec["source_kind"] = "jaune_associations"
        records.append(rec)
    return records
