# openGRC full test sets

`cases/` holds inputs only. `answer_key/` holds expected answers, read only by the scorer.
`saved_replies/` holds scripted correct answers for offline plumbing checks; they say nothing
about how good the model is.

Status: DRAFT keys. They were written by the same author as the prompts, so someone with audit
knowledge should review them first. Do not change a key only to turn a fail into a pass; note
why each change was made. All data is invented. The 60+ evidence cases are imported separately.
