# Group 3 Project

* **Research Question:** How do Zephyr contributors evaluate and respond to Gen-AI-generated outputs in development conversations?

* **Repository mined:** zephyrproject-rtos/zephyr (branch: main, clone HEAD '50f99e1f21a0dc306ebe10264a406048e72dcff0')

* **Period of time:** ```2022-09-21 00:00 UTC to 2026-09-21 00:00 UTC```

  *  We are mining the last 4 years of the public zephyr Github repository, for the project: How Are Gen-AI Outputs Evaluated in Zephyr Development.

* **Unit of Analysis:** The conversation thread (an issue or pull request together with all of its issue comments and inline review comments).

* **Goal:** Understand how Zephyr contributors assess, verify, correct, or reject Gen-AI-generated suggestions during software development.



## The Setup

### Initialization

* **Repository:** create a '480' directory and clone both repositories into it (full clone, **not** '--depth 1', because PyDriller needs the full commit history):
  
    ```git clone https://github.com/zephyrproject-rtos/zephyr.git```
    
    ```git clone https://github.com/catrinacoons/CS480-Group-3-Project.git```

* **Use the same Zephyr version we mined** (for exact replication):

    ```cd zephyr && git checkout 50f99e1f21a0dc306ebe10264a406048e72dcff0 && cd ..```

* **Python 3.11 or newer** (We used 3.14.7). Check your version using ```<python --version>``` and update if necessary. Then, create and activate a virtual environment. Once completed, install the pinned packages, found in requirements.txt:

    ```python -m venv venv```

    ```source venv/bin/activate```    (Windows: ```venv\Scripts\activate```)

    ```pip install -r requirements.txt```

  * Python dependencies are pinned in ```requirements.txt``` (sourced from provenance.json).


### API Authentication token and RABBIT Setup

* An authentication token allows 5,000 API requests/hr compared to 60/hr without a token (Source: RABBIT-ng repo description)

* **Generate a token:** <https://github.com/settings/tokens> -> Click on the Token (classic) tab -> Generate new token and click the (classic) option -> Leave all boxes unchecked -> Name token -> Set an expiration for it -> Copy the token immediately (GitHub only shows it once) -> Store that token in a safe place. 

* **Set the token as an environment variable**
  * Use the following command if you have a Mac/Linux:
    ```export GITHUB_TOKEN="input_token"```

  * Use the following command if you have a Windows: 
    ```set GITHUB_TOKEN=input_token```

  * The token only persists as long as terminal tab is open, redo as needed.
  * **Never commit the token or a `.env` file** (both are in `.gitignore`) 



## How to Run Everything

### Part 1 - Data Retrieval and Dataset (Deliverable 1)

* **Run the following stages in this order:**
    1. ```python zephyr_mining.py commits```    -> ```commits.csv```

    2. ```python zephyr_mining.py threads```    -> ```threads.csv``` (compressed as ```threads.zip```)
     
    3. ```python zephyr_mining.py comments```   -> ```comments.csv``` (compressed as ```comments.zip```)

    4. ```python zephyr_mining.py links```      -> ```commit_pr_links.csv```

    5. ```python zephyr_mining.py build```      -> first ```final_dataset.csv``` (provides the 922 candidate-thread authors sent to RABBIT)

    6. ```python zephyr_mining.py rabbit```     -> ```rabbit.csv```, ```rabbit_users.csv```

    7. ```python zephyr_mining.py build```      -> rebuild via ```rabbit.csv```:  ```final_dataset.csv```, ```final_comments.csv```, ```threads_derived.csv``` (compressed as ```threads_derived.zip```), ```validation_sample.csv```, ```coding_sample.csv```, ```coding_sample_comments.csv```, ```checkpoints.json```, ```provenance.json```

**Notes:**
* It can take hours to run stages, but they will save as they progress forward, so they can be restarted.
  
  * Run the stages one by one, **exactly as listed**. Do not use ```all```, as it will run ```rabbit``` prior to the first ```build```.

  * To skip mining, unzip ```comments.zip```, ```threads.zip```, and ```threads_derived.zip``` and use the CSV file provided in each folder.


