"""Ablation policy NU: noise-aware split + uniform merge.

Wires NA's exponential split to the uniform fair_policies merge so we can ask
"does the split-time intervention alone change anything, or is the win entirely
in the merge?". Used in the Phase-3 RQ2 ablation alongside:

  UU = sw_fair_policies          (uniform / uniform — paper baseline)
  NU = this module               (NA split / uniform merge)
  UN = uniform_split_na_merge    (uniform split / NA merge)
  NN = noise_aware_policies      (NA split / NA merge — the full proposal)
"""

from . import noise_aware_policies as _na
from . import sw_fair_policies as _uniform

# Pair NA's exponential split with the uniform merge.
split = _na.split_exp
merge = _uniform.merge
