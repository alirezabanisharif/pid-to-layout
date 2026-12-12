# Contributing

Thank you for helping. Most useful right now:

* **real-world layout examples** (anonymised): a YAML input and what a piping designer would have done differently;
* **equipment types** (air coolers, filters, package units, tanks with bunds ...);
* **spacing rule sets** from other standards (as values with their source, not copies of the documents);
* bug reports with a small input that shows the problem.

## Working on the code

```bash
git clone https://github.com/alirezabanisharif/pid-to-layout.git
cd pid-to-layout
pip install -e ".[test]"
pytest -q
```

* Keep the inputs and outputs as plain text (YAML, JSON, SVG, DXF) that an engineer can read and review.
* New rules come with a test (`tests/test_layout.py`): one test per rule, ideally one that fails without the change.
* `*_routing_input.json` is read by other tools ([docs/data-contract.md](skills/pid-to-layout/references/data-contract.md)): add fields freely, but do not rename or remove fields without a major version.
* If an example output changes, regenerate it:
  `pid2layout skills/pid-to-layout/examples/methanol_unit_400.yaml -o skills/pid-to-layout/examples/output --optimize --iters 40000 --color yes --lines yes`

## Standards and copyrighted material

Spacing values may be cited with their source (document, edition, table). Do not add copies or scans
of standards, handbooks or company documents to the repository.