### Part 2 - Qualitative Coding (Deliverable 2)

* **Run the following stages in this order (after all stages from Deliverable 1 have been executed):**
    8. ```python zephyr_split_coding_sample.py```       -> ```id_lists/``` (this splits the 300 coding-sample threads into ```open_coding_ids.csv``` (25 threads), ```pilot_ids.csv``` (30 threads), ```irr_ids.csv``` (60 threads), ```remainder_ids.csv``` (185 threads) and ```split_summary.csv```)

    9. ```python zephyr_thread_views.py```              -> ```thread_views/``` (produces one readable ```<thread_number>.txt``` per thread, which is then coded for (or from) the codebook)

    10. ```python zephyr_coding_sheets.py```            -> ```coding_sheets/``` (produces a blank coding sheet per coder as well as the set of threads for them to code)

    11. **Manual Coding** with the codebook (```docs/codebook.md```):
        * Open Coding (Everyone, 25 identical threads) -> draft codebook, version 0.9
        * Pilot (Everyone, 30 identical threads)         -> codebook frozen, version 1.0 (Adelle's pilot sheet has 29 threads; 89293 was not coded)
        * IRR (Two coders, 60 identical threads)         -> ```coding_sheets/irr/alessia.csv``` and ```coding_sheets/irr/catrina.csv``` 
        * Remainder (Four coders, 185 unique threads)   -> ```coding_sheets/remainder/```

    12. ```python agreement.py```                       -> ```agreement_results/irr/``` ```python agreement.py --set pilot --coders julia catrina```  ->  ```agreement_results/pilot/``` These calculate Cohen's kappa, the raw agreement, the confusion matrices, and build ```disagreements.csv``` as well as ```report.txt``` for each the irr and pilot

    13. **Adjudication:** A third researcher resolves the 17 disagreement threads, found in ```agreement_results/irr/disagreements.csv```. The IRR and remainder labels were merged into ```coding_sheets/final_labelled_dataset.csv```, where the original IRR coder labels are kept in the three Coder A and Coder B columns. 


### Part 3 - Analysis: Tables and figures (Deliverable 2) 

* **Run the following stages in this order (after all stages from Deliverable 1 and 2 have been executed):**
    14. ```python zephyr_analysis_script.py --labels coding_sheets/final_labelled_dataset.csv --signals final_dataset.csv --out results```                   -> ```results/```: ```T1_primary_frequencies.csv```, ```T2_secondary_frequencies.csv```, ```T3_primary_by_secondary.csv```, ```T4_primary_by_signal.csv```, ```T5_secondary_by_signal.csv```, ```F1_primary_frequencies.png```, ```F2_secondary_frequencies.png```, ```F3_primary_by_signal.png```, ```report.txt```

## Step Breakdown

  1. **Detection procedure:** ```genai_signals.py```, regex on the commit messages, the thread titles and bodies, and comments for: ```assisted_by_tag```, ```ai_coauthor```, and ```ai_keyword```.

  2. **Flagged:** threads with comments by AI-assistant bot accounts (```ai_bot```), plus PRs linked to flagged commits (```linked_commit_only```).

  3. **Our Filters**                         -> ```zephyr_build_dataset.py```
   
      * Removed duplicate threads or comments from restarted collection runs.
        
      * Observation period filter applied, dates given above.
        
      * Excluded automation bots (account type Bot, `[bot]` suffix, known Zephyr automation accounts, RABBIT); AI-assistant bots were identified and kept.
  
      * Threads with at least 1 Gen-AI signal, were also kept. 

* **Derived variables per thread** -> ```n_comments```,```n_participants```, ```n_ai_bot_comments```, ```n_genai_comments```, ```all_signals```, ```strongest_signal```, ```has_assisted_by_tag```, ```linked_flagged_commit```, ```is_merged```, ```censored```, ```days_open```, ```days_to_first_genai_comment```

* **Validation** -> ```validation_sample.csv``` used 80 candidate threads (20 per signal type) and 40 non-candidate threads, which produced ```validation_results.json``` (written by ```zephyr_build_dataset.py``` during Part 1 at number 7: ```python zephyr_mining.py build```)

### The Checkpoints

* **Deliverable 1 - Dataset Construction**

| - | Threads | Comments | Commits | Unique authors |
| :--- | :---: | :---: | :---: | :---: |
| Artifacts retrieved | 67,036 | 496,268 | 81,079 | |
| After deduplication | 67,036 | 496,268 | | |
| After observation period filter | 67,036 | 496,268 | | |
| After exclusions (the automation bots) | 62,408 | 414,584 | | |
| Final observations (the Gen-AI candidates) | 3,065 | 49,833 | | |
| Commits with Gen-AI signals | | | 3,148 | |
| Unique authors sent to RABBIT | | | | 922 |
| Coding sample threads | 300| | | |
| Validation sample threads | 120 | | | | 

* **Deliverable 2 - Analysis**

| Checkpoint | N |
| :--- | :---: |
| Coding sample threads (157 ai_bot, 82 linked_commit_only, 35 assisted_by_tag, 26 ai_keyword) | 300 |
| Validation sample threads (80 candidate and 40 non-candidates) | 120 |
| Used for codebook development (open coding 25 and pilot 30) | 55 |
| Threads coded with frozen codebook, version 1.0 (IRR 60 and remainder 185) | 245 |
| Non-Gen-AI threads excluded (False Positive) | 69 |
| **Observations used in the analysis (Gen-AI threads)** | **176** |

* **Validation results:** Precision = 0.75 overall (ai_bot = 1.00, ai_keyword = 0.90, assisted_by_tag = 0.85, linked_commit_only = 0.25), and the miss rate = 0.025.

* **IRR (60 threads):** Cohen's kappa = 0.65 for the primary categories (73.3% raw agreement), 0.86 for the secondary categories, and 0.92 for the False Positive flag. 

* **Full counts:**                        -> ```checkpoints.json```
  
* **Run:** Settings and package versions  -> ```provenance.json```

## The Files

1. **The Code:**
    ```zephyr_mining.py``` (the runner), ```zephyr_pydriller.py```, ```zephyr_github_api.py```, ```genai_signals.py```, ```zephyr_build_dataset.py```, ```zephyr_thread_views.py```, ```zephyr_split_coding_sample.py```, ```backfill_provenance.py```, ```zephyr_coding_sheets.py```, ```agreement.py```, ```zephyr_analysis_script.py```

2. **Raw Data:** ```commits.csv```, ```threads.zip``` (inside is ```threads.csv```), ```comments.zip``` (inside is ```comments.csv```), ```commit_pr_links.csv```, ```rabbit.csv```, ```rabbit_users.csv```

3. **Dataset Files:** ```final_dataset.csv``` (one row per candidate thread), ```final_comments.csv```, ```threads_derived.zip``` (inside is ```threads_derived.csv```), ```validation_sample.csv```, ```validation_results.json```, ```coding_sample.csv```, ```coding_sample_comments.csv```, ```provenance.json```, ```checkpoints.json```

4. **Coding Material:** ```docs/codebook.md``` (frozen codebook, version 1.0), ```id_lists/```, ```thread_views/```, ```coding_sheets/``` (open coding, pilot, irr, remainder sheets per coder, and ```final_labelled_dataset.csv```), ```agreement_results/``` (pilot and irr agreement as well as their ```disagreements.csv```)

5. **Analysis Outputs:** ```results/``` (tables T1 through T5, figures F1 through F3, and ```report.txt```)

6. **Setup files:** ```requirements.txt```, ```.gitignore```, ```README.md``` and/or ```README.txt``` (they have the same content)
