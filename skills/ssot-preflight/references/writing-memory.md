# Writing for a cold reader

Write for a newcomer, whether the next agent or a person delegating without reading code.

- **Lead with the situation.** Explain who acts, why, current governing truth and active boundaries before mechanisms, names, paths and commands; cold pointers/history come last. Entries must explain the current path, user-visible result and main boundaries themselves; links supply depth.
- **Make it delegable.** For anything a reader might hand to an agent, say what result they should see, what evidence would show it, and when to stop and ask.
- **Use plain words.** Explain project terms positively where first needed; glossary links add depth. Repeat definitions in context only with consistent meaning. Preserve identifiers, enum values, commands and quotes exactly across languages.
- **Explain in prose, look up in tables.** Paragraphs carry reasons, causes, and consequences. Use tables for lookups and comparisons. If a cell needs a sentence of reasoning, that reasoning belongs in a paragraph.
- **Be concrete.** One real example ("a retry after a gateway timeout") makes a rule easier to apply than an abstract description does.
- **State the scope the code has.** Use absolutes only with domain evidence; otherwise state defaults, platform, conditions and exceptions. Omitted conditions mislead.
- **Keep one fact in one place.** Link instead of copying. When you change a fact, search routed owners, `SSOT/`, agent instruction files, and repo-local project skills (check hidden `.*/skills/` folders directly, excluding externally managed bundles) for older statements of it and update or link them when authorized, or report the drift.
- **Write in the declared language.** Use the README's `language`.
- **One paragraph, one line — kept short and atomic.** Do not break a paragraph or a list item across lines to fit a width: editors wrap text themselves, and hard breaks create ragged lines or stray CJK spaces. Keep each paragraph to one point (~2–4 sentences, ~400–600 characters) on a single line; break multi-condition rules, sequences, or lists into separate short paragraphs or one-item-per-line bullets instead of appending onto `>1,000`-character walls that trigger tool truncation and noisy diffs.
- **Make diagrams parse.** In Mermaid diagrams, write comments with Mermaid's own `%%` syntax, never `<!-- -->` inside the fence, because Mermaid rejects HTML comments.

### Checking behavior claims

For each behavior claim this batch adds or broadens, check the wording itself before the structural checker:

1. Read the final changed passages. Copy each new or broader behavior sentence verbatim into scratch or tool input, keeping its input types, conditions and words such as "all" or "only".
2. For human decisions, apply [human-decision evidence](memory-model.md#human-decision-evidence); for creative or research claims, check the canonical text or original sources and state unverified portions. For software behavior, find the code condition that would make that sentence true. Name the value the condition tests. When a guard tests a derived value, name that derived value in the sentence. Being convertible does not make an input satisfy the converted value's condition: a positive input can become zero during integer conversion.
3. For software behavior, choose an input the sentence includes that might fail that condition. Run it and compare the result with the exact sentence, recording the claim, input and outcome together in scratch or tool output. A before/after differential checks preservation; it does not establish a new generalization's truth.
4. Correct or narrow unsupported wording, or state what could not be checked. Carry the checked conditions into the final response too.

Finish when every new or broader claim in the final saved text is matched to domain evidence and readback, or explicitly qualified as unchecked; software behavior claims additionally need their condition and probe result. A later wording change reopens only that sentence. Check this batch's claims, not every unchanged document. Scratch evidence belongs to the task, not a new SSOT ledger.


Length is not the goal in either direction. Write as much as a newcomer needs to understand the point, and nothing that only restates the code.
