import html
import json


def short(value, words):
    if not isinstance(value, str):
        raise ValueError('Expected report text')
    return ' '.join(value.split()[:words])


def validate_report(value):
    if not isinstance(value, dict) or not isinstance(value.get('observations'), list):
        raise ValueError('Model did not return a report object')
    return {
        'headline': short(value['headline'], 10),
        'summary': short(value['summary'], 35),
        'observations': [short(x, 18) for x in value['observations'][:3]],
        'improvement': short(value['improvement'], 25),
        'alternative': short(value['alternative'], 25),
        'roast': short(value['roast'], 20),
    }


def local_report(metrics):
    return {'headline': 'The receipts stayed local.',
            'summary': 'The image queue reached its seven-day limit. This report uses capture metadata only; no AI activity interpretation was completed.',
            'observations': [f"Saved {metrics['frames']:,} screen samples before cleanup.",
                             'App presence is evidence of a visible window, not completed work.'],
            'improvement': 'Start Side-eye with a working vision model to get activity-based feedback.',
            'alternative': 'Use a local vision endpoint if you want screenshots to stay on this computer.',
            'roast': 'I brought the notebook. The brain missed the meeting.',
            'kind': 'Local fallback', 'metrics': metrics}


def render_html(report):
    e = lambda text: html.escape(str(text), quote=True)
    m = report['metrics']
    hours = m['hours']
    top = max(hours + [1])
    bars = ''.join(f'<rect x="{i*24+8}" y="{110-n/top*90:.1f}" width="15" height="{max(n/top*90, 1):.1f}" rx="2" fill="{"#F25BD0" if n else "#333333"}"/>' for i, n in enumerate(hours))
    obs = ''.join(f'<li>{e(item)}</li>' for item in report['observations'])
    coverage = report.get('coverage')
    evidence = (f"Visual sample: {coverage['selected_images']} of {coverage['captured_frames']:,} screenshots. Brief activities and small text changes may be missed."
                if coverage else '')
    apps = ''.join(f'<div class="app"><span>{e(name)}</span><span>{count*5/60:.1f} min sampled</span></div>' for name, count in m['apps'])
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:">
<title>Side-eye / {e(report['day'])}</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f2eb;color:#292d28;font:16px/1.55 'Bahnschrift',sans-serif}}main{{max-width:760px;margin:auto;padding:40px 28px}}header,.app,.meta{{display:flex;justify-content:space-between;gap:16px}}header{{border-bottom:1px solid #d9d9d0;padding-bottom:18px}}.brand{{font-weight:700}}.muted,small{{color:#666d63}}h1{{font:38px/1.12 Georgia,serif;letter-spacing:-1px;margin:30px 0 14px}}h2{{font-size:16px;margin:24px 0 8px}}.meta{{justify-content:flex-start;margin:24px 0;gap:40px}}.number{{font-size:26px;display:block}}figure{{margin:24px 0}}svg{{width:100%;height:auto}}.axis{{display:flex;justify-content:space-between;font-size:12px;color:#666d63}}.app{{padding:8px 0;border-bottom:1px solid #deded7;font-size:14px}}li{{margin:7px 0}}ul{{padding-left:20px}}.roast{{padding:18px 0;border-top:1px solid #d9d9d0;font:italic 21px/1.4 Georgia,serif;margin-top:28px}}footer{{font-size:12px;color:#666d63}}@media(max-width:480px){{main{{padding:24px 20px}}h1{{font-size:30px}}.meta{{gap:24px}}}}@media print{{body{{background:white}}main{{padding:0}}}}
body{{background:#101010;color:#ffffff}}main{{background:linear-gradient(145deg,rgba(242,91,208,.12),transparent 42%)}}header,.app{{border-color:#333333}}.muted,small,.axis,footer{{color:#b7b7b7}}h1{{font:600 36px/1.15 'Bahnschrift',sans-serif}}.roast{{border-color:#333333;font:500 20px/1.4 'Bahnschrift',sans-serif;color:#F25BD0}}@media print{{body{{background:white;color:#151515}}small,.muted,.axis,footer{{color:#555}}.roast{{color:#444444}}}}
</style></head><body><main><header><span class="brand">side-eye</span><span>{e(report['day'])}</span></header>
<p class="muted">Daily field notes · {e(report.get('kind','AI report'))}</p><h1>{e(report['headline'])}</h1><p>{e(report['summary'])}</p><p><small>{e(evidence)}</small></p>
<div class="meta"><div><span class="number">{m['sampled_minutes']:g}</span><small>minutes sampled</small></div><div><span class="number">{m['frames']:,}</span><small>screenshots</small></div></div>
<figure><svg viewBox="0 0 592 120" role="img" aria-labelledby="coverage-title coverage-desc"><title id="coverage-title">Screen samples by hour</title><desc id="coverage-desc">Hourly screenshot counts, from midnight to 11 pm. Gaps are unobserved time, not inactivity.</desc>{bars}</svg><div class="axis"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>24:00</span></div><figcaption><small>Capture coverage, not a productivity score. Each sample represents a five-second slot.</small></figcaption></figure>
<h2>What showed up</h2><ul>{obs}</ul>{apps}<h2>One small upgrade</h2><p>{e(report['improvement'])}</p><h2>Another way</h2><p>{e(report['alternative'])}</p><div class="roast">{e(report['roast'])}</div><footer>Screen evidence is incomplete. Confirm inferred tasks yourself. Reports stay here; raw images are deleted after a successful report or the seven-day limit.</footer></main></body></html>'''


def demo_report():
    return dict(day='2026-12-03', kind='Example · synthetic data',
                headline='A solid build. A few scenic detours.',
                summary='Most observed time went into a desktop prototype. Documentation appeared between editing sessions; a video break showed up later.',
                observations=['Worked on the prototype interface; completion is unconfirmed.',
                              'Compared capture and model integration approaches.',
                              'Returned to the editor after a video break.'],
                improvement='Keep one small acceptance checklist beside the editor. Finish a slice before opening another research thread.',
                alternative='Try a short capture-to-report test before polishing more screens.',
                roast='Your tabs formed a committee. Somehow, you still shipped code.',
                coverage={'selected_images': 32, 'captured_frames': 1440},
                metrics={'frames': 1440, 'sampled_minutes': 120, 'idle_samples': 50,
                         'hours': [0]*9+[240, 360, 120, 0, 180, 360, 180]+[0]*8,
                         'apps': [('Code.exe', 960), ('msedge.exe', 360), ('explorer.exe', 120)]})
