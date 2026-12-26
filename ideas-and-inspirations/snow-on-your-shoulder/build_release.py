"""Package reviewed timing against the selected master and an isolated website checkout."""
import csv
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

from PIL import Image
from pypinyin import Style, lazy_pinyin

song = "snow-on-your-shoulder"
title = "去年的雪花 · Snow on Your Shoulder"
summary = "去年撑一把红伞，只有你的肩上落了雪。今年独自走到车站，我还是把伞往左边偏了偏。"
site = Path(sys.argv[1]) / 'website'
folder = site / 'data/songs' / song
base = Path('data/creative_projects/snow-on-your-shoulder-20261226')
analysis = Path('data/runs/snow-on-your-shoulder-20261226-analysis/analysis')
selected = base / 'selected'
source = Path(__file__).parent
audio = selected / (song + '-mul.mp3')
url = 'https://fun.lazying.art/#' + song
cover = 'assets/covers/' + song + '-16x9.png'
mp3url = 'https://lazyingart.github.io/MusiaSongs/audio/snow-on-your-shoulder-mul-20261226.mp3'


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def read(path):
    return json.loads(path.read_text())


def tokens_for(code, text):
    if code == 'en':
        return [dict(text=word) for word in text.split()]
    if code == 'ja':
        tokens = []
        for part in text.split():
            word, _, kana = part.partition(':')
            assert not re.search('[一-鿿]', word) or kana
            tokens.append(dict(text=word, **({'reading': kana} if kana else {})))
        return tokens
    toks = []
    for char, py in zip(text, lazy_pinyin(text, style=Style.TONE3, neutral_tone_with_five=True, errors=list)):
        if char == '，':
            toks[-1]['text'] += char
        else:
            toks.append(dict(text=char, pinyin={'落':'luo4', '巷':'xiang4', '了':'le5'}.get(char,py)))
    return toks


def line(code, row, idx):
    lang, ticks, *words = row
    if code == 'mul':
        code = lang
    text = words[['en','ja','zh-Hans'].index(code)]
    ts = list(map(float, ticks.split()))
    assert all(a < b for a, b in zip(ts,ts[1:]))
    tokens = tokens_for(code, text)
    if lang == code:
        assert len(tokens) == len(ts)-1, (text,ts)
    else:
        ts = [round(ts[0]+(ts[-1]-ts[0])*i/len(tokens),3) for i in range(len(tokens)+1)]
    for t,a,b in zip(tokens,ts,ts[1:]):
        t.update(start=a,end=b)
    visible = (' ' if code=='en' else '').join(t['text'] for t in tokens)
    return dict(id=f'l{idx:02d}', start=ts[0], end=ts[-1], text=visible, singableText=visible,
                sungLanguage=lang, role='lyric', tokens=tokens)


with (source / 'reviewed.tsv').open() as f:
    rows = list(csv.reader(f,delimiter='\t'))[1:]
spec = {
    'mul': ('Mixed','Mixed','Latn+Hans+Jpan',['active-vocal','word-highlight']),
    'en': ('English','English','Latn',['translation','rough-highlight']),
    'ja': ('Japanese','日本語','Jpan',['translation','furigana','rough-highlight']),
    'zh-Hans': ('Mandarin Chinese','中文','Hans',['translation','pinyin','rough-highlight'])
}
info, tracks = [], {}
for code,(label,native,script,features) in spec.items():
    lang = dict(code=code,label=label,nativeLabel=native,script=script)
    rel = 'lyrics/mixed-vocal/'+code+'.json'
    lines = [line(code,r,i+1) for i,r in enumerate(rows)]
    assert all(a['end'] <= b['start'] for a,b in zip(lines,lines[1:]))
    track = dict(schema='fun.lazying.media.text-track.v1',version=1,mediaId=song,language=lang,lines=lines,
                 provenance=dict(vocalSet='mixed-vocal',correction='Whisper large-v3 ASR on vocals and mix in three languages without VAD; compared with original lyrics, listening and silence boundaries.'))
    tracks[code] = lines
    info.append(dict(**lang,features=features,path=rel))
    save(folder/rel,track)
    save(selected/'lyrics'/(code+'.json'),track)
active = tracks['mul']
(selected/'lyrics/corrected.txt').write_text(''.join(x['text']+'\n' for x in active))
for x in active:
    print(x['start'],x['end'],x['text'])

