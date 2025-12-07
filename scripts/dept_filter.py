"""
This script loads the full `dtu_courses.json` dataset and extracts only the courses belonging to a specified department. 
The department is identified by matching the full department string (e.g., "01 Department of Applied Mathematics and Computer Science").

Outputs:
- `dept_<number>.json`  
  Contains only the courses belonging to the selected department.

"""



import os
import json
import re


# Open file
file = "dtu_courses.json"   
script_dir = os.path.dirname(__file__)
proc_dir = os.path.join(script_dir, "../data/processed")
file_path = os.path.join(proc_dir, file)
with open(file_path, "r", encoding="utf-8") as f:
    courses = json.load(f)


# New file from chosen department
target_dept = "01 Department of Applied Mathematics and Computer Science"
dept_number = re.match(r"\d+", target_dept).group()
new_file = f"dept_{dept_number}.json"
new_path = os.path.join(proc_dir, new_file)

filtered = {course_id: data for course_id, data in courses.items() if data.get("department") == target_dept}
print(f"Found {len(filtered)} courses in department {target_dept}")


with open(new_path, "w", encoding="utf-8") as f:
    json.dump(filtered, f, indent=2, ensure_ascii=False)
print(f"Saved filtered courses to {new_file}")
