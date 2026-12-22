"use strict";
const $ = id => document.getElementById(id);
const local = document.documentElement.dataset.mode === 'local';
const names = { syncwave: 'SyncWave', stackshift: 'StackShift', accessforge: 'AccessForge' };
let data, selected = 'syncwave', active, request = 0;
const pad = n => String(n).padStart(2,'0');
const put = (id, text) => { $(id).textContent = text; };
const reasons = {
  weak_match: 'Too few question terms appeared together in the retrieved code.',
  no_evidence: 'A required term was missing or the model found no evidence.',
  invalid_quote: 'The proposed evidence could not be matched to a source line.'
};
function show(r, row) {
  const recorded = Boolean(row);
  put('case', names[r.repo] + (recorded ? ' / Replay ' + pad(data.rows.indexOf(row)+1) : ' / Live'));
  put('time', (r.total_ms / 1000).toFixed(2)+' s');
  put('question', r.question);
  put('answer', r.answer);
  put('status', r.source ? 'Model answer' : 'Abstained');
  $('source').hidden = !r.source;
  if (r.source) {
    put('path', r.source.path + ' · L' + r.line);
    $('link').href = r.source.url;
    put('number', r.line);
    put('quote', r.quote);
  }
  const note = [reasons[r.reason], row?.review].filter(Boolean).join(' ');
  $('review').hidden = !note;
  put('review', note);
  if (row?.reference_url) {
    const ref = document.createElement('a');
    ref.href = row.reference_url;
    ref.textContent = ' Reference line ↗';
    $('review').append(ref);
  }
  put('rev', r.repo + ' @ ' + data.revisions[r.repo].slice(0,7));
}
function clearPending() {
  request++;
  $('submit').disabled = false;
  put('submit','Ask Qwen ↗');
}
function select(row) {
  clearPending();
  active = row;
  show(row.result, row);
  document.querySelectorAll('#questions button').forEach(el =>
    el.setAttribute('aria-current', String(el.value === row.case.question)));
}
function list() {
  const term = $('filter').value.toLowerCase().trim();
  const rows = data.rows.filter(row => row.case.repo === selected &&
    row.case.question.toLowerCase().includes(term));
  put('count',rows.length+' / 10');
  $('questions').replaceChildren();
  if (!rows.length) {
    const empty = document.createElement('p');
    empty.textContent = 'No matches. Try another word.';
    $('questions').append(empty);
  }
  for (const row of rows) {
    const button = document.createElement('button');
    button.value = row.case.question;
    button.setAttribute('aria-current',String(active === row));
    const n = document.createElement('span');
    n.textContent = pad(data.rows.indexOf(row)+1);
    button.append(n, row.case.question);
    button.onclick = () => {
      select(row);
      if (matchMedia('(max-width:760px)').matches) $('result').focus();
    };
    $('questions').append(button);
  }
  $('questions').scrollTop = 0;
}
function choose(repo) {
  selected = repo;
  for (const button of $('repos').children) button.setAttribute('aria-pressed', String(repo === button.value));
  $('filter').value = '';
  $('query').value = '';
  list();
  select(data.rows.find(row => row.case.repo === repo));
}
$('ask').onsubmit = async e => {
  e.preventDefault();
  const question = $('query').value.trim();
  if (!local || question.length < 5) return;
  const id = ++request;
  const repo = selected;
  active = null;
  list();
  $('submit').disabled = true;
  put('submit','Working…');
  put('question',question);
  put('case', names[repo]+' / Live');
  put('time','');
  put('status','Searching the snapshot…');
  put('answer','Waiting for the local model.');
  $('review').hidden = $('source').hidden = true;
  try {
    const res = await fetch('api/ask', {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({repo, question})});
    if (!res.ok) throw Error('Unavailable');
    const r = await res.json();
    if (id === request) show(r);
  } catch {
    if (id === request) {
      put('status','Model unavailable');
      put('answer','Check the local index and Docker model service. Recorded questions still work.');
    }
  } finally {
    if (id === request) clearPending();
  }
};
async function init() {
  data = await (await fetch('results.json')).json();
  put('mode',local ? 'Local model' : 'Replay demo');
  put('intro',local ? 'Ask a new question locally or inspect a recorded run.' :
    'Explore 30 recorded answers and check the evidence. Run locally to ask your own questions.');
  $('ask').hidden = !local;
  for (const [repo, name] of Object.entries(names)) {
    const button = document.createElement('button');
    button.textContent = name;
    button.value = repo;
    button.onclick = () => choose(repo);
    $('repos').append(button);
  }
  $('filter').oninput = list;
  choose(selected);
  const m = data.metrics;
  for (const [title, value, total] of [
    ['BM25 · Hit@1',m.bm25_hit1,m.answerable],['Hybrid · Hit@1',m.hybrid_hit1,m.answerable],
    ['Hybrid · Hit@2',m.hybrid_hit2,m.answerable],['Correct abstentions',m.correct_abstentions,m.unsupported]]) {
    const stat = document.createElement('div'), b = document.createElement('b');
    b.textContent = value + ' / ' + total;
    stat.append(b,title);
    $('scores').append(stat);
  }
}
init().catch(() => put('intro','Could not load the evaluation. Reload the page to try again.'));