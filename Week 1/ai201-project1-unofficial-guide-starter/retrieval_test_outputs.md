# Milestone 4 — Retrieval Test Outputs

Generated with `embed_and_retrieve.py` against the ChromaDB index
(612 chunks, 10 professors, `all-MiniLM-L6-v2`, cosine distance, top-k = 3).

Reproduce any row with:

```
python embed_and_retrieve.py query "<question>" -k 3
```

Smaller distance = more similar (cosine distance, range 0..2).

---

## Q1 — "Which professor is the best to take for CS310?"

Expected answer (planning.md): **Mike Lewis** (should be the only one).

```
[1] mike_lewis-345   distance=0.2772
    Mike Lewis (CS350): He is the best CS professor Binghamton has to offer. You will learn so much from him.
    professor='Mike Lewis' course='CS350' score=5 difficulty=4 date='2019-08-30'

[2] steven_moore-474   distance=0.2837
    Steven Moore (CS240): So far the best CS professor I have taken so far. The grade distribution of the class is very fair. Steve teaches the content in an easy to understand manner. However the class is not an easy A, still, need to put in the work. Overall I would definitely take him again if given the chance.
    professor='Steven Moore' course='CS240' score=5 difficulty=3 date='2019-04-27'

[3] thomas_bartenstein-564   distance=0.2861
    Thomas Bartenstein (CS495): Really great professor, I had him as a TA for CS120 and then again for CS495 (replaced by CS301). Very friendly, understanding and accommodating. My only complaint was that I got a 93 in the class and that was a B+.
    professor='Thomas Bartenstein' course='CS495' score=5 difficulty=2 date='2013-11-11'
```

**Observation:** Mike Lewis ranks #1, but none of the top-3 are actually CS310
reviews (CS350, CS240, CS495). The embedder matched on the *"best CS professor"*
sentiment rather than the course code — a relevance limitation worth noting for
the failure-case analysis.

---

## Q2 — "Does Steven Moore assign weekly coding homework, or is it just a few big projects?"

Expected answer (planning.md): **Projects**.

```
[1] steven_moore-442   distance=0.3053
    Steven Moore (CS110): Going into this class I had 0 knowledge of coding, but Professor Moore it easily understandable. The workload for this class is the best. Only like 2-3 (15-minute) assignments + a lab (20 mins) a week. Also, he is Extremely knowledge in coding, if you ever have an issue, he usually resolves it immediately; + he is super nice and caring. Great guy.
    professor='Steven Moore' course='CS110' score=5 difficulty=2 date='2024-05-04'

[2] mike_lewis-351   distance=0.4151
    Mike Lewis (CS240): Michael Lewis creates whimsical assignments (which he has never demonstrated knowledge of how to code any of it) and will give you an extra couple of days when he realizes the assignments are extremely difficult. Also, forces a group project when it's totally unnecessary to. Enjoy trying to understand unclear professors? Take CS240 with him.
    professor='Mike Lewis' course='CS240' score=3 difficulty=4 date='2015-01-02'

[3] steven_moore-465   distance=0.4164
    Steven Moore (CS110): Prof Moore is a good guy and a good teacher. He knows that group projects can suck but he allows different kids in the same group to get different grades (thank God). He made a difficult class easier than I expected if you do the work and go to class. Make sure you go to class. All of the stuff you learn leads up to one giant project at the end
    professor='Steven Moore' course='CS110' score=4 difficulty=2 date='2020-05-20'
```

**Observation:** Hits #1 and #3 are genuinely Moore and answer the question
(weekly small assignments + "one giant project at the end"). Hit #2 is **Mike
Lewis, not Moore** — a live example of cross-professor contamination
(planning.md Anticipated Challenge #3). The `professor="Steven Moore"` filter
in `retrieve()` resolves this.

---

## Q3 — "How does Bartenstein prepare his lectures?"

Expected answer (planning.md): lectures are slow-paced, irrelevant to test.

```
[1] thomas_bartenstein-533   distance=0.2855
    Thomas Bartenstein (CS220): Professor Bartenstein teaches a very difficult course that he is clearly passionate about and tries to help in as many ways as he can. Classes can be boring, but that's due to the content of the material, not his lectures, which are typically very intuitive and logical. He is a very down-to-earth man who only wants the very best for his students.
    professor='Thomas Bartenstein' course='CS220' score=5 difficulty=3 date='2022-05-27'

[2] thomas_bartenstein-519   distance=0.2882
    Thomas Bartenstein (CS220): Bartenstein's teaching style is dry, with slides tailored only for his lectures, making self-study challenging. He claims to be open to questions but responds in a demeaning manner. Offered little assistance in office hours, and told me to watch C tutorials instead (not joking). Assumes prior C knowledge, and tests on topics not covered in class.
    professor='Thomas Bartenstein' course='CS220' score=1 difficulty=5 date='2023-12-18'

[3] thomas_bartenstein-526   distance=0.2969
    Thomas Bartenstein (CS220): Lectures should teach students assuming that nobody has sat through the class before. Bartenstein acts as if his students know everything already. The lectures are painfully boring and useless. His slides are oversaturated. He shows code snippets and doesn't explain enough at all. Who is he teaching? CS 520? Get out of here. Oh, and he's very rude!
    professor='Thomas Bartenstein' course='CS220' score=1 difficulty=5 date='2023-05-19'
```

**Observation:** Strongest result of the three — all hits are Bartenstein/CS220
with tight distances (0.286–0.297) and directly support the expected answer:
dry/boring slides "tailored only for his lectures" and "tests on topics not
covered in class."
