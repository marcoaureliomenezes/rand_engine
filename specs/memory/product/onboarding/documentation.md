---
slug: documentation
title: Documentation site, llms.txt and agent skill
tldr: "Strict-built docs, README, llms.txt and Agent guidance cover APIs, tutorials, compatibility, migration, support and security routes."
summary: "Zensical builds an isolated site from Markdown and public docstrings, deployed to GitHub Pages from master only; README becomes the site home; every other page carries its own search description; rendered references and five tutorials cover package use; one compatibility guide covers tested boundaries, migration and recovery; llms.txt indexes rendered guides, the mirrored canonical skill and all six starter resources; and canonical contribution and security files route support and private reports."
tags: [docs, site, llms-txt, agent-skill, readme]
sources:
  - docs/**
  - mkdocs.yml
  - rand_engine/llms.txt
  - context7.json
  - README.md
  - skills/**
  - .github/workflows/docs.yml
  - scripts/docs_site.py
---

## Site

- Zensical builds `mkdocs.yml` for the `https://marcoaureliomenezes.github.io/rand_engine/` GitHub Pages target. Mkdocstrings renders numpy-style docstrings; the main reference follows `rand_engine.__all__`, and separate destinations render the returned writer classes and the caller-facing exception family ([[public-api]], [[writers-and-streaming]]).
- Navigation: Home (the README, copied at build), Getting started and Agent context, Compatibility and migration, five Tutorials, How-to guides, a Reference group for the main API, returned writers and errors, Explanation, a factual Comparison, Benchmarks, Contributing and Security ([[benchmarks]]).
- The comparison page uses primary sources to distinguish rand-engine, Faker and dbldatagen by execution model, output, relationship support and deployment fit. It separates the internal same-runner regression authority from one bounded CI observation whose two exact workloads, pins, runner, validation, raw samples, medians, setup costs and retained artifact are stated in full, and states each workload's measured result: rand-engine's median 4.8× lower than Faker's on 100,000 dictionaries, dbldatagen's 2.6× lower than rand-engine's on 1,000,000 Spark rows. It claims no production throughput, universal speed or statistical significance.
- Getting started maps the five runnable scaffolds to their command, filename, run command, prerequisite, observable outcome and tutorial. Each tutorial includes its case file verbatim, the same bytes `rand-engine get-started <slug>` writes; a separate Agent-context section explains the sixth starter and its `AGENTS.md` output ([[get-started-cli]]).
- The DataGenerator method guide states the date rules the engines apply — the supported directives, a bound that does not parse under `date_format` read as `%Y-%m-%d`, and the refusal of a bound that carries a timezone — with a runnable example ([[generation-methods]]).
- Compatibility and migration is the canonical path for the package range versus tested Python set, optional Faker and caller-supplied Spark/Java requirements, platform and engine feature boundaries, concrete migration actions and symptom-to-recovery guidance.
- One preparation authority copies tracked source into a caller-owned build input and emits a byte copy of `rand_engine/llms.txt` at the site root, raw Markdown, starter resources and a byte copy of the canonical skill. The workflow renders the isolated input with Zensical and combines its HTML with those prepared resources; neither step mutates the tracked documentation tree.
- Preparation publishes the tracked text as written: installs are ordinary PyPI commands and own-project source routes name the principal branch.
- Every navigation page but Home opens with a front-matter `description` of 50 to 160 characters, distinct from the others and from `site_description`, which covers the generated Home; the rendered page's `<meta name="description">` is that description. The Benchmarks page takes its description from its generator ([[benchmarks]]).
- `context7.json` at the repo root titles the project `rand-engine` for Context7, indexes `docs` and excludes `specs`, `tests`, `benchmarks` and `evals`.
- The docs workflow runs the strict build, which fails on a broken internal link, on pull requests to `development` and `master` and on pushes to `feature/**` and `master`. Only a push to `master` uploads the site and deploys it through the bounded `pages-public-site` queue. `site/`, `.cache/` and the generated `docs/index.md` are ignored build products.

## Landing README

- In order: one need sentence, PyPI, Python, license and CI badges, the install lines, three examples — a table with a null rate, a parent and a child table joined by `pk`/`fk` with an orphan count of 0, a dict stream for a queue producer — each followed by the output it prints, a which-tool table, five runnable starters plus the optional Agent context, and documentation and support routes; it links the skill and holds no method reference table.
- The need sentence, with no digit and no link, states test data for pipelines from one Python dict: a pandas DataFrame, related tables whose foreign keys match, files or a dict stream, the same rows for the same seed.
- The which-tool table has one row for rand-engine and one each for Faker, Mimesis and dbldatagen, each linking that tool's own repository. Above the starters the README carries no duration, ratio or run id; one line links the comparison page for scope and benchmarks.
- The README, Getting started and the Faker tutorial install Faker as `pip install "rand-engine[faker]"`. The Faker case file carries no install command and points readers to Getting started.

## llms.txt and the agent skill

- `rand_engine/llms.txt` is the one tracked source: the wheel ships it and the site serves it byte-equal at `/llms.txt`. The `pyproject.toml` project URLs `llms.txt` and `Agent skill` and the Agent starter name its published copy and the skill's ([[public-api]]). It links rendered guides and references, compatibility and migration, canonical contribution and security files, the agent skill, the Agent context resource and all five runnable case files. Its site routes correspond to navigation destinations; preparation publishes the raw resources and the skill copy that machine readers follow.
- `skills/rand-engine/SKILL.md` carries Agent Skills front matter (`name: rand-engine`, a `description` saying when to use it) and covers the complete catalog-backed method inventory, engine outcomes, the RandSpec grammar, builders, event-time `pk`/`fk`, file and SQLite sinks, Spark key parity, normalized record streams, `rand-engine get-started` and errors ([[generation-methods]], [[rand-spec-grammar]], [[templates-and-examples]]). It points to compatibility, contribution and security authorities and explains the opt-in Agent starter without duplicating them. It lives in the repo, never in the wheel.
- `CONTRIBUTING.md` gives public setup, tests, strict docs build, a repeatable adoption sample and GitHub Issues intake. `SECURITY.md` sends potential vulnerabilities to GitHub's enabled private-reporting route and ordinary bugs to Issues, with no email, SLA or bounty.

## Executed docs

- Runnable `python` blocks of the README, each Markdown page under `docs/` and the skill run in order in a temporary directory; each runnable README block is followed by a `text` fence equal to what it prints. A `python no-run` fence is reserved for the Kafka producer, each tutorial's case-file include and the skill's Spark blocks; separate contracts execute the packaged cases.
- Documentation contracts derive method parameters from `METHOD_CATALOG`, Spark outcomes from live validation, returned-writer and error inventories from their classes, factory inventories from the example classes, and starter resource, filename and kind partitions from `CASES`. README and `llms.txt` links resolve, and the strict site build validates internal routes. The public texts — README, `llms.txt`, the CLI starter descriptions, the Faker case, the explanation, recipes and comparison pages, `site_description`, the skill, the package Summary and the repo `AGENTS.md` — are scanned outside code spans and fences for an unmeasured speed word (`fast`, `very fast`, `fastest`, `slow`, `NumPy speed`). No release-candidate version string appears in `docs/`, `README.md`, `rand_engine/llms.txt` or `skills/`.
