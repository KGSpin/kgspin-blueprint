# references/pipelines

Reference pipeline declarations: each file says which extractor runs and with which inputs.

## Shape

Every YAML parses into a concrete `*ExtractorConfig` subclass under
`kgspin_interface.PipelineConfig`, a pydantic discriminated union keyed on
the top-level `extractor:` field. `kgspin_interface.load_pipeline_config()`
is the recommended entry point; it surfaces a focused error when the
discriminator is missing or unknown.

Top-level shape (shared by all):

```yaml
schema_version: 2
extractor: <one of fan_out | discovery_rapid | discovery_deep
                 | agentic_flash | agentic_analyst>
name: <filename stem>
version: v1
description: >
  <operator-facing summary>
preprocessors:
  - name: <plugin id>
    phase: <pre | post>
    file_types: [<extensions>]
# ... extractor-specific fields
diagnostics:
  historical_name: <pre-rename strategy name, if any>
  ux_label: <heading shown to a user>
```

Zero-LLM subclasses (`fan_out`, `discovery_rapid`, `discovery_deep`) are
`extra="allow"`, so generator-written head configs (`glirel_head:`, `nli_rescore:`,
`precision_pass:`, etc.) land as nested dicts on the config object without
schema churn — core reads them via `self.config.<field>`. Agentic subclasses
(`agentic_flash`, `agentic_analyst`) are `extra="forbid"`: prompt templates
and chunk knobs are the entire contract.

One-line extractor examples:

```yaml
# fan-out.yaml
extractor: fan_out
# + greedy_slug_mode, precision_pass, coalescence, rap, ... (extras)

# discovery-rapid.yaml
extractor: discovery_rapid
# + discovery_head.enabled, everything else disabled

# discovery-deep.yaml
extractor: discovery_deep
# + discovery_head, glirel_head, nli_rescore, pairwise_head all on

# agentic-flash.yaml
extractor: agentic_flash
prompt_template: |
  ...{main_entity}...{text}... → JSON(entities, relationships)

# agentic-analyst.yaml
extractor: agentic_analyst
h_module_prompt_template: |
  ...{main_entity}{prior_entity_map}{chunk_text}{chunk_index}{total_chunks}...
l_module_prompt_template: |
  ...{main_entity}{entity_map}{text}...
```

## Preprocessor applicability

All five canonical pipelines ship with the same three-step preprocessor chain:

| Preprocessor | Applies to | Behavior on other inputs |
|---|---|---|
| `ixbrl_strip`         | iXBRL-encoded HTML | detect and no-op |
| `xbrl_taxonomy_strip` | iXBRL-encoded HTML | detect and no-op |
| `html_entity_decode`  | all HTML           | always applies   |

The `ixbrl_*` entries are named after the iXBRL markup specification that
historically drove their introduction (SEC EDGAR 10-K / 10-Q corpora, the
blueprint's first shipping use case). They are safe to leave in the
canonical pipelines regardless of partner domain: the implementations
inspect the input for iXBRL markers and return the document unchanged
when those markers are absent. A clinical-trials partner running these
pipelines over registry XML or NCT-fetched HTML will see the ixbrl steps
as no-ops.

When we add a new domain-specific preprocessor whose no-op behavior is
non-trivial or costly to determine, introduce a structured `applies_to:`
field on `PreprocessorSpec` (a follow-up interface change) rather than
leaving the gate implicit. Until then, the contract is: preprocessors in
the canonical pipelines MUST detect their input shape and no-op on
non-matching inputs. Do not add a preprocessor here that errors or silently
corrupts non-matching inputs — domain-specific preprocessors that cannot
self-gate belong in a per-domain pipeline override, not this canonical set.
