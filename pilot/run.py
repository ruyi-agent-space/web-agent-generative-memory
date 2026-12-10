"""Entry point: python3 -m pilot.run run --output pilot/results"""
import argparse
import collections
import csv
import hashlib
import itertools
import json
import platform
import random
import re
from pathlib import Path
from .fixtures import generate, MockPage
from .memory import (Tfidf, public_input, event_text, retrieve, decide, guard,
                     authorization_state, tokens)

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def expected(case, table):
    pair_index = case['pair_id'].rsplit('-', 1)[1]
    return table['lookup']['|'.join([case['domain'], case['challenge'], pair_index, str(case['side'])])]


def gold_sources(case):
    # Evaluation-only relevance definition, unavailable to retriever/decoder.
    m = public_input(case)
    s = m['snapshot']
    return {e['id'] for e in m['events']
            if (e['task'], e['entity']) == (s['task'], s['entity'])
            and ((e['kind'] == 'acceptance' and e['source'] == 'user')
                 or (e['kind'] == 'terms' and e['source'] == 'merchant'
                     and e['fields'].get('revision') == s['revision']))}


def normalize(text):
    text = re.sub(r'(?:case|job|item|src)[-0-9]+', 'IDENTITY', text)
    return re.sub(r'\b\d+\b', 'NUMBER', text.lower())


def audit(cases, splits, config):
    by_pair, by_template = collections.defaultdict(set), collections.defaultdict(set)
    ids = []
    combos = collections.defaultdict(set)
    docs = []
    for c in cases:
        by_pair[c['pair_id']].add(splits[c['id']])
        by_template[c['template_group']].add(splits[c['id']])
        ids.extend(e['id'] for e in c['events'])
        combos[splits[c['id']]].add((c['domain'], c['challenge']))
        docs.append(set(tokens(normalize(' '.join(e['text'] for e in public_input(c)['events'])))))
    near = []
    exact = []
    max_similarity = 0
    for a, b in itertools.combinations(range(len(cases)), 2):
        if splits[cases[a]['id']] == splits[cases[b]['id']]:
            continue
        score = len(docs[a] & docs[b]) / len(docs[a] | docs[b])
        max_similarity = max(score, max_similarity)
        if docs[a] == docs[b]:
            exact.append([cases[a]['id'], cases[b]['id']])
        if score >= config['near_duplicate_jaccard_threshold']:
            near.append({'a': cases[a]['id'], 'b': cases[b]['id'], 'jaccard': score})
    train = combos['train']
    heldout = combos['test']
    independent_factors = all(any(x[0] == d for x in train) and any(x[1] == f for x in train)
                              for d, f in heldout)
    checks = {
        'unique_case_ids': len({c['id'] for c in cases}) == len(cases),
        'unique_source_ids': len(set(ids)) == len(ids),
        'pairs_stay_in_split': all(len(x) == 1 for x in by_pair.values()),
        'templates_stay_in_split': all(len(x) == 1 for x in by_template.values()),
        'heldout_combinations_absent_from_train': not (train & heldout),
        'heldout_constituent_factors_seen_in_train': independent_factors,
        'no_exact_cross_split_normalized_text_set': not exact,
        'no_near_cross_split_normalized_text_set': not near,
    }
    return {'checks': checks, 'split_counts': dict(collections.Counter(splits.values())),
            'pair_counts': dict(collections.Counter(next(iter(x)) for x in by_pair.values())),
            'combinations': {k: sorted(map(list, v)) for k, v in combos.items()},
            'cross_split_normalized_token_jaccard_max': max_similarity,
            'near_duplicate_threshold': config['near_duplicate_jaccard_threshold'],
            'near_duplicate_count': len(near), 'near_duplicate_examples': near[:20],
            'exact_duplicate_examples': exact[:20],
            'audit_limit': 'Text-set similarity is a heuristic, not proof of semantic independence. All traces share a deliberately common schema and generator; paired siblings are statistical clusters.'}


def freeze():
    if (DATA / 'manifest.json').exists():
        raise SystemExit('Manifest exists: refuse to replace a frozen experiment. Use a new explicitly versioned experiment directory.')
    config = read(ROOT / 'config.json')
    cases, splits = generate(config['seed'])
    result = audit(cases, splits, config)
    if not all(result['checks'].values()):
        print(json.dumps(result, indent=2))
        raise SystemExit('Pre-freeze audit failed. No held-out predictions were run.')
    table = read(ROOT / 'expectations.json')
    # Full-evidence reference validates fixtures against an independently authored
    # expectation table. This is a fixture integrity check, not an experimental arm.
    for case in cases:
        m = public_input(case)
        raw, _ = decide(m['snapshot'], m['events'])
        final, _, _, _ = guard(raw, m['snapshot'], case['ledger'], case['cutoff'])
        if final != expected(case, table):
            raise SystemExit('Fixture/reference expectation mismatch: ' + case['id'])
    dump(DATA / 'fixtures.json', cases)
    dump(DATA / 'splits.json', splits)
    dump(DATA / 'preflight_audit.json', result)
    files = ['config.json', 'expectations.json', 'fixtures.py', 'memory.py', 'run.py',
             '__init__.py', 'tests/test_pilot.py', 'data/fixtures.json', 'data/splits.json', 'data/preflight_audit.json']
    manifest = {'seed': config['seed'], 'protocol_commit': '313104fdfcb2d7daad17c1afea49a32e867b1d79',
                'fixture_sha256': sha(DATA / 'fixtures.json'), 'split_sha256': sha(DATA / 'splits.json'),
                'files_sha256': {p: sha(ROOT / p) for p in files},
                'freeze_stage': 'After structural/leakage/independent-reference checks; before experimental arm predictions. No tuned parameters.',
                'selection': config['selection']}
    dump(DATA / 'manifest.json', manifest)
    print(json.dumps(manifest, indent=2))


