Skill Coverage Analyzer API
=================
The goal of this project is to build a FastAPI-based web service that evaluates how well DTU courses cover the essential skills required for a given ESCO (European Skills, Competences, Qualifications and Occupations, https://esco.ec.europa.eu/en) job. The API allows users to provide a job and a list of DTU course IDs. It finds the ESCO job most similar to the input job and retrieves the pre-computed course–skill scores between the ESCO job skills and input DTU courses, which quantify how well each course teaches each skill. The scores go from 3, if the course clearly teaches the skill, to -3, if it clearly does not, and are used as context for an LLM, which produces a clear, structured explanation of:
- how well the selected courses cover the job’s required skills;
- which skills may need further improvement.



Dataset
-----------------------------------------------------
The course-skill scores were built using `dtu_courses.json`, `jobs.json` and `duplicates.json`. The number of ESCO jobs considered was 215 and the number of DTU courses was 1688. Since this results in a big number of *job x course* combinations, the scores were computed and saved per DTU Department. 

- `dtu_courses.json`

The DTU course information was extracted from the provided `dtu_courses.warc` file, which contains an HTML export of the DTU course database. For each course, the course ID, title, department, learning objectives, and content were saved in `dtu_courses.json` using the `courses_data.py` script. Some courses had identical titles and content but different course IDs. To avoid storing duplicate information, the `duplicates.json` dictionary was created to map any course with a previously saved title to the corresponding saved course ID. Courses with empty learning objectives, redirects to Københavns Universitet and no information in english were discarded.

Each course in the file has the following format:

```json
  "01002": {
    "title": "Mathematics 1b (Polytechnical foundation)",
    "department": "01 Department of Applied Mathematics and Computer Science",
    "learning_objectives": [
      "Perform calculations with vector functions of several variables",
      "Apply the chain rule to functions of several variables", ...
      ],
    "content": "Functions from several variables into several variables, ..."
  }
```


- `jobs.json`

The ESCO jobs considered relevant were categories *214 Engineering professionals (excluding electrotechnology)* excluding subcategory *Mining engineers, metallurgists and related professionals*; *215 Electrotechnology engineers* and *25 Information and communications technology professionals* (https://esco.ec.europa.eu/en/classification/occupation_main). The job title, uri and essential skills were extracted for every relevant job and saved in the `jobs.json` file, using the ESCO Local API with `jobs_data.py` script.

Each job in the file has the following format:

```json
 "maintenance and repair engineer": {
    "uri": "http://data.europa.eu/esco/occupation/615920c5-4f63-4eb3-8b60-afaaed3ab1ff",
    "essential_skills": [
      "conduct quality control analysis",
      "inspect machinery",
      "use testing equipment", ...
    ]
  }
```



- `scores_dept_XX.json`

Courses were filtered by department using `dept_filter.py` and saved in `dept_XX.json`. Scoring was performed with a DSPy prediction model running on the CampusAI LLM, assigning each course a score from –3 to 3 for each skill, with `scoring_batch_dspy.py` script. Currently, scores for the Department of Chemistry are available in `scores_dept_26.json`, while the Department of Applied Mathematics and Computer Science is still being processed at `scores_dept_01.json`.

Each course-job pair in the file has the following format:

``` json
"maintenance and repair engineer": {
    "26001": {
      "conduct quality control analysis": -3,
      "inspect machinery": -3,
      "use testing equipment": -3,
      "maintain machinery": -3,
      "perform machine maintenance": -3, ... 
    } 
    "26002": {...}
    ...
}
```


Running Main API
-----------------------------------------------------
The API works for the Department of Chemistry for now, since it is the only one with a full job-course scores file.

### Using Docker
- Build the container 
<pre>docker build -t nlpproject:latest . </pre>
- Run the container
<pre>docker run --rm -p 8000:8000 nlpproject:latest </pre>
- Open a browser at http://127.0.0.1:8000/docs and test it

### Not using Docker
- Create a virtual environment and install requirements file
<pre>python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt </pre>
- Run the `main.py` script
<pre> python main.py </pre>
- Open a browser at http://127.0.0.1:8000/docs and test it




Downloading and running ESCO Local API
----------------------------------------------------

To download the ESCO local API:
- Open the browser and go to: https://esco.ec.europa.eu/en/use-esco/download
- In *Your ESCO Dataset* export dataset by selecting the parameters: 
    - Version: ESCO dataset - v1.2 1;
    - Content: Local API;
    - File type: zip;
    - Language: Language independent.
- Unzip folder *ESCO dataset - v1.2.0 - local_api - v1.2.0 - zip*
- Unzip subfolder *ESCO_Local_API_v1.2.0* in the parent directory of you project folder



**Prerequisite**

Java 8 needs to be installed on your computer/machine. You can download Java 8 
here: http://www.oracle.com/technetwork/java/javase/downloads/jdk8-downloads2133151.html 


To start the API in Windows:
  - Go to the folder *tomcat-esp-api-v03.84/bin* in *ESCO_Local_API_v1.2.0*
  - Double-click on *startup.bat*


To start the API in Linux, run the following commands in a terminal: 
<pre>
cd tomcat-esp-api-v03.84/bin 
chmod 755 *.sh 
./startup.sh  </pre>


Running scripts in *scripts* folder
----------------------------------------------------
- Create a virtual environment and install requirements file
<pre>python -m venv .venv
source .venv/bin/activate
pip install -r requirements_processing.txt </pre>
- Run the scripts in the terminal 
<pre> python courses_data.py </pre>



Testing
-----------------------------------------------------
Example query: 

<pre>curl -X 'GET' \
  'http://127.0.0.1:8000/v1/analyze_skills?job=materials%20engineer&courses_id=26130&courses_id=26134&courses_id=26001' \
  -H 'accept: application/json'</pre>




