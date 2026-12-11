#!/usr/bin/env python3
"""Apply the scoped, evidence-backed three-paper curation transaction.

Run from any directory. The default is a read-only preflight; --apply appends
only missing target rows and rolls every touched CSV back on write failure.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path

try:
    from .curated_schema import (PAPERS_COLUMNS, PAPER_TAXONOMY_COLUMNS,
        AUTHOR_INSTITUTION_MAPPING_COLUMNS, VENUE_ALIAS_COLUMNS)
    from .paper_exclusions import normalized_title_year_key
except ImportError:
    from curated_schema import (PAPERS_COLUMNS, PAPER_TAXONOMY_COLUMNS,
        AUTHOR_INSTITUTION_MAPPING_COLUMNS, VENUE_ALIAS_COLUMNS)
    from paper_exclusions import normalized_title_year_key

ROOT = Path(__file__).resolve().parents[1]
CURATED = ROOT / "data/curated"
STAMP = "2026-12-10T00:00:00Z"
SOURCES = {
    "P1": ["https://onlinelibrary.wiley.com/doi/10.1155/int/8530953",
           "https://www.gipsa-lab.grenoble-inp.fr/team/kai-wang/"],
    "P2": ["https://ieeexplore.ieee.org/document/10219617/",
           "https://arxiv.org/abs/2212.13466",
           "https://www.proceedings.com/content/070/070326webtoc.pdf"],
    "P3": ["https://arxiv.org/abs/2611.06046",
           "https://neurips.cc/Downloads/2026",
           "https://huggingface.co/spaces/DeepfakeGenome/DFG_Page",
           "https://huggingface.co/DeepfakeGenome/DeepfakeGenome_Codebase",
           "https://huggingface.co/datasets/DeepfakeGenome/DeepfakeGenome"],
}

PAPERS = [
    dict(key="P1", title="Building a Universal Detector of AI-Generated Images Without Training on Them",
         year="2025", authors="Ji Li; Kai Wang", venue="International Journal of Intelligent Systems",
         venue_id="venue:international-journal-of-intelligent-systems", venue_acronym="IJIS",
         venue_type="journal", venue_track="", doi="10.1155/int/8530953", arxiv_id="",
         openalex_url="", paper_url="https://doi.org/10.1155/int/8530953",
         publication_type="journal", tasks="detection", image_scopes="fully_generated",
         research_types="method", publication_status="published",
         details={"publisher":"Wiley", "published_online":"2025-09-30", "volume":"2025",
                  "issue":"1", "article_number":"8530953", "pages":"23", "open_access":True,
                  "special_issue":"Active Defense and Forensics Against Deepfake",
                  "orcid":{"Ji Li":"0009-0005-6211-5182", "Kai Wang":"0000-0003-0053-3352"},
                  "related_formal_version":{"title":"Detecting Computer-Generated Images by Using Only Real Images",
                      "venue":"ICMV 2024", "proceedings_year":2025, "doi":"10.1117/12.3055092",
                      "hal":"https://hal.science/hal-04751823"},
                  "official_code":"unverified", "journal_preprint":"unverified",
                  "held_mapping":"CNRS is a confirmed organization, but its registry location is Paris; this paper affiliation is Grenoble, so the paper-specific map relationship needs review."},
         abstract="Supervised real-versus-generated image detector trained with real images and color-transfer/elastic-transformation proxy fakes; adapts CLIP features with a margin-based Donut loss."),
    dict(key="P2", title="General GAN-generated Image Detection by Data Augmentation in Fingerprint Domain",
         year="2023", authors="Huaming Wang; Jianwei Fei; Yunshu Dai; Lingyun Leng; Zhihua Xia",
         venue="IEEE International Conference on Multimedia and Expo",
         venue_id="venue:ieee-international-conference-on-multimedia-and-expo",
         venue_acronym="ICME", venue_type="conference", venue_track="main",
         doi="10.1109/ICME55011.2023.00207", arxiv_id="2212.13466",
         openalex_url="https://openalex.org/W4386172494",
         paper_url="https://ieeexplore.ieee.org/document/10219617/",
         publication_type="conference", tasks="detection", image_scopes="fully_generated",
         research_types="method", publication_status="published",
         details={"publisher":"IEEE", "pages":"1187-1192", "ieee_document_id":"10219617",
                  "preprint_date":"2022-12-27", "conference_dates":"2023-07-10/2023-07-14",
                  "xplore_added":"2023-08-25", "conference_location":"Brisbane, Australia",
                  "official_code":"unverified"},
         abstract="GAN image detector using autoencoder fingerprint extraction, content suppression, fingerprint perturbation and mixup; evaluated on cross-GAN binary detection."),
    dict(key="P3", title="DeepfakeGenome: Toward Next-Generation Deepfake Attribution",
         year="2026", authors="Shunli Wang; Xinyu Zhou; Yandan Zhao; Wenbin Liang; Taiping Yao; Ke-Yue Zhang; Zhiyuan Yan; Shouhong Ding; Lizhuang Ma",
         venue="Advances in Neural Information Processing Systems", venue_id="venue:neurips",
         venue_acronym="NeurIPS", venue_type="conference", venue_track="main",
         doi="", arxiv_id="2611.06046", openalex_url="",
         paper_url="https://arxiv.org/abs/2611.06046", publication_type="conference",
         tasks="detection;source_attribution", image_scopes="fully_generated;generative_editing;deepfake",
         research_types="dataset;benchmark;analysis_study", publication_status="accepted",
         details={"preprint_date":"2026-11-04", "conference_edition":"40th",
                  "formal_proceedings_doi":"unverified", "formal_volume":"unverified",
                  "formal_pages":"unverified", "formal_track":"unverified",
                  "equal_contribution":["Shunli Wang", "Xinyu Zhou"],
                  "corresponding_authors":["Shouhong Ding", "Lizhuang Ma"],
                  "dataset_name":"DeepfakeGenome", "reported_images_or_frames":"approximately 2 million",
                  "algorithms_total":100, "algorithms_integrated":92, "algorithms_new":8,
                  "forgery_categories":{"entire_face_synthesis":48,"face_swapping":18,
                      "face_reenactment":18,"face_editing":16},
                  "architecture_categories":{"GAN":41,"diffusion":35,"closed_source":13,
                      "CNN":6,"computer_graphics":3,"visual_autoregressive":2},
                  "new_sources":["BAGEL","GPT-4o","HART","HunyuanImage-2.1",
                      "HunyuanImage-3.0","Infinity","Nano Banana","Qwen-Image"],
                  "code_url":"https://huggingface.co/DeepfakeGenome/DeepfakeGenome_Codebase",
                  "dataset_url":"https://huggingface.co/datasets/DeepfakeGenome/DeepfakeGenome",
                  "dataset_license":"DeepfakeGenome Academic Research License; non-commercial academic research",
                  "code_license":"unverified", "complete_benchmark_reconstruction":False},
         abstract="Deepfake detection and attribution dataset and benchmark with 100 facial forgery algorithms, approximately 2 million images/frames, four evaluation protocols, and more than 2,000 analyses yielding ten findings."),
]

# Each item represents a paper-specific canonical organization, and every
# listed author gets one raw paper-author-affiliation pair for that item.
AFFILIATIONS = {
    "P1": [
        ("GIPSA-Lab", "institution:ab37cf6fbc2c38dd", "location:ae9c2f1e4b4bcde3400d", [1, 2], "GIPSA-Lab, CNRS, Grenoble INP, Univ. Grenoble Alpes, Grenoble, France"),
        ("French National Centre for Scientific Research", "institution:29645bb566fcd576", "", [1, 2], "GIPSA-Lab, CNRS, Grenoble INP, Univ. Grenoble Alpes, Grenoble, France"),
        ("Grenoble INP", "institution:475fa3f7d32d5d27", "location:09ebf6af6fedbee7126e", [1, 2], "GIPSA-Lab, CNRS, Grenoble INP, Univ. Grenoble Alpes, Grenoble, France"),
        ("Université Grenoble Alpes", "institution:ef7c68d6edbab550", "location:ef7c68d6edbab550f034", [1, 2], "GIPSA-Lab, CNRS, Grenoble INP, Univ. Grenoble Alpes, Grenoble, France"),
    ],
    "P2": [
        ("Jinan University", "institution:8632718a2c1444c6", "location:8632718a2c1444c6cc38", [1, 4, 5], "Jinan University, China"),
        ("Nanjing University of Information Science and Technology", "institution:0af8b0b3be8e7963", "location:0af8b0b3be8e7963fda8", [2, 3], "Nanjing University of Information Science and Technology, China"),
    ],
    "P3": [
        ("Tencent Youtu Lab", "institution:3e78e883c14f8bb8", "", [1, 3, 5, 6, 8], "Tencent Youtu Lab"),
        ("Shanghai Jiao Tong University", "institution:fccd5d0ac9cc52f9", "location:fccd5d0ac9cc52f960f2", [2, 4, 9], "Shanghai Jiao Tong University"),
        ("East China Normal University", "institution:a8d8c5fe60be3e65", "location:a8d8c5fe60be3e652f83", [4], "East China Normal University"),
        ("Peking University", "institution:46e4866d3b2954ab", "location:46e4866d3b2954ab314b", [7], "Peking University"),
    ],
}

TAXONOMY_EVIDENCE = {
    "P1": ("Wiley full text: real/proxy-fake binary detector with CLIP adapter and Donut loss; no source classification.",
           "Wiley full text: generated GAN, diffusion and autoregressive images are test targets.",
           "Wiley full text, method sections: proxy construction and margin-based detection objective constitute a detector method."),
    "P2": ("IEEE abstract and ICME paper: cross-GAN binary detection on unknown GANs; fingerprints are intermediate features.",
           "IEEE abstract: GAN-generated still images.",
           "arXiv sections 3-4: autoencoder fingerprint extractor, adversarial content suppression, scaling/mixup, detector training."),
    "P3": ("arXiv protocols 1-4: protocol 1 binary detection; protocols 2-4 attribution and retrieval matching.",
           "arXiv dataset: 48 entire-face synthesis and 16 face-editing algorithms, alongside swapping and reenactment; still-image evaluations.",
           "arXiv contribution/limitations: 92 integrated and 8 new sources; four standardized protocols; >2,000 evaluations and ten findings; no novel attribution framework."),
}

def rows(name: str) -> list[dict[str, str]]:
    with (CURATED / name).open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))

def encoded(columns: tuple[str, ...], records: list[dict[str, str]]) -> bytes:
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n", extrasaction="raise")
    writer.writerows(records)
    return stream.getvalue().encode("utf-8")

def paper_id(p: dict) -> str:
    return "curated:" + hashlib.sha256(normalized_title_year_key(p).encode()).hexdigest()[:20]

def make_rows() -> dict[str, list[dict[str, str]]]:
    additions = {name: [] for name in ("papers.csv", "paper_taxonomy.csv", "author_institution_mappings.csv", "venue_aliases.csv")}
    institutions = {r["institution_id"] for r in rows("institutions.csv")}
    locations = {r["location_id"] for r in rows("institution_locations.csv")}
    for p in PAPERS:
        pid = paper_id(p)
        source = "Primary-source three-paper review: " + json.dumps({
            "sources": SOURCES[p["key"]], "publication_status": p["publication_status"],
            "publication_details": p["details"]}, ensure_ascii=False, separators=(",", ":"))
        paper = dict.fromkeys(PAPERS_COLUMNS, "")
        paper.update({k:p[k] for k in ("title","year","authors","venue","venue_id","venue_acronym",
            "venue_type","venue_track","doi","arxiv_id","openalex_url","paper_url","publication_type",
            "abstract","tasks","image_scopes","research_types")})
        paper.update(paper_id=pid, venue_name=p["venue"], raw_venue=p["venue"],
            scope_status="in_scope", source_database="manual", metadata_source=source,
            curation_status="confirmed", review_status="reviewed", created_at=STAMP, updated_at=STAMP)
        additions["papers.csv"].append(paper)
        evidence = TAXONOMY_EVIDENCE[p["key"]]
        tax = dict.fromkeys(PAPER_TAXONOMY_COLUMNS, "")
        tax.update(taxonomy_id="paper_id:"+pid, paper_id=pid, title=p["title"], year=p["year"],
            doi=p["doi"], arxiv_id=p["arxiv_id"], openalex_url=p["openalex_url"],
            tasks=p["tasks"], image_scopes=p["image_scopes"], research_types=p["research_types"],
            taxonomy_status="reviewed", audited_at="2026-12-10")
        for dimension, excerpt in zip(("tasks","image_scopes","research_types"), evidence):
            tax[dimension+"_status"] = "reviewed"
            tax[dimension+"_evidence_tier"] = "primary_full_text"
            tax[dimension+"_evidence_source"] = SOURCES[p["key"]][0]
            tax[dimension+"_evidence_excerpt"] = excerpt
        additions["paper_taxonomy.csv"].append(tax)
        authors = p["authors"].split("; ")
        for affiliation_order, (institution, iid, lid, orders, raw) in enumerate(AFFILIATIONS[p["key"]], 1):
            if iid not in institutions or (lid and lid not in locations):
                raise ValueError(f"unregistered institution or location for {p['key']}: {iid}, {lid}")
            mapping = dict.fromkeys(AUTHOR_INSTITUTION_MAPPING_COLUMNS, "")
            mapping.update(mapping_id="mapping:"+hashlib.sha256(f"{pid}|{iid}".encode()).hexdigest()[:20],
                paper_id=pid, title=p["title"], year=p["year"], doi=p["doi"],
                openalex_url=p["openalex_url"], institution=institution, institution_id=iid,
                location_id=lid, institution_authors="; ".join(authors[n-1] for n in orders),
                author_order="; ".join(map(str, orders)), affiliation_order=str(affiliation_order),
                raw_affiliation=raw, provenance_source=SOURCES[p["key"]][0],
                mapping_status=("needs_review" if p["key"] == "P1" and iid == "institution:29645bb566fcd576" else "active"),
                created_at=STAMP, updated_at=STAMP)
            additions["author_institution_mappings.csv"].append(mapping)
    alias = dict.fromkeys(VENUE_ALIAS_COLUMNS, "")
    alias.update(alias="International Journal of Intelligent Systems",
        venue_id="venue:international-journal-of-intelligent-systems",
        venue_name="International Journal of Intelligent Systems", venue_acronym="IJIS",
        venue_type="journal", review_status="confirmed",
        notes="Wiley publisher record https://doi.org/10.1155/int/8530953")
    additions["venue_aliases.csv"].append(alias)
    return additions

def publication_fact() -> dict:
    """Keep accepted status in the exporter’s reviewed version overlay."""
    paper = next(p for p in PAPERS if p["key"] == "P3")
    return {
        "identity": {"paper_id": paper_id(paper), "arxiv_id": paper["arxiv_id"]},
        "fields": {"publication_status": "accepted", "year": 2026,
                   "preprint_date": paper["details"]["preprint_date"]},
        "sources": [SOURCES["P3"][1], SOURCES["P3"][0]],
        "acceptance_source": SOURCES["P3"][1],
        "known_dois": [""],
    }

def preflight(additions: dict[str, list[dict[str, str]]]) -> dict[str, list[dict[str, str]]]:
    needed = {}
    for name, candidates in additions.items():
        current = rows(name)
        key = {"papers.csv":"paper_id", "paper_taxonomy.csv":"taxonomy_id",
               "author_institution_mappings.csv":"mapping_id", "venue_aliases.csv":"alias"}[name]
        existing = {r[key]:r for r in current}
        missing = []
        for candidate in candidates:
            old = existing.get(candidate[key])
            if old:
                if old != candidate:
                    raise ValueError(f"existing target differs; manual reconciliation required: {name} {candidate[key]}")
            else:
                missing.append(candidate)
        needed[name] = missing
    facts = json.loads((CURATED / "publication_details.json").read_text(encoding="utf-8"))
    fact = publication_fact()
    prior = [entry for entry in facts if entry.get("identity", {}).get("paper_id") == fact["identity"]["paper_id"]]
    if prior and (len(prior) != 1 or prior[0] != fact):
        raise ValueError("existing DeepfakeGenome publication facts require manual reconciliation")
    needed["publication_details.json"] = [] if prior else [fact]
    existing_papers = rows("papers.csv")
    exclusions = rows("paper_exclusions.csv")
    preview = json.loads((ROOT/"web/data/public_preview_papers.json").read_text())["records"]
    for p in PAPERS:
        identity = normalized_title_year_key(p)
        for source, records in (("canonical",existing_papers),("exclusions",exclusions),("public",preview)):
            hits = [r for r in records if r.get("doi","").lower()==p["doi"].lower() and p["doi"]
                    or normalized_title_year_key(r)==identity]
            if hits and (source == "exclusions" or len(hits) != 1
                         or hits[0].get("paper_id") != paper_id(p)):
                raise ValueError(f"duplicate target identity in {source}: {p['title']}")
    return needed

def apply(needed: dict[str, list[dict[str, str]]]) -> None:
    staged, original, replaced = {}, {}, []
    try:
        for name, additions in needed.items():
            if not additions: continue
            path = CURATED/name
            data = path.read_bytes()
            if name == "publication_details.json":
                original[path] = data
                facts = json.loads(data)
                fd, tmp = tempfile.mkstemp(prefix=".three-paper-", dir=CURATED)
                staged[path] = Path(tmp)
                with os.fdopen(fd, "wb") as stream:
                    stream.write((json.dumps([*facts, *additions], ensure_ascii=False, indent=2)
                                  + "\n").encode("utf-8"))
                    stream.flush(); os.fsync(stream.fileno())
                continue
            header = tuple(next(csv.reader([data.splitlines()[0].decode("utf-8-sig")])))
            expected = {"papers.csv":PAPERS_COLUMNS, "paper_taxonomy.csv":PAPER_TAXONOMY_COLUMNS,
                "author_institution_mappings.csv":AUTHOR_INSTITUTION_MAPPING_COLUMNS,
                "venue_aliases.csv":VENUE_ALIAS_COLUMNS}[name]
            if header != expected: raise ValueError(f"schema mismatch: {name}")
            original[path] = data
            fd, tmp = tempfile.mkstemp(prefix=".three-paper-", dir=CURATED)
            staged[path] = Path(tmp)
            with os.fdopen(fd,"wb") as stream:
                stream.write(data)
                if data and not data.endswith((b"\n",b"\r")):stream.write(b"\n")
                stream.write(encoded(expected, additions))
                stream.flush(); os.fsync(stream.fileno())
        for path, tmp in staged.items():
            os.replace(tmp,path); replaced.append(path)
    except Exception:
        for path in reversed(replaced): path.write_bytes(original[path])
        raise
    finally:
        for tmp in staged.values(): tmp.unlink(missing_ok=True)

def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    needed=preflight(make_rows())
    print(json.dumps({"planned_additions":{k:len(v) for k,v in needed.items()},
        "paper_ids":{p["key"]:paper_id(p) for p in PAPERS}},indent=2))
    if args.apply: apply(needed)

if __name__ == "__main__":main()
