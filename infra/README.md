# Terraform in this repo

| Folder | What it is | In use? |
|---|---|---|
| `console/` | The console's service, and the dev copy of the site | Yes |
| `track_record/` | The public address, its bucket and the daily record job | Yes |
| `bootstrap/` | The bucket and lock table that keep Terraform state | Yes: the console's state is kept there |
| `platform/` | A draft of a shared network, Postgres, containers and sign-in | **No.** No code here uses it, CI does not check it, and it holds no claim about what runs |
| `environments/` | Settings for `platform/` | No, for the same reason |

`platform/` mentions Postgres with checkpoints, memory and pgvector. That is a design. This repo has no Postgres code: its
state is in SQLite files on a laptop and in DynamoDB for the public console.
