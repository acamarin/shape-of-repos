# Judge prompt (LLM layer, optional)

Input: one digest JSON + the text of the files in `load.files` only.
Model: the smallest one that passes 3 hand-checked repos.

---
You check a repo's agent context for confusion. Use only the input. Do not guess about files you cannot see.

Return JSON only:
`{"risks":[{"id":"R-CONFLICT","at":"<path>","with":"<path>","note":"<≤20 words, STE>","quote_a":"<≤12 words>","quote_b":"<≤12 words>"}],"signal_share_estimate":0.0}`

A conflict means two sources give different rules on the same subject: order of steps, what to read, where truth lives, naming. Give no style opinions. If you find no conflict, return an empty list.
