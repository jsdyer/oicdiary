"""Cross-check printed P.C. lines and independent register identifiers."""
from collections import defaultdict
from datetime import date
import gzip
import json
import re

INSTRUMENT = re.compile(r'\b(SOR|SI)/(\d{4})-(\d+)\b')
REGISTRATION = re.compile(r'Registration: ((?:SOR|SI)/\d{4}-\d+) Publication Date: (\d{4}-\d\d-\d\d)')


def instrument(value):
    numbers = {f'{kind}/{year}-{int(n)}' for kind,year,n in INSTRUMENT.findall(value)}
    return numbers.pop() if len(numbers) == 1 else None


def captures_for_issues(stage, current, history, issues):
    yield current
    # Include the last capture of the prior year while December issues overlap.
    previous = str(int(current['records'][0]['date'][:4]) - 1)
    if any(issue['date'].startswith(previous) for issue in issues):
        for entry in reversed(history):
            if entry['captured_at'].startswith(previous):
                with gzip.open(stage / entry['file'], 'rt', encoding='utf-8') as file:
                    yield json.load(file)
                break


def candidates(issues, captures):
    """Find independent registration and publication evidence in PCO."""
    by_number = defaultdict(list)
    for capture in captures:
        for row in capture['records']:
            match = REGISTRATION.fullmatch(row.get('registration') or '')
            if match:
                by_number[instrument(match[1])].append((row['order'], match[2]))
    for issue in issues:
        for item in issue.get('contents', []):
            if issue['part'] != 2 or item['kind'] != 'Published instrument':
                continue
            matches = by_number.get(item.get('registration'), [])
            if len(matches) == 1 and matches[0][1] == issue['date']:
                yield item, matches[0][0]


def title_key(text):
    # Keep every word and numeral. Allow differences in case and punctuation.
    return ' '.join(re.findall(r'\w+', text.casefold()))


def match_orders(issues, captures):
    """Every match requires a printed P.C. number. Keep both source dates."""
    captures = list(captures)
    registered = {item['url']: pc for item, pc in candidates(issues, captures)}
    by_order, found = defaultdict(list), defaultdict(list)
    for capture in captures:
        for row in capture['records']:
            by_order[row['order']].append((row, capture['captured_at']))
    for issue in issues:
        for item in issue.get('contents', []):
            if item['kind'] == 'Erratum':
                continue
            for pc, printed in item.get('printed_orders', {}).items():
                if len(by_order[pc]) != 1:
                    continue
                row, at = by_order[pc][0]
                basis = 'P.C. number and date'
                if item['kind'] == 'Published instrument':
                    if registered.get(item['url']) == pc:
                        basis = 'P.C. number, ' + item['registration'] + ' and issue date'
                    elif row.get('registration') in ('N/A', '', None) and item['url'] not in registered:
                        if printed != row['date']:
                            title = title_key(item.get('document_title', ''))
                            if not title or title != title_key(row.get('title', '')):
                                continue
                            basis = 'P.C. number and full document title'
                    else:
                        # Never override a conflicting/partial registration with a title.
                        continue
                elif printed != row['date']:
                    continue
                delta = (date.fromisoformat(issue['date']) - date.fromisoformat(row['date'])).days
                if delta < 0 or printed > issue['date']:
                    continue
                found[pc].append(dict(at=at, pco=row['date'], printed=printed,
                                      days=delta if printed == row['date'] else None,
                                      basis=basis, title=issue['title'], url=item['url']))
    return {pc: entries[0] for pc, entries in found.items() if len(entries) == 1}
