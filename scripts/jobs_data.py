"""
This script connects to a locally hosted ESCO API and recursively retrieves job categories, occupations,
and their essential skills. It produces a dataset mapping each occupation to:
- Its ESCO URI
- A list of essential skills (filtered to include only skill-type entries)

Workflow:
1. Load a list of ESCO category codes (ISCO groups).
2. For each category:
   - Construct its ESCO URI.
   - Count all occupations under it (recursive).
   - Recursively collect occupations under subcategories and their essential skills.
3. Merge the results from all categories into a single dictionary.
4. Save the final dataset to `jobs.json`
"""



import requests
import os
import json
from functools import lru_cache
from tqdm import tqdm


# Local ESCO API base URL
base_url = "http://localhost:8080"

# Save new file
new_file = "jobs.json"
script_dir = os.path.dirname(__file__)
proc_dir = os.path.join(script_dir, "../data/processed")
new_path = os.path.join(proc_dir, new_file)



# Auxiliar functions

@lru_cache(maxsize=None)
def get_links(uri):
    """Fetch and cache the _links dictionary for a category or occupation (job) URI."""
    response = requests.get(f"{base_url}/resource/concept", params={"uri": uri, "language": "en"})
    if response.status_code != 200:
        raise RuntimeError(f"[ERROR] Could not retrieve category or occupation for URI: {uri} (HTTP {response.status_code})")
    data=response.json()
    links=data.get("_links", {})
    return links


@lru_cache(maxsize=None)
def get_skill_type(uri):
    """Fetch and cache the skill type from a skill URI."""
    response = requests.get(f"{base_url}/resource/skill", params={"uri": uri, "language": "en"})
    if response.status_code != 200:
        raise RuntimeError(f"[ERROR] Could not retrieve skill for URI: {uri} (HTTP {response.status_code})")
    data=response.json()
    skill_type = data.get("_links", {}).get("hasSkillType", [{}])[0].get("title")
    return skill_type


@lru_cache(maxsize=None)
def get_essential_skills(uri):
    """Fetch and cache the list of essential skills for the given occupation (job) if the skill type is 'skill'. """
    response = requests.get(f"{base_url}/resource/occupation", params={"uri": uri, "language": "en"})
    if response.status_code != 200:
        raise RuntimeError(f"[ERROR] Could not retrieve ocupation for URI: {uri} (HTTP {response.status_code})")
    data=response.json()

    # skills and knowledge together
    essential = data.get("_links", {}).get("hasEssentialSkill", [])
    skills_list=[]

    # filter to only save skills with type "skill"
    for skill in essential:
        skill_uri=skill.get("uri")
        skill_title=skill.get("title")
        if not skill_uri:
            print(f"[WARN] Essential skill missing URI for occupation {uri}. Skipping.")
            continue
        skill_type = get_skill_type(skill_uri)
        if skill_type == "skill":
            skills_list.append(skill_title)

    return skills_list


def collect_jobs_skills(uri, collected=None, progress=None):
    """
    Recursively collect occupations (jobs) and their essential skills.
    Returns a dict: {job_title: {"uri":..., "essential_skills":[...]}}
    """
    if collected is None:
        collected = {}

    links = get_links(uri)

    # Collect subcategories
    for sub in links.get("narrowerConcept", []):
        collect_jobs_skills(sub["uri"], collected, progress)

    # Collect occupations (jobs) and skills
    for occ in links.get("narrowerOccupation", []):
        title = occ["title"]
        occ_uri = occ["uri"]

        if progress:
            progress(title)

        essential = get_essential_skills(occ_uri)
        collected[title] = {
            "uri": occ_uri,
            "essential_skills": essential
        }

        # check if occupation (job) has nested occupations
        occ_links = get_links(occ_uri)
        if occ_links.get("narrowerOccupation"):
            collect_jobs_skills(occ_uri, collected, progress)

    return collected


def count_occupations(uri):
    """Count occupations (jobs) recursively for tqdm."""

    links = get_links(uri)
    # counts direct occupations under this URI
    count = len(links.get("narrowerOccupation", []))

    # counts all occupations under subcategories
    for sub in links.get("narrowerConcept", []):
        count += count_occupations(sub["uri"])

    # counts nested occupations of each occupation
    for occ in links.get("narrowerOccupation", []):
        count += count_occupations(occ["uri"])

    return count




# codes for categories i want occupations from
codes=["C2141", "C2142", "C2143", "C2144", "C2145", "C2149","C215","C25"]

all_jobs={}

for c in codes:
    print(f"\nCollecting jobs for category {c} ...")
    category_uri = f"http://data.europa.eu/esco/isco/{c}"

    total_occ = count_occupations(category_uri)
    print(f"Found {total_occ} occupations")

    with tqdm(total=total_occ, desc=f"Category {c}", unit="occ") as pbar:
        
        def update_progress(_):
            pbar.set_description(f"Category {c}")
            pbar.update(1)

        try:
            jobs = collect_jobs_skills(category_uri, progress=update_progress)
        except RuntimeError as e:
            print(f"[ERROR] Skipping category {c}: {e}")
            continue

    all_jobs.update(jobs)
    print(f"Collected {len(jobs)} occupations in category {c}.")


with open(new_path, "w", encoding="utf-8") as f:
    json.dump(all_jobs, f, indent=2, ensure_ascii=False)

print(f"Jobs, essential skills and uri saved in {new_file} in /data/processed folder.")

