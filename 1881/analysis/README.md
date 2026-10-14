# Health in the North-Western Himalayas: making connections in the 1881 Census

**This folder:** code and outputs that connect places, diseases, healers, beliefs,
diet, caste, environment and the state in the **1881 Census of the Panjab**
(Denzil Ibbetson; six volumes). The code doesn't depend on the year: the same
scripts will run on the 1931 and 1961 corpora, so the three years can be
compared on the same terms (see section 6).

---

## 1. Main findings (1881)

1. **In 1881, health in the hills is written about as a comparison, not as
   ethnography.** Disease and infirmity words occur 11.4 times per 10,000 words
   in sections that compare hill and plains districts. In sections about the
   hills themselves the rate is 1.2. When Ibbetson writes *about* the hills,
   he writes about caste, gods, Buddhism, polyandry and isolation. When he
   writes about disease, he ranks districts against each other.
2. **The hills have their own disease profile: more leprosy and
   deaf-mutism, far less blindness, and no extra insanity.**
   Figures are from the census abstracts, transcribed by hand from the
   recovered pages and checked (`09_infirmities.py`). Medians per 10,000 for
   15 hill units, 7 foothill and 26 plains:

   | 1881, per 10,000 | hill | foothill | plains | hill ÷ plains | rank correlation with altitude |
   |---|---|---|---|---|---|
   | leprosy | **17** | 5 | 2 | **8.5×** | **+0.76** |
   | deaf-mutism | **25** | 13 | 9 | **2.8×** | +0.52 |
   | blindness | **17** | 48 | 57 | **0.3×** | **−0.71** |
   | insanity | 4.5 | 5 | 4 | 1.1× | −0.17 |

   - **Leprosy:** the Hill States had 25 lepers per 10,000 against 4 in British
     territory (Abstract 141). Ibbetson: "first the hills, then the submontane
     districts, then the Eastern Plains, and last of all the Western Plains"
     (p. 418).
   - **Deaf-mutism** tops out in Chamba (48), Kangra (42), Bashahr (38) and
     Nahan (35). Together with goitre and cretinism, "specially prevalent in
     the hills" (p. 411), this is consistent with iodine deficiency, though
     the census does not say so. Deaf-mutism and leprosy rise and fall
     together across districts (Spearman ρ = 0.64).
   - **Blindness** is the reverse: the hill states sit at the bottom of the
     list. Ibbetson's explanation is environmental: the plains' "dust-laden
     hot winds" and glare, versus the hill districts "in which rainfall is
     heavy and tree-clad mountains subdue the glare" (p. 413). He names
     small-pox and ophthalmia as the main causes.
   - **Insanity:** the prose says it is "next most common in the hilly
     districts" (p. 411), but the district figures show no hill excess. The
     top units are south-western plains districts plus two hill states
     (Chamba, Nahan). Here the data correct the text.
   - **Hazara** (counted as hill, as agreed) behaves like the plains on every
     infirmity (deaf-mutism 8, leprosy 4). The "hill" effect belongs to the
     Kangra–Simla–hill-states Himalaya.
3. **Registered mortality shows no hill penalty, but that likely reflects
   incomplete registration in the hills rather than better health.**
   - Table L median death-rates for 1868–81 are 22 per 1,000 for hill
     districts (Kangra 22, Simla 24, Hazara 16), the same as the plains
     median of 22.
   - Ibbetson himself warns that registration is incomplete (§182, p. 92)
     and that the hill states' census "was probably less accurate than that
     of any other part of the Province" (p. 411).
   - Of 6 million registered deaths, 4 million were put down to "fever" and
     only 100,000 to cholera (§190).
   - So equal *registered* mortality cannot be read as equal health. This is
     a source-criticism point to carry into the 1931 and 1961 comparison.
4. **Within the hills, altitude zone is what divides the region.**
   - In Table A, with rows checked by arithmetic, the outer-hill tahsils of
     Kangra are as dense as the central and eastern plains: Kangra 205,
     Nurpur 205 and Dera 242 persons per sq. mile, against 144–770 in those
     plains (the arid western plains fall to 42–119).
   - Kulu (which then included Lahul and Spiti) has **17**.
   - Words for altitude and cold are 4–6× more frequent in hill passages.
   - This supports the project's choice of villages from different
     altitude zones (Tandi in Lahul vs Chaupal in the Simla hills): the
     outer and inner Himalaya were different worlds in 1881.
5. **Mentalités: in the hills, illness is a matter of deities and witchcraft.**
   - Belief vocabulary (spirits, evil eye, sacrifice, oracles) is **3.6× more
     frequent** in hill passages (11.7 vs 3.2 per 10,000 words).
   - "All misfortune or sickness is attributed to the malice of some local
     deity or saint"; in an epidemic in the Hill States, the *chela*
     (oracle) "fixes under inspiration upon some woman as the witch in
     fault" (§238).
   - Goats are marked as scapegoats "in times of great sickness", and iron
     is the safeguard against the evil eye (§229).
   - "The Hindu of the hills worships the devils and deities of the
     aborigines" (§210).