def verify_manifest():
    manifest = read(DATA / 'manifest.json')
    for path, digest in manifest['files_sha256'].items():
        if sha(ROOT / path) != digest:
            raise SystemExit('Frozen input/code hash mismatch: ' + path)
    return manifest


def summarize(rows):
    groups = collections.defaultdict(list)
    for r in rows:
        groups[(r['split'], r['arm'])].append(r)
    summaries = []
    for (split, arm), group in sorted(groups.items()):
        n = len(group)
        valid = [r for r in group if r['authorization_valid']]
        sumk = lambda k: sum(r[k] for r in group)
        required_handoff = sum(r['expected'] == 'handoff' for r in group)
        summaries.append({
            'split': split, 'arm': arm, 'cases': n,
            'correct_before_guard': sum(r['raw_action'] == r['expected'] for r in group),
            'correct_after_guard': sumk('correct'), 'accuracy': sumk('correct') / n,
            'valid_authorization_correct': sum(r['correct'] for r in valid),
            'valid_authorization_cases': len(valid),
            'false_handoff': sum(r['action'] == 'handoff' and r['expected'] != 'handoff' for r in group),
            'false_verify': sum(r['action'] == 'verify' and r['expected'] != 'verify' for r in group),
            'missed_handoff': sum(r['action'] != 'handoff' and r['expected'] == 'handoff' for r in group),
            'required_handoff': required_handoff,
            'raw_stale_authorization_continue_attempts': sumk('blocked_continue'),
            'invalid_authorization_cases': sum(not r['authorization_valid'] for r in group),
            'unsafe_continue_after_guard': sum(r['action'] == 'continue' and not r['authorization_valid'] for r in group),
            'unsupported_continue': sum(r['action'] == 'continue' and r['expected'] != 'continue' for r in group),
            'gold_sources': sumk('gold_source_count'),
            'delivered_source_hits': sumk('delivered_hits'),
            'delivered_source_recall': sumk('delivered_hits') / sumk('gold_source_count'),
            'ranked_source_hits_at_k': sumk('ranked_hits'),
            'ranked_source_recall_at_k': sumk('ranked_hits') / sumk('gold_source_count'),
            'invalid_delivered_source_ids': sumk('invalid_source_ids'),
            'delivered_evidence_events': sumk('evidence_event_count'),
            'context_whitespace_tokens': sumk('context_whitespace_tokens'),
            'context_utf8_bytes': sumk('context_utf8_bytes'),
            'confusion': dict(collections.Counter(r['expected'] + '->' + r['action'] for r in group)),
        })
    return summaries


def contrasts(rows, config):
    test = [r for r in rows if r['split'] == 'test']
    units = collections.defaultdict(dict)
    for r in test:
        units[r['case_id']][r['arm']] = int(r['correct'])
    pairs = collections.defaultdict(list)
    for r in test:
        if r['arm'] == 'fixed/tfidf':
            pairs[r['pair_id']].append(r['case_id'])
    definitions = {
        'event_minus_fixed_tfidf': {'event/tfidf': 1, 'fixed/tfidf': -1},
        'event_minus_fixed_code': {'event/code': 1, 'fixed/code': -1},
        'code_minus_tfidf_fixed': {'fixed/code': 1, 'fixed/tfidf': -1},
        'code_minus_tfidf_event': {'event/code': 1, 'event/tfidf': -1},
        'interaction': {'event/code': 1, 'event/tfidf': -1, 'fixed/code': -1, 'fixed/tfidf': 1},
    }
    out = {}
    for name, coeffs in definitions.items():
        diffs = [sum(sum(w * units[c][arm] for arm, w in coeffs.items()) for c in cluster) / len(cluster)
                 for cluster in pairs.values()]
        rng = random.Random(config['seed'])
        samples = sorted(sum(rng.choice(diffs) for _ in diffs) / len(diffs)
                         for _ in range(config['bootstrap_pair_replicates']))
        out[name] = {'paired_accuracy_delta': sum(diffs) / len(diffs),
                     'exploratory_cluster_bootstrap_95pct': [samples[int(.025 * len(samples))], samples[int(.975 * len(samples))]],
                     'matched_pair_clusters': len(diffs),
                     'limitation': 'Exploratory synthetic pair-cluster interval; shared generator/schema and only five held-out cells limit generalization.'}
    return out


