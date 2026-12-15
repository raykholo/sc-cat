"""Reuse the sheets just checked by coat-golden during the same build."""
from pathlib import Path


class Frames:
    def __init__(self, preview, layout, enabled=False):
        self.preview = preview
        self.enabled = enabled
        self.coats = [(p.stem, preview.check.load(p))
                      for p in sorted((preview.ROOT/'coats').glob('*.json'))
                      if p.name != 'coat.schema.json'] if enabled else []
        self.columns = {next(a['first'] for a in layout['animations'] if a['name'] == pose): i
                        for i, pose in enumerate(('sit', 'walk', 'nap', 'look_up', 'loaf'))}
        self.sheets = {}

    def sheet(self, coat, amount):
        suffix = {0: '-chonk-0', .3: '', 1: '-chonk-1'}.get(amount)
        name = next((name for name, config in self.coats if config == coat), None)
        if name is None or suffix is None:
            return None
        path = self.preview.ROOT/f'.lane/coat-previews/{name}{suffix}.png'
        if path not in self.sheets:
            self.sheets[path] = self.preview.image.read(path)
        return self.sheets[path]

    def __call__(self, coat, n, w, atlas, mask, layout, amount=.3, size=1):
        sheet = self.sheet(coat, amount) if n in self.columns and size == 1 else None
        if sheet is None:
            return self.preview.frame(coat, n, w, atlas, mask, layout, amount, size)
        sw, sh, raw = sheet
        cw, ch = layout['cell_px']
        assert (sw, sh) == (cw*5, ch)
        col = self.columns[n]
        return b''.join(raw[(y*sw+col*cw)*4:(y*sw+(col+1)*cw)*4] for y in range(ch))

    def render(self, coat, out):
        sheet = self.sheet(coat, .3)
        if sheet is None:
            return self.preview.render(coat, out)
        self.preview.image.write(Path(out), *sheet)
