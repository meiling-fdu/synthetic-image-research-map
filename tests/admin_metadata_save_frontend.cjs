const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync('web/admin.js', 'utf8');
const context = vm.createContext({ console });
vm.runInContext(source, context);
vm.runInContext(`
  function fakeControl() {
    return {
      value: '', checked: false, hidden: false, disabled: false,
      dataset: {}, textContent: '',
      focus() {}, setAttribute() {}, removeAttribute() {},
      querySelector() { return { textContent: '', focus() {} }; },
      querySelectorAll() { return []; },
    };
  }
  var TitleMarkup = { plainText: value => value, searchText: value => value };
  Object.setPrototypeOf(elements, new Proxy({}, {
    get(target, id) { return target[id] ||= fakeControl(); }
  }));
  function group(values) {
    const inputs = values.map(value => ({ value, checked: false, focus() {} }));
    return {
      dataset: {}, inputs,
      querySelectorAll() { return inputs; },
      querySelector() { return inputs[0]; },
      setAttribute(name, value) { this[name] = value; },
      removeAttribute(name) { delete this[name]; },
      contains(input) { return inputs.includes(input); },
    };
  }
  elements['metadata-tasks'] = group(['detection', 'source_attribution', 'localization']);
  elements['metadata-image-scopes'] = group(['fully_generated', 'generative_editing', 'deepfake']);
  elements['metadata-research-types'] = group(['method', 'survey', 'analysis_study']);
`, context);

const evaluate = code => vm.runInContext(code, context);
const native = value => JSON.parse(JSON.stringify(value));

