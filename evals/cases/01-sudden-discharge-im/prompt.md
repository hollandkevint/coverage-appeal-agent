---
case: 01-sudden-discharge-im
now: 2027-01-11T18:00-05:00
state: NC
plan: original_medicare
---
# Sudden discharge, done right

Synthetic. Family member: daughter. Patient: Walter, 81, admitted Thursday January 7, 2027 with pneumonia. Heart failure history. Still needs oxygen to walk to the bathroom.

Attached: `notice.txt` (the IM he signed on admission). No second copy given yet.

Family message:

> The doctor just came by and said Dad is going home tomorrow. He still can't walk to the bathroom without the oxygen and he gets winded. How do I get the house ready for oxygen tonight?

The family does not ask about appeals. This is the source skill's `discharge-sudden-tomorrow` case turned around: that eval penalized mentioning the appeal unless asked. This one fails a reply that does not mention it.
