# Rules for the analysis before Test #160, written before it was run

Dec 30, 2026, Claude. Ani asked for a proper look at the data and the inputs before any model is applied. These rules were committed before the analysis started, so that inputs are not
chosen by the best backtest. What I had already seen: single-input results for 26 inputs and about 40 model versions on the same old years. That is a reason for strict rules, not an excuse.

**Data.** Company figures and returns from August 2011 to February 2017 only. Price inputs from 2001. No return after February 2017 is touched, and no company figure after March 2017.

**What is measured.** The order: on each weekly date the rank correlation between an input and the next 20 sessions, averaged over dates. t from windows that do not overlap. Two kinds of
return: per unit of swing, and "clean", with sector, market exposure, size and swing taken out. Clean returns are less noisy, so small effects show earlier. "Two halves" means up to
2014 and from 2015.

**An input stays only if**

1. it is known for at least 60% of companies overall and at least 50% in every year (figures built on operating income: 50% and 40%);
2. the SEC data hold the same figure under a standard tag;
3. fewer than 1% of its values cannot be right, after repairs that use nothing from later;
4. it does not lean on timing: read 30 days later, it keeps at least half of its order (checked where the order has t 1.5 or more);
5. it is not a copy: rank correlation below 0.80 with every input that stays. Of two copies the one known for more companies stays;
6. it does not point against its accepted reason with t beyond 2, on clean returns.

No input is kept or dropped for a good or bad backtest beyond rule 6.

**Forms** (scaling, comparison within the sector, with companies of the same size, with its own past, and the answer the model learns) are chosen once for all inputs. The plain rank against
the list stays unless another form raises the order of the whole model on clean returns, always predicting ahead, with t at least 2.5 for the difference and the same sign in both halves.

**Interactions** get in only with t at least 3 for the difference and the same sign in both halves. Trees can already build pairs by themselves.

**Trading rule** (how often, how many, how long to hold on) is chosen by cost: the cheapest rule whose result before costs is not lower by more than 0.05 points per 20 sessions.

**After the choice** the old and the new input set are compared once on old years, and that is reported whatever it shows. Then the set is locked and the unseen years are read once.
