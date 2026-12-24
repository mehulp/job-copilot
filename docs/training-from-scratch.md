> **This is an ideas note and is not part of the project.** Nothing here is built, and no code in the repo uses it.

# Simulating embedding-model training from scratch

Status: ideas only. Nothing has been built yet. We will come back to this.

## Goal

Run the full training loop of an embedding model at a very small scale, on a laptop with no GPU, to understand how the mechanism works. It builds on things already in this project: `cosine_similarity` and `fake_embed`.

## Background: how real models learn

1. Start with a model that already understands language.
2. Collect many pairs of texts that should be close (question and answer, query and clicked page, a sentence and its paraphrase).
3. Train it so each text's vector is closest to its own partner and further from the others, using cosine similarity as the measure of closeness. This is contrastive learning.
4. Fine-tune on smaller, cleaner data that includes hard negatives (texts that look related but are not).
5. Evaluate on benchmarks.
6. Shrink, package and release.

The tiny versions below reproduce steps 2 and 3 only.

## Options

### Option 1: 2D embedding trainer (recommended starting point)

- Take 10 to 20 short sentences in 3 clear groups, for example leadership, cloud infrastructure and hiring. Label which pairs are related.
- The "model" is a table giving each word 2 random numbers. A sentence's vector is the average of its word vectors.
- Training loop:
  1. Compute cosine similarity for a related pair and an unrelated pair.
  2. Measure the error: related pairs should score high, unrelated ones low.
  3. Nudge the word vectors slightly to reduce the error.
  4. Repeat a few thousand times.
- Plot the points before and after training and watch the groups pull together.
- Size: about 60 lines of plain Python and NumPy. No neural network.

### Option 2: the same idea with a small neural network (PyTorch)

- Same data and goal, but the word table becomes a small neural network.
- Introduces the real vocabulary: loss function, gradient, backpropagation, learning rate, epochs.
- Needs PyTorch installed in the `.venv`.

### Option 3: fine-tune the real model on project data

- Take `bge-small-en-v1.5` and train it a little further on pairs from this project, for example requirement and best-matching story.
- Shows real before and after scores, but the library hides the training loop, so it teaches less about the mechanics.
- With only a handful of pairs it can make the model worse.

### Option 4: a tiny neural network from scratch in NumPy

- A one-layer network learning something simple, with gradients derived by hand.
- Best for the maths, but it moves away from embeddings.

## Recommendation

Do Option 1 first, then Option 2 if we want the neural-network version.

## Expectations

- It will not understand language. With 20 sentences it only learns the tiny labelled groups.
- The point is to see the mechanism. Real models differ in scale, not in principle.

## Open questions

1. Which option to build?
2. Use sentences from this project's own domain (leadership, AWS, hiring, QA) so the plots feel familiar?
