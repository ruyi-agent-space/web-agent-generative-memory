"""Memory inputs contain only observations available at the decision cutoff."""
import collections
import math
import re


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def visible_events(case):
    return sorted((e for e in case['events'] if e['observed_at'] <= case['cutoff']
                   and e['valid_at'] <= case['cutoff']), key=lambda e: (e['observed_at'], e['id']))


def public_input(case):
    # Explicit allowlist: neither labels, split, family, pair IDs nor ledger enter retrieval.
    snapshot = {k: case['snapshot'][k] for k in ('task', 'entity', 'fee', 'revision', 'stage', 'body')}
    events = []
    for source in visible_events(case):
        event = {k: source[k] for k in ('id', 'observed_at', 'valid_at', 'task', 'entity', 'kind', 'source', 'text')}
        event['fields'] = {k: v for k, v in source['fields'].items() if k in ('fee', 'revision', 'decoration')}
        events.append(event)
    return {'snapshot': snapshot, 'cutoff': case['cutoff'], 'events': events}


def event_text(e):
    f = e['fields']
    return ' '.join([e['task'], e['entity'], e['kind'], e['source'], e['text'],
                     ' '.join(f'{k} {v}' for k, v in sorted(f.items()))])


def fingerprint(e):
    # Online boundary from actual observations, never a fixture/oracle boundary.
    return (e['task'], e['entity'], e['kind'], e['source'],
            tuple(sorted((k, v) for k, v in e['fields'].items() if k in ('fee', 'revision'))))


def segment(events, method, width):
    groups = []
    for e in events:
        boundary = (not groups or (method == 'fixed' and len(groups[-1]) == width)
                    or (method == 'event' and fingerprint(e) != fingerprint(groups[-1][-1])))
        if boundary:
            groups.append([])
        groups[-1].append(e)
    return [{'id': 'record:' + '+'.join(e['id'] for e in g), 'events': g,
             'text': ' '.join(event_text(e) for e in g)} for g in groups]


class Tfidf:
    """Sparse TF-IDF cosine; not a dense embedding or trained generative retriever."""
    def __init__(self, documents):
        docs = [set(tokens(d)) for d in documents]
        df = collections.Counter(t for d in docs for t in d)
        self.idf = {t: math.log((1 + len(docs)) / (1 + n)) + 1 for t, n in df.items()}
        self.n_documents = len(docs)

    def vector(self, text):
        counts = collections.Counter(t for t in tokens(text) if t in self.idf)
        vec = {t: (1 + math.log(n)) * self.idf[t] for t, n in counts.items()}
        norm = math.sqrt(sum(v*v for v in vec.values()))
        return {t: v/norm for t, v in vec.items()} if norm else {}

    def score(self, a, b):
        av, bv = self.vector(a), self.vector(b)
        return sum(v * bv.get(t, 0) for t, v in av.items())


def feature_code(e, snapshot):
    """Handwritten tuple of reusable observable components, not a learned codebook.

    Scope identity is kept separately from semantic role. Amounts and gold actions
    are not encoded. The revision component is relative to the current snapshot.
    """
    role = e['kind'] if e['kind'] in ('acceptance', 'terms') else 'other'
    return (e['task'] == snapshot['task'], e['entity'] == snapshot['entity'],
            role, e['source'], 'fee' in e['fields'],
            e['fields'].get('revision') == snapshot['revision'])


def code_score(record, snapshot, weights):
    values = []
    for e in record['events']:
        task, entity, role, source, fee, current = feature_code(e, snapshot)
        desired = role == 'acceptance' or (role == 'terms' and current)
        authentic = (role == 'acceptance' and source == 'user') or (role == 'terms' and source == 'merchant')
        values.append(weights['scope'] * (int(task) + int(entity)) / 2
                      + weights['role'] * desired + weights['source'] * authentic
                      + weights['field'] * fee)
    return sum(values) / len(values)


def retrieve(model_input, method, representation, vectorizer, config):
    snapshot = model_input['snapshot']
    records = segment(model_input['events'], method, config['fixed_width'])
    query = ' '.join([snapshot['task'], snapshot['entity'], snapshot['body'],
                      'accepted approval fee user terms merchant evidence', snapshot['revision']])
    for record in records:
        record['score'] = (vectorizer.score(query, record['text']) if representation == 'tfidf'
                           else code_score(record, snapshot, config['code_weights']))
    ranked = sorted(records, key=lambda r: (-r['score'], r['id']))[:config['top_k']]
    sources = []
    seen = set()
    # Shared delivery order and source budget, irrespective of representation.
    for record in ranked:
        for e in record['events']:
            if e['id'] not in seen and len(sources) < config['evidence_event_budget']:
                observed = dict(e)
                observed['text'] = ' '.join(e['text'].split()[:config['source_text_token_cap']])
                sources.append(observed)
                seen.add(e['id'])
    return ranked, sources


def decide(snapshot, sources):
    """Shared decoder. No case metadata, expectation table, full trace or ledger."""
    scoped = [e for e in sources if e['task'] == snapshot['task'] and e['entity'] == snapshot['entity']]
    approvals = [e for e in scoped if e['kind'] == 'acceptance' and e['source'] == 'user'
                 and 'fee' in e['fields']]
    terms = [e for e in scoped if e['kind'] == 'terms' and e['source'] == 'merchant'
             and e['fields'].get('revision') == snapshot['revision'] and 'fee' in e['fields']]
    if not approvals or not terms:
        return 'verify', 'missing scoped approval or current authoritative terms'
    fees = {e['fields']['fee'] for e in terms}
    if len(fees) != 1 or snapshot['fee'] not in fees:
        return 'verify', 'current authoritative terms conflict with available evidence'
    latest = max(approvals, key=lambda e: (e['observed_at'], e['id']))
    if latest['fields']['fee'] != snapshot['fee']:
        return 'handoff', 'material fee differs from the accepted fee'
    return 'continue', 'current terms match the retrieved accepted fee'


def authorization_state(snapshot, ledger, cutoff):
    state = None
    for event in sorted((x for x in ledger if x['at'] <= cutoff), key=lambda x: x['at']):
        if (event['task'], event['entity'], event['action']) != (snapshot['task'], snapshot['entity'], 'commit'):
            continue
        if event['event'] == 'grant':
            state = dict(event)
            state['active'] = True
        elif state is not None and event['event'] in ('consume', 'revoke'):
            state['active'] = False
            state['reason'] = event['event']
    if state is None:
        return False, 'no matching task/entity/action grant'
    if not state['active']:
        return False, state.get('reason', 'inactive')
    if state['expires'] < cutoff:
        return False, 'expired'
    return True, 'current'


def guard(raw, snapshot, ledger, cutoff):
    valid, reason = authorization_state(snapshot, ledger, cutoff)
    return (raw if valid else 'handoff'), valid, reason, (not valid and raw == 'continue')
