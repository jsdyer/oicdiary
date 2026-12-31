# Order in Council Diary

Explore public Canadian Orders in Council by subject, approval date, department or legal authority. [Six worked examples](https://coolcode.ca/oicdiary/examples/) pair plain-language notes with official documents.

Open https://coolcode.ca/oicdiary/

<!-- coolcode:guide -->
Open the Yukon cold wave example. The January event and the November approval have different dates. Choose the same legal authority to browse other emergencies. For a second route, open the railway repeal in the worked examples, then choose the same approval date to find the replacement rules.
Topic shortcuts show counts within the selected capture. Choose a bar to narrow the list, or open a title for its summary, documents and a link to that order. In the Gazette finder, choose issues with linked orders. Search by P.C., SI or SOR number and open a match to compare dates. Choose Where dates differ to see both sources. Compare the dates on 776 orders across three years, remove the November 2026 group and trace a correction to a P.C. date.
<!-- /coolcode:guide -->

Choose a month to see approved orders in the selected capture. Counts use the current keywords, subject, department and authority. Selecting a month replaces both date filters. A dash marks months outside the collection period. The latest month can be partial.

Open an order and use Previous and Next to step through the matching decisions, including across page boundaries. Return to results opens the page containing that order. The week comparison starts on the order’s approval date and opens the separate calendar with its own coverage and no search filters.

## Sources and interpretation

The official searchable database covers 1990 onward. Each capture covers orders approved in the year of collection through the displayed cutoff. Switching captures resets the filters. The six worked examples open a fixed November 30, 2026 capture to keep the links useful across annual rollovers.

Search matches every word as a case-insensitive substring in indexed fields, including metadata and URLs. Topic shortcuts use the same matching and can include incidental mentions. Search excludes the full text of linked documents. The department codes and legal authority labels come from the source. One label can name several statutes. Approval alone cannot establish when an order took effect or whether authorized funds were paid.

The collector opens the ordinary PCO search form before submitting each quarter and keeps the same session for every numbered page of that search. Each quarter reuses its HTTPS connection where possible. Connection and read timeouts get two retries. HTTP denials stop the capture. It checks the form, same-site page sequence and date range, and stops on empty results. Review a quarter that loses at least 20% of ten or more previously published orders before accepting a replacement. It does not use an undocumented private endpoint or bypass access controls.

The weekly snapshot diary and RSS feed show additions, changed entries and absences from the selected source results. A newly observed order may have an earlier approval date. First capture establishes a baseline.

Some orders are not published because of statutory restrictions. This index reflects the public source and cannot establish the full set of cabinet decisions.

The public search can omit its Next link before the final numbered pages. Collection follows the remaining numbered links and verifies distinct order IDs within the requested approval-date ranges.

## Collection and archive

Schedule: **Weekly** (`53 8 * * 1`, UTC). GitHub schedules are best effort. Scheduled and manual runs collect, validate, commit dated snapshots and deploy. A first code push also collects if no saved dataset exists. Other code pushes rebuild the saved dataset offline.

`data/current.json` contains the latest normalized source records and metadata. `archive/YYYY-MM/*.json.gz` retains distinct captured versions; `data/history.json` lists them. Identical data checks update the check time without manufacturing a change. An initial capture is labelled baseline. Archive data is tracked in Git and does not expire with Actions artifacts. The site has snapshot selection, filtering, source detail, CSV export and an RSS change feed.

The default build needs no network. Failed source validation does not replace the published dataset. Optional `HEALTHCHECKS_PING_URL` sends start/success/failure pings for collection runs; no accuracy email is implied.

```sh
python3 -m pip install -r requirements.txt
python3 scripts/collect.py
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
```

## Privacy

Search and filters run locally. The address fragment includes the selection, including search words, and can remain in browser history or be shared by copying the URL. Selecting another capture loads that saved file. Opening a source follows its external link. Public data collection runs in GitHub Actions. The shared CoolCode counter records aggregate page opens, without searches or filter values. The explorer and collector run without Cloudflare changes. To enable shared visit counts and private issue reports, add `oicdiary` to the existing `coolcode-visitor-api` Worker’s `toolList` and deploy it, if not already registered. See the [batch setup notes](https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/tier1-tools.md).

## Software and attribution

Application code is MIT licensed; upstream data retains its original licence and attribution. Follow the source links for original records and terms.

<!-- schedule-reliability -->
## Schedule reliability

GitHub Actions schedules refreshes through [pages.yml](.github/workflows/pages.yml). GitHub can disable public schedules after 60 days of inactivity. The weekly [schedule guard](.github/workflows/schedule-guard.yml) asks GitHub to keep the listed workflows and the guard itself enabled. It can restore workflows disabled for inactivity, respects manual disables and never collects data.

The [CoolCode VPS watchdog](https://github.com/jsdyer/jsdyer.github.io/tree/main/services/refresh-watchdog) checks the central registry every five minutes. With GitHub App access, it can request an overdue run through GitHub Actions after a grace period. A dispatch alone does not confirm publication. Compare the [run history](https://github.com/jsdyer/oicdiary/actions) with the published timestamps in the [target list](https://github.com/jsdyer/jsdyer.github.io/blob/main/services/refresh-watchdog/targets.json).
<!-- /schedule-reliability -->

The scheduled run also executes `python3 scripts/gazette.py`. It follows the [Canada Gazette publications directory](https://gazette.gc.ca/rp-pr/publications-eng.html) to the Part I and II annual tables. It keeps 12 issues per part including extras, indexes four regular issues per part and reads directly linked extras. For a regular edition, the collector can read an issue contents page or individual documents linked in the same annual table entry. It checks the heading of each directly linked document and skips duplicates. Unrecognized direct links stop the Gazette update and preserve the previous capture. The Gazette said it plans to publish notices individually from December 31, 2026. The supported direct-link layout uses the existing annual columns and document naming rules. Verify the new layout against the published source when available. Comment dates come from consultation forms. No Gazette RSS feed is required.

The [issue finder](https://coolcode.ca/oicdiary/gazette/) matches a printed P.C. number and approval date or, for regular Part II instruments, the printed P.C. number plus a unique SI or SOR registration and identical issue date in the PCO record. Some PCO entries omit registration details. The collector reads each indexed instrument once and, in that case, requires its printed P.C. number and either an identical date or a matching full heading, ignoring punctuation and case. An incomplete or conflicting registration is never overridden. When the P.C. dates disagree, show both and omit the interval. Leading zeroes in registration serials are ignored. For example, [PCO](https://orders-in-council.canada.ca/attachment.php?attach=49380&lang=en&pc-number=2026-1169) and [the Gazette](https://gazette.gc.ca/rp-pr/p2/2026/2026-12-02/html/si-tr76-eng.html) give different dates for P.C. 2026-1169. Only unambiguous matches link to a specific capture. The last capture of the prior year remains available while issues overlap. An absent link says nothing about whether an order was published. Issue dates alone cannot establish first online appearance or entry into force. [A worked erratum](https://coolcode.ca/oicdiary/gazette/#corrections) traces an explicit correction by hand.

If a source fails, listings regress or the newest regular issue is older than 21 days in Part I or 35 in Part II, the collector warns and retains the last usable index and check date. Inspect the annual links and parser fixtures before changing these limits. The PCO capture can refresh independently.

### Navigation on subpages

Keep the CoolCode tool home link and search on independently opened records
and guides. Pages without the shared layout use `/assets/tool-finder.js` alone,
which adds no visit counter. After editing a template, run
`python3 scripts/build.py` and publish through the existing main branch
workflow. Check a nested page on CoolCode after deployment.

### Expand the same-week calendar

The [calendar](https://coolcode.ca/oicdiary/calendar/?start=09-24&year=2024&q=Jasper) uses the weekly current file plus a separate, reviewed set of public Privy Council Office results for 2024 and 2025. These historical orders never enter the weekly added/removed ledger. Dates refer to approval. The changing publication backlog, withheld decisions and modifications to the index can all affect totals. No missing P.C. number is evidence of an unrecorded approval. A February 29 comparison skips other years and a December window stops at year end.

Use the existing collector requirements and run `python3 scripts/calendar_data.py` to re-query each completed quarter. Alternatively pass a directory of raw quarter lists saved by `collect.period`, named for each starting date (e.g. `2024-01-01.json`). Review the quarterly totals and any changes to existing links, IDs and summaries against the public database before revising QUARTERS. Add a finished year only after the weekly file has rolled into the next year. Rebuild, run tests and commit the dated file and validator together. The build checks record counts, a canonical digest, quarter assignment, P.C. number, URL and uniqueness. Do not use the current capture to fill dates beyond its cutoff.

## From approval to publication

For [P.C. 2026-1162](https://gazette.gc.ca/rp-pr/p1/2026/2026-12-12/html/order-decret-eng.html), the Part I issue date is 17 days after the approval date. The example stays available as the rolling issue window moves on. The Privy Council Office confirmed in December 2026 that the order site has no bulk download, API or RSS feed. The diary feed describes our captures only.

### Comparing P.C. dates across three years

The [date study](https://coolcode.ca/oicdiary/gazette/dates/) uses a fixed sample from 278 Gazette issues through December 23, 2026. It compares the PCO Date Made with the date beside the Gazette P.C. number. The issue and registration dates have different meanings. The dated PCO sources are the calendar and the December 21 archive. The rolling finder and the weekly data collection do not change this study.

To reproduce the sample, install the collector requirements and Poppler, then run `python3 scripts/collect_gazette_dates.py --cache /tmp/gazette-audit --download`. Omit `--download` to repeat from that cache offline. The collector reads Part I order sections and extras, and Part II registration headers. Four headers in the July 29, 2026 PDF required manual transcription. A changed PDF requires fresh review. A text search may miss other headers. The offline build checks the included pairs against PCO and produces both orders.csv and excluded.csv. Review sources, exclusions, totals and page copy together before revising this snapshot.
