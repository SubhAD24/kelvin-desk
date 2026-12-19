# Kelvin Desk

An offline support queue for a three-person team. **24 messages → 21 review groups → 8 editable drafts → 0 sends.**

[Client note](CLIENT.md) · [All decisions](results.json) · [Watch the review flow](walkthrough.mp4)

![Kelvin service desk showing safety triage](preview.png)

## Run the replay

From the repository root with Python 3.10+ run `python desk.py`. On Windows, `py desk.py` works too. No dependencies, account, model or keys. Open the generated **index.html** locally in your browser. Both outputs are committed so you can inspect them immediately.

1. Start with **Safety**. Each row gives an action and the evidence available at receipt. Use the message ID to locate the original in the fictional [inbox](client-inbox.json).
2. Open **Dispatch / m15**. Compare the two earlier contacts. A shared reference links messages for review only.
3. Filter **Draft**, choose **m22**, edit the text or add a correction, then save or flag it. Export decisions before refreshing. Unsaved changes disappear on navigation. The download contains reviewed items only. Nothing is transmitted.

## Why these decisions

The brief calls this Thursday’s mail. The timestamps say Friday 11 December 2026 IST. I used the timestamps. Two of the 13 “open” tickets are closed. The export has no sender identity, thread IDs, payment records or live location.

| Example | Decision |
| --- | --- |
| m03, m20 | Closed tickets still need investigation for repeat failure and reported misconduct. |
| m08, m11 | Prioritise privacy and safety. Omit raw subject and body from generated files. |
| m04, m24 | Recognise Roman Hindi and spaced IDs. Distinguish unassigned from scheduled. |
| m12, m22 | Keep both contacts and offer one draft on the latest. Check both senders. |
| m14, m21 | Separate incomplete IDs from exact IDs absent in the export. Never autocomplete. |
| m13 | A scheduled ticket does not authorise cancellation. |

[desk.py](desk.py) indexes exact references, checks risk rules before status intent, validates the time window, then resolves related messages across the batch. Same-day visits go to dispatch. Dates are absolute. [template.html](template.html) renders the same data as results.json. Run `python -m unittest -v` for the regression suite.

## What I’d change first

Replace the batch grouping with verified customer and conversation IDs plus a fresh ticket read. Today a later message can suppress an earlier draft, and two people quoting one ticket can be grouped incorrectly. Keyword rules can miss unfamiliar phrasing or mixed requests. The demo assumes the supplied schema, unique message IDs and IST. Never substitute real inbox data in this public repo. Only the supplied fictional fixture contains raw mail.

## At 1,800 messages per week

Use read-only mailbox events, a durable queue keyed by provider message ID, retry limits and a failed-job queue. Keep originals in the helpdesk. Restrict access by role, record edits centrally and alert a named on-call owner for urgent cases. Require a final live check and a unique send record before enabling delivery. Keep a global stop switch.

Planning assumptions, not vendor prices or a forecast. At 7,800 messages per average month, model spend is $0. Allow $10–30/month for a small worker and logs if existing helpdesk infrastructure is available, excluding integration, licences and labour. At 45 seconds of review per message, review alone costs 22.5 staff-hours/week across three agents, before resolving exceptions. Time a real week and compare against baseline before claiming savings. This sample is too small to project automation rates.

## Try the shadow pilot

The original one-command replay still works. The pilot adds two independent paths.

**1. Check identity against a running service.** Start `python mock_gateway.py` and leave that window open. In another terminal in this folder run

```shell
python pilot.py --url http://127.0.0.1:8765
```

Open `private/Demo-review.html`. Six fictional contacts exercise an owner match, wrong account, unverified sender, missing thread, safety signal and follow-up. Only the last contact receives a draft. Stop the server with Ctrl+C.

For a real deployment, Kelvin must supply a trusted HTTPS endpoint and a scoped KELVIN_TOKEN environment variable. Run `python pilot.py --url https://YOUR-GATEWAY/inbox` with the actual URL. It performs one read-only GET with bearer authentication and no redirects. Each response must match [mock_gateway.py](mock_gateway.py). Supply the original inbox and export fields plus these values from authenticated systems.

| Field | Source |
| --- | --- |
| inbox.id | Stable, unique opaque message ID |
| inbox.sender_verified | Boolean from the identity service |
| inbox.verified_customer_id | Stable account ID supplied independently of the email text |
| inbox.thread_id | Provider conversation ID |
| tickets.customer_id | Owner in the service database |
| exported_at | Time of an actual fresh ticket read, including offset |

The client trusts the gateway to authenticate senders. Never derive these fields from message content. The snapshot must follow receipt and be at most five minutes old at lookup. Generated pages are historical snapshots, so refresh before acting. A failed fetch leaves existing files unchanged. Use one tenant per workspace. Protect and delete local exports under your retention policy. Never publish the private folder or downloaded reviews.

**2. Run a correction round.** In index.html choose m22, select Review, record a reason and save. Export decisions, move the downloaded file to a folder called private inside this project and run

```shell
python pilot.py --reviews private/kelvin-review.json
python pilot.py --week 2026-12-11 --reviews private/kelvin-review.json
```

Open private/Sample-review.html. The prior m22 draft is withheld. Only import lead-checked reviews. Exact wording after lowercasing, whitespace normalization and SR removal is matched by hash. A correction may only raise priority. Common wording may over-route unrelated requests. Hashes are for matching and do not guarantee anonymity. No model training occurs.

### Seven-day measurement plan

Start with a fresh gateway pull each shift. Keep sending disabled. Have a second reviewer independently label the original messages before comparing their labels with the suggested route. Include every urgent incident and a random sample of routine mail. Enter the adjudicated route, any corrections and optional measured baseline and assisted seconds. Use comparable trials and keep unmeasured times blank. Export before closing. Keep the original predictions fixed during evaluation and apply reviewed corrections to the next batch.

Pass the seven daily files together after --reviews and replace the week date with the first date in IST. The last file wins for repeated source/message IDs. Results are grouped by source and receipt date. Agreement measures matching routes among reviewed messages only. Inspect every missed urgent ID. Savings sum baseline minus assisted seconds for paired entries only. Negative values mean slower handling. Neither route agreement nor a simulated week establishes safe automatic delivery.

The tests generate 2,100 messages across seven dates using ten case types including Roman Hindi, Devanagari fallback, mixed intent, invalid slots and ownership mismatches. This checks repeatability at weekly volume. Real language coverage, accuracy and productivity remain unmeasured.
