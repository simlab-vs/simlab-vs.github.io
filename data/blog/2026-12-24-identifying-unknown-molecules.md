## Naming the unknown: from mass spectra to molecules in food

author:  Francesco Rubbo
tags:    AI × Science & Engineering, Life sciences & Chemistry, Mass spectrometry
summary: Mass spectrometry detects far more molecules in a sample than anyone can name. We built a machine-learning system that proposes structures for the unknown ones and finished 67th of 7,275 participants in the Enveda CASMI 2026 challenge. Here is how it works, where it still fails, and what it would take to apply it to food.

A single run of liquid chromatography–mass spectrometry (LC-MS) on a food sample yields many signals 
without a match in the laboratory's reference library. Any of them could be
a harmless plant metabolite, a flavour compound, a product of processing, or a contaminant.
Until a signal is matched to a molecular structure, it is hard to assess its risk or quantify it reliably.

Food chemistry has no shortage of such molecules. A 2019 perspective in *Nature Food* counted more
than 26,000 distinct biochemicals in food, most of them not systematically quantified, and
called them the "dark matter" of nutrition
([Barabási et al.](https://doi.org/10.1038/s43016-019-0005-1)).

[Enveda CASMI 2026](https://secure.businesswire.com/news/home/20260915334355/en/Enveda-Is-Launching-the-Next-AlphaFold-Contest.-This-Time-to-Solve-the-Structures-of-90-of-Biological-Molecules-That-No-One-Can-Identify.),
an open competition on identifying molecules from their spectra, was a chance to test how
far machine learning can take this problem. We finished in the top 1%. The test molecules
were natural products, not food samples, but the question is the same: *what is this
molecule?*

## The task: from spectrum to structure

In tandem mass spectrometry (MS/MS), the instrument isolates a molecule, breaks it apart and
weighs the fragments. The competition provided such spectra for about 400 undisclosed
molecules and asked for up to 25 candidate structures for each, best guess first.

What makes a molecule hard to identify depends on how much is already known about it. The
test mixed three situations, each with a counterpart in a food laboratory:

| Situation | What is available | A food example |
| --- | --- | --- |
| **Known, with spectra** | Public reference spectra of the molecule | A regulated residue or a common metabolite |
| **Known, without spectra** | The structure is in a public database, but no spectrum is | A documented plant compound that nobody has measured and shared |
| **Novel** | Nothing: the molecule is in no public database | An undescribed product of processing or fermentation |

Conventional library search only covers the first row. Our system is built to cover all three.

## How the system works

<figure>
  <img src="assets/blog/casmi-pipeline.svg" alt="Diagram in four steps. MS/MS spectra of one unknown molecule feed four sources of candidate structures: a focused library of 1.1 million structures, 92 million further PubChem structures, close variants of library hits, and a generative model that proposes new structures. All candidates are scored by the same models: simulated fragmentation, a neural fragmentation model, a spectrum encoder, and structural plausibility and library match. A ranking step then orders them into a list of up to 25 structures." />
  <figcaption>Four sources propose candidates, the same models score all of them, and a ranking step produces the final list.</figcaption>
</figure>

### Proposing candidates

Each molecule gets one pool of candidates whose mass is within 10 parts per million of the one
measured from the spectrum. Four sources contribute to the pool:

- **A focused library** of about 1.1 million molecules, mostly natural products and
  well-documented compounds, assembled from the competition's training data and public
  databases. We search it with a neural network trained to match spectra to structures,
  so a candidate does not need a reference spectrum.
- **The rest of PubChem**, 92 million more structures, searched the same way. It covers far
  more chemistry, but most of it is irrelevant to a given sample, so we keep it separate to
  avoid crowding out the more plausible candidates.
- **Close variants** of the library hits, one chemical edit away: 
  addition or removal of a methyl group, an added oxygen, an attached sugar. 
  These are typical biological modifications;
  we found that a single edit could reach 53% of the novel natural products in one of our validation sets.
- **A generative model** that writes new structures directly from the spectrum, for
  novel molecules that are not listed in any database.

### Scoring them

Every candidate, whatever its source, is then described by the same 52 features. The most
informative ones come from *forward models*, which turn the question around: if this
candidate were the right one, what spectrum would we expect to see?

We built two forward models for this project. 
The first is mechanistic: it cuts the candidate's bonds, estimates which fragments are likely to form,
and computes the likelihood that the candidate would yield the observed spectra. 
The second is an end-to-end neural network. On drug-like molecules it separates structures
with the same formula better than the mechanistic model (AUC of 0.88 against 0.81), but the
two make different mistakes. Replacing the first with the second lowered our score, while
using both raised it.

### Ranking them

One learned model (LightGBM) orders the candidates based on these 52 features.

That order is meaningful among candidates of the same kind, but known, documented and novel
candidates also compete with each other for the same 25 places. We settle this in a separate
step. From the ranker's scores and the quality of the best library match, a small classifier
estimates how likely the molecule is to be known, documented or novel. Each candidate's final
position then depends on two probabilities multiplied together: that the molecule belongs to
the candidate's category, and that the candidate is the right answer if it does.

The classifier also needs a starting assumption: how common each category is before
looking at the spectrum. Our validation data could not tell us the proportions in the test
set, so we tuned this assumption on the public leaderboard. A food laboratory could set it
from experience, since a routine residue screen and an exploratory study of a fermented
product call for different expectations.

## Knowing whether it works

The hardest part of the competition was to build a reliable benchmark. In our first validation set, every
novel molecule happened to come from a different type of instrument than the test data. A
model could score well by recognizing the instrument, without learning any chemistry.

We rebuilt the evaluation around three rules, which apply to any project of this kind:

- **Remove close relatives.** When a molecule plays the role of an unknown, its near neighbours
  must leave the training data too. Otherwise "novel" only means "slightly different from
  something already seen".
- **Check identity carefully.** The same molecule can be described in several ways. An
  early version of our benchmark leaked 44 answers through this gap, thus inflating evaluation scores.
- **Test on another laboratory's data.** We built a second validation set from a public
  library measured on the same family of instruments (timsTOF) as what Enveda
  used to build the competition's test set. The natural products without reference spectra 
  from this library gave us a validation set
  whose score moved in the same direction as the competition score.

This discipline is what enabled consistent progress in the competition, without overfitting
to the public leaderboard. At the end we were one of the few top teams for which the public score matched the private one.

## Results

The competition scores each answer by its position in the list: 1 if the correct structure
comes first, 1/2 if second, 1/3 if third, and 0 if it is not among the 25. The average over
all molecules is the *mean reciprocal rank* (MRR). Our best submission reached 0.409 on
both the public and the private leaderboard, up from a public score of 0.253 for our first
retrieval model.

<figure>
  <img src="assets/blog/casmi-progress.svg" alt="Bar chart of the public leaderboard score after each of 15 steps. Retrieval 0.253; better spectrum encoder 0.273; mechanistic forward model 0.302; close variants and structural prior 0.338; stricter benchmark 0.331; spectral library matches 0.342; better noise model 0.355; learned ranking 0.360; more encoder features 0.370; generated candidates 0.378; PubChem candidates 0.387; one unified ranking 0.381; neural forward model 0.388; better choice of generated candidates 0.402; explicit novelty assumption 0.409." />
  <figcaption>Public leaderboard score (MRR, higher is better) after each step. The two grey steps lowered the score on purpose: one for a stricter benchmark, one for a simpler system.</figcaption>
</figure>

No single model explains the result. The largest gains came from proposing more candidates,
simulating their fragmentation and learning a better match between spectra and structures.

## What it cannot do yet

The output is a ranked list of hypotheses, not a confirmed identification. It narrows down
what a chemist has to check, and a reference standard is still needed to confirm the answer.
Two limits stand out:

- **Telling look-alikes apart.** For documented natural products without spectra, the right
  structure is usually among the candidates. When we lose points, it is mostly because
  another molecule with the same formula, but a different skeleton, explains the
  spectrum almost equally well.
- **Truly novel skeletons.** For molecules absent from every database, the generative model
  finds the right formula 99% of the time and often a related structure, but rarely the
  exact one. In our strictest test, most of these answers were never proposed at all.

Both limits point to missing data: we found only 250 natural
products measured on the competition's type of instrument in the training data. More
reference spectra of the right chemistry should help more than further tuning.

## From natural products to food

We have not tested the system on food samples yet, and we expect it to need adaptation.
Three things make us think it is worth doing:

- **The chemistry overlaps.** Many food compounds, especially those from plants and
  fermentation, are natural products, the class of molecules the competition focused on.
- **The missing ingredient is one that food laboratories have.** In-house reference spectra,
  known ingredients and archives of unidentified signals are the kind of data the public
  libraries lack.
- **Context narrows the search.** An ingredient list, a process or a supplier's
  history says a lot about which molecules are plausible. The system can take such knowledge
  into account through its candidates and its assumptions about novelty.

Possible uses include prioritizing unknown signals in contaminant screening, finding the
molecules behind an authenticity marker or an off-flavour, and characterizing what forms
during processing or fermentation.

The competition's training data is licensed for non-commercial use only. Work with a company
would therefore start by retraining the models on openly licensed libraries and the partner's
own reference spectra.

## Working together

A sensible first step is small: take a set of molecules your laboratory has already
identified, hide the answers, and measure how often the system finds them. That shows what
it is worth on your samples and your instruments before anyone commits to more.

We are looking for partners in the food industry with LC-MS/MS data and signals they cannot
explain. If that sounds familiar, we would be glad to hear from you: see
[Work with us](index.html#work-with-us).