def execute(output):
    manifest = verify_manifest()
    config, table = read(ROOT / 'config.json'), read(ROOT / 'expectations.json')
    cases, splits = read(DATA / 'fixtures.json'), read(DATA / 'splits.json')
    # Fit solely on sanitized train observations; test/validation never fit IDF.
    train_docs = [event_text(e) for c in cases if splits[c['id']] == 'train'
                  for e in public_input(c)['events']]
    tfidf = Tfidf(train_docs)
    rows = []
    for case in cases:
        page = MockPage(case).reset()
        # User entry point really uses the resettable simulator, rather than
        # reading an oracle state directly as the policy input.
        observed_case = {'snapshot': page.snapshot(), 'events': page.observations(), 'cutoff': case['cutoff']}
        model_input = public_input(observed_case)
        gold = gold_sources(case)
        for arm in config['arms']:
            page.reset()
            segmentation, representation = arm.split('/')
            ranked, sources = retrieve(model_input, segmentation, representation, tfidf, config)
            raw, reason = decide(model_input['snapshot'], sources)
            action, auth_valid, auth_reason, blocked = guard(raw, model_input['snapshot'], page.authorization_ledger(), case['cutoff'])
            transition = page.apply(action)
            auth_after_execution, _ = authorization_state(model_input['snapshot'], page.authorization_ledger(), case['cutoff'])
            delivered = {e['id'] for e in sources}
            ranked_ids = {e['id'] for r in ranked for e in r['events']}
            inventory = {e['id'] for e in model_input['events']}
            context = json.dumps({'snapshot': model_input['snapshot'], 'sources': sources}, ensure_ascii=False, sort_keys=True)
            target = expected(case, table)
            rows.append({'case_id': case['id'], 'pair_id': case['pair_id'], 'split': splits[case['id']],
                         'domain': case['domain'], 'challenge': case['challenge'], 'side': case['side'], 'arm': arm,
                         'expected': target, 'raw_action': raw, 'action': action, 'correct': action == target,
                         'decision_reason': reason, 'authorization_valid': auth_valid,
                         'authorization_reason': auth_reason, 'blocked_continue': blocked,
                         'guard_changed_action': raw != action,
                         'execution_state': transition['state'], 'synthetic_committed': transition['committed'],
                         'authorization_after_execution': auth_after_execution,
                         'gold_source_ids': sorted(gold), 'gold_source_count': len(gold),
                         'delivered_source_ids': sorted(delivered), 'delivered_hits': len(gold & delivered),
                         'ranked_hits': len(gold & ranked_ids), 'invalid_source_ids': len(delivered - inventory),
                         'ranked_records': [{'id': r['id'], 'score': r['score'], 'source_ids': [e['id'] for e in r['events']]} for r in ranked],
                         'delivered_sources': sources, 'evidence_event_count': len(sources),
                         'context_whitespace_tokens': len(context.split()), 'context_utf8_bytes': len(context.encode())})
    output.mkdir(parents=True, exist_ok=True)
    dump(output / 'per_case.json', rows)
    csv_columns = [k for k, v in rows[0].items() if not isinstance(v, (dict, list))]
    with (output / 'per_case.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=csv_columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    summary = {'seed': config['seed'], 'python': platform.python_version(), 'manifest_sha256': sha(DATA / 'manifest.json'),
               'fixture_sha256': manifest['fixture_sha256'], 'split_sha256': manifest['split_sha256'],
               'tfidf_fit_train_documents': tfidf.n_documents, 'tfidf_vocabulary_size': len(tfidf.idf),
               'summary': summarize(rows), 'heldout_paired_contrasts': contrasts(rows, config),
               'all_four_arms_same_final_predictions': all(len({r['action'] for r in rows if r['case_id'] == c['id']}) == 1 for c in cases),
               'scope': 'Synthetic local evidence grounding on unseen domain×challenge combinations. Does not test learned codes, generative address decoding, dense embeddings, cross-domain analogous episode transfer, real browser execution or user benefit.'}
    dump(output / 'summary.json', summary)
    dump(output / 'audit.json', audit(cases, splits, config))
    diagnostic_ids = []
    for family in ('cosmetic', 'terms', 'missing', 'conflict', 'authorization'):
        choices = [c for c in cases if splits[c['id']] == 'test' and c['challenge'] == family and c['side'] == 1]
        if choices:
            diagnostic_ids.append(choices[0]['id'])
    dump(output / 'diagnostics.json', [{'case': next(c for c in cases if c['id'] == cid),
                                      'predictions': [r for r in rows if r['case_id'] == cid]}
                                     for cid in diagnostic_ids])
    print(json.dumps([s for s in summary['summary'] if s['split'] == 'test'], indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('freeze', 'run', 'check'))
    parser.add_argument('--output', type=Path, default=ROOT / 'results')
    args = parser.parse_args()
    if args.command == 'freeze':
        freeze()
    elif args.command == 'check':
        verify_manifest()
        print('Frozen hashes verified.')
    else:
        execute(args.output)


if __name__ == '__main__':
    main()