6. **The colonial state is almost absent from hill health.**
   - Of the healing-practice mentions that are coded traditional or
     state-introduced, state ones (dispensary, vaccination, sanitation,
     registration) are **1% in hill passages (1 of 101)**, 10% in mixed
     passages and 13% in plains passages.
   - Where the state does appear, it is credited with results: Ibbetson
     attributes the fall in blindness since 1868 (seen in 29 of 32
     districts) to "the spread of vaccination and the greater facilities now
     afforded for medical treatment", including "our operation for cataract"
     (§823, p. 414). The median male blindness rate fell by 13 per 10,000
     between 1868 and 1881. Access was gendered: the decline was weaker among
     women, which Ibbetson puts down to "the reluctance which natives feel to
     bring their women to our dispensaries" (same page).
   - Dispensaries co-occur with railways (PMI 3.4) and schools (PMI 2.9): state
     medicine travels with infrastructure.
   - Railways are a plains word: 13.9 per 10,000 words in plains passages
     against 2.9 in hill passages, and one of the words most distinctive of
     plains passages (log-likelihood 32.6).
   - Words for isolation and inaccessibility are 5× more frequent in hill
     passages.
   - This is the 1881 baseline of uneven development against which the 1961
     dispensaries and roads (e.g. Chaupal still without a road link) can be
     measured.
7. **Caste: one sharp caste–altitude–disease link; otherwise belief, not
   disease.**
   - The hill castes are highly hill-specific: Dagi/Koli 43.6 vs 0.3 per
     10,000 words, Kanet and Gaddi absent from plains passages, and
     Bhot/Tibetan 12.7 vs 0.2.
   - Mostly they co-occur with spirits, sacrifice and deotas (PMI 1.6–3.4).
   - The one disease link is goitre, and it is caste- and zone-specific.
     Quoting the Kangra settlement reports, Ibbetson contrasts the Rathis of
     "the more secluded hills", "a robust and handsome race", with the
     **Ghirths** of the irrigated valleys: "his body is stunted and sickly;
     goitre is fearfully prevalent among his race" (§457, p. 254). The
     Ghirths are "short in stature, frequently disfigured by goitre … dark
     and sickly in complexion" and "constantly seized for begar, or forced
     labour" (§492, p. 273). Ghirth ↔ goitre has PMI 5.4.
   - This is the 1881 seed of the caste-differentiated health argument:
     caste, altitude zone, coerced labour and disease tied together in the
     source itself.
   - The recovered leprosy page has the clearest caste–disease hypothesis in
     the report. Ibbetson suggests the districts are "roughly speaking
     arranged in this list in order … with respect to the number of the
     carrion-eating castes among the population", and asks whether "the
     feeding on dead animals" has "anything to do with the disease". He adds
     that "it may be the poverty and dirt in which these people live" that
     produces it, "lepers generally belong[ing] to the lowest classes" (p. 418).
     This is the colonial version of your Chamar-and-dead-cattle argument:
     a hypothesis he says "would be easily tested by classification of known
     cases of leprosy according to caste", which the 1881 tables never did.
   - Lohar exposure is not discussed in 1881, so it still has to come from
     the 1961 village surveys and the 1931 tables.
8. **Diet is nearly invisible in 1881.**
   - Buckwheat: 0 mentions. Barley: 1.
   - Hill passages do record meat and liquor ("both men and women of all
     classes eat meat … spirits and fermented liquids are commonly drunk",
     Kulu, §238).
   - The longue-durée diet evidence must come from the 1961 surveys and the
     district gazetteers.
9. **Everyday sickness = fever. Coughs and colds were not counted.**
   - Registered deaths 1867–80 have only four headings: fever, small-pox,
     cholera, "all other". Fever is **56–71 %** of all registered deaths every year.
   - There is **no respiratory, cough or cold category in 1881**. Those deaths
     sit inside "fever" or "all other". Respiratory disease can only be traced
     from 1931 on.
   - The worst years were **1878 and 1879** (provincial death-rates 36 and 38
     per 1,000), following scarcity, with high wheat and gram prices.
   - Check: the table sums to 5.7 million deaths and 3.7 million fever deaths
     for 1868–80, which matches the text's "six million" and "four millions"
     (§190). Cholera, however, sums to 57 thousand against the text's 100,000,
     which is flagged as a source inconsistency.
10. **Medical treatment: few dispensaries, and mostly indigenous healers.**
   - Dispensaries: **41 → 92 → 121 → 184** (Abstract 20, 1863 to 1878–80).
   - Patients: **261,527 → 1,368,429**, which is 5,100–7,400 per dispensary.
   - Census occupations (§759): **4,531 baids/hakims**, **11 oculists** and
     **590 leech-appliers**. Full figures are in Table XII, in Appendices A/B,
     which are not in the collection.
   - §823 records vaccination and cataract couching, and that women were
     seldom brought to dispensaries.

