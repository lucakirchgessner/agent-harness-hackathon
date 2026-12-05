# Example knowledge bases of the test runs

The runs in `runs/` were pipeline tests. Their decisions are test decisions (`decided_by: TEST`),
so they are kept here and not in `knowledge/`. The knowledge base of the repository starts empty:
the first real run asks every open question.

| Folder | Used by |
|---|---|
| `knowledge-test-uc1/` | `runs/uc1-20261205-164434` (first run, questions asked) and `runs/uc1-20261205-171310` (second run, nothing asked) |
| `knowledge-test-uc2/` | `runs/uc2-20261205-170220` (the agent proposed, the proposals were confirmed) |

To repeat the second-run demo without answering the questions first:

```bash
HARNESS_KNOWLEDGE_DIR=examples/knowledge-test-uc1 ./start.sh      # then: /mission uc1
```
