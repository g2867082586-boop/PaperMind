"""Bundle only the three public sample images and their local F2 text predictions."""
import argparse
import base64
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / 'public_tools/samples'
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('results', type=Path, help='results.json from the three built-in pages in order')
args = parser.parse_args()
pages = json.loads((folder / 'samples.json').read_text(encoding='utf-8'))
predictions = json.loads(args.results.read_text(encoding='utf-8'))
for page, result in zip(pages, predictions, strict=True):
    jpg = folder / (page['id'] + '.jpg')
    if result['tag'] != 'F2' or (result['width'],result['height']) != (1500,2120):
        raise ValueError('Unexpected sample or model')
    page['image'] = 'data:image/jpeg;base64,' + base64.b64encode(jpg.read_bytes()).decode('ascii')
    page['lines'] = result['lines']
(root / 'demo/web/examples.js').write_text(
    'window.examples=' + json.dumps(pages, separators=(',', ':')) + ';\n',encoding='utf-8')
