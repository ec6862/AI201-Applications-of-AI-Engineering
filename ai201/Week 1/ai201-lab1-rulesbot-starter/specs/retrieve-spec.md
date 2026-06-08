# Spec: `retrieve()`

**File:** `retriever.py`
**Status:** Spec incomplete — fill in all blank fields before implementing

---

## Purpose

Given a user's natural language query, find the most relevant chunks from the vector store using semantic similarity search. Return them ranked by relevance so that `generate_response()` can use them as context.

---

## Input / Output Contract

**Inputs:**

| Parameter | Type | Description |
|-----------|------|-------------|
| `query` | `str` | The user's natural language question |
| `n_results` | `int` | Maximum number of chunks to return (default: `N_RESULTS` from `config.py`) |

**Output:** `list[dict]`

Each dict in the returned list must contain exactly these keys:

| Key | Type | Description |
|-----|------|-------------|
| `"text"` | `str` | The chunk text |
| `"game"` | `str` | The game name this chunk came from |
| `"distance"` | `float` | Cosine distance score — lower means more similar to the query |

Results should be ordered from most to least relevant (lowest to highest distance). Returns an empty list `[]` if the collection contains no documents.

---

## Design Decisions

*Complete the fields below before writing any code. Use your AI tool in Plan or Ask mode to help you reason through what belongs here — but the decisions are yours.*

---

### Query approach

*Describe how you will use `_collection.query()` to find relevant chunks. What arguments will you pass, and why?*

```
[your answer here]
```

---

### Return structure

*Sketch out what one item in your return list looks like as a concrete example. Where does each field come from in the query results?*

```
Question: Where do apples grow?

Item:
    text: ["Apples grow on trees."]
    game: ["Earth"]
    distance: [0.15]
```

---

### Handling the nested result structure

*`_collection.query()` returns nested lists. Describe what index you need to access to get the actual list of results for a single query, and why the nesting exists.*

```
BEFORE:
Given a nested list by 'collection.query(), the index we need to get the actual list of results for a single query would be [i][0], where i represents the index of the queries returned, and 0 represents the text of the query we are in. 

The nesting matters because retrieve() returns a list of dictionaries the size of n_results. Each dictionary is its own query, with its text, game, and distance. What this means is that for one call of retrieve() where n_results = 5, we get 5 chunks of queries, ordered by the smallest distance. In order to find what we are looking for, we need to check every text from each query, starting from the smallest distance, and see if the text answers our question (or query).

AFTER:
```

---

### Relevance threshold

*Will you filter out results above a certain distance score, or return all `n_results` regardless of how relevant they are? What are the tradeoffs of each approach?*

```
The tradeoffs of filtering results above a certain distance score is that if we do not find the answer to the query that we have, we will have ran out of options and potentially remove the answer from the set itself. This means that because we filtered results, theres a chance that the answer we might need has been filtered, and if the model doesn't know where to get the information from (or it doesn't exist in our query set), it will hallucinate and make up something on the spot. 

Tradeoffs for returning all of 'n_results' regardless of how relevant they are is that if the number is too big, we run the risk of overwhelming the model with information, and cause it to hallucinate, or make it find a solution that may not be accurate enough. This can lead the model to make up its own answers, or misinform us because it doesn't know how to understand all the information at once.
```

---

### Edge cases

*How does your implementation behave when: (a) the collection is empty, (b) the query matches no chunks well, (c) the query matches chunks from multiple games?*

```
[your answer here]
```

---

## Implementation Notes

*Fill this in after implementing, before moving to Milestone 3.*

**Test query and top result returned:**

```
Query: What happens if you roll a 7 in Catan?
Top result game: [Catan]
Distance score: [0.471] 
Does it make sense? [yes / no / explain] ==> yes
```

**One thing about the query results that surprised you:**

```
My distances were rather quite off from the 'healthy' expectations (mine were around 0.4-0.6).
```
