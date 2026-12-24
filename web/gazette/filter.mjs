const issues = Array.from(document.querySelectorAll('[data-part]'));
const query = document.querySelector('#query');
const part = document.querySelector('#part');
const scope = document.querySelector('#scope');
document.querySelector('#filters').hidden = false;
function filter() {
  const words = query.value.trim().toLocaleLowerCase().split(/\s+/);
  let count = 0;
  for (const issue of issues) {
    const title = issue.querySelector('summary').firstChild.textContent.toLocaleLowerCase();
    const terms = words.filter(word => !title.includes(word));
    let visible = !terms.length && scope.value !== 'different';
    for (const row of issue.querySelectorAll('li')) {
      const text = row.textContent.toLocaleLowerCase();
      row.hidden = (scope.value === 'orders' && !row.querySelector('.match'))
        || (scope.value === 'different' && !row.querySelector('.different'))
        || !terms.every(word => text.includes(word));
      if (!row.hidden) visible = true;
    }
    issue.hidden = Boolean(part.value && part.value !== issue.dataset.part)
      || (scope.value === 'orders' && issue.dataset.matches === '0')
      || (scope.value === 'extras' && issue.dataset.extra === '0')
      || !visible;
    const badge = issue.querySelector('summary span');
    if (badge) {
      const total = Number(issue.dataset.matches);
      const shown = issue.querySelectorAll('li:not([hidden]) .match').length;
      badge.textContent = (shown === total ? total : shown + ' of ' + total)
        + (total === 1 ? ' linked order' : ' linked orders');
    }
    if (!issue.hidden) count++;
    issue.open = !issue.hidden && (Boolean(query.value.trim()) || scope.value === 'different');
  }
  document.querySelector('#count').textContent = count ? `${count} of ${issues.length} issues shown`
    : 'No matches here. Try a shorter number or check the annual indexes for earlier issues.';
}
query.addEventListener('input',filter);
part.addEventListener('change',filter);
function showDifferences() {
  query.value = '';
  part.value = '';
  scope.value = 'different';
  filter();
}
if (location.hash === '#different') showDifferences();
document.querySelector('#differences').addEventListener('click', showDifferences);
scope.addEventListener('change', () => {
  if (scope.value === 'different' || location.hash === '#different') {
    history.replaceState(null,'',location.pathname + location.search + (scope.value === 'different' ? '#different' : ''));
  }
  filter();
});
filter();
