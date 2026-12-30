"""Write a self-contained engineering view next to the comparison videos."""
import json
from pathlib import Path

from tools.cue_demo import read

PARTS = ('brows', 'eyes', 'mouth')
NAMES = dict(level='平缓眉', worried='困扰眉', sharp='锐利眉',
             drooping='下垂眼', upswept='上挑眼', half='半睁眼',
             short='短嘴线', short_downturned='下弯嘴', smile='微笑嘴', parted='微张嘴')
# Reference intentions belong to the example, never infer them for custom recipes.
INTENTIONS = ('生气', '不屑', '开心', '困惑', '悲伤')


def describe(plan, example):
    result = {}
    default = plan['default_strength']
    for panel, variants in plan['styles'].items():
        rows = [dict(name='原重放', parts=[None] * 3)]
        for index, style in enumerate(variants):
            if panel == 'combined':
                name = (INTENTIONS[index] if variants == example else f'组合 {index + 1}')
            else:
                name = NAMES[style[panel]['preset']]
            parts = []
            for part in PARTS:
                if part not in style:
                    parts.append(None)
                    continue
                choice = style[part]
                parts.append([NAMES[choice['preset']], choice.get('strength', default)])
            rows.append(dict(name=name, parts=parts))
        result[panel] = rows
    if len(result.get('combined', [])) == 6:
        result['detail'] = result['combined']
    return dict(panels=result, fps=plan['fps'], count=len(plan['tracks']['base']), default=default)


def publish(root):
    plan = read(root / 'comparison.json')
    example = Path(__file__).resolve().parents[1] / 'docs/guides/expressions.example.json'
    data = describe(plan, read(example)['combined'])
    template = Path(__file__).with_suffix('.html').read_text(encoding='utf8')
    html = template.replace('__DATA__', json.dumps(data, ensure_ascii=False))
    (root / 'index.html').write_text(html, encoding='utf8')
