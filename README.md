# Summarising HIV Clinical Records with BART

This is the code for my MSc dissertation in Big Data Analytics at Chinhoyi University of Technology (CUT), Graduate Business School.

**Title:** Developing a BART-Based Transformer Model for Automated Summarisation of HIV Clinical Reports at Chitungwiza City Health Facilities

**Author:** Esther Rumbidzai Magaya 

---

## What this project does

Nurses at ART (antiretroviral therapy) clinics often have to read long patient records in a few minutes. Important facts can get missed.

This project trains a computer model to write a **short summary** of each patient's HIV record. It then checks whether the summaries are correct and safe.

## Important: no real patient data

**All the patient records in this project are synthetic (made up).** A Python script created them to look like ART records from four Chitungwiza clinics. No record describes a real person.

The synthetic records were made with help from an AI assistant (Claude, Anthropic).

## The four notebooks

Run them in this order.

| Notebook | What it does |
|---|---|
| `Rumbidzai_ART_Analysis.ipynb` | Checks the data, then removes names, ID numbers, phone numbers and dates (de-identification) |
| `Rumbidzai_ART_Analysis_notebook2.ipynb` | Cleans the data, expands abbreviations and explores it with charts |
| `Rumbidzai_ART_Analysis_notebook3.ipynb` | Finds the most important features, builds each patient's input text and makes two simple baselines |
| `Rumbidzai_ART_Analysis_notebook4.ipynb` | Trains the BART model, then tests it with scores, a fact check and nurse ratings |

## Other files

| File or folder | What it is |
|---|---|
| `generate_synthetic_art_data.py` | Creates the 500 synthetic patients |
| `generate_summaries.py` | Creates a reference summary for each patient |
| `retained_features.json` | The six feature groups the clinician panel chose |
| `requirements.txt` | The Python packages used |
| `figures/` | Charts used in the dissertation |
| `tables/` | Result tables |
| `logs/` | Run logs |

## How to run it

You need Python 3.11 and, ideally, an NVIDIA graphics card. Training needs a GPU. The other notebooks run on a normal computer.

```bash
# 1. Create and switch on an environment
conda create -n gpuenv python=3.11
conda activate gpuenv

# 2. Install the packages
pip install -r requirements.txt

# 3. Make the synthetic data
python generate_synthetic_art_data.py
python generate_summaries.py

# 4. Open Jupyter and run the four notebooks in order
jupyter notebook
```

The random seeds are fixed (20261212 for the data, 777 for the summaries and 42 for training), so you should get the same results.

## Main tools

- Python 3.11.14
- PyTorch 2.14.1 with CUDA 12.6
- Hugging Face Transformers 5.27.1, using the `facebook/bart-base` model
- Pandas, scikit-learn, Matplotlib and Seaborn
- GPU used: NVIDIA GeForce RTX 3050 Laptop (4 GB)

## Main results

Tested on 75 synthetic patients:

| Measure | BART | Template baseline |
|---|---|---|
| ROUGE-L | 0.796 | 0.288 |
| BERTScore F1 | 0.706 | 0.257 |
| Summaries with a serious error | 5 of 75 (6.7%) | 0 |

- BART always got the regimen, the line of therapy and the viral load category right.
- It got **11 viral load numbers wrong** and sometimes **left out pregnancy, breastfeeding or TB treatment**.
- Two nurses rated the summaries highly but missed some of these gaps. Nurse ratings alone are not enough, so the summaries also need a fact check.

**Bottom line:** the model is promising but **not safe for use in a clinic yet**. It must first be trained and tested on real, de-identified records, with proper approvals.

## What is in this repository, and what is not

Because every record is synthetic, the files needed to check the study are included:

- the identifier key used to score de-identification (`art_data/art_identifier_key.csv`)
- the blinding keys for the rating task (`study_keys/`)
- the nurses' completed rating sheets (`tables/clinician_study/`)

These files were kept private during the study and were released afterwards. The roles and years of experience of the panellists, the raters and the reviewer have been removed. With real patient records none of these files would be published.

The trained model files are not included because they are too large for GitHub. Notebook 4 rebuilds them (about 12 minutes for the final model on a 4 GB GPU) and saves them to `models/final_bart_gold/best`.The folder name is left over from the original plan to train on clinician-written "gold" summaries; the model in it was trained on the generated reference summaries.

## Which run these results come from

All results are from the run first tagged `v1.0` (commit a840f28, 20 December 2026). This is the run reported in the dissertation and the one whose summaries the two nurses rated. Notebook 4 was later re-run with the same seed and gave a test ROUGE-L of 0.781 instead of 0.796, because training on a GPU is not bit-for-bit deterministic. That re-run is not part of this release.

## How to cite

Code and data (this release):

> Magaya, E. R. (2026). *Rumbidzai_ART_Analysis: Code and synthetic data for BART-based summarisation of HIV clinical reports* (Version 1.2.1) [Computer software and dataset]. Zenodo. https://doi.org/10.5281/zenodo.25799204

Dissertation:

> Magaya, E. R. (2026). *Developing a BART-based transformer model for automated summarisation of HIV clinical reports at Chitungwiza City Health facilities* [Master's dissertation, Chinhoyi University of Technology].

## Contact

Esther Rumbidzai Magaya · emagayah@gmail.com
