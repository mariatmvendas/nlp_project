"""
This script processes DTU courses stored in a WARC file. 
For each valid course entry, it parses the HTML using BeautifulSoup and extracts:

- Course ID and title
- Learning objectives (as a list of strings)
- Course content
- Department

The script applies several filtering rules:
- Skips KU courses (course IDs starting with "KU")
- Skips courses without learning objectives or whose learning objectives are "-"
- Skips courses whose first learning objective indicates Danish-only content
- Avoids duplicate course titles and duplicates are recorded in a mapping

Outputs:
1. `dtu_courses.json`  
   A dictionary where keys are unique course IDs containing course metadata.

2. `duplicates.json`  
   A mapping from duplicate course IDs to the first encountered course ID with the same title.
"""



from warcio.archiveiterator import ArchiveIterator
from bs4 import BeautifulSoup
import re
import json
import os


# Source file
file = "dtu_courses.warc"   
script_dir = os.path.dirname(__file__)
raw_dir = os.path.join(script_dir, "../data/raw")
file_path = os.path.join(raw_dir, file)

# New file
new_file = "dtu_courses.json"
proc_dir = os.path.join(script_dir, "../data/processed")
new_path = os.path.join(proc_dir, new_file)



# Auxiliar functions

def get_title(soup):
    """Extract the title of a course from its HTML section as a string"""
    if not soup.title:
        return None, None
    title = soup.title.get_text(strip=True) 
    match = re.match(r"^(\S+)\s+(.+)$", title)
    if not match:
        return None, None
    course_id = match.group(1)  
    course_title = match.group(2) 
    return course_id, course_title


def get_lobjs(soup):
    """
    Extract the learning objectives of a course from its HTML section.
    Returns a list where each learning objective is a string.
    """
    header = soup.find("div", string=lambda x: x and "Learning objectives" in x)
    if not header:
        return None
    ul = header.find_next("ul")
    learning_list = get_text_list(ul)
    return learning_list


def get_content(soup):
    """Extract the content of a course from its HTML section as a string."""
    header = soup.find("div", class_="bar", string=lambda x: x and "Content" in x)
    if not header:
        return None
    parts = []
    # sibling as element after header
    for sibling in header.next_siblings:
        # stop at next section header
        if getattr(sibling, "name", None) == "div" and "bar" in sibling.get("class", []):
            break

        # extract text from each element
        #if sibling is a tag
        if hasattr(sibling, "get_text"):
            text = sibling.get_text(" ", strip=True).replace("\n", " ")
        # if its a navigatable string
        else:
            text = str(sibling).strip().replace("\n", " ")
        if text:
            parts.append(text)
    
    content_text = " ".join(parts).strip()
    
    return content_text


def get_dept(soup):
    """Extract the department of a course from its HTML section."""
    label = soup.find("label", string=lambda x: x and "Department" in x)
    if not label:
        return None
    td = label.find_parent("td").find_next_sibling("td")
    if not td:
        return None

    text = " ".join(td.get_text().split())
    text_clean = re.sub(r"\(\d+%\)$", "", text).strip()

    return text_clean


def get_text_list(ul): 
    """Return a list of text from <li> elements.""" 
    return [li.get_text(strip=True).replace("\n", " ") for li in ul.find_all("li")] if ul else []




# Main Processing Loop

# stores unique courses by course ID
courses = {}
# stores mapping of duplicate course IDs and first saved course ID
duplicates = {}
# tracks titles already saved and first course ID
titles_id = {}

# skip first response, it is empty
skip_first_response = True

with open(file_path, "rb") as f:
    print("Opening WARC file", file)

    for record in ArchiveIterator(f):

        # skip the first response
        if record.rec_type == "response" and skip_first_response:
            skip_first_response = False
            continue

        # check responses only
        if record.rec_type != "response":
            continue

        # only check sections "kurser.dtu.dk/course" in url
        url = record.rec_headers.get_header("WARC-Target-URI")
        if not url or "kurser.dtu.dk/course" not in url:
            continue

        payload = record.content_stream().read()
        html = payload.decode("utf-8", errors="ignore")
        soup = BeautifulSoup(html, "lxml")


        # Extract relevant information
        # Title
        course_id, course_title = get_title(soup)
        if not course_id or not course_title:
            print("No title found for URL:", url)
            continue

        if course_id.startswith("KU"):
            print("Skipping KU course:", course_id)
            continue

        # Learning objectives
        learning_list = get_lobjs(soup)
        if learning_list is None:
            print("Skipping course with no learning objectives:", course_id)
            continue

        # remove learning objectives that are "-"
        learning_list = [obj for obj in learning_list if obj != "-"]
        if len(learning_list) == 0:
            print(f"Skipping course with all learning objectives as '-' :", course_id)
            continue

        # skip course if 1st objective indicates Danish-only content
        first_obj = learning_list[0].lower()
        if first_obj in ["see danish description", "this course is only in danish"]:
            print("Skipping course in Danish only:", course_id)
            continue

        # If course title has already appeared, dont save it again
        if course_title in titles_id:
            first_id = titles_id[course_title]
            duplicates[course_id] = first_id
            continue 

        titles_id[course_title] = course_id

        # Content
        content_text = get_content(soup)
        if content_text is None:
            print("No content section found for course:", course_id)
            continue

        # Department
        department = get_dept(soup)
        if department is None:
            print("No department found for course:", course_id)
            continue

        # Store the course
        courses[course_id] = {
            "title": course_title,
            "department": department,
            "learning_objectives": learning_list,
            "content": content_text
        }


no_courses=len(courses)
print(f"Learning objectives, content and department collected for {no_courses} courses.")


# Save to json file
with open(new_path, "w", encoding="utf-8") as f:
    json.dump(courses, f, indent=2, ensure_ascii=False)


# Save duplicate mapping
duplicates_file = os.path.join(proc_dir, "duplicates.json")
with open(duplicates_file, "w", encoding="utf-8") as f:
    json.dump(duplicates, f, indent=2, ensure_ascii=False)

print(f"Courses information saved in {new_file} in /data/processed folder.")
print(f"Duplicate mapping saved in duplicates.json in /data/processed folder.")