# Collapse short passing tones and reconcile the instrumental analysis with the bass.
changes = """0:G 4.296:Em 7.175:Am 10.031:G 15.813:C 17.276:Em 18.692:Am 21.571:G
27.376:C 30.256:Am 31.742:D 33.205:G 38.963:C 41.842:Am 43.282:D 44.768:G
47.601:C 49.087:D 50.480:B 52.036:Em 52.756:D 53.476:Am 54.915:A 56.401:D 59.466:B
60.976:Em 65.434:Am 68.313:D 69.753:G 70.473:D 71.192:G 74.072:C 75.511:Am 78.414:D
81.270:G 84.149:Em 87.028:Am 89.908:D 92.810:Bm 94.227:B 95.689:Em 97.802:D 98.592:C
101.448:Am 104.350:D 107.253:B 111.642:Em 114.521:Am 117.423:D 118.863:G 119.606:D 121.835:G
126.804:Am 132.284:D 132.934:G 138.670:Am 141.642:D 144.567:G 147.470:C 151.069:Am 153.275:D 156.061:G"""
starts = [v.split(':') for v in changes.split()]
chords = [dict(start=float(x[0]), end=float(y[0]), name=x[1]) for x,y in zip(starts,starts[1:]+[['162']])]
beats = read(analysis/'beats.json')
music = dict(key="G major", bpm=round(beats['tempo_bpm'],3),timeSignature='4/4',meterStatus='estimate',
             quality='analysis',chords=chords,beats=[dict(index=b['index'],time=round(b['time'],3)) for b in beats['beats']],
             chordSource='Instrumental and bass analysis, simplified for guitar; estimated chord changes.',
             beatSource='Beat tracking on the separated accompaniment.')
width,height=Image.open(base/'cover-16x9.png').size
assert abs(width/height-16/9)<.025
shutil.copyfile(base/'cover-16x9.png',site/cover)
assets = {key:dict(id=key,label=title,role=key,src=cover,mime='image/png',width=width,height=height) for key in ['cover','poster']}
label = '日本語 · English · 中文'
assets.update(alternateAudio=[],primaryAudio=dict(id=song+'-mul',label=label,role='vocal',languageCode='mul',
    lyricSetId='mixed-vocal',languageLabel=label,selectorLabel=label,src=mp3url,mime='audio/mpeg'))
common = dict(id=song,kind='song',title=title,artist='Musia',workId=song,displayTitle=title,edition=dict(status='selected'))
proof = dict(createdBy='Musia',aiGenerated=True,model='acestep-v15-xl-turbo',seed=122602,
             coverSource='Original winter station illustration with one red umbrella, generated for this song.',
             audioSha256=read(base/'candidates/batch-122602/completed.json')[0]['sha256'],
             publicMp3Sha256=hashlib.sha256(audio.read_bytes()).hexdigest(),analysisRun=str(analysis.parent),
             generationProject=str(base),lyricCorrection='ideas-and-inspirations/snow-on-your-shoulder/reviewed.tsv')
manifest = dict(**common,schema='fun.lazying.media.manifest.v1',version=1,assets=assets,
    description=summary,caption='去年的雪花落在肩头，今年你浮在我心上。',duration=162,canonicalUrl=url,
    localizedTitles={'en':'Snow on Your Shoulder','ja':'君の肩に降る雪','zh-Hans':'去年的雪花'},
    publication=dict(visibility='public',stage='published',listed=True),
    share=dict(title=title+' | Musia',description=summary,url=url,image=cover,siteName='Fun Lazying Art'),
    musical=music,textTracks=[],lyricSets=[dict(id='mixed-vocal',languageCode='mul',label=label,tracks=info)],
    timeline=dict(unit='seconds',lines=[{k:x[k] for k in ['id','start','end','text']} for x in active]),
    provenance=proof)
save(folder/'manifest.json',manifest)
save(selected/'manifest.json',dict(**proof,mp3=str(audio),lyrics=str(selected/'lyrics'),reviewedLineCount=len(active)))
catalog = read(site/'data/catalog.json')
item = dict(**common,summary=summary,manifest='data/songs/'+song+'/manifest.json',cover=cover,
            visibility='public',releaseStage='published',category='music',languages=list(spec),
            tags=['music','Christmas','folk','Japanese','Mandarin','English','chords'])
catalog['items']=[item]+[c for c in catalog['items'] if c['id']!=song]
save(site/'data/catalog.json',catalog)
