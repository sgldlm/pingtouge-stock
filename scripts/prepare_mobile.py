"""Stage a self-contained mobile bundle; exclude downloadable APKs and desktop-only files."""
from pathlib import Path
import shutil,gzip
ROOT=Path(__file__).resolve().parents[1]
stage=ROOT/'mobile-www'
# Never recursively remove a redirected or out-of-project path.
if stage.is_symlink() or stage.resolve()!=ROOT/'mobile-www' or stage.resolve().parent!=ROOT:
 raise SystemExit('Unsafe mobile staging directory')
if stage.exists():shutil.rmtree(stage)
shutil.copytree(ROOT/'www',stage,ignore=shutil.ignore_patterns('app','*.apk','app.ico','web.html','admin'))
# Android's asset packager strips .gz and inflates it. Make the native model
# format explicit so Tesseract requests the actual packaged .traineddata files.
for file in (stage/'vendor/ocr').glob('*.traineddata.gz'):
 file.with_suffix('').write_bytes(gzip.decompress(file.read_bytes()))
 file.unlink()
assert not list(stage.rglob('*.apk'))
print('Mobile bundle staged:',len(list(stage.rglob('*'))),'entries')
