Subject: Progress update: findings so far, and where I am stuck (slides attached, v1.34)

Dear Professor [Name],

I have attached the latest slides (v1.34). Below is a short summary of what the new data show and where I am stuck. Slides 59–75 carry the details.

**What I have now**
- The main data set is rebuilt: 50 UEs with handover, 8 development seeds. Four new seeds (4208–4215) were read once, with the evaluation rules fixed beforehand. Another four (4216–4223) are being collected and should be ready around December 12–13.
- Fusion with handover-aware list checking (v2.1) lowers the collateral loss (other nodes' reports wrongly disabled) from 36.2 % to 24.5 % when one node drops a UE using its own history. However, a simple rule given the same trusted handover records and waiting one window reaches 0.11 % collateral (slide 59). So under v2.1's own timing assumption its hold step adds nothing. It only helps if events can arrive later than one window, which I have not measured.
- The rule-based defense does not reduce how often a delay attack steers decisions (the "lure rate", about 20 %). The learned defender lowers it to about 12–14 %, but on the new seeds it does so only when the attacker backs off. It does not flag the attacker more often (slide 64).
- On the new seeds, neither the learned defender (0/8 seeds) nor the simple rule (4/8) reliably keeps clean-data cost at or below the rule baseline while lowering the lure rate. The earlier claim that "a simple rule gets a similar result" was not confirmed (undecided, 3/8 vs 0/8; slide 75). A non-RL learned control mostly falls back to the rule baseline.
- Safety properties S1–S4 have no counterexample over 334 M (threshold, action) pairs, but the veto and missing-evidence cases never occurred in the tested scenarios. S5 (logging the threshold used) fails and needs a fix.
- OAI + FlexRIC integration is done at the interface level: 339/339 real E2 reports were handled, including missing reports and fields. With 2 DUs and 1 UE every decision is abstain, so this shows handling and timing, not detection.

**Where I am stuck**
1. **The main claim.** The results fit "protect decisions while keeping clean-data cost low" better than "the learned defense detects more". I do not yet know how to present the DRL part as a contribution when its extra benefit over a simple rule is not established on new data. I need your view on the main claim and on how to position DRL.
2. **Evaluation fairness.** The learned defender gets a lower average lure rate, but exceeds the clean-data cost limit in some folds. I need to decide whether the limit or the average should be the headline.
3. **Baselines.** I have no external baseline under the same conditions yet, apart from a supervised LSTM against scripted attacks. I plan to add at least one, but would like your advice on which.
4. **Remaining formal run.** The redesigned formal co-evolution run (18 groups, two Lagrange multipliers, new seeds) starts once the current job finishes and will take about 9–20 days.

**What I would like to discuss**
- Which main claim to write the paper around, and how to present the DRL results given the above.
- Whether to submit to IEEE OJCOMS, and the target date.
- Which external baseline to add.

I can send the full result notes if useful. Thank you for your time.

Best regards,
[Your name]
