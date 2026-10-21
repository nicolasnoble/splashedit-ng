# The scene inspector's Video mode row (issue 202), driven through the GUI:
# pick 640x480 interlaced, save with Ctrl+S and read the saved scene; one
# Ctrl+Z puts 320x240 back, and a scene left at 320x240 saves no videoMode key
# (existing scene files do not change). Controls are clicked by name.
# usage: python3 videomodecheck.py <splashedit>   (needs a display: xvfb-run -a)
import json, os, re, shutil, subprocess, sys, tempfile

editor = os.path.abspath(sys.argv[1])
here = os.path.dirname(os.path.abspath(__file__))
example = os.path.join(here, '..', 'examples', 'courtyard')
fails = 0
ENV = dict(os.environ, SPLASHEDIT_REDUX='/nonexistent/pcsx-redux', SPLASHEDIT_PSXSPLASH='/nonexistent/psxsplash.ps-exe')


def check(name, ok, detail=''):
    global fails
    print(('ok   ' if ok else 'FAIL ') + name + ('' if ok else ': ' + str(detail)))
    fails += not ok


mid = None  # with SAVE_MID in the script: the settings as saved at that point
rects = {}


def run(args):
    """Runs the editor on a fresh courtyard copy (nothing selected, so the
    inspector shows the scene), then `args` and Ctrl+S; returns the saved
    scene's settings and the editor's output (without its list of controls)."""
    global mid, rects
    project = os.path.join(tempfile.mkdtemp(), 'courtyard')
    shutil.copytree(example, project)
    scene = os.path.join(project, 'courtyard.scene')
    snap = os.path.join(os.path.dirname(project), 'mid.scene')
    args = [a.replace('{scene}', scene).replace('{snap}', snap) for a in args]
    cmd = [editor, '--size', '1600x960', '--project', project, '--wait', '5'] + args + [
        '--key', 'ctrl+s', '--wait', '10', '--screenshot', os.path.join(project, 'shot.png')]
    r = subprocess.run(cmd, capture_output=True, text=True, env=ENV, timeout=120)
    mid = json.load(open(snap, encoding='utf-8'))['settings'] if os.path.exists(snap) else None
    lines = (r.stdout + r.stderr).strip().splitlines()
    missing = [l for l in lines if 'no such control drawn' in l]
    check('every control the script names was drawn', not missing, missing)
    rects = {}
    for l in lines:
        m = re.match(r'control (\S+) at (-?\d+),(-?\d+) (-?\d+),(-?\d+)$', l)
        if m: rects[m.group(1)] = tuple(int(v) for v in m.groups()[1:])
    out = '\n'.join(l for l in lines if not l.startswith('control '))
    return json.load(open(scene, encoding='utf-8'))['settings'], out


def click(name):
    return ['--click', '@' + name, '--wait', '3']


UNDO = ['--key', 'ctrl+z', '--wait', '3']
SAVE_MID = ['--key', 'ctrl+s', '--wait', '10', '--copy-file', '{scene}@{snap}', '--wait', '2']
PICK_HIRES = click('scene.videomode') + click('videomode/640x480 interlaced')

original = json.load(open(os.path.join(example, 'courtyard.scene'), encoding='utf-8'))['settings']
assert 'videoMode' not in original, 'the example already has a video mode'

s, out = run([])
check('save alone writes no videoMode key', 'videoMode' not in s, s)
check('the inspector reports 320x240', 'scene video: 320x240' in out, out[-300:])
check('the Video mode row is drawn', 'scene.videomode' in rects, sorted(k for k in rects if k.startswith('scene.')))

s, out = run(PICK_HIRES)
check('picking 640x480 interlaced lands in the saved scene', s.get('videoMode') == '640x480i', (s.get('videoMode'), out[-300:]))
check('the inspector reports 640x480i', 'scene video: 640x480i' in out, out[-300:])

s, out = run(PICK_HIRES + SAVE_MID + UNDO)
check('one Ctrl+Z puts 320x240 back',
      mid is not None and mid.get('videoMode') == '640x480i' and 'videoMode' not in s,
      (mid and mid.get('videoMode'), s.get('videoMode'), out[-300:]))

s, out = run(PICK_HIRES + click('scene.videomode') + click('videomode/320x240'))
check('picking 320x240 again removes the key', 'videoMode' not in s, (s.get('videoMode'), out[-300:]))

print(f'{fails} failures')
sys.exit(1 if fails else 0)
