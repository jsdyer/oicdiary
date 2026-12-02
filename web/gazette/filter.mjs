const issues = Array.from(document.querySelectorAll('[data-part]'));
const query = document.querySelector('#query');
const part = document.querySelector('#part');
document.querySelector('#filters').hidden = false;
function filter() {
  const words = query.value.trim().toLocaleLowerCase().split(/\s+/);
  let count = 0;
  for (const issue of issues) {
    const text = issue.textContent.toLocaleLowerCase();
    issue.hidden = Boolean(part.value && part.value !== issue.dataset.part) || !words.every(word => text.includes(word));
    if (!issue.hidden) count++;
    issue.open = !issue.hidden && Boolean(query.value.trim());
  }
  document.querySelector('#count').textContent = `${count} of ${issues.length} issues shown`;
}
query.addEventListener('input',filter);
part.addEventListener('change',filter);
filter();
