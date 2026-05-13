# Project Overview

A plain-English guide to the OpenMDR Medical Metadata Pipeline, written for a reader with no technical background.

---

## 1. What This Project Is

Imagine every clinic in the country writes its blood-test reports in a slightly different way — one calls it "Hb", another "HGB", a third "Haemoglobin". A human doctor can tell they all mean the same thing. A computer cannot. **This project is a universal translator that turns those messy, inconsistent medical reports into one standard, clean, searchable format that any computer (or hospital, or researcher) can understand.**

The problem in one sentence: medical reports look different at every clinic, and that makes them almost impossible to compare or search at scale.

The solution in one sentence: this project reads any report, recognises what each value actually means, organises everything into a clean structure, automatically flags worrying results and possible diseases, and stores the cleaned-up record where doctors and researchers can search through it.

---

## 2. The Big Picture

In one sentence: messy report goes in at one end, neat searchable medical record comes out at the other.

**What goes in.** A doctor or technician uploads a lab report. It can be plain typed text, a PDF, or a Microsoft Word document. The report might list patient details, blood counts, cholesterol levels, thyroid hormones, kidney values, and even a free-text radiology impression like "mild hepatomegaly, no focal lesion".

**What happens in the middle.** The system reads the report, identifies every measurable value, looks up each one in an internal medical dictionary so that "Hb", "HGB" and "Haemoglobin" all become the same single thing, organises everything into a tidy tree, applies medical rules to spot likely conditions (such as anaemia, diabetes, kidney disease), optionally hides personal information, and finally saves the cleaned record.

**What comes out.** A structured electronic record that contains every lab value with its proper name, unit and a flag saying whether it is normal or abnormal; a list of likely diseases each one labelled with international medical codes; and a browser dashboard the user can open to walk through any report from raw text to final structured form.

**Why it matters.** Small clinics in India usually cannot afford expensive hospital software. Doctors are busy and need a quick way to spot abnormal patients. Researchers want to ask population-level questions like *"how many patients in this district have undiagnosed thyroid problems"*. All three of these become possible once reports stop being free-form text and start being clean structured records.

---

## 3. The Core Idea — Ontology

In one sentence: an **ontology** is a master dictionary that every clinic agrees to use, so the same fact always has the same name.

A medical report contains words. Words are slippery — different clinics, different doctors, even different decades all use slightly different terms for the same thing. Before any computer work can be done, the system has to pin every word down to a single agreed name. That agreed list of names is called an ontology.

This project actually uses **two** ontologies, working as a pair.

**The diagnostic ontology** is the dictionary of measurable things. It says "the canonical name is `Hemoglobin`, the unit is `g/dL`, the normal range for an adult male is 13.5 to 17.5". When the report says "Hb 12", the dictionary recognises "Hb" as Hemoglobin, applies the male-adult range, sees that 12 is below 13.5, and marks it abnormal.

**The conditions ontology** is the rulebook of diseases. It says "if the haemoglobin is below the lower bound for this patient's age and gender, then the condition `Anaemia` is likely". Each disease in this rulebook carries four international codes — Mondo, SNOMED CT, ICD-10 and UMLS — which act like four different shelf-label systems used in international medical libraries. By stamping every condition with all four labels, the record can be understood by any other system in the world that uses any one of those code systems.

The two ontologies are linked through a relationship called *interprets*. A condition does not invent its own measurements; it points back at one or more entries in the diagnostic ontology and says "I read from these". This split is what allows new diseases to be added to the rulebook without changing anything in the measurements dictionary, and vice versa.

---

## 4. The Pipeline (one report's journey, step by step)

A **pipeline** is an assembly line. The report enters at one end and passes through several stations, each doing one well-defined job, before emerging as a finished record.

**Step 1 — Reading.** The first station has two readers working in parallel. One is a fine-tuned AI language model (a kind of very fast text-reading robot that has been given a specialist medical course); the other is a stricter pattern-matcher that recognises predictable shapes like "Age: 34 yrs". Their outputs are reconciled — when they agree, the value is accepted; when they disagree, the strict pattern-matcher wins for numbers and the AI wins for free-text descriptions.

**Step 2 — Translating.** The extracted facts are passed through the diagnostic ontology, which assigns every value its canonical name, expected unit, and normal range. Anything the dictionary doesn't recognise is set aside rather than allowed to pollute the clean record.

**Step 3 — Structuring.** The system then organises everything into a tree, much like a family tree, with the root labelled `MedicalReport` and branches like `PatientDemographics`, `Hematology`, `BiochemistryProfile`, `Endocrinology` and `Imaging`. This tree is called a **DOM**, which simply stands for *Document Object Model* — the formal name for an organised tree of facts. The shape of this tree is fixed in advance, which guarantees that every record looks the same regardless of which clinic produced the original report.

