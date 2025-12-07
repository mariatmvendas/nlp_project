from fastapi import FastAPI, Query, HTTPException
import os
import json
from openai import OpenAI
from dotenv import load_dotenv
from pydantic import BaseModel
from typing import Dict, List, Optional
from sentence_transformers import SentenceTransformer
import numpy as np



# To use Department of Chemistry courses -> 26
# To use Department of Applied Mathematics and Computer Science courses -> 01 (not finished)
dept_number = "26"



# Initialize FastAPI App
app = FastAPI()

# Pydantic model for API response
class SkillsResponse(BaseModel):
    warnings: Optional[list] = None
    explanation: str
    scores: Dict[str, Dict[str, int]]


# Load environment variables and initialize OpenAI client
load_dotenv()
CAMPUSAI_API_KEY = os.getenv("CAMPUSAI_API_KEY")

client = OpenAI(
    api_key=CAMPUSAI_API_KEY,
    base_url="https://chat.campusai.compute.dtu.dk/api/v1"
)

# Load sentence transformer model
sentence_model = SentenceTransformer("sentence-transformers/distiluse-base-multilingual-cased-v2")



# Load data
script_dir = os.path.dirname(__file__)
proc_dir = os.path.join(script_dir, "data/processed")

# scorings
scores_file = f"scores_dept_{dept_number}.json"   
scores_path = os.path.join(proc_dir, scores_file)

with open(scores_path, "r", encoding="utf-8") as f:
    scores = json.load(f)
    print("Scores loaded.")

# duplicates dictionary
dup_file = "duplicates.json"
dup_path = os.path.join(proc_dir, dup_file)

with open(dup_path, "r", encoding="utf-8") as f:
    duplicates = json.load(f)
    print("Duplicates loaded.")


jobs_list = list(scores.keys())
# Create/load job embeddings for job matching
embeddings_file = os.path.join(proc_dir, "esco_embeddings.npy")
if os.path.exists(embeddings_file):
    esco_embeddings = np.load(embeddings_file)
    print("Loaded ESCO embeddings from file.")
else:
    esco_embeddings = sentence_model.encode(jobs_list, convert_to_numpy=True, normalize_embeddings=True)
    np.save(embeddings_file, esco_embeddings)
    print("Computed and saved ESCO embeddings.")



# Auxiliar functions

def find_job(user_job):
    """
    Return the closest ESCO job title using normalized embeddings and dot product.
    """
    a_query_emb = sentence_model.encode([user_job], convert_to_numpy=True, normalize_embeddings=True)
    a_sim_dense = a_query_emb @ esco_embeddings.T  
    a_best_idx = int(np.argmax(a_sim_dense))
    return jobs_list[a_best_idx]


def build_prompt(job, fetched_scores):
    return f"""
    You are helping a university student understand how different courses teach the skills of job: {job}.

    Here are the scores mapping course → {{"skill": score}}:
    {json.dumps(fetched_scores, indent=2)}

    Scores are from -3 to 3 with the following meaning:
    - 3: The course clearly teaches this skill
    - 2: The course mostly teaches this skill
    - 1: The course partially teaches this skill
    - 0: Neutral / unclear
    - -1: The course barely teaches this skill
    - -2: The course does not teach this skill
    - -3: The course is totally unrelated to this skill

    Write a clear and concise plain-text summary with NO markdown, no \n characters, no lists or JSON. Mention these topics:
    - Skills that are very well covered and which courses cover them  
    - Skills that are partially or moderately covered and by which courses
    - Skills that are not covered or poorly covered 
    - Overall assessment of which skills the student has learned well and which need more work.

    Use natural language sentences, easy to read for a student.
    """




@app.get("/v1/analyze_skills", response_model=SkillsResponse)
def retrieve_skills(
        job: str = Query("materials engineer"),
        courses_id: list[str] = Query(["26130","26134","26001"])):
    
    """
    Generate an explanation of how well the skills of the provided job are covered by the provided courses.
    Returns warnings if courses are not found, the explanation and the skills scores for each course.
    """ 

    # if not ESCO job
    warnings = []
    if job not in scores:
        old_job=job
        job=find_job(old_job)
        warnings.append(f"Job '{old_job}' not found. Using closest match '{job}' instead.")
    
    job_values=scores[job]
    fetched_scores={}
    not_found_courses = []  

    for course_id in courses_id:
        if course_id in duplicates:
            course_id = duplicates[course_id]
        if course_id in job_values:
            fetched_scores[course_id] = job_values[course_id]
        else:
            not_found_courses.append(course_id)

    if len(fetched_scores) == 0:
        raise HTTPException(status_code=404,detail=f"None of the provided courses could be found for job '{job}'.")

    if len(not_found_courses) > 0:
        warnings.append(f"The following courses were not found and were skipped: {not_found_courses}")

    prompt=build_prompt(job, fetched_scores)
    response = client.chat.completions.create(
        model="Gemma3",
        messages=[{"role": "user", "content": prompt}],
        stream=False
    )

    explanation = response.choices[0].message.content
    return SkillsResponse(warnings=warnings, explanation=explanation, scores=fetched_scores)


    
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)