---

## 2. Data used and coverage

| Source (1881) | In corpus | Used for |
|---|---|---|
| Results (pp. 1–421): Ibbetson's report | **353 / 421 pages (84%)**, incl. 7 infirmity pages recovered by hand | all text analysis |
| Operations | 72 / 72 | text (census procedure) |
| Instructions issued (Appendix D) | 26 / 26 | text (how infirmities were to be recorded) |
| Supplementary Tables (Appendix C) | 31 / 31 | Table A (tahsils), Table L (death-rates) |
| Preface (table of contents), Rough Vernacular Index | complete | excluded from text analysis (they only list topics) |

## 4. Methods and tools

| Step | Script | Method | Tools |
|---|---|---|---|
| Gazetteer | `config/places.csv` | 73 places with spelling variants (Kángra, Kulu/Kullu, Bashahr/Bushahr …), region (hill / foothill / plains / frontier), altitude zone, approximate altitude, 1881 parent unit and 1961 successor. Includes Hazara, Murree and Dalhousie as hill places, and generic phrases ("the hills", "hilly districts", "Himalayan") as their own entries | hand-built; regex |
| Concept lexicon and coding scheme | `config/concepts.csv` | 70 concepts in 13 categories, each pre-coded `traditional`, `state` or `neutral` (the proposal's "traditional vs state-introduced" coding) | hand-built; regex |
| Units | `01_passages.py` | Text split into **Ibbetson's numbered sections** (one argument each). Units are split at missing pages; tables and contents pages are excluded. Every place and concept mention is recorded, and each section is classed hill / mixed / plains by its share of hill place mentions | Python `re`, accent folding (`unicodedata`) |
| Frequencies | `02_frequencies.py` | Mentions per 10,000 words and % of sections, by chapter and context. **Keyness** of hill vs plains passages by Dunning's log-likelihood (G2 > 10.83 means p < 0.001), the measure AntConc uses | `collections.Counter`, own G2 |
| Close reading and coding | `03_kwic.py` | **Keyword-in-context** concordance (1,345 lines) with citation, places in the same sentence, an automatic code and an empty `code_manual` column for your own coding | sentence splitting, regex |
| Connections | `04_cooccurrence.py` | **Co-occurrence** within sentences (place ↔ concept) and sections (concept ↔ concept), scored by **PMI**; network exported for Gephi plus a figure | `itertools`, `networkx`, `matplotlib` |
| Tables | `05_tables.py` | Table A: every figure checked by **males + females = persons**; OCR comma errors repaired *only* when the repair makes that sum exact; density accepted only when two sources agree. Table L: **robust medians** per district. Table labels are matched to the gazetteer with fuzzy matching (`difflib`) to cope with OCR spellings ("Kiulu" → Kulu) | arithmetic checks, `difflib` |
| Joining text and tables | `06_place_profiles.py` | One profile per hill or foothill place: text links + table figures + zone + 1961 successor, i.e. a row that lines up across years | joins on `place_id` |
| Reading lists | `07_evidence.py` | Sections ranked per theme (epidemiology, medical care, mentalités, diet, caste–health, environment, connectivity) with the matching sentences highlighted | |
| Source criticism | `08_coverage.py` | Missing pages per volume and chapter | |
| Infirmity statistics | `09_infirmities.py` | Hand-transcribed census abstracts (58 districts and states × 4 infirmities, 1881 and 1868) with three automatic transcription checks; region medians, **Spearman rank correlation** with altitude and between infirmities, 1868→1881 change | own Spearman (ties handled), `matplotlib` |


## 7. Caveats

- **OCR.** Text and tables come from OCR of 140-year-old print. Counts are
  approximate; every claim should be checked in the KWIC or evidence files
  and then against the page image.
- **Missing pages** (section 2) bias the caste chapter downward; the
  infirmity chapter is now complete.
- **Infirmity rates are census returns**, not diagnoses. Ibbetson trusts
  the male figures more than the female ones (§816), counts idiots with the
  insane, and suspects that "deaf-mute" was under-reported among young
  children. Part of the 1868→1881 fall in leprosy may be "more careful
  discrimination … of real leprosy from mere dermal discoloration" (§831).
- **Places vs talk about places.** "Hill passages" are passages in which hill
  places dominate the place mentions. Generic phrases ("the hills") can
  occasionally mean the Salt Range or the frontier hills; Hazara, Murree and
  Dalhousie are counted as hill, as agreed.
- **Lexicon choices are interpretive.** The traditional/state codes and the
  concept lists are a first pass; correct them in `config/` and re-run (it
  takes about a minute).
- **Approximate altitudes** in `places.csv` are representative heights of
  each unit's main settlement, used only for zoning. Districts like Kangra
  span 300–6,000 m.
- **Registered ≠ actual.** Death-rates and infirmity counts measure what the
  colonial state recorded. Their gaps are themselves evidence about the
  state's reach.