**Step 4 — Inferring conditions.** A second pass walks across the tree's measurement leaves, applies the rules from the conditions ontology, and adds a new branch called `Conditions`. Every condition that fires is recorded together with the exact lab values that triggered it, so a clinician can always trace why the system flagged a particular disease.

**Step 5 — Hiding personal information (optional).** If anonymisation is requested, a privacy filter walks across the record and replaces the patient's name with `[REDACTED]` and the patient's identifier with a scrambled code. Importantly, the original record is never altered — the filter operates only on a copy at the moment of retrieval.

**Step 6 — Storing.** The finished record is written into two places at once: a small local filing cabinet (a lightweight database) on the same laptop that ran the pipeline, and the official OpenMDR registry running in the background. This dual storage is explained in the next section.

**Step 7 — Showing.** Finally, the user can open a browser dashboard that lets them walk through any stored report — see the original text, the extracted facts, the structured tree drawn as a picture, the inferred conditions in a table, and the polished final report side by side.

---

## 5. Why Two Servers

In one sentence: our pipeline is a **chef** who cooks the meal; OpenMDR is the **standard restaurant kitchen** the meal is served through, so it fits the menu every restaurant in the country recognises.

The project includes two running servers because they each do a different job. The first is our own Python server. It is the dashboard — the friendly browser interface the user actually clicks through. It is also a simple registry on its own, and could be the only server in a tiny clinic.

The second is the original OpenMDR system. OpenMDR is a real, free, internationally recognised piece of software written by other people in a different programming language; it is the canonical "official" registry that hospitals and integrators already know. By running it alongside our pipeline and pushing every cleaned-up record into it, we are not merely *claiming* to follow the OpenMDR standard — we are *demonstrating* that our output is accepted unchanged by the real, official OpenMDR software.

The bridge between the two is a small file called the **bridge**, a delivery van that picks up each finished record from our side and drops it off at the official OpenMDR side. It is only about a hundred and sixty lines long; the integration is genuinely lightweight, not a second heavy system.

A clinic that only has a small laptop runs only our side. A hospital that already runs OpenMDR runs only the official side and uses our pipeline as a front-end. The dual-server setup is mostly for demonstrations, where being able to point at both sides at the same time is the clearest possible proof that the project really does what it claims.

---

## 6. File-by-File Tour

Each entry below is one or two sentences explaining what that file or folder does. Names in italics are the actual names you would see if you opened the project folder.

