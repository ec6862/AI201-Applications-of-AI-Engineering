# Project 1 Planning: The Unofficial Guide

> Write this document before you write any pipeline code.
> Your spec and architecture diagram are what you'll use to direct AI tools (Claude, Copilot, etc.) to generate your implementation — the more specific they are, the more useful the generated code will be.
> Update the Retrieval Approach and Chunking Strategy sections if you change your approach during implementation.
> Update this file before starting any stretch features.

---

## Domain

<!-- What domain did you choose? Why is this knowledge valuable and hard to find through official channels? -->
The domain I chose was "Student Reviews of CS Professors at Binghamton University". I specifically chose 10 professors that I took over the years,
and had lots of reviews under their page (10+). Most of them were relatively good, but there are some bad apples with a few of them. I also took 
a few professors that had few ratings (~10), while some had more (~50+). The knowledge is hard to find otherwise as students often communicate about
their professors either in-person, online in their own conversations, or to each other. Ratemyprofessors is the only site that you are able to accurately
know what else goes on in a professor's classroom, outside of contacting students otherwise.
---

## Documents

<!-- List your specific sources: URLs, subreddit names, forum threads, or file descriptions.
     Aim for at least 10 sources that together cover different subtopics or perspectives within your domain. -->

| # | Source | Description | URL or location |
|---|--------|-------------|-----------------|
| 1 | RateMyProfessors | Mike Lewis | https://www.ratemyprofessors.com/professor/166445 |
| 2 | RateMyProfessors | Zerksis Umrigar | https://www.ratemyprofessors.com/professor/1582121 |
| 3 | RateMyProfessors | Thomas Bartenstein | https://www.ratemyprofessors.com/professor/1789308 |
| 4 | RateMyProfessors | George Weinschenk | https://www.ratemyprofessors.com/professor/1549122 |
| 5 | RateMyProfessors | David Garrison | https://www.ratemyprofessors.com/professor/556289 |
| 6 | RateMyProfessors | Jeremy Blackburn | https://www.ratemyprofessors.com/professor/2683571 |
| 7 | RateMyProfessors | Kenneth Chiu | https://www.ratemyprofessors.com/professor/932699 |
| 8 | RateMyProfessors | Lijun Yin | https://www.ratemyprofessors.com/professor/181536 |
| 9 | RateMyProfessors | Steven Moore | https://www.ratemyprofessors.com/professor/1962969 |
| 10 |  RateMyProfessors | Patrick Madden | https://www.ratemyprofessors.com/professor/140813 |

---

## Chunking Strategy

<!-- How will you split documents into chunks?
     State your chunk size (in tokens or characters), overlap size, and explain why those
     numbers fit the structure of your documents.
     A review-heavy corpus warrants different chunking than a long FAQ. -->

**Chunk size:**

     350 characters limit, so (~150 tokens). Chunk base on review boundary, with 350 char as validation check. (as a review with 50 characters could get spliced with another).

**Overlap:**

     0.

**Reasoning:**

     RateMyProfessor limits each review to only 350 characters, so this should be the max chunk size for each review. This is roughly about 60-80 words, translating to 80-100 tokens. By chunking slightly larger than that (around 120-150), it guarantees each review is captured entirely without any splitting.

     Because there is a strict limit of 350 characters, there should be 0 overlap to avoid confusing two different reviews.

     Chunk should contain:
          - professor name
          - metadata
          - course tag
          - score
          - difficulty
          - date

---

## Retrieval Approach

<!-- Which embedding model are you using (e.g., all-MiniLM-L6-v2 via sentence-transformers)?
     How many chunks will you retrieve per query (top-k)?
     If you were deploying this for real users and cost wasn't a constraint, what tradeoffs would you weigh in choosing a different embedding model — context length, multilingual support, accuracy on domain-specific text, latency? -->

Guiding questions:
- How many retrieved chunks is enough to give the LLM useful context? What happens if you retrieve too few? Too many?
     Typically around 3. If its lower than that, theres a chance there's a chunk out there that got cut off that contained the answers, but if its too much, theres a good chance the LLM will get overwhelmed with information and give a inaccurate answer.
- Why does semantic search find relevant chunks even when the query doesn't share exact words with the document?
     Because semantic search applies distance, which measures how close the chunks are to the question through key words, it's able to find the top relevant chunks.
          - meaning, not wording, determines the distance


**Embedding model:** stick to all-MiniLM-L6-v2 via sentence transformers

**Top-k:** 3

**Production tradeoff reflection:** 
     without cost, accuracy on domain-specific text would be priority. As RMP has small context, and is in English only, the only tradeoffs that would bring me to another model is whether that model can accurately distinguish better or not.

---

## Evaluation Plan

<!-- List your 5 test questions with their expected correct answers.
     Questions should be specific enough that you can judge whether the system's response
     is right or wrong. "What are good dining halls?" is too vague.
     "What do students say about wait times at [dining hall name] during lunch?" is testable. -->

