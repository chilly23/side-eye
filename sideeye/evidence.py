"""Bounded, local-only evidence selection; never interprets screenshots with a model."""
import io
import json
from collections import Counter
from datetime import datetime

from PIL import Image

from .store import atomic_json, atomic_bytes

VERSION = 'sampled-v1'
MAX_IMAGES = 64
MAX_IMAGE_BYTES = 192 * 1024
MAX_BATCH_IMAGES = 4
MAX_BATCH_SLOTS = 12
LIMITATION = ('Visual evidence is sampled, resized and deduplicated, not exhaustive. '
             'Brief activities and small text changes may be missed. Timeline counts use all '
             'captured metadata, with only the top three window contexts per interval shown. '
             'Idle means no recent input, not necessarily absence or unproductive time.')


def preview(image):
    image = image.convert('RGB')
    image.thumbnail((960, 960), Image.Resampling.LANCZOS)
    # JPEG compression bounds upload bytes; dimensions and image count bound visual input.
    for edge, quality in ((960, 70), (768, 60), (512, 45)):
        image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
        stream = io.BytesIO()
        image.save(stream, 'JPEG', quality=quality, optimize=True)
        if stream.tell() <= MAX_IMAGE_BYTES:
            return stream.getvalue()
    raise ValueError('Preview exceeded the image payload limit')


def prepare(store, day, rows, identity, check):
    check()
    folder = store.day_path(day)
    manifest = folder / 'evidence.json'
    if manifest.exists():
        try:
            plan = json.loads(manifest.read_text('utf-8'))
            valid=plan.get('identity') == identity
            for batch in plan['batches']:
                for item in batch:
                    if item['image']:
                        path=(folder/item['image']).resolve()
                        valid = valid and path.is_relative_to(folder.resolve()) and path.is_file()
                        if valid:
                            with Image.open(path) as image:
                                image.verify()
            if valid:
                return plan
        except (OSError,ValueError,KeyError,TypeError):
            pass
    check()
    output = folder / 'previews'
    output.mkdir(exist_ok=True)
    # Equal observed-sample intervals cover the whole captured day, even across sleep gaps.
    slots = min(MAX_IMAGES, len(rows))
    groups, seen = [], {}
    selected = duplicates = idle_skips = 0
    for index in range(slots):
        check()
        block = rows[index * len(rows) // slots:(index + 1) * len(rows) // slots]
        contexts = Counter((r['app'], r['title']) for r in block)
        top = contexts.most_common(3)
        timeline = {'from': block[0]['ts'], 'to': block[-1]['ts'], 'samples': len(block),
                    'idle_samples': sum(r['idle'] >= 60 for r in block),
                    'windows': [{'app': app[:48], 'title': title[:96], 'samples': count}
                                for (app, title), count in top],
                    'other_samples': len(block) - sum(n for _, n in top)}
        item = {'timeline': timeline, 'image': None}
        active = [r for r in block if r['idle'] < 60]
        if not active:
            idle_skips += 1
        else:
            context = Counter((r['app'], r['title']) for r in active).most_common(1)[0][0]
            candidates = [r for r in active if (r['app'], r['title']) == context]
            row = candidates[len(candidates) // 2]
            path = (store.root / row['file']).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise ValueError('Frame outside day folder')
            try:
                with Image.open(path) as image:
                    fingerprint = image.convert('RGB').resize((32, 18)).tobytes()
                    old = seen.get(context)
                    distance = sum(abs(a-b) for a,b in zip(fingerprint, old)) / len(fingerprint) if old else 255
                    if distance <= 3:
                        duplicates += 1
                    else:
                        check()
                        data = preview(image)
                        name = f'previews/{index:03d}.jpg'
                        atomic_bytes(folder / name, data)
                        item['image'] = name
                        item['image_time'] = row['ts']
                        seen[context] = fingerprint
                        selected += 1
            except (OSError, ValueError):
                item['timeline']['visual_gap'] = 'Selected screenshot missing or damaged; metadata only.'
        # Repeated single-window intervals need one timeline entry, not repeated prompts.
        previous = groups[-1]['timeline'] if groups else None
        if (previous and not item['image'] and len(previous['windows']) == len(timeline['windows']) == 1
                and not previous['other_samples'] and not timeline['other_samples']
                and [(w['app'], w['title']) for w in previous['windows']] == [(w['app'], w['title']) for w in timeline['windows']]
                and (previous['idle_samples'] == previous['samples']) == (timeline['idle_samples'] == timeline['samples'])
                and 0 <= datetime.fromisoformat(timeline['from']).timestamp() - datetime.fromisoformat(previous['to']).timestamp() <= 10):
            previous['to'] = timeline['to']
            previous['samples'] += timeline['samples']
            previous['idle_samples'] += timeline['idle_samples']
            previous['windows'][0]['samples'] += timeline['windows'][0]['samples']
        else:
            groups.append(item)
    batches, batch, images = [], [], 0
    for group in groups:
        if batch and (len(batch) == MAX_BATCH_SLOTS or (group['image'] and images == MAX_BATCH_IMAGES)):
            batches.append(batch)
            batch, images = [], 0
        batch.append(group)
        images += bool(group['image'])
    if batch:
        batches.append(batch)
    plan = {'identity': identity, 'batches': batches,
            'coverage': {'captured_frames': len(rows), 'selected_images': selected,
                         'near_duplicate_candidates_skipped': duplicates, 'idle_intervals_skipped': idle_skips,
                         'timeline_intervals': len(groups), 'candidate_intervals': slots, 'image_limit': MAX_IMAGES,
                         'planned_requests': len(batches)+1, 'limitation': LIMITATION}}
    check()
    atomic_json(manifest, plan)
    return plan