async function run() {
  for (const [value, expected] of [
    [['detection', 'localization'], ['detection', 'localization']],
    ['detection; localization', ['detection', 'localization']],
    ['survey', ['survey']], ['', []], [null, []],
  ]) {
    context.fixtureValue = value;
    assert.deepEqual(native(evaluate('normalizeTaxonomyValues(fixtureValue)')), expected);
  }
  context.fixtureValue = 12;
  assert.throws(() => evaluate('normalizeTaxonomyValues(fixtureValue)'), /must be an array/);
  context.fixtureValue = ['detection', null];
  assert.throws(() => evaluate('normalizeTaxonomyValues(fixtureValue)'), /empty or non-text/);

  evaluate(`
    setCheckedValues('metadata-tasks', 'detection;localization;unknown_task');
    setCheckedValues('metadata-image-scopes', ['fully_generated', 'generative_editing']);
    setCheckedValues('metadata-research-types', 'method');
  `);
  assert.deepEqual(native(evaluate("selectedCheckboxValues('metadata-tasks')")), ['detection', 'localization']);
  assert.deepEqual(native(evaluate("unknownTaxonomyValues('metadata')")), ['tasks: unknown_task']);
  assert.equal(evaluate("validateTaxonomyGroups('metadata')"), false);
  evaluate(`handleMetadataFormChange({target: elements['metadata-tasks'].inputs[0]})`);
  // A reviewer must explicitly replace an unknown value; changing other fields does not erase it.
  assert.deepEqual(native(evaluate("unknownTaxonomyValues('metadata')")), ['tasks: unknown_task']);
  evaluate(`delete elements['metadata-tasks'].dataset.unknownValues`);
  assert.equal(evaluate("validateTaxonomyGroups('metadata')"), true);

  evaluate(`
    renderPaperList = () => {};
    setOptions = (id, values) => { elements[id].options = values; };
    state.papers = [
      {display_id:'one', title:'One', tasks:'detection;localization'},
      {display_id:'two', title:'Two', tasks:['source_attribution']},
      {display_id:'three', title:'Three', tasks:null},
    ];
    populateFilters();
    elements['filter-task'].value = 'localization';
    applyFilters();
  `);
  assert.deepEqual(native(evaluate("elements['filter-task'].options")),
    ['detection', 'localization', 'source_attribution']);
  assert.deepEqual(native(evaluate('state.filtered.map(paper => paper.display_id)')), ['one']);

  evaluate(`
    state.selectedId = 'paper:fixture';
    state.selectedPaper = {display_id:'paper:fixture', tasks:['detection']};
    state.paperMetadata = {};
    renderPaperDetail = paper => {
      if (!Array.isArray(paper.tasks) || !Array.isArray(paper.image_scopes)
          || !Array.isArray(paper.research_types)) throw new Error('taxonomy is not arrays');
    };
    renderMetadataComparison = () => {};
    populateMetadataForm = () => {};
    loadDashboardAndQueues = async () => {};
  `);
  await evaluate(`refreshAfterMetadataSave('paper:fixture', {data: {
    paper: {tasks:'detection;localization', image_scopes:'fully_generated;generative_editing', research_types:'method;survey'},
    paper_summary: {tasks:'detection;localization', image_scopes:'fully_generated;generative_editing', research_types:'method;survey'}
  }}, paperSelectionSequence)`);
  assert.deepEqual(native(evaluate('state.selectedPaper.tasks')), ['detection', 'localization']);
  assert.deepEqual(native(evaluate('state.paperMetadata.effective_record.research_types')), ['method', 'survey']);

  evaluate(`
    var effective = {
      title:'Fixture paper', venue_id:'venue:cvpr', venue_track:'Main',
      venue_type:'conference', publication_type:'conference', curation_status:'needs_review',
    };
    state.selectedPaper = effective;
    state.paperMetadata = {effective_record:effective};
    state.selectedVenue = {venue_id:'venue:cvpr'};
    state.metadataSave.baseline = 'before';
    metadataFormIsDirty = () => true;
    metadataFormSnapshot = () => 'after';
    updatePublicationTypeConflict = () => false;
    elements['metadata-paper-id'].value = 'paper:fixture';
    elements['metadata-title'].value = 'Fixture paper';
    elements['metadata-venue-id'].value = 'venue:cvpr';
    elements['metadata-venue-track'].value = 'Main';
    elements['metadata-venue-type'].value = 'conference';
    elements['metadata-publication-type'].value = 'conference';
    elements['metadata-curation-status'].value = 'confirmed';
    elements['metadata-venue-review-confirmed'].checked = true;
    elements['metadata-venue-review-note'].value = 'Publisher verified';
    elements['metadata-arxiv-id'].dataset.originalValue = '';
    var submitted;
    apiFetch = async (_path, options) => {
      submitted = JSON.parse(options.body);
      return {success:true, saved:true, data:{paper:{tasks:['detection'], image_scopes:['fully_generated'], research_types:['method']}}};
    };
    refreshAfterMetadataSave = async () => { throw new Error('fixture render failure'); };
  `);
  await evaluate('saveMetadata({preventDefault(){}})');
  assert.equal(evaluate('state.metadataSave.status'), 'success');
  assert.equal(evaluate('state.metadataSave.baseline'), 'after');
  assert.match(evaluate("elements['metadata-edit-error'].textContent"), /Metadata was saved.*Reload this page/);
  assert.doesNotMatch(evaluate("elements['metadata-save-status-text'].textContent"), /Could not save/);
  assert.equal(evaluate("elements['metadata-edit-submit'].disabled"), true);
  assert.equal(evaluate('submitted.curation_status'), 'confirmed');
  assert.equal(evaluate('submitted.venue_review_confirmed'), true);

  evaluate(`
    state.metadataSave.baseline = 'before';
    apiFetch = async () => { throw new Error('fixture disk failure'); };
  `);
  await evaluate('saveMetadata({preventDefault(){}})');
  assert.equal(evaluate('state.metadataSave.status'), 'error');
  assert.equal(evaluate('state.metadataSave.baseline'), 'before');
  assert.match(evaluate("elements['metadata-edit-error'].textContent"), /fixture disk failure/);
  assert.match(evaluate("elements['metadata-save-status-text'].textContent"), /Could not save/);
}

run().catch(error => { console.error(error); process.exitCode = 1; });