| File or Folder | What it does, in plain English |
|---|---|
| *main.py* | The conductor. Runs every step of the pipeline in the right order when you launch the system. |
| *inference_pipeline.py* | The reader. Pulls facts out of the messy original report using both the AI model and the strict pattern-matcher. |
| *medical_ontology.py* | The master dictionary of measurable things. Holds every canonical name, unit and reference range. |
| *medical_conditions.py* | The rulebook of diseases. Lists every condition the system can flag, along with its four international codes and threshold rules. |
| *condition_linker.py* | The judge. Walks across the structured tree, applies the rules from the rulebook and adds the `Conditions` branch. |
| *dom_generator.py* | The librarian. Takes the dictionary-checked facts and arranges them into the standardised tree (the DOM). |
| *anonymizer.py* | The privacy filter. Replaces names and identifiers with redacted placeholders at the moment of retrieval. |
| *dom_visualizer.py* | The artist. Draws the structured tree as a picture so a human can look at it on the dashboard. |
| *openmdr_server.py* | The website and the filing cabinet rolled into one. Runs the browser dashboard and stores every record in a small local database. |
| *openmdr_bridge.py* | The messenger. Picks up each stored record from our side and delivers it to the official OpenMDR system. |
| *templates/* | The page designs of the website. Each file inside is one page (Reports gallery, Search, Ontology browser, etc.). |
| *sample_reports/* | A folder of seven example reports the project uses to test itself. |
| *output/* | Where the cleaned-up versions of every processed report are saved, in three different formats (XML, JSON, polished HTML). |
| *OpenMDRServer/* | The official OpenMDR system itself, written in a different programming language by other people. The project includes it but did not author it. |
| *start_services.bat* | The "switch on" button for the official OpenMDR system. Double-clicking it boots all the official services in the background. |
| *openmdr_store.db* | The actual filing cabinet — a single file on disk that holds every cleaned-up record. |

---

## 7. Key Concepts Glossary

A short, no-jargon definition of every technical word that appears in this document, in case any of them are unfamiliar.

| Term | One-line analogy | What it actually is |
|---|---|---|
| **Pipeline** | An assembly line | A chain of stations, each doing one job, with the output of one becoming the input of the next. |
| **Ontology** | A master dictionary | A controlled list of canonical names, units and rules, used to make sure everyone agrees on terms. |
| **DOM** | A family tree of facts | A formal tree shape that a record is organised into. Stands for *Document Object Model*. |
| **LLM** | A very fast text-reading robot | A "Large Language Model" — an AI trained on huge amounts of text. |
| **LoRA fine-tuning** | Sending the robot on a specialist medical course | A lightweight way of teaching an existing AI new domain-specific behaviour. |
| **Regex** | A strict pattern-match recipe | A formal way of describing the shape of a piece of text, used by the pattern-matcher. |
| **REST API** | The restaurant's order menu | A list of fixed requests the server knows how to answer. |
| **Database** | A filing cabinet | A program that stores records and lets you search them later. |
| **SQLite** | A small filing cabinet that fits on one laptop | The simple database used by our side of the project. |
| **MongoDB** | A bigger, more flexible filing cabinet | The database used by the official OpenMDR system. |
| **Elasticsearch** | A very fast search index | A specialised tool for searching across large numbers of records by free text. |
| **Flask / Node.js** | The staff who run the website | Two different programming frameworks used to build web servers; we use Flask, OpenMDR uses Node.js. |
| **Jinja2 / AngularJS** | The page-painters | Two different frameworks for building the actual pages a user sees in the browser. |
| **SVG** | A drawing made of instructions, not pixels | A way of describing pictures so they stay sharp at any size; used to draw the DOM tree on the dashboard. |
| **Anonymisation** | Blacking out names with a marker | The act of hiding personal information without altering the underlying record. |
| **Mondo / SNOMED CT / ICD-10 / UMLS** | Four international shelf-label systems for diseases | Four respected, separately maintained code systems for naming diseases. Stamping a condition with all four makes it understandable everywhere. |

---

## 8. A Worked Example

To make all of this concrete, here is one real report walked end to end. The example is based on `report_006_realworld_cardiac`, a real-world cardiac panel for a 64-year-old male patient named Venkataraman Subramaniam.

**The original report**, as the system first sees it, looks something like this:

> Patient: Venkataraman Subramaniam
> Age: 64 / Sex: Male
> Date: 14-Nov-2024
>
> Lipid profile: Total cholesterol 245 mg/dL, LDL 168 mg/dL, HDL 38 mg/dL, Triglycerides 220 mg/dL.
> Glucose (fasting) 142 mg/dL.
> Hemoglobin 13.2 g/dL.
> Creatinine 1.1 mg/dL.
> ECG: sinus rhythm, occasional ventricular ectopics.

**Step by step.** The reader picks out the patient's name, age, gender and date. It identifies eight numeric values, each with a unit. The dictionary matches every one — "LDL" becomes the canonical `LDL`, "Triglycerides" stays `Triglycerides`, and the ranges are applied.

The system spots that LDL is above the safe threshold, total cholesterol is above its threshold, fasting glucose is in the diabetic range, and triglycerides are elevated; haemoglobin and creatinine are in range. Twelve abnormal values are recorded across the full panel.

The conditions linker then runs. It fires several conditions — `DiabetesMellitusType2` because fasting glucose is above the diabetic cut-off, `Dyslipidemia` because total cholesterol and LDL are both elevated, `Hypertriglyceridemia` because triglycerides are above their threshold. Each is stamped with its Mondo, SNOMED, ICD-10 and UMLS codes, and each carries an evidence trail saying *"fired because LDL was 168 which is above the threshold of 130"*, so a clinician can audit every inference.

**Where it ends up.** The cleaned record is written to the small local filing cabinet on the laptop. The bridge then forwards it to the official OpenMDR system, where it is also stored in the bigger filing cabinet and indexed for full-text search. Both copies remain identical and synchronised.

**What the user sees.** Opening the dashboard in a browser, the user can click on Venkataraman Subramaniam's card. They are presented with five tabs: the original raw report; the extracted facts as a clean list; the DOM drawn as a coloured tree picture, with the `Conditions` branch highlighted in red; a table of inferred conditions with their codes and evidence; and finally the polished final report. The same record can also be opened inside the official OpenMDR registry's browser interface, where it appears as a normal entry.

---

## 9. Why This Matters

For a **small Indian diagnostic centre** with no IT department, the pipeline is a free, offline, self-contained tool. It runs on an ordinary laptop, requires no cloud subscription, and turns paper-style text reports into structured records that look the same regardless of which technician wrote them.

For a **busy doctor**, the conditions ontology surfaces a short list of likely diagnoses with full evidence trails, so abnormal patients can be triaged in seconds rather than minutes. The privacy filter means records can be shared for a second opinion without exposing personal identity.

For a **medical researcher**, every record is consistently structured and consistently coded, which means population-level questions — *"how many patients with undiagnosed Type 2 diabetes did this clinic see last quarter"* — become a single search instead of weeks of manual chart review.

The core promise of the project is the same in all three cases: messy text in, standard searchable record out, on a laptop, offline.
