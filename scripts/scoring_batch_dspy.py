"""
This script scores how well university courses teach the essential skills required by ESCO
occupations, using a Large Language Model via DSPy and the DTU CampusAI API.

This script improves on the single-call scoring workflow by batching many
course–job scoring requests together. It processes:

- A department-specific set of DTU courses (`dept_<number>.json`)
- A full list of ESCO occupations and their essential skills (`jobs.json`)

For every occupation, the script sends a batch of course evaluations to the LLM.
The LLM assigns a relevance score for every essential skill using the following
scale:

    3: The course clearly teaches the skill  
    2: The course mostly teaches the skill  
    1: The course partially teaches the skill  
    0: Neutral / unclear  
   -1: The course barely teaches the skill  
   -2: The course does not teach the skill  
   -3: The course is totally unrelated to the skill

Output:
- `scores_dept_<number>_batch.json`  

"""



import os
import json
import dspy
from dotenv import load_dotenv
from tqdm import tqdm
from dspy import Example



# To use Department of Chemistry courses -> 26
# To use Department of Applied Mathematics and Computer Science courses -> 01 (not finished)
dept_number = "01"


# Load Checkpoint
new_file = f"scores_dept_{dept_number}.json"
script_dir = os.path.dirname(__file__)
proc_dir = os.path.join(script_dir, "../data/processed")

CHECKPOINT_FILE = os.path.join(proc_dir, new_file)

if os.path.exists(CHECKPOINT_FILE):
    with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
        pairs = json.load(f)
else:
    pairs = {}

def save_checkpoint():
    """Write the current 'pairs' dict."""
    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(pairs, f, ensure_ascii=False, indent=2)




# Environment Configuration
load_dotenv()

CAMPUSAI_API_KEY = os.getenv("CAMPUSAI_API_KEY")
CAMPUSAI_API_URL = "https://chat.campusai.compute.dtu.dk/api/v1"
CAMPUSAI_MODEL = "Gemma3"

# Configure DSPy with the local CampusAI LLM
model = "openai/" + CAMPUSAI_MODEL # Note the ‘openai/‘ prefix!
lm = dspy.LM(model, api_key=CAMPUSAI_API_KEY, api_base=CAMPUSAI_API_URL)
dspy.configure(lm=lm)

# DSPy Signature
class ScoreSkills(dspy.Signature):
    """
    You are an expert at matching job skills with course learning objectives and content.

    Give every skill a score from -3 to 3:
    - 3: The course clearly teaches this skill
    - 2: The course mostly teaches this skill
    - 1: The course partially teaches this skill
    - 0: Neutral / unclear
    - -1: The course barely teaches this skill
    - -2: The course does not teach this skill
    - -3: The course is totally unrelated to this skill

    Instructions:
    Consider both the learning objectives and the course content.
    For each job skill, return an integer score from -3 to 3.
    Only return a dictionary mapping skill → score.
    """

    job_title: str = dspy.InputField()
    job_skills: list[str] = dspy.InputField()
    course_title: str = dspy.InputField()
    course_objectives: list[str] = dspy.InputField()
    course_content: str = dspy.InputField()

    scores: dict[str, int] = dspy.OutputField()

skill_scorer = dspy.Predict(ScoreSkills)



# Load data
script_dir = os.path.dirname(__file__)
proc_dir = os.path.join(script_dir, "../data/processed")

file = "jobs.json"   
jobs_path = os.path.join(proc_dir, file)
with open(jobs_path, "r", encoding="utf-8") as f:
    all_jobs = json.load(f)
    print("Jobs data loaded.")

file = f"dept_{dept_number}.json"   
courses_path = os.path.join(proc_dir, file)
with open(courses_path, "r", encoding="utf-8") as f:
    all_courses = json.load(f)
    print("Courses data loaded.")




# Main Scoring Loop 

for job_title, jobs_data in tqdm(all_jobs.items(), desc="Jobs"):
    skills = jobs_data.get("essential_skills", [])
    if job_title not in pairs:
        pairs[job_title] = {}

    # Prepare all courses not scored yet
    pending_courses = {cid: cdata for cid, cdata in all_courses.items() if cid not in pairs[job_title]}
    batch_inputs = [
        Example(
            job_title=job_title,
            job_skills=skills,
            course_title=c["title"],
            course_objectives=c["learning_objectives"],
            course_content=c["content"]
        ).with_inputs("job_title", "job_skills", "course_title", "course_objectives", "course_content")
        for c in pending_courses.values()
    ]

    # Run batch with dspy, disable internal progress bars
    results = skill_scorer.batch(batch_inputs, num_threads=10, disable_progress_bar=True)

    # Save results
    for cid, result in zip(pending_courses.keys(), results):
        pairs[job_title][cid] = result.scores

    save_checkpoint()

print("All scoring completed.")