| # | Question | Expected answer |
|---|----------|-----------------|
| 1 | Which professor is the best to take for CS310?| Mike Lewis, should be the only one |
| 2 | Does Steven Moore assign weekly coding homework, or is it just a few big projects? | a few projects |
| 3 | How does Bartenstein prepare his lectures? | Lectures are slow-paced, irrelevant to test |
| 4 | How are Lijun's homeworks? | Very hard, often taking hours |
| 5 | Weinschenk's 301 course, is it relevant to a CS course? | No, very long assignments and is primarily a writing course. |

---

## Anticipated Challenges

<!-- What could go wrong? Name at least two specific risks with reasoning.
     Consider: noisy or inconsistent documents, missing source attribution, off-topic
     retrieval, chunks that split key information across boundaries. -->

1. **Temporal drift — retrieval has no recency signal.** Because some professors are tenured for a longer period of time than others, their older reviews may contradict their more recent reviews (e.g. a 2015 "easy A" vs. a 2024 "tough grader"). Retrieval ranks chunks by semantic similarity, not by date, so both are equally retrievable and reach the LLM together — and the model either contradicts itself or averages them into a vague answer.
     - Fix
          - Store the review date as chunk metadata and either filter to recent reviews or instruct the model to weight them more heavily.

2. **Rating polarization skews the retrieved sample.** Documents might contain biases (1 or 5 for professor grade) because students post when thrilled or furious, rarely when neutral. A polarized section means a professor could get three 5s at k=3, while the overall average is really 2.7/5 — producing a lopsided answer that misrepresents the professor.
     - Fix
          - Retrieve a larger k value, balance across sentiment, and surface the overall rating distribution alongside the answer.

3. **Cross-professor contamination at retrieval.** Chunks are short review text, so a query like "How are Lijun's homeworks?" embeds mainly around "homework / hard," not the professor's name. Semantic search can return homework complaints about Madden or Chiu instead, since "homework is hard" sits in nearly the same place in vector space for every professor — and the model attributes the wrong professor's workload to Lijun.
     - Fix
          - Attach the professor name as chunk metadata and filter retrieval by professor.

---

## Architecture

<!-- Draw a diagram of your pipeline showing the five stages:
     Document Ingestion → Chunking → Embedding + Vector Store → Retrieval → Generation
     Label each stage with the tool or library you're using.
     You can use ASCII art, a Mermaid diagram, or embed a sketch as an image.
     You'll use this diagram as context when prompting AI tools to implement each stage. -->

========================================================================================
                      THE UNOFFICIAL GUIDE: RAG SYSTEM ARCHITECTURE
========================================================================================

 [ DATA PREPARATION PIPELINE ]
 
 +------------------------+      Raw Text       +------------------------+
 | 1. Document Ingestion  | ------------------> |      2. Chunking       |
 |  (Python json/os libs) |                     | (LangChain TextSplitter|
 +------------------------+                     | Size: 150, Overlap: 0) |
                                                +------------------------+
                                                            |
                                                   Single Review Text
                                                            v
 +------------------------+    Vector Vectors   +------------------------+
 |    4. Vector Store     | <------------------ |      3. Embedding      |
 |      (ChromaDB)        |                     |   (all-MiniLM-L6-v2)   |
 +------------------------+                     +------------------------+
             :
             : (Semantic Indexing)
             v
 [ INFERENCE / QUERY LOOP ]
 
 +------------------------+                     +------------------------+
 |       User Query       | ------------------> |      5. Retrieval      |
 | (Plain Language Search)|                     | (ChromaDB Vector Query)|
 +------------------------+                     +------------------------+
             |                                              |
             |                                       Fetched Context
             |                                       & Metadata Tags
             |                                              v
             |                                  +------------------------+
             +--------------------------------> |     6. Generation      |
                                                |       (LLM: Groq)      |
                                                +------------------------+
                                                            |
                                                            v
                                                  [[ Grounded Answer ]]
========================================================================================

---

## AI Tool Plan

<!-- For each part of the pipeline below, describe:
     - Which AI tool you plan to use (Claude, Copilot, ChatGPT, etc.)
     - What you'll give it as input (which sections of this planning.md, which requirements)
     - What you expect it to produce
     - How you'll verify the output matches your spec

     "I'll use AI to help me code" is not a plan.
     "I'll give Claude my Chunking Strategy section and ask it to implement chunk_text()
     with my specified chunk size and overlap" is a plan. -->

     1. Claude + Gemini
          - Claude will access planning.md, access chunking strategy and how it will work, and implement chunking.
          - Claude will also access retrieval approach and see what models to use, and what it will access to continue its approach.


**Milestone 3 — Ingestion and chunking:**

**Milestone 4 — Embedding and retrieval:**

**Milestone 5 — Generation and interface:**
