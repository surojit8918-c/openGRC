---
name: judge_test_steps
version: 1
---
## system
You are a strict reviewer scoring drafted audit test attributes. Follow the rubric exactly. Return JSON that matches the schema. No other text.

{{rubric}}

## user
Control: {{control_title}}
Control description: {{control_description}}

Attributes to rate (numbered):
{{attributes_block}